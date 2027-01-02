package dev.nxnative.android;
// 3DECKER-NX: new file. Battery saver (Settings › Performance and picture, and each game's Game settings › Speed). It only combines switches the app already has, at the
// game's next start: the GPU clock floor off (GpuClock Off, DM_VK_GPU_FLOOR=0: the driver's own clock governor; on a Galaxy Z Fold6 with Turnip and NSMBU Deluxe the floor at the
// highest clock was 1000 MHz and +2.0 W against 231 MHz and +1.3 W without it, both at 60 fps, 2026-12-20), Handheld as the Console mode default where the game lets
// the player choose it (ScreenMode), the Heat guard on unless the player turned it off (ThermalGuard), frame generation off unless the player turned it on for this
// game (Lsfg.on), and a game whose own rate is 30 fps (game.tsv fps_target 30 or fps_limit 30) kept at 30 when the player chose no cap for it: a recommended or
// Settings-wide 60 is not taken (Prefs.recCap, Prefs.fpsCap). A 60 fps game keeps 60: a 30 fps cap can slow a game made for 60 down (LightMode's note).
// Each game's own choice (its Console mode, its frame rate cap, its frame generation) still wins; lines of env.txt or the game's own come later and win too.

import android.content.Context;
import android.content.SharedPreferences;

import java.util.List;

final class BatterySaver {
    private BatterySaver() {}

    static final String KEY = "battery_saver";   // boolean; per game: Prefs.gameKey(KEY, id), absent = Settings'
    static final String NOTE = "Cooler and longer on the battery: the GPU clock is left to the phone, Handheld where the game allows it, the Heat guard on and no frame generation unless you turn it on for a game. 30 fps games stay at 30; 60 fps games keep 60. Switch 2 games: only the GPU clock. From the next start.";

    /** Settings' value, the default for every game (off) */
    static boolean global(Context c) { return Prefs.of(c).getBoolean(KEY, false); }
    static void global(Context c, boolean on) { Prefs.of(c).edit().putBoolean(KEY, on).commit(); }

    static boolean own(Context c, String id) { return id != null && Prefs.of(c).contains(Prefs.gameKey(KEY, id)); }
    /** On for this game: with Battery on its Performance card (BatteryMode), else its own choice, else Settings' */
    static boolean on(Context c, String id) {
        SharedPreferences p = Prefs.of(c);
        return id == null ? global(c) : BatteryMode.on(p, id) || p.getBoolean(Prefs.gameKey(KEY, id), global(c));
    }
    /** null: back to Settings'. The player's word here ends what Battery on the Performance card turned on */
    static void set(Context c, String id, Boolean v) {
        BatteryMode.leave(Prefs.of(c), id);
        if (v == null) Prefs.of(c).edit().remove(Prefs.gameKey(KEY, id)).commit();
        else Prefs.of(c).edit().putBoolean(Prefs.gameKey(KEY, id), v).commit();
    }

    /** A game whose own rate is 30 fps: its profile's fps_target or fps_limit is 30 */
    static boolean thirty(String id) { Profile p = Profile.of(id); return p != null && (p.fpsTarget == 30 || p.fpsLimit == 30); }
    /** Battery saver keeps this game at its own 30: a recommended or Settings-wide cap above 30 is not taken (the game's own cap still is) */
    static boolean keeps30(Context c, String id) { return id != null && thirty(id) && on(c, id); }

    /** The run's lines (GameActivity.settingsEnv); the game's process remembers the choice for the Heat guard */
    static void env(Context c, String id, List<String> env) {
        boolean on = on(c, id);
        ThermalGuard.saverRun = on;
        GpuClock.env(c, id, env);   // Off under Battery saver (DM_VK_GPU_FLOOR=0), else Settings' GPU clock
        power(on, AutoTune.pref(c), env);
    }

    /** 3DECKER-NX: under Battery saver, with Smart performance on too, the frame's threads prefer power efficiency (DM_VK_ADPF_EFFICIENT=1: the ADPF session's setPreferPowerEfficiency, Android 15); Switch 2 games too (S2) */
    static void power(boolean on, boolean smart, List<String> env) {
        if (smart) env.add("DM_VK_POWER_SAVE=1");   // Smart performance only (off by default), not Battery saver: the engine's savings not measured on a phone yet: the 60 Hz mode for a steady 60 / 30 fps, the GPU clock floor that follows each frame, the frame's span in the ADPF reports, the background shader threads on efficient cores
        if (on && smart) env.add("DM_VK_ADPF_EFFICIENT=1");   // not measured either: who has only Battery saver keeps the processor as before
        if (on && smart) env.add("DM_LSFG_AUTO_BELOW=50");   // frame generation (when the player turned it on for this game) pauses while the game holds 50 fps by itself (vka_framegen.c)
    }   // 3DECKER-NX: Battery saver alone changes nothing for who already used it until each is measured

    static String label(boolean on) { return on ? "On" : "Off"; }

    /** Settings › Performance and picture; changed runs after a flip (the GPU clock row's value says Off while Battery saver is on) */
    static Ui.Setting defaultRow(MainActivity a, Runnable changed) {
        return new Ui.Setting(a, "🔋", "Battery saver", null).toggle(a, global(a), (b, on) -> { global(a, on); changed.run(); }).note(NOTE);
    }

    /** The game's row in Speed: Default (Settings' value), On or Off */
    static Ui.Setting row(MainActivity a, Game g, Runnable done) {
        String id = g.titleId;
        return new Ui.Setting(a, "🔋", "Battery saver", v -> {
            String[] labels = {"Default (Settings: " + label(global(a)) + ")", "On", "Off"};
            int sel = own(a, id) || BatteryMode.on(Prefs.of(a), id) ? (on(a, id) ? 1 : 2) : 0;
            new dev.peanuts.ui.Sheet(a).setTitle("Battery saver \u00b7 " + g.name).setMessage(NOTE).setSingleChoiceItems(labels, sel, (x, w) -> {
                set(a, id, w == 0 ? null : w == 1);
                x.dismiss();
                done.run();
            }).setNegativeButton("Cancel", null).show();
        }).value(BatteryMode.on(Prefs.of(a), id) ? "On (Battery)" : label(on(a, id)) + (own(a, id) ? "" : " (default)")).note(NOTE).chevron(a);
    }
}
