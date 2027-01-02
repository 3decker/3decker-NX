package dev.nxnative.android;
// PEANUTS: new file. Resolution scale: the size the game's picture is drawn at, as a factor of the size the game itself asks for, for every game (the host's
// DM_RES_SCALE, dm/gfx/vk_android/vka_resscale.inc: the game's render targets are made larger or smaller without the game knowing). A default in Settings › Game
// defaults and a row in each game's Picture settings, from the next start. It lives in this package because Ui.Setting, Prefs.of and Profile are
// package-private; the hooks are one line each (Prefs.GAME_SETTINGS, GameActivity.settingsEnv, GameSettings' Picture, MainActivity's Settings, the card Performance and picture), as ScreenMode's.

import android.content.Context;

import java.util.List;

public final class ResScale {
    private ResScale() {}

    static final String KEY = "res_scale";   // int: the factor in quarters (2 = 0.5x … 8 = 2x); absent: the default (the game's own key: Prefs.gameKey)
    static final int ONE = 4;
    private static final int[] QUARTERS = {2, 3, 4, 5, 6, 8};
    private static final String[] NAMES = {"0.5x", "0.75x", "1x (the game's own)", "1.25x", "1.5x", "2x"};
    private static final String[] SHORT = {"0.5x", "0.75x", "1x", "1.25x", "1.5x", "2x"};
    private static final String[] VALUE = {"0.5", "0.75", "1", "1.25", "1.5", "2"};   // DM_RES_SCALE's values
    static final String NOTE = "The size the game's picture is drawn at. Above 1x is sharper and heavier, below 1x is lighter. From the next start.";
    /** 3DECKER-NX: the default's note: a player who sets it here never opens the game's row, which says so (#3470) */
    static final String DEFAULT_NOTE = "The size the game's picture is drawn at. Above 1x is sharper and heavier, below 1x is lighter. From the next start. A few games stay at their own size: their settings say so.";

    // 3DECKER-NX begin: games whose reports show no target scaled at all ("0 images scaled": #136, #157, #409, #505): the engine for Adreno leaves targets a shader may
    // write as images at the game's size. The setting says so there instead of promising a change, and a switch of the game's own tries them too (off by default)
    static final String KEY_TRY = "res_scale_image";   // boolean, per game: DM_RES_SCALE_IMAGE
    private static final java.util.Set<String> UNSCALED = new java.util.HashSet<>(java.util.Arrays.asList(
            "010003F003A34000", "0100187003A36000",   // Pokemon: Let's Go, Pikachu! / Eevee!
            "0100DCA0064A6000",                       // Luigi's Mansion 3
            "010060700AC50000",                       // MARVEL ULTIMATE ALLIANCE 3 (#2990)
            // every report at a factor other than 1x has 0 images scaled and no scale-up (read on 1-1-2027; on Mali, whose engine has no such rule, those with reports do scale)
            "010044700DEB0000",  // Assassin's Creed IV: Black Flag (#1133 #1498 #2141 #2209 #6103)
            "0100EAE003A5A000",  // Fire Emblem Warriors (#3132 #4129 #4130 #6707 #6708)
            "01009040091E0000",  // Wolfenstein II (#3714 #3734 #4520 #6797: one scale-up, undone at once)
            "01006FE013472000",  // Mario Party Superstars (#2692 #2995 #7127 #8055)
            "0100F7B002340000",  // FIFA 18 (#5466 #6481)
            "0100216014472000",  // FIFA 22 (#3432 #5370 #6332)
            "0100544020572000",  // Atelier Yumia (#2950 #4418 #5571)
            "0100ABF008968000",  // Pokemon Sword (#2347: deduced, the same)
            "01008DB008C2C000",  // Pokemon Shield (#2586 #4661)
            "01004D300C5AE000",  // Kirby and the Forgotten Land (#905 #7333)
            "0100A8E016236000",  // Kirby's Dream Buffet (#3743)
            "01007E3006DDA000",  // Kirby Star Allies (#8191: deduced, one report with no count by rule)
            "01005EA01C0FC000",  // SONIC X SHADOW GENERATIONS (#8181)
            "0100111004460000",  // SONIC FORCES (#3719)
            "01004A4010FEA000",  // Bayonetta 3 (#6938 #7953)
            "01003AE01AA76000",  // Fate/Samurai Remnant (#1272 #4280)
            "01004A600EC0A000",  // Immortals Fenyx Rising (#1071 #1104)
            "0100965017338000",  // Super Mario Party Jamboree (#3010: deduced, the same)
            "010036B0034E4000",  // Super Mario Party (#7379)
            "0100A00019DE0000",  // Hades II (#1484: deduced from one short run, no count by rule)
            "01001C8016B4E000"));                     // EA SPORTS FIFA 23
    /** The Mali engine scales those targets always, but in these a compute shader writes them each frame and they stayed at the game's size (#2975, #3003) */
    private static final java.util.Set<String> UNSCALED_MALI = new java.util.HashSet<>(java.util.Arrays.asList(
            "0100F7B002340000",                       // FIFA 18: no pass scaled in nine reports, 8 to 10 images undone by a shader's write (#6039 #6703 #6706 #6907 #7143 #7462 #7479 #7692 #7790)
            "01001C8016B4E000"));                     // EA SPORTS FIFA 23
    /**
     * Of those, the ones where every report says that no pass was scaled, on both engines (FIFA 23: #3444, #3456, #3462, #3470 with no scale-up at all on Adreno; #2975, #3003,
     * #3427, #3452 with each one undone on Mali). A factor is not offered there and none is sent, whatever Settings says, until Try the scale in this game is on
     */
    private static final java.util.Set<String> FIXED = new java.util.HashSet<>(java.util.Arrays.asList("01001C8016B4E000"));   // EA SPORTS FIFA 23
    static final String UNSCALED_NOTE = "This game stays at its own size: the scale does nothing in it yet.";
    static final String TRYING_NOTE = "Being tried in this game: it can look wrong or change nothing.";
    static final String TRY_NOTE = "A test. Scales pictures this game keeps at its own size. Turn it off if something looks wrong. From the next start.";

    static boolean unscaled(String id, String flavor) { return id != null && ("mali".equals(flavor) ? UNSCALED_MALI : UNSCALED).contains(id.toUpperCase(java.util.Locale.ROOT)); }
    static boolean trying(Context c, String id) { return id != null && Prefs.of(c).getBoolean(Prefs.gameKey(KEY_TRY, id), false); }
    /** A factor changes nothing in this game now: a step of it (Heat guard, AutoTune, Heat mode) would do nothing, and the player would be told that it did */
    static boolean idle(Context c, String id) { return unscaled(id, BuildConfig.NX_FLAVOR) && !trying(c, id); }
    /** The game runs at its own size and the setting has no choices */
    public static boolean fixed(Context c, String id) { return id != null && FIXED.contains(id.toUpperCase(java.util.Locale.ROOT)) && !trying(c, id); }
    /** What the game's row and the panel say about it: null for a game the scale works in */
    static String own(Context c, String id, String works) { return trying(c, id) ? TRYING_NOTE : unscaled(id, BuildConfig.NX_FLAVOR) ? UNSCALED_NOTE : works; }

    /** The switch under the game's row: in the games named above, and in any other once it has a factor (one the list does not know yet, or where only some pictures scale); else null */
    static Ui.Setting tryRow(MainActivity a, Game g, Runnable done) {
        String id = g.titleId;
        if (!trying(a, id) && !unscaled(id, BuildConfig.NX_FLAVOR) && (quarters(a, id) == ONE || Pack.guestVulkan(id))) return null;
        return new Ui.Setting(a, "🧪", "Try the scale in this game", null).toggle(a, trying(a, id), (b, on) -> {
            if (on) Prefs.of(a).edit().putBoolean(Prefs.gameKey(KEY_TRY, id), true).commit(); else Prefs.of(a).edit().remove(Prefs.gameKey(KEY_TRY, id)).commit();
            done.run();
        }).note(TRY_NOTE).sub();
    }
    // 3DECKER-NX end

    private static int index(int quarters) {
        for (int i = 0; i < QUARTERS.length; i++) if (QUARTERS[i] == quarters) return i;
        return 2;   // anything else stored: 1x
    }

    /** The default for every game, in quarters (1x when nothing is chosen) */
    static int global(Context c) {
        if (!Prefs.of(c).contains(KEY)) { int l = LightMode.scaleQuarters(c); if (l > 0) return l; }   // 3DECKER-NX: Light mode's default on an older phone
        return QUARTERS[index(Prefs.of(c).getInt(KEY, ONE))];
    }

    public static void global(Context c, int quarters) {
        Prefs.of(c).edit().remove(LEGACY_ONE).commit();   // 3DECKER-NX: the player's own pick replaces a 1x kept from before Light mode
        if (quarters == ONE && LightMode.scaleQuarters(c) == 0) Prefs.of(c).edit().remove(KEY).commit();   // 3DECKER-NX: 1x picked under Light mode is kept as a choice
        else Prefs.of(c).edit().putInt(KEY, quarters).commit();
    }

    // 3DECKER-NX begin: before Light mode (1.5.3) a 1x picked in Settings was stored as no setting at all (global above removed the key), so Light mode read it
    // as "nothing chosen" and started those players' games at 0.75x or 0.5x. A 1x picked then and a default never touched left the same prefs, so they cannot be
    // told apart: an install that ran before Light mode (the system driver's facts kept, which the launcher's first GPU probe writes, and no GPU name kept for
    // Light mode, which 1.5.3's probe writes) keeps the 1x it played at, once. An install that already ran 1.5.3 or 1.5.4 is left as it is (it has played at
    // Light mode's scale, and a 1x picked there was stored), as is a new install. Picking Light mode or a scale later replaces the kept 1x (LEGACY_ONE).
    static final String LEGACY_CHECKED = "res_scale_legacy_checked";   // boolean: the check ran on this install
    static final String LEGACY_ONE = "res_scale_legacy_1x";   // boolean: KEY holds the 1x kept by the check, not a pick of the player's

    /** Whether the check keeps 1x: no scale stored, the install ran before Light mode, and Light mode never ran or was set on it */
    static boolean keepsLegacyOne(boolean scaleStored, boolean ranBefore, boolean lightModeRan, boolean lightModeSet) {
        return !scaleStored && ranBefore && !lightModeRan && !lightModeSet;
    }

    /** Once per install, before the first GPU probe of the process can write Light mode's GPU name (NxApp) */
    static void keepLegacyOne(Context c) {
        android.content.SharedPreferences p = Prefs.of(c);
        if (p.getBoolean(LEGACY_CHECKED, false)) return;
        android.content.SharedPreferences.Editor e = p.edit().putBoolean(LEGACY_CHECKED, true);
        if (keepsLegacyOne(p.contains(KEY), p.contains("vk_facts@" + Recommend.SYSTEM), p.contains(LightMode.GPU_KEY), p.contains(LightMode.KEY)))
            e.putInt(KEY, ONE).putBoolean(LEGACY_ONE, true);
        e.commit();
    }

    /** Light mode picked in Settings: a 1x kept by the check gives way to it */
    static void lightModePicked(Context c) {
        android.content.SharedPreferences p = Prefs.of(c);
        if (p.getBoolean(LEGACY_ONE, false)) p.edit().remove(LEGACY_ONE).remove(KEY).commit();
    }
    // 3DECKER-NX end

    static boolean own(Context c, String id) { return Prefs.of(c).contains(Prefs.gameKey(KEY, id)); }

    /** The factor a game starts with, in quarters */
    static int quarters(Context c, String id) { return fixed(c, id) ? ONE : QUARTERS[index(Prefs.of(c).getInt(Prefs.gameKey(KEY, id), unset(c, id)))]; }

    /** 3DECKER-NX: the factor of a game without its own: the default, lower with Memory › Save the most unless the player picked a default */
    private static int unset(Context c, String id) { return Prefs.of(c).contains(KEY) ? global(c) : MemLevel.scale(MemLevelUi.level(c, id), global(c)); }

    public static void set(Context c, String id, Integer quarters) {
        if (quarters == null) Prefs.of(c).edit().remove(Prefs.gameKey(KEY, id)).commit();
        else Prefs.of(c).edit().putInt(Prefs.gameKey(KEY, id), quarters).commit();
    }

    /** 3DECKER-NX: the factor this run of the game started with (env, in the game's own process), in quarters; 0 before a start */
    private static int runStart;
    /** This run's game has no scale (idle): Heat guard and AutoTune take no step of it, and do not tell the player that they did */
    private static boolean runFixed;

    /** The host's line: none at 1x */
    static void env(Context c, String id, List<String> env) {
        int q = AutoAdjust.startScale(c, id, quarters(c, id));   // 3DECKER-NX: lower where Automatic tuning found that good for this game
        runStart = q;
        runFixed = idle(c, id);
        ThermalGuard.newRun();   // 3DECKER-NX: Heat guard starts each run with nothing held
        if (q != ONE) env.add("DM_RES_SCALE=" + VALUE[index(q)]);
        if (trying(c, id)) env.add("DM_RES_SCALE_IMAGE=1");   // 3DECKER-NX: at 1x too: the scale can be changed while the game runs
    }

    // 3DECKER-NX begin: the in-game panel's row (SidePanel.resScaleRow), the same per-game setting as Game settings' row
    /** The value the row shows: the factor, "(default)" when the game has no choice of its own */
    static String value(Context c, String id) { return fixed(c, id) ? NAMES[index(ONE)] : SHORT[index(quarters(c, id))] + (own(c, id) ? "" : " (default)"); }
    /** The choices: Default (the Settings default's factor) first, then each factor */
    static String[] labels(Context c, String id) {
        String[] labels = new String[NAMES.length + 1];
        labels[0] = unset(c, id) == global(c) ? "Default (Settings: " + SHORT[index(global(c))] + ")" : "Default (Memory: " + SHORT[index(unset(c, id))] + ")";
        System.arraycopy(NAMES, 0, labels, 1, NAMES.length);
        return labels;
    }
    static int checked(Context c, String id) { return own(c, id) ? index(quarters(c, id)) + 1 : 0; }
    /** A choice from labels: 0 Default, else the factor */
    static void pick(Context c, String id, int w) { set(c, id, w == 0 ? null : QUARTERS[w - 1]); }
    /** The stored factor sent to the running game at once (a DM_CTL line, as CrtFilter's): its render targets follow it within a frame or two (both Switch 1
     *  engines take it live: vk_android and the Mali flavor's vk_android_mali, vka_resscale.inc vka_rs_live) */
    static void push(Context c, String id) {
        if (runStart == 0) return;
        ThermalGuard.userSet();   // the player's choice ends Heat guard's steps
        HeatMode.userRes();
        AutoAdjust.userRes();
        sendLive(c, quarters(c, id));
    }

    /** The factor the running game is at now (its start's, or the last one sent), in quarters; 0 before a start */
    static int live() { return runStart; }

    /** Sends a factor to the running game without saving it (push for the saved one; Heat guard, ThermalGuard, for its steps). False when it could not be sent */
    static boolean sendLive(Context c, int q) {
        if (runStart == 0) return false;
        java.io.File ext = c.getExternalFilesDir(null);   // GameActivity's DM_CTL: <app files>/ctl.txt (only the running game reads it)
        if (ext == null) return false;
        try (java.io.FileWriter w = new java.io.FileWriter(new java.io.File(ext, "ctl.txt"), true)) {
            w.write("env DM_RES_SCALE=" + VALUE[index(q)] + "\n");
            runStart = q;   // (this run is at it now: nothing left for a restart)
            return true;
        } catch (java.io.IOException e) { Native.note("[RED] Resolution scale: the setting could not be sent to the game (" + e.getMessage() + "); it applies at the next start"); return false; }
    }

    /** The next factor down (quarters), 0 at 0.5x and in a run whose game has no scale */
    static int lower(int q) { if (runFixed) return 0; return below(q); }
    /** As lower, for any game */
    static int below(int q) { int i = index(q); return i > 0 ? QUARTERS[i - 1] : 0; }
    /** The next factor up (quarters), 0 at 2x */
    static int higher(int q) { int i = index(q); return i + 1 < QUARTERS.length ? QUARTERS[i + 1] : 0; }
    /** A factor in short words ("0.75x") */
    static String name(int q) { return SHORT[index(q)]; }
    // 3DECKER-NX end

    /** The game's row in Picture */
    static Ui.Setting row(MainActivity a, Game g, Runnable done) {
        String id = g.titleId;
        if (fixed(a, id)) return new Ui.Setting(a, "🔍", "Resolution scale", null).value(value(a, id)).note(UNSCALED_NOTE);   // 3DECKER-NX: said, not offered
        Ui.Setting s = new Ui.Setting(a, "🔍", "Resolution scale", v -> {
            new dev.peanuts.ui.Sheet(a).setTitle("Resolution scale for " + g.name).setMessage(own(a, id, NOTE)).setSingleChoiceItems(labels(a, id), checked(a, id), (x, w) -> {
                pick(a, id, w);
                x.dismiss();
                done.run();
            }).setNegativeButton("Cancel", null).show();
        }).value(value(a, id)).chevron(a);
        return s.note(own(a, id, NOTE));
    }

    /** Settings › Performance and picture */
    static Ui.Setting defaultRow(MainActivity a) {
        Ui.Setting[] s = new Ui.Setting[1];
        s[0] = new Ui.Setting(a, "🔍", "Resolution scale", v -> new dev.peanuts.ui.Sheet(a).setTitle("Resolution scale")
                .setSingleChoiceItems(NAMES, index(global(a)), (d, w) -> {
                    global(a, QUARTERS[w]);
                    s[0].value(NAMES[index(global(a))]);
                    d.dismiss();
                }).setNegativeButton("Cancel", null).show()).chevron(a);
        return s[0].value(NAMES[index(global(a))]).note(DEFAULT_NOTE);
    }
}
