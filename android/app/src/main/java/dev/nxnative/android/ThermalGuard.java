package dev.nxnative.android;

import android.app.Activity;
import android.content.Context;
import android.os.Handler;
import android.os.PowerManager;
import android.os.SystemClock;

import java.util.function.BooleanSupplier;

/**
 * 3DECKER-NX: Heat guard. While a game plays, every 10 s, the phone's thermal headroom (PowerManager.getThermalHeadroom: 1.0 is where the system throttles hard)
 * is read; at 0.95 or more for 10 s the running game's resolution scale goes down one step (ResScale.lower: 2x, 1.5x, 1.25x, 1x, 0.75x, 0.5x, never below 0.5x),
 * live through the same ctl.txt line the in-game Resolution scale row sends (ResScale.sendLive: both Switch 1 engines take it at once, vka_resscale.inc), and
 * again after each further 10 s that stay as hot. Under 0.8 for 60 s it goes back up one step, up to where it was before the guard lowered it. The player is told
 * once per run, with a small pop-up. The game's saved Resolution scale is never changed; a choice made in the in-game panel while the guard holds ends the guard's
 * steps (ResScale.push). Without a headroom (Android 10 and some phones) the thermal status stands in: SEVERE or worse is hot, LIGHT or cooler is cool.
 * Off by default (Settings › Graphics › Speed, and the in-game panel's Performance tab). While AutoTune runs (a phone with a thermal forecast) this guard takes no steps of
 * its own: AutoTune's ladder does, and with this guard on it may lower the resolution even when the GPU is not the limit (AutoTune, ThermalGuard.lowerOne)
 */
final class ThermalGuard {
    private ThermalGuard() {}

    static final String KEY = "thermal_guard";
    static final long POLL_MS = 10_000, HOT_MS = 10_000, STEP_MS = 30_000, COOL_MS = 60_000;   // STEP_MS: a further step only after 30 s more as hot (on the Fold6, 1x to 0.5x took 10 s at 10 s steps, before the first step could cool anything)
    static final float HOT = 0.95f, COOL = 0.80f;
    static final String NOTE = "When the phone gets hot, the resolution scale goes down a step at a time while the game plays (never below 0.5x), and back up once it has cooled down. Your saved setting is not changed.";

    static boolean on(Context c) { return Prefs.of(c).getBoolean(KEY, LightMode.active(c) || saverRun); }   // 3DECKER-NX: on by default under Light mode, and in a run with Battery saver
    /** This process's run has Battery saver on (BatterySaver.env, in the game's process): the guard is on unless the player turned it off */
    static volatile boolean saverRun;
    static void on(Context c, boolean on) { Prefs.of(c).edit().putBoolean(KEY, on).apply(); }

    /** The factor (quarters) this run had before the guard's first step down; 0 while the guard holds nothing */
    private static int from;
    private static boolean told;
    private static long hotSince = -1, coolSince = -1;
    private static boolean stepped;   // a step down was taken this run: the next one waits STEP_MS

    /** A new run (ResScale.env): nothing held, the player not told yet */
    static void newRun() { from = 0; told = false; stepped = false; hotSince = coolSince = -1; }

    /** The player picked a scale while the game runs (ResScale.push): that is the scale now, the guard's steps end */
    static void userSet() { from = 0; hotSince = coolSince = -1; }

    /** The resolution is held below the run's own by this guard or by AutoTune */
    static boolean holds() { return from != 0; }

    private static Runnable tick;

    /** From GameActivity's start and resume: the reading every POLL_MS while playing says */
    static void start(Activity a, Handler ui, BooleanSupplier playing) {
        if (tick != null) ui.removeCallbacks(tick);
        Context app = a.getApplicationContext();
        PowerManager pm = app.getSystemService(PowerManager.class);
        Runnable[] self = {null};
        self[0] = () -> {
            if (a.isFinishing() || a.isDestroyed()) return;
            try { step(a, app, pm, playing.getAsBoolean()); } catch (RuntimeException e) { android.util.Log.w(dev.peanuts.LogTags.APP, "heat guard: " + e); }
            ui.postDelayed(self[0], POLL_MS);
        };
        tick = self[0];
        ui.postDelayed(tick, POLL_MS);
    }

    /**
     * 3DECKER-NX: AutoTune's resolution step: one step down through this guard's mechanism (the scale before the first step kept in from, so turning either off goes back
     * to it). False at 0.5x or when it could not be sent
     */
    static boolean lowerOne(Context c, String who) {
        int now = ResScale.live(), lower = now == 0 ? 0 : ResScale.lower(now);
        if (lower == 0) return false;
        if (from == 0) from = now;
        if (!ResScale.sendLive(c, lower)) return false;
        Native.note("[3decker-NX] " + who + ": resolution scale " + ResScale.name(now) + " -> " + ResScale.name(lower));
        return true;
    }
    /** AutoTune's step back: one step up, never above the scale before the first step; false when nothing is held (the player picked a scale meanwhile) */
    static boolean raiseOne(Context c, String who) {
        int now = ResScale.live();
        if (now == 0 || from == 0) return false;
        int up = ResScale.higher(now);
        if (up == 0 || up > from) up = from;
        if (!ResScale.sendLive(c, up)) return false;
        if (up == from) from = 0;
        Native.note("[3decker-NX] " + who + ": resolution scale " + ResScale.name(now) + " -> " + ResScale.name(up));
        return true;
    }

    private static void step(Activity a, Context c, PowerManager pm, boolean playing) {
        int now = ResScale.live();
        if (now == 0) return;   // no run yet
        if (AutoTune.active(c) && (from == 0 || AutoTune.holdsRes())) { hotSince = coolSince = -1; return; }   // 3DECKER-NX: AutoTune runs: it takes the resolution steps (lowerOne), this guard's setting allowing them without the GPU reading. A step this guard took before AutoTune ran (turned on in the panel, or before its first forecast) stays this guard's to give back
        if (!on(c) || HeatMode.on(c)) {   // turned off while it held a step (or "When the phone gets hot" does the work now): back to where it was
            if (from != 0) { int to = from; from = 0; ResScale.sendLive(c, to); Native.note("[3decker-NX] heat guard off: resolution scale back to " + ResScale.name(to)); }
            hotSince = coolSince = -1;
            return;
        }
        if (!playing) { hotSince = coolSince = -1; return; }
        float h = Compat.headroom(pm, 10);
        int st = pm != null ? pm.getCurrentThermalStatus() : -1;
        boolean hot = !Float.isNaN(h) ? h >= HOT : st >= PowerManager.THERMAL_STATUS_SEVERE;
        boolean cool = !Float.isNaN(h) ? h < COOL : st >= 0 && st <= PowerManager.THERMAL_STATUS_LIGHT;
        long t = SystemClock.elapsedRealtime();
        if (hot) {
            coolSince = -1;
            if (hotSince < 0) { hotSince = t; return; }
            if (t - hotSince < (stepped ? STEP_MS : HOT_MS)) return;
            hotSince = t; stepped = true;   // the next step after another HOT_MS as hot
            int lower = ResScale.lower(now);
            if (lower == 0) return;   // at 0.5x already
            if (from == 0) from = now;
            if (!ResScale.sendLive(c, lower)) return;
            Native.note(String.format(java.util.Locale.ROOT, "[3decker-NX] heat guard: headroom %.2f, thermal status %d: resolution scale %s -> %s", h, st, ResScale.name(now), ResScale.name(lower)));
            if (!told) {
                told = true;
                dev.peanuts.ui.Popups.info(a, dev.peanuts.ui.Lang.any(a, "The phone is hot: resolution scale lowered to " + ResScale.name(lower) + " for now. It goes back up when the phone cools down."), "heat-guard");
            }
        } else if (cool && from != 0) {
            hotSince = -1;
            if (coolSince < 0) { coolSince = t; return; }
            if (t - coolSince < COOL_MS) return;
            coolSince = t;
            int up = ResScale.higher(now);
            if (up == 0 || up > from) up = from;
            if (!ResScale.sendLive(c, up)) return;
            if (up == from) from = 0;
            Native.note(String.format(java.util.Locale.ROOT, "[3decker-NX] heat guard: headroom %.2f, thermal status %d: resolution scale %s -> %s", h, st, ResScale.name(now), ResScale.name(up)));
        } else {
            hotSince = -1;
            if (!cool) coolSince = -1;
        }
    }
}
