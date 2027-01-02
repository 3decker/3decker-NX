package dev.nxnative.android;
// 3DECKER-NX: new file. Automatic tuning (Settings › Performance and picture, the in-game panel's Performance tab; off by default: not measured on a phone yet). While a game plays
// it reads the engine's last window (Native.perfStatus, every 5 s), the phone's heat (HeatRead) and, unplugged, the battery's draw, and AdjustPlan decides: what limits the game, one
// live change at a time tried as A-B-A, kept only when it clearly helps. The changes: the resolution scale a step down (ResScale.sendLive), the GPU clock floor off
// (DM_VK_GPU_FLOOR=0) and 30 fps where the game keeps its speed (Cap30). The app only asks the phone for more or less: it sets no clock. Never the driver, frame generation, an option
// marked as a test, or anything the player chose for the game: what it changes is never written in their settings, and their own pick of one of the three ends its part for the run.
// What was found is kept per game on the phone (auto_adjust_found) for one driver, app version, Android build and goal, and the next start begins there. Before each change a mark is
// written (auto_adjust_mark); it goes after two minutes of play or when the player closes the game. A mark found at the next start with an end Android calls a crash or a hang
// means the change is not repeated; a close for lack of memory, or by the system, does not count against it.
// Switch 1 games on the engine for Adreno only: the Mali engine and the Switch 2 side have no such readings (peanuts-docs/reference/automatic-tuning.md says what they need).
// Log lines start "[3decker-NX] tuning:" and carry no readings.

import android.app.Activity;
import android.app.ActivityManager;
import android.app.ApplicationExitInfo;
import android.content.Context;
import android.content.SharedPreferences;
import android.os.Build;
import android.os.Handler;
import android.os.SystemClock;

import dev.peanuts.ui.Lang;
import dev.peanuts.ui.Sheet;

import java.util.List;
import java.util.function.BooleanSupplier;

final class AutoAdjust {
    private AutoAdjust() {}

    static final String KEY = "auto_adjust";   // int: 0 off, else the goal + 1
    static final String FOUND = "auto_adjust_found", MARK = "auto_adjust_mark";   // strings, per game: AdjustPlan.save; "knob pid time"
    static final String TITLE = "Automatic tuning";
    static final String[] NAMES = {"Off", "Smoother", "Balanced", "Cooler, with more battery"};   // 0, AdjustPlan.SMOOTH + 1, BALANCED + 1, COOL + 1
    static final String NOTE = "While you play, it measures the game on this phone, tries one change at a time and keeps only what clearly helps: a lower resolution, the graphics chip's speed left to the phone, or (Cooler) 30 fps where the game keeps its speed. It remembers what it found for each game. Your own settings are not changed and always win. New and still being tested. It does not work in Switch 2 games yet.";
    static final String NO_MALI = "It does not work on phones with a Mali graphics chip yet. Nothing is changed.";
    static final String NO_READINGS = "This game gives no readings to decide with. Nothing is changed.";
    static final String MEASURING = "Measuring this game. Nothing is changed so far.";
    /** What it did and why, by AdjustPlan's numbers */
    static final String[] SAID = {null,
            "Lowered the resolution: the graphics chip was at its limit, and the game now runs faster.",
            "Lowers the resolution while the phone is hot. It goes back when the phone cools down.",
            "Left the graphics chip's speed to the phone: the game runs as before and uses less.",
            "Lowered the game to 30 fps: it holds them, and the phone works less.",
            "Tried a lower resolution: it did not help, so it went back.",
            "Tried leaving the graphics chip's speed to the phone: it did not help, so it went back.",
            "Tried 30 fps: it did not help, so it went back.",
            "The last test was not clear, so everything went back.",
            "The game had slower moments, so the last change was taken back.",
            "The phone cooled down, so the last change was taken back.",
            "The game closed soon after a change, so that change is not repeated.",
            "There is room again, so the resolution went back up.",
            "The processor is the limit in this game: no change here makes it faster."};
    private static final String[] TRYING = {
            "Automatic tuning: testing a lower resolution for about a minute. The picture may change a few times.",
            "Automatic tuning: testing for about a minute how the game runs with the graphics chip's speed left to the phone.",
            "Automatic tuning: testing 30 fps for about a minute."};
    private static final String[] KNOB = {"resolution scale", "GPU clock floor", "30 fps"};
    private static final long POLL_MS = 2_500, MARK_MS = 120_000;

    /** 30 fps, live and not saved (GameActivity): can() only where the game keeps its speed, the player chose no frame rate for it and no restart is needed */
    interface Cap30 { boolean can(); boolean set(boolean on); }

    /** The engine for Mali gives no readings (Native.perfStatus is empty there) */
    static boolean works() { return !"mali".equals(BuildConfig.NX_FLAVOR); }
    static int mode(Context c) { int v = Prefs.of(c).getInt(KEY, 0); return v < 0 || v >= NAMES.length ? 0 : v; }
    static void mode(Context c, int v) { if (v <= 0) Prefs.of(c).edit().remove(KEY).commit(); else Prefs.of(c).edit().putInt(KEY, v).commit(); }
    static boolean on(Context c) { return works() && mode(c) > 0; }

    // This run (the :game process, its main thread)
    private static AdjustPlan plan;
    private static String id, key;
    private static Context app;
    private static Cap30 host;
    private static Runnable tick;
    private static int base;                                    // the resolution scale without this (quarters)
    private static final boolean[] theirs = new boolean[AdjustPlan.N];   // set by the player or an env line in this run
    private static long markAt, windowAt;
    private static int polls, reads;
    private static boolean told;

    private static String key(Context c, String id) {
        GpuDriver.Info d = GpuDriver.selected(c, id);
        return ((d == null ? "system" : d.dir.getName()) + " " + BuildConfig.VERSION_CODE + " " + BuildConfig.NX_COMMIT + " " + Integer.toHexString(Build.FINGERPRINT.hashCode()) + " " + mode(c)).replace('|', ' ');
    }

    /** The plan for this run, with what is remembered; once, and again after a change of the goal */
    private static void begin(Context c, String titleId) {
        app = c.getApplicationContext(); id = titleId; key = key(c, titleId);
        plan = new AdjustPlan(mode(c) - 1);
        plan.load(Prefs.of(c).getString(Prefs.gameKey(FOUND, titleId), null), key);
        polls = reads = 0;
        String m = Prefs.of(c).getString(Prefs.gameKey(MARK, titleId), null);
        if (m == null || markAt != 0) return;
        String[] f = m.split(" ");
        try {
            int k = Integer.parseInt(f[0]), pid = Integer.parseInt(f[1]);
            if (k >= 0 && k < AdjustPlan.N && blame(c, pid, Long.parseLong(f[2]))) {
                plan.closedAfter(k);
                Native.note("[3decker-NX] tuning: the game closed by itself soon after a change (" + KNOB[k] + "): not in this run" + (plan.blocked(k) ? ", and not again" : ""));
            }
        } catch (RuntimeException e) { /* not a mark of ours */ }
        Prefs.of(c).edit().remove(Prefs.gameKey(MARK, titleId)).commit();
        keep(c);
    }
    /** Whether the run that left the mark ended in a way that speaks against its change: a crash or a hang, or an end nobody can tell (Android 10). The player's own closing, little memory and the system's ends do not */
    private static boolean blame(Context c, int pid, long at) {
        if (Build.VERSION.SDK_INT < 30) return true;
        ActivityManager am = c.getSystemService(ActivityManager.class);
        ApplicationExitInfo end = null;
        if (am != null) for (ApplicationExitInfo e : am.getHistoricalProcessExitReasons(c.getPackageName(), pid, 0)) {   // the newest first
            if (e.getTimestamp() < at) break;
            end = e;
        }
        return end == null || AdjustPlan.blames(end.getReason(), end.getStatus());
    }
    private static void keep(Context c) { if (plan != null && plan.takeDirty()) Prefs.of(c).edit().putString(Prefs.gameKey(FOUND, id), plan.save(key)).apply(); }
    private static boolean mark(Context c, int k) {
        if (!Prefs.of(c).edit().putString(Prefs.gameKey(MARK, id), k + " " + android.os.Process.myPid() + " " + System.currentTimeMillis()).commit()) return false;
        markAt = SystemClock.elapsedRealtime();
        return true;
    }
    /** The player closes the game (ExitWatch.stopped), or the change lasted two minutes */
    static void unmark() {
        if (markAt <= 0 || app == null) return;
        markAt = -1;
        Prefs.of(app).edit().remove(Prefs.gameKey(MARK, id)).commit();
    }

    // ---- The start ----
    private static boolean resFree(Context c, String titleId) { return !ResScale.own(c, titleId) && !ResScale.unscaled(titleId, BuildConfig.NX_FLAVOR); }

    /** ResScale.env, which a start calls more than once: the scale to start with (quarters), lower than the setting's q only where that was found good before */
    static int startScale(Context c, String titleId, int q) {
        base = q;
        if (!on(c) || c instanceof Activity && dev.peanuts.build.ShaderCapture.active((Activity) c)) return q;
        boolean first = plan == null;
        if (first) begin(c, titleId);
        if (!resFree(c, titleId)) { plan.close(AdjustPlan.RES); return q; }
        int n = first ? plan.startWith(AdjustPlan.RES) : plan.held(AdjustPlan.RES), to = down(q, n);
        if (first && n > 0 && !mark(c, AdjustPlan.RES)) { plan.close(AdjustPlan.RES); return q; }
        return to;
    }
    private static int down(int q, int steps) { for (; steps > 0; steps--) { int l = ResScale.below(q); if (l == 0) break; q = l; } return q; }

    /** The run's final lines (GameActivity): what the player or a line of theirs set is left alone */
    static void newRun(Context c, String titleId, List<String> env) {
        id = titleId;
        int scales = 0; boolean floor = GpuClock.mode(c, titleId) != GpuClock.AUTO;
        for (String l : env) {
            if (l.startsWith("DM_RES_SCALE=")) scales++;
            else if (l.startsWith("DM_VK_GPU_FLOOR=") || l.startsWith("DM_VK_GPU_FLOOR_AUTO=")) floor = true;
        }
        theirs[AdjustPlan.RES] = !resFree(c, titleId) || scales > (ResScale.live() == ResScale.ONE ? 0 : 1);
        theirs[AdjustPlan.FLOOR] = floor;
        theirs[AdjustPlan.CAP] = Prefs.ownFpsCap(c, titleId);
        closeTheirs();
    }
    private static void closeTheirs() { for (int k = 0; plan != null && k < AdjustPlan.N; k++) if (theirs[k]) plan.close(k); }

    /** The player picked a resolution scale or a frame rate while the game runs */
    static void userRes() { took(AdjustPlan.RES); }
    static void userCap() { took(AdjustPlan.CAP); }
    private static void took(int k) { if (id == null) return; theirs[k] = true; if (plan != null) plan.userTook(k); }

    // ---- While it plays ----
    /** From GameActivity's start and resume, as ThermalGuard.start */
    static void start(Activity a, Handler ui, Cap30 h, BooleanSupplier playing) {
        host = h;
        if (tick != null) ui.removeCallbacks(tick);
        if (!works() || dev.peanuts.build.ShaderCapture.active(a)) return;
        Context c = a.getApplicationContext();
        Runnable[] self = {null};
        self[0] = () -> {
            if (a.isFinishing() || a.isDestroyed()) return;
            try { step(a, c, playing.getAsBoolean()); } catch (RuntimeException e) { android.util.Log.w(dev.peanuts.LogTags.APP, "automatic tuning: " + e); }
            ui.postDelayed(self[0], POLL_MS);
        };
        tick = self[0];
        ui.postDelayed(tick, POLL_MS);
    }

    private static void step(Activity a, Context c, boolean playing) {
        if (id == null || ResScale.live() == 0) return;   // no run yet
        long t = SystemClock.elapsedRealtime();
        if (markAt > 0 && t - markAt >= MARK_MS) unmark();
        if (plan != null && (!on(c) || plan.goal != mode(c) - 1)) undo(c);
        if (!on(c)) return;
        if (plan == null) { base = ResScale.live(); begin(c, id); closeTheirs(); }   // turned on while the game runs
        AdjustPlan.In in = new AdjustPlan.In();
        in.playing = playing && !ThermalGuard.holds() && !HeatMode.holds() && !AutoTune.holding();   // another of the app's own helpers has lowered something: nothing is measured meanwhile
        if (in.playing) read(c, in, t);
        int r = plan.tick(t, in);
        if (r != 0) {
            int k = Math.abs(r) - 1; boolean down = r > 0, test = plan.trying();
            if (!apply(c, k, down)) { plan.failed(t, r); Native.note("[RED] tuning: " + KNOB[k] + " could not be changed"); }
            else {
                Native.note("[3decker-NX] tuning: " + KNOB[k] + (k == AdjustPlan.RES ? " " + ResScale.name(ResScale.live()) : down ? (k == AdjustPlan.CAP ? " on" : " off") : " as before") + (test ? " (a test)" : ""));
                tell(a, c, k, down, test);
            }
        }
        keep(c);
    }
    /** One short line for what the player sees: each test's start (a game's first test always), and once a run a change without a test */
    private static void tell(Activity a, Context c, int k, boolean down, boolean test) {
        String s = null;
        if (test) { if (down && (k != AdjustPlan.FLOOR || !plan.told())) { s = Lang.any(a, TRYING[k]); plan.told(true); } }
        else if (k == AdjustPlan.RES && !told && plan.trials() == 0 && SAID[plan.say()] != null) { told = true; s = Lang.any(a, SAID[plan.say()]); }
        if (s != null) dev.peanuts.ui.Popups.info(a, s, "auto-adjust");
    }

    private static void read(Context c, AdjustPlan.In in, long t) {
        polls++;
        String st = Native.perfStatus();
        double age = AutoTune.num(st, "age"), slow = AutoTune.num(st, "slow99"), mhz = AutoTune.num(st, "gpu_mhz");
        HeatRead.read(c, false);
        if (HeatMode.mode(c, id) == HeatPlan.NONE && !ThermalGuard.on(c)) {   // else heat is theirs. The marks are HeatPlan's
            float h = HeatRead.headroom(), gpu = HeatRead.gpuOfSeen(); int s = HeatRead.status();
            in.hot = h >= HeatPlan.HOT || h >= HeatPlan.EARLY && gpu <= HeatPlan.CAPPED || s >= 2;
            in.cool = !in.hot && (Float.isNaN(h) ? s == 0 : h < HeatPlan.COOL && !(gpu < HeatPlan.UNCAPPED) && s <= 1);
        }
        if (!(age >= 0) || age > 15_000 || t - (long) age - windowAt < 2_000) return;
        windowAt = t - (long) age;
        in.fresh = true;
        in.still = Native.warmStatus() <= 0 && Native.moviePlaying() != 1;
        in.fps = AutoTune.num(st, "fps"); in.low = slow > 0 ? 1000 / slow : Double.NaN; in.period = AutoTune.num(st, "period");
        in.gpu50 = AutoTune.num(st, "gpu50"); in.gpu90 = AutoTune.num(st, "gpu90"); in.draws = AutoTune.num(st, "draws");
        if (in.gpu50 > 0 && in.draws > 0) reads++;
        in.mhz = mhz > 0 ? mhz : Double.NaN; in.watts = SessionStats.watts(c);
        in.cap = limit();
        int now = ResScale.live(), up = ResScale.higher(now);
        in.resUp = up == 0 ? 1 : (double) up * up / (now * now);
        in.can[AdjustPlan.RES] = ResScale.lower(now) != 0 && HeatMode.room(c);
        in.can[AdjustPlan.FLOOR] = AutoTune.num(st, "floor") > 0;
        in.can[AdjustPlan.CAP] = host != null && host.can();
    }
    /** The frame limit the host holds now, 0 for none */
    private static double limit() {
        try { String[] f = Native.fpsCapStatus().split(" "); return f.length > 3 ? Math.max(0, Integer.parseInt(f[3])) : 0; } catch (RuntimeException e) { return 0; }
    }

    /** Makes the plan's change of k (the plan already counts it) */
    private static boolean apply(Context c, int k, boolean down) {
        if (!mark(c, k)) return false;
        if (k == AdjustPlan.RES) return ResScale.sendLive(c, down(base, plan.held(k)));
        if (k == AdjustPlan.FLOOR) return AutoTune.ctlEnv(c, "DM_VK_GPU_FLOOR", down ? "0" : "100");   // (100: the engine's own; a run with another value is not touched)
        return host != null && host.set(down);
    }
    /** Turned off, or another goal: everything as the player has it, at once */
    private static void undo(Context c) {
        int[] ks = new int[AdjustPlan.N]; int n = plan.undoAll(ks);
        for (int i = 0; i < n; i++) {
            if (ks[i] == AdjustPlan.RES) { if (ThermalGuard.holds()) ThermalGuard.userSet(); if (HeatMode.holds()) HeatMode.userRes(); }
            apply(c, ks[i], false);
            Native.note("[3decker-NX] tuning: " + KNOB[ks[i]] + " as before (turned off or another goal)");
        }
        keep(c);
        plan = null;
    }

    // ---- What the player sees ----
    /** What it did in this game and why, in the player's language */
    static String line(Context c, String titleId) {
        if (!works()) return Lang.any(c, NO_MALI);
        int s;
        if (plan != null && titleId.equals(id)) s = plan.say();
        else { AdjustPlan p = new AdjustPlan(mode(c) - 1); p.load(Prefs.of(c).getString(Prefs.gameKey(FOUND, titleId), null), key(c, titleId)); s = p.say(); }
        return Lang.any(c, SAID[s] != null ? SAID[s] : plan != null && polls >= 24 && reads == 0 ? NO_READINGS : MEASURING);
    }
    static String value(Context c) { return works() ? NAMES[mode(c)] : "Not on this phone yet"; }
    /** The choices; picked runs after one. In the game it counts at once */
    static Sheet sheet(Activity a, Runnable picked) {
        return new Sheet(a).setTitle(TITLE).setMessage(NOTE).setSingleChoiceItems(NAMES, mode(a), (d, w) -> {
            mode(a, w);
            if (a instanceof GameActivity && plan != null && (!on(a) || plan.goal != w - 1)) undo(a.getApplicationContext());
            d.dismiss();
            picked.run();
        }).setNegativeButton("Cancel", null);
    }
    /** Settings › Performance and picture */
    static Ui.Setting defaultRow(MainActivity a) {
        if (!works()) return new Ui.Setting(a, "🎛️", "Automatic tuning", null).value(value(a)).note(NO_MALI);
        Ui.Setting[] s = new Ui.Setting[1];
        s[0] = new Ui.Setting(a, "🎛️", "Automatic tuning", v -> sheet(a, () -> s[0].value(value(a))).show()).chevron(a);
        return s[0].value(value(a)).note(NOTE);
    }
}
