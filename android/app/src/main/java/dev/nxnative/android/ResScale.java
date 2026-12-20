package dev.nxnative.android;
// PEANUTS: new file. Resolution scale: the size the game's picture is drawn at, as a factor of the size the game itself asks for, for every game (the host's
// DM_RES_SCALE, dm/gfx/vk_android/vka_resscale.inc: the game's render targets are made larger or smaller without the game knowing). A default in Settings › Game
// defaults and a row in each game's Picture settings, from the next start. It lives in this package because Ui.Setting, Prefs.of and Profile are
// package-private; the hooks are one line each (Prefs.GAME_SETTINGS, GameActivity.settingsEnv, GameSettings' Picture, MainActivity's Settings, the card Performance and picture), as ScreenMode's.

import android.content.Context;

import java.util.List;

final class ResScale {
    private ResScale() {}

    static final String KEY = "res_scale";   // int: the factor in quarters (2 = 0.5x … 8 = 2x); absent: the default (the game's own key: Prefs.gameKey)
    static final int ONE = 4;
    private static final int[] QUARTERS = {2, 3, 4, 5, 6, 8};
    private static final String[] NAMES = {"0.5x", "0.75x", "1x (the game's own)", "1.25x", "1.5x", "2x"};
    private static final String[] SHORT = {"0.5x", "0.75x", "1x", "1.25x", "1.5x", "2x"};
    private static final String[] VALUE = {"0.5", "0.75", "1", "1.25", "1.5", "2"};   // DM_RES_SCALE's values
    static final String NOTE = "The size the game's picture is drawn at. Above 1x is sharper and heavier, below 1x is lighter. From the next start.";

    private static int index(int quarters) {
        for (int i = 0; i < QUARTERS.length; i++) if (QUARTERS[i] == quarters) return i;
        return 2;   // anything else stored: 1x
    }

    /** The default for every game, in quarters (1x when nothing is chosen) */
    static int global(Context c) {
        if (!Prefs.of(c).contains(KEY)) { int l = LightMode.scaleQuarters(c); if (l > 0) return l; }   // 3DECKER-NX: Light mode's default on an older phone
        return QUARTERS[index(Prefs.of(c).getInt(KEY, ONE))];
    }

    static void global(Context c, int quarters) {
        if (quarters == ONE && LightMode.scaleQuarters(c) == 0) Prefs.of(c).edit().remove(KEY).commit();   // 3DECKER-NX: 1x picked under Light mode is kept as a choice
        else Prefs.of(c).edit().putInt(KEY, quarters).commit();
    }

    static boolean own(Context c, String id) { return Prefs.of(c).contains(Prefs.gameKey(KEY, id)); }

    /** The factor a game starts with, in quarters */
    static int quarters(Context c, String id) { return QUARTERS[index(Prefs.of(c).getInt(Prefs.gameKey(KEY, id), global(c)))]; }

    static void set(Context c, String id, Integer quarters) {
        if (quarters == null) Prefs.of(c).edit().remove(Prefs.gameKey(KEY, id)).commit();
        else Prefs.of(c).edit().putInt(Prefs.gameKey(KEY, id), quarters).commit();
    }

    /** 3DECKER-NX: the factor this run of the game started with (env, in the game's own process), in quarters; 0 before a start */
    private static int runStart;

    /** The host's line: none at 1x */
    static void env(Context c, String id, List<String> env) {
        int q = quarters(c, id);
        runStart = q;
        ThermalGuard.newRun();   // 3DECKER-NX: Heat guard starts each run with nothing held
        if (q != ONE) env.add("DM_RES_SCALE=" + VALUE[index(q)]);
    }

    // 3DECKER-NX begin: the in-game panel's row (SidePanel.resScaleRow), the same per-game setting as Game settings' row
    /** The value the row shows: the factor, "(default)" when the game has no choice of its own */
    static String value(Context c, String id) { return SHORT[index(quarters(c, id))] + (own(c, id) ? "" : " (default)"); }
    /** The choices: Default (the Settings default's factor) first, then each factor */
    static String[] labels(Context c) {
        String[] labels = new String[NAMES.length + 1];
        labels[0] = "Default (Settings: " + SHORT[index(global(c))] + ")";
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

    /** The next factor down (quarters), 0 at 0.5x */
    static int lower(int q) { int i = index(q); return i > 0 ? QUARTERS[i - 1] : 0; }
    /** The next factor up (quarters), 0 at 2x */
    static int higher(int q) { int i = index(q); return i + 1 < QUARTERS.length ? QUARTERS[i + 1] : 0; }
    /** A factor in short words ("0.75x") */
    static String name(int q) { return SHORT[index(q)]; }
    // 3DECKER-NX end

    /** The game's row in Picture */
    static Ui.Setting row(MainActivity a, Game g, Runnable done) {
        String id = g.titleId;
        Ui.Setting s = new Ui.Setting(a, "🔍", "Resolution scale", v -> {
            new dev.peanuts.ui.Sheet(a).setTitle("Resolution scale for " + g.name).setSingleChoiceItems(labels(a), checked(a, id), (x, w) -> {
                pick(a, id, w);
                x.dismiss();
                done.run();
            }).setNegativeButton("Cancel", null).show();
        }).value(value(a, id)).chevron(a);
        return s.note(NOTE);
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
        return s[0].value(NAMES[index(global(a))]).note(NOTE);
    }
}
