package dev.nxnative.android;
// 3DECKER-NX: new file. GPU clock (Settings › Performance and picture): the Switch 1 engine's GPU clock floor (vka_dev.c, dm/peanuts/peanuts_gpufloor.c), for every game.
// Auto passes nothing: the engine's own default: a fixed floor at the highest clock with VK_QCOM_queue_perf_hint (the system driver) and with KGSL on gen8; on the "highest only" kernels
// of the 8 Gen 2 and 8 Gen 3 with Turnip DM_VK_GPU_FLOOR_AUTO=1, the floor follows what each frame needs. With Smart performance (DM_VK_POWER_SAVE=1) it follows with every
// driver; a profile with gpu_floor fixed (Donkey Kong Bananza) keeps the fixed floor. Always max: DM_VK_GPU_FLOOR=100 and DM_VK_GPU_FLOOR_AUTO=0, the
// highest clock while the game plays. Off: DM_VK_GPU_FLOOR=0, the driver's own governor (also no ADPF floor). Battery saver (BatterySaver) makes it Off for its games.
// Measured on a Galaxy Z Fold6 (Turnip) in NSMBU Deluxe, 2026-12-20: Auto 231 MHz, +1.3 W, 49 °C; the floor at 100 % 1000 MHz, +2.0 W, 54 °C; 60 fps both.
// Switch 2 games take it too, with Battery saver's Settings value (S2.look sets S2Hooks.runEnv; the Switch 2 GameActivity.settingsEnv adds these lines; s2 vka_dev.c reads the same
// names; since 1.5.5 its Auto is the same as here: the automatic floor on "highest only" kernels, ported to s2 vka_dev.c with the beat, s2 vka_gpufloor.c).
// env.txt lines and the game's own lines come later and win. Live while a game runs through ctl.txt "env DM_VK_GPU_FLOOR=…" (not sent from here: from the next start).

import android.content.Context;

import java.util.List;

final class GpuClock {
    private GpuClock() {}

    static final String KEY = "gpu_clock";   // int: AUTO, MAX, OFF
    static final int AUTO = 0, MAX = 1, OFF = 2;
    static final String[] NAMES = {"Auto: as fast as each frame needs", "Always max: the highest clock, more heat", "Off: the phone decides, coolest"};
    static final String[] SHORT = {"Auto", "Always max", "Off"};
    static final String NOTE = "How the app holds the GPU's clock while a game plays. Auto suits most games; Always max can help a game that stutters, but the phone gets warmer. Battery saver makes it Off. Switch 2 games follow it too. From the next start.";

    static int mode(Context c) { int v = Prefs.of(c).getInt(KEY, AUTO); return v < AUTO || v > OFF ? AUTO : v; }
    static void mode(Context c, int v) { Prefs.of(c).edit().putInt(KEY, v).commit(); }

    /** The mode a game's run takes: Off under Battery saver, else Settings' */
    static int mode(Context c, String id) { return BatterySaver.on(c, id) ? OFF : mode(c); }

    /** The run's lines (GameActivity.settingsEnv) */
    static void env(Context c, String id, List<String> env) {
        switch (mode(c, id)) {
            case MAX: env.add("DM_VK_GPU_FLOOR=100"); env.add("DM_VK_GPU_FLOOR_AUTO=0"); break;
            case OFF: env.add("DM_VK_GPU_FLOOR=0"); break;
            default: break;   // Auto: the engine's default
        }
    }

    static String label(Context c) { return BatterySaver.global(c) ? "Off (Battery saver)" : SHORT[mode(c)]; }

    /** Settings › Performance and picture */
    static Ui.Setting defaultRow(MainActivity a) {
        Ui.Setting[] s = new Ui.Setting[1];
        s[0] = new Ui.Setting(a, "⚡", "GPU clock", v -> new dev.peanuts.ui.Sheet(a).setTitle("GPU clock").setMessage(NOTE)
                .setSingleChoiceItems(NAMES, mode(a), (d, w) -> { mode(a, w); s[0].value(label(a)); d.dismiss(); })
                .setNegativeButton("Cancel", null).show()).chevron(a);
        return s[0].value(label(a)).note(NOTE);
    }
}
