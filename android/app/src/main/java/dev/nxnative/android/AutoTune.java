package dev.nxnative.android;
// 3DECKER-NX: new file. AutoTune (Settings › Performance and picture "Smart performance", the in-game panel's Performance tab; pref auto_tune, default off until a phone A/B on battery shows its gain; the run's
// DM_AUTO_TUNE=0/1 line wins, read at the start). While a game plays it reads, every 10 s (never more often), the phone's thermal forecast for 30 s
// (PowerManager.getThermalHeadroom(30), the same as AThermal_getThermalHeadroom) and the engine's last pace window (Native.perfStatus: GPU busy p90 against the frame
// period, the span, the fastest cluster's clock cap). A forecast of 0.85 or more for 20 s takes one step down a ladder; under 0.70 for 60 s gives the last one back; at
// most one change a minute (AutoTunePolicy). The ladder, each step only where it applies: (a) frame generation off, (b) the GPU clock floor off (DM_VK_GPU_FLOOR=0, live),
// (c) the resolution scale a step down when the GPU is the limit (its busy p90 over 0.8 of the frame period) or the player has the Heat guard on (Light mode, Battery saver),
// through the Heat guard's own live mechanism (ThermalGuard.lowerOne), at most two steps, (d) a 40 fps cap for a game whose speed does not follow its frame rate
// (fps_decouple, fps_steps, a frame step) on a 120 Hz panel. Nothing is saved: the player's settings stay as they are.
// Only where the forecast is a number: a phone that gives NaN (AYN Thor) for the first 3 readings leaves AutoTune off for the run, and the Heat guard works as before.
// While AutoTune runs the Heat guard leaves the resolution to it (ThermalGuard.step). It also asks frame generation to pause while the game holds 50 fps by itself
// (DM_LSFG_AUTO_BELOW=50, live) unless the run sets DM_LSFG_AUTO_BELOW itself. Log lines start "[3decker-NX] auto:". Not measured on a phone yet.
// On at the start of a run it also passes DM_VK_POWER_SAVE=1 (BatterySaver.power): the engine's own savings that are not measured yet either

import android.app.Activity;
import android.content.Context;
import android.os.Handler;
import android.os.PowerManager;
import android.os.SystemClock;

import java.util.List;
import java.util.Locale;
import java.util.function.BooleanSupplier;

final class AutoTune {
    private AutoTune() {}

    static final String KEY = "auto_tune";
    static final String NOTE = "Before the phone gets hot, the load goes down one step at a time while the game plays (frame generation, the GPU clock, the resolution, then a 40 fps cap where the game allows it), and comes back once it has cooled down. Your settings are not changed. The easing works only on phones that report their temperature forecast. From the next start the screen also drops to 60 Hz while a game holds a steady 60 or 30 fps, and with GPU clock on Auto the clock follows each frame.";

    static boolean pref(Context c) { return Prefs.of(c).getBoolean(KEY, false); }
    static void pref(Context c, boolean on) { Prefs.of(c).edit().putBoolean(KEY, on).apply(); }

    /** What GameActivity does for the 40 fps step */
    interface Host {
        boolean cap40Possible();
        void cap40(boolean on);
    }

    private static final AutoTunePolicy policy = new AutoTunePolicy();
    private static Integer envOn;            // the run's DM_AUTO_TUNE (null: the setting)
    private static boolean envFgAuto;        // the run sets DM_LSFG_AUTO_BELOW itself
    private static String floorBack = "100"; // the run's DM_VK_GPU_FLOOR to go back to
    private static boolean floorAtStart = true;
    private static int support;              // 0 not known yet, 1 the forecast is a number, -1 NaN (off for this run)
    private static int nanReads;
    private static boolean fgAutoSent;
    private static String id;
    private static Host host;
    private static Runnable tick;

    /** A new run (GameActivity, with the run's final environment lines): nothing held */
    static void newRun(String titleId, List<String> env) {
        id = titleId; envOn = null; envFgAuto = false; floorBack = "100"; floorAtStart = true; support = 0; nanReads = 0; fgAutoSent = false;
        policy.reset();
        for (String l : env) {
            if (l.startsWith("DM_AUTO_TUNE=")) { String v = l.substring(13).trim(); envOn = v.equals("0") ? 0 : 1; }
            else if (l.startsWith("DM_LSFG_AUTO_BELOW=")) envFgAuto = true;
            else if (l.startsWith("DM_VK_GPU_FLOOR=")) { String v = l.substring(16).trim(); floorAtStart = !v.equals("0"); if (floorAtStart) floorBack = v; }
        }
    }

    static boolean on(Context c) { return envOn != null ? envOn == 1 : pref(c) && !AutoAdjust.on(c); }   // (Automatic tuning does its work and more)
    /** It holds a step now (Automatic tuning waits until it is given back) */
    static boolean holding() { return policy.depth() > 0 || fgAutoSent; }
    /** AutoTune runs in this run now (on, and the phone gives a forecast): the Heat guard leaves the resolution to it */
    static boolean active(Context c) { return support > 0 && on(c) && !HeatMode.on(c); }
    /** The resolution is lowered by AutoTune's own steps now, not by the Heat guard's */
    static boolean holdsRes() { return policy.holds(AutoTunePolicy.RES); }

    /** Frame generation's pause at 50 fps, while AutoTune runs and the player has frame generation on: sent once, and taken back when either ends */
    private static void fgAuto(Context c) {
        boolean want = active(c) && !envFgAuto && Lsfg.on(c, id);
        if (want == fgAutoSent || !ctlEnv(c, "DM_LSFG_AUTO_BELOW", want ? "50" : "0")) return;
        fgAutoSent = want;
        Native.note(want ? "[3decker-NX] auto: frame generation pauses while the game holds 50 fps by itself (DM_LSFG_AUTO_BELOW=50)" : "[3decker-NX] auto: frame generation no longer pauses by itself");
    }

    /** From GameActivity's start and resume, as ThermalGuard.start */
    static void start(Activity a, Handler ui, Host h, BooleanSupplier playing) {
        host = h;
        if (tick != null) ui.removeCallbacks(tick);
        Context app = a.getApplicationContext();
        PowerManager pm = app.getSystemService(PowerManager.class);
        Runnable[] self = {null};
        self[0] = () -> {
            if (a.isFinishing() || a.isDestroyed()) return;
            try { step(a, app, pm, playing.getAsBoolean()); } catch (RuntimeException e) { android.util.Log.w(dev.peanuts.LogTags.APP, "auto tune: " + e); }
            ui.postDelayed(self[0], AutoTunePolicy.POLL_MS);
        };
        tick = self[0];
        ui.postDelayed(tick, AutoTunePolicy.POLL_MS + 5_000);   // (5 s after the Heat guard's and SessionStats' readings)
    }

    /** key=value of Native.perfStatus */
    static double num(String status, String key) {
        if (status == null) return Double.NaN;
        for (String p : status.split(" ")) if (p.startsWith(key + "=")) { try { return Double.parseDouble(p.substring(key.length() + 1)); } catch (NumberFormatException e) { return Double.NaN; } }
        return Double.NaN;
    }

    private static void step(Activity a, Context c, PowerManager pm, boolean playing) {
        if (id == null || ResScale.live() == 0) return;   // no run yet
        if (!on(c) || HeatMode.on(c)) { if (policy.depth() > 0) undoAll(c, on(c) ? "\"When the phone gets hot\" is on" : "AutoTune off"); if (fgAutoSent) fgAuto(c); return; }
        if (!playing) { policy.pause(); return; }
        if (support < 0) return;
        float h30 = Compat.headroom(pm, 30);
        if (support == 0) {
            if (Float.isNaN(h30)) { if (++nanReads >= 3) { support = -1; Native.note("[3decker-NX] auto: off for this run: this phone gives no thermal forecast (headroom NaN); the Heat guard works as before"); } return; }
            support = 1;
            Native.note(String.format(Locale.ROOT, "[3decker-NX] auto: on (30 s forecast %.2f; a step down at %.2f for 20 s, back at under %.2f for 60 s)", h30, AutoTunePolicy.HOT, AutoTunePolicy.COOL));
        }
        fgAuto(c);
        String st = Native.perfStatus();
        double age = num(st, "age"), gpu90 = num(st, "gpu90"), period = num(st, "period"), head = num(st, "head"), cmax = num(st, "cpu_max"), chw = num(st, "cpu_hw");
        boolean fresh = age >= 0 && age < 15_000 && period > 0;
        AutoTunePolicy.In in = new AutoTunePolicy.In();
        in.headroom30 = h30;
        in.fgOn = Native.frameGenEnabled() > 0;
        in.floorOn = floorAtStart;
        int now = ResScale.live();
        in.resCanLower = ResScale.lower(now) != 0 && (!ThermalGuard.holds() || holdsRes());   // (a step the Heat guard took before this one ran is the guard's to give back)
        in.gpuBound = fresh && gpu90 > 0.8 * period;
        in.resAllowed = ThermalGuard.on(c);
        in.cap40Can = host != null && host.cap40Possible();
        int r = policy.tick(SystemClock.elapsedRealtime(), in);
        if (r == 0) return;
        int k = Math.abs(r) - 1;
        boolean down = r > 0;
        boolean done = apply(c, k, down);
        if (!done) policy.failed(r);
        String cap = chw > 0 && cmax > 0 ? Math.round(cmax * 100 / chw) + " %" : "not readable";
        Native.note(String.format(Locale.ROOT, "[3decker-NX] auto: headroom %s (30 s: %.2f), GPU p90 %s, CPU cap %s: step %d -> %s%s",
                Double.isNaN(head) || !fresh ? "?" : String.format(Locale.ROOT, "%.2f", head), h30,
                fresh ? String.format(Locale.ROOT, "%.1f/%.1f ms", gpu90, period) : "not read", cap, policy.depth(), down ? AutoTunePolicy.OFF[k] : AutoTunePolicy.BACK[k], done ? "" : " (could not be applied)"));
    }

    /** Takes (down) or gives back knob k; false when it could not be sent */
    private static boolean apply(Context c, int k, boolean down) {
        switch (k) {
            case AutoTunePolicy.FG:
                if (down) { Native.frameGenSet(false, Lsfg.multiplier(c), Lsfg.target(c), Lsfg.flow(c)); return true; }
                if (Lsfg.on(c, id)) Lsfg.push(c, id);   // only if the player still has it on
                return true;
            case AutoTunePolicy.FLOOR:
                return ctlEnv(c, "DM_VK_GPU_FLOOR", down ? "0" : floorBack);
            case AutoTunePolicy.RES:
                return down ? ThermalGuard.lowerOne(c, "AutoTune") : !ThermalGuard.holds() || ThermalGuard.raiseOne(c, "AutoTune");   // (nothing held: the player picked a scale meanwhile)
            case AutoTunePolicy.CAP40:
                if (host == null) return false;
                host.cap40(down);
                return true;
            default: return false;
        }
    }

    private static void undoAll(Context c, String why) {
        int[] ks = new int[8]; int n = policy.popAll(ks);
        for (int i = 0; i < n; i++) { apply(c, ks[i], false); Native.note("[3decker-NX] auto: " + why + ": " + AutoTunePolicy.BACK[ks[i]]); }
    }

    /** A live switch for the running game (GameActivity's DM_CTL: &lt;app files&gt;/ctl.txt, as ResScale.sendLive) */
    static boolean ctlEnv(Context c, String key, String value) {
        java.io.File ext = c.getExternalFilesDir(null);
        if (ext == null) return false;
        try (java.io.FileWriter w = new java.io.FileWriter(new java.io.File(ext, "ctl.txt"), true)) { w.write("env " + key + "=" + value + "\n"); return true; }
        catch (java.io.IOException e) { Native.note("[RED] auto: " + key + " could not be sent to the game (" + e.getMessage() + ")"); return false; }
    }

    /** Settings › Performance and picture */
    static Ui.Setting defaultRow(MainActivity a) {
        return new Ui.Setting(a, "🧠", "Smart performance", null).toggle(a, pref(a), (b, on) -> pref(a, on)).value("Eases the load step by step before the phone gets hot").note(NOTE);
    }
}
