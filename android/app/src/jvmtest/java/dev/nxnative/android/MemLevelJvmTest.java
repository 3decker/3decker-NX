package dev.nxnative.android;

import java.util.Arrays;
import java.util.List;

/** MemLevel: what each level of Game settings › Memory gives the host (test_android_exit_cause.py) */
public final class MemLevelJvmTest {
    static void eq(Object got, Object want, String what) { if (!want.equals(got)) throw new AssertionError(what + ": " + got + ", not " + want); }

    public static void main(String[] a) {
        String id = "0100EC9010258000", needs = "010069401ADB8000";
        long gb8 = 8L << 30;
        eq(MemLevel.lines(MemLevel.AUTO, id, gb8), List.of(), "Automatic gives no line");
        for (int q : new int[] {2, 3, 4, 5, 6, 8}) for (int l : new int[] {MemLevel.AUTO, MemLevel.ROOM, MemLevel.SAVE}) eq(MemLevel.scale(l, q), q, "the scale is as it was");
        eq(MemLevel.lines(MemLevel.ROOM, id, gb8), List.of("DM_ALLOC_BIG_ALIGN=0"), "room");
        eq(MemLevel.lines(MemLevel.ROOM, needs, gb8), List.of(), "a game that needs the alignment keeps it");
        eq(MemLevel.lines(MemLevel.SAVE, id, 12L << 30), List.of(), "Save memory is RAM saver alone");
        eq(MemLevel.lines(MemLevel.SAVE, id, 0), List.of(), "Save memory, memory not known");
        eq(MemLevel.lines(MemLevel.SAVE, id, 7439L << 20), Arrays.asList("DM_VK_UPLOAD_INFLIGHT_MB=32", "DM_NUP_CACHE_MB=32"), "Save memory on an 8 GB phone (#695)");
        eq(MemLevel.lines(MemLevel.AUTO, id, 7439L << 20), List.of(), "Automatic gives no line on an 8 GB phone either");
        eq(MemLevel.lines(MemLevel.MOST, id, gb8), Arrays.asList("DM_VK_IMG_RESERVE_MB=1024", "DM_VK_UPLOAD_INFLIGHT_MB=32", "DM_NUP_CACHE_MB=32"), "most");
        eq(MemLevel.lines(MemLevel.MOST, id, 3L << 30).get(0), "DM_VK_IMG_RESERVE_MB=512", "never under the automatic floor");
        eq(MemLevel.lines(MemLevel.MOST, id, 0).size(), 2, "memory not known");
        eq(MemLevel.scale(MemLevel.MOST, 4), 3, "0.75x");
        eq(MemLevel.scale(MemLevel.MOST, 2), 2, "a lower default stays");
        eq(MemLevel.level(0, false), MemLevel.AUTO, "nothing stored");
        eq(MemLevel.level(0, true), MemLevel.SAVE, "RAM saver turned on before this setting");
        eq(MemLevel.level(MemLevel.ROOM, true), MemLevel.ROOM, "room");
        eq(MemLevel.level(99, false), MemLevel.AUTO, "a value from elsewhere");
        eq(MemLevel.offered(id).length, 4, "four levels");
        eq(MemLevel.offered(needs).length, 3, "no room level");
        String ds = "0100309016E7A000"; List<String> astc = List.of("DM_VK_MALI_TEX_OUTPUT=1");
        eq(MemLevel.maliTextures(ds, 7439L << 20), astc, "Demon Slayer's textures on an 8 GB Mali phone (#3438)");
        eq(MemLevel.maliTextures(ds.toLowerCase(java.util.Locale.ROOT), 5L << 30), astc, "6 GB, the ID in small letters");
        eq(MemLevel.maliTextures(ds, 11L << 30), List.of(), "12 GB: as before");
        eq(MemLevel.maliTextures(ds, 0), List.of(), "memory not known: as before");
        eq(MemLevel.maliTextures(id, gb8), List.of(), "another game: as before");
        eq(MemLevel.maliTextures(null, gb8), List.of(), "no title");
        for (String s : MemLevel.NEEDS_ALIGN) System.out.println("needs " + s);
        System.out.println("ok");
    }
}
