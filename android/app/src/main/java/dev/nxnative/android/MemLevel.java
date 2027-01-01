package dev.nxnative.android;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Set;

/**
 * 3DECKER-NX: Game settings › Memory, what each level gives the host. Two different things that must not be mixed: ROOM gives the game's own heap (the fixed amount a
 * console gives it) more usable room and saves the phone nothing; SAVE and MOST make the app hold less of the phone's RAM and give the game's heap nothing.
 * <ul>
 * <li>AUTO: no line at all, as before this setting</li>
 * <li>ROOM: DM_ALLOC_BIG_ALIGN=0. The game's blocks of 64 KB and more are no longer moved to a 64 KB boundary, which leaves up to 60 KB unused before each
 *     (dm/host/sa_align.h; up to 120 MB in Streets of Rage 4's report #545)</li>
 * <li>SAVE: RAM saver (Prefs.ramSaver, which GameActivity passes on its own); on a phone of 8 GB or less also MOST's two smaller buffers, which cost loading time and
 *     never the picture (report #695: The Hinokami Chronicles ended by Android on 8 GB while it loaded, with RAM saver on)</li>
 * <li>MOST: RAM saver, a fixed eighth of the RAM kept out of the texture cache (vka_texlimit.h vktl_reserve), 32 MB of upload buffers in flight instead of 256
 *     (vka_dev.c vka_up_throttle) and 32 MB of unpacked game files kept instead of 128 (nup_image.h), and 0.75x as the default scale (ResScale)</li>
 * </ul>
 * The lines go before the player's own (Advanced, env.txt, Extra environment), which win. No Android classes (JVM test); MemLevelUi stores and shows it.
 */
final class MemLevel {
    private MemLevel() {}

    static final int AUTO = 0, ROOM = 1, SAVE = 2, MOST = 3;
    static final String[] NAMES = {"Automatic", "More room for the game", "Save memory", "Save the most"};
    static final String[] NOTES = {
            "As the app decides for this phone.",
            "For a game that runs out of its own memory. It does not free the phone's memory. If the game gets worse, go back to Automatic.",
            "For a phone short of memory. The same as RAM saver: textures go to a file, which needs gigabytes free.",
            "RAM saver, fewer textures kept, and 0.75x scale if you did not pick one. Loads slower and can stutter more."};

    /** Games whose engine needs its large blocks aligned (alloc_big_align on in their profile): without it they crash, so ROOM is not for them */
    static final Set<String> NEEDS_ALIGN = Collections.unmodifiableSet(new HashSet<>(Arrays.asList(
            "01003FC01670C000", "010045C014650000", "01008D7016438000",   // 13 Sentinels: Aegis Rim
            "010054B01AD92000", "010069401ADB8000")));                    // Unicorn Overlord

    /** Games Android closed for memory on Mali phones of 8 GB or less while their unpacked textures took most of it (maliTextures) */
    static final Set<String> MALI_TEXTURES = Collections.unmodifiableSet(new HashSet<>(Arrays.asList(
            "0100309016E7A000", "0100285016010000", "01004B2016E7C000",   // Demon Slayer -Kimetsu no Yaiba- The Hinokami Chronicles, and its Japanese and Korean releases
            "0100AD80208A8000", "01001080208AA000",   // the second one, and its Korean release (#6453, #6714, #2868)
            "0100F2200C984000",    // Mortal Kombat 11 (#6047)
            "01006560184E6000",    // Mortal Kombat 1 (#4698, #6602)
            "01001040220E8000",    // Troublemaker (#6688, #6722)
            "010093C01F256000")));   // MOBILE SUIT GUNDAM SEED BATTLE DESTINY REMASTERED (#7264, #7269, #7277)

    static final long SMALL_RAM = 17L << 29;   // 8.5 GiB: what an 8 GB phone reports is under 8

    static boolean roomFits(String titleId) { return titleId != null && !NEEDS_ALIGN.contains(titleId.toUpperCase(Locale.ROOT)); }

    /** The level a game is at: the stored one (ROOM or MOST: 0 for none), else SAVE when the player turned RAM saver on for the game */
    static int level(int stored, boolean ownRamSaverOn) { return stored == ROOM || stored == MOST ? stored : ownRamSaverOn ? SAVE : AUTO; }

    /** The levels a game can be put at */
    static int[] offered(String titleId) { return roomFits(titleId) ? new int[] {AUTO, ROOM, SAVE, MOST} : new int[] {AUTO, SAVE, MOST}; }

    /** The host's lines of a level; RAM saver's own are GameActivity's. ramBytes: the phone's memory, 0 when unknown */
    static List<String> lines(int level, String titleId, long ramBytes) {
        List<String> out = new ArrayList<>();
        if (level == ROOM && roomFits(titleId)) out.add("DM_ALLOC_BIG_ALIGN=0");
        boolean small = ramBytes > 0 && ramBytes <= SMALL_RAM;
        if (level == MOST || level == SAVE && small) {
            if (level == MOST && ramBytes > 0) out.add("DM_VK_IMG_RESERVE_MB=" + Math.max(512, ramBytes / 8 >> 20));   // (never under the automatic rule's own floor)
            out.add("DM_VK_UPLOAD_INFLIGHT_MB=32");
            out.add("DM_NUP_CACHE_MB=32");
        }
        return out;
    }

    /**
     * The Mali engine unpacks a game's BC textures to four bytes a pixel, four to eight times their size, as Arm's GPUs do not read them. On a phone of 8 GB or less the games
     * here were closed by Android for it, so their colour textures are packed again as ASTC 4x4, one byte a pixel (vka_tex.c vka_astc_eligible; normal maps and HDR ones stay
     * unpacked). A little detail is lost and a load has more work, so phones with more memory, or an unknown amount, keep them as they were. ramBytes as in lines()
     */
    static List<String> maliTextures(String titleId, long ramBytes) {
        boolean small = ramBytes > 0 && ramBytes <= SMALL_RAM;
        return small && titleId != null && MALI_TEXTURES.contains(titleId.toUpperCase(Locale.ROOT)) ? Collections.singletonList("DM_VK_MALI_TEX_OUTPUT=1") : Collections.emptyList();
    }

    /** The scale a game starts at, in quarters, when neither the game nor Settings has one of the player's: MOST at most 0.75x */
    static int scale(int level, int quarters) { return level == MOST ? Math.min(quarters, 3) : quarters; }
}
