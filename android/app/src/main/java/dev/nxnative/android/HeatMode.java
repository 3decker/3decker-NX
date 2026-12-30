package dev.nxnative.android;

import android.app.Activity;
import android.app.ActivityManager;
import android.content.Context;
import android.content.SharedPreferences;
import android.os.Handler;
import android.os.PowerManager;
import android.os.SystemClock;

import dev.peanuts.ui.Lang;
import dev.peanuts.ui.Sheet;

import java.io.BufferedReader;
import java.io.File;
import java.io.FileReader;
import java.io.IOException;
import java.util.Locale;
import java.util.function.BooleanSupplier;

/**
 * 3DECKER-NX: "When the phone gets hot": what a game does shortly before the phone lowers its clocks (HeatPlan says when, and when to go back): nothing (the default), a lower
 * resolution enlarged (about 720p, through ResScale's live line), or the same resolution at 30 fps where the game keeps its speed there. One choice for every game (heat_mode) and
 * one per game (heat_mode@&lt;title ID&gt;), changed in the in-game panel too. The player's own resolution and frame rate settings are never written. While a mode is chosen the Heat
 * guard and Smart performance's steps stay out of the way. The Switch 2 side has its own (its HeatMode, the same words and numbers): change one, change the other.
 * Not measured on a phone yet.
 */
final class HeatMode {
    private HeatMode() {}

    static final String KEY = "heat_mode", TITLE = "When the phone gets hot";
    static final String[] NAMES = {"Change nothing", "Smooth: about 720p, enlarged", "Sharp: same resolution, 30 fps"};   // HeatPlan.NONE, SMOOTH, SHARP
    static final String NOTE = "Acts a little before the phone slows down and goes back once it has cooled. Your saved settings are not changed. The picture may go black for a moment when it changes.";
    static final String NO_SMOOTH = "In this game Smooth does nothing: its resolution cannot be lowered while you play.";
    static final String NO_SHARP = "In this game Sharp does nothing: it is at 30 fps already, picks its own frame rate, or would run in slow motion.";
    static final String SAID_SMOOTH = "The phone is getting hot: lower resolution for now. It goes back when the phone cools down.";
    static final String SAID_SHARP = "The phone is getting hot: 30 fps for now. It goes back when the phone cools down.";
    private static final long NEED = 256L << 20;   // free RAM over Android's mark before the render targets are made again

    /** What GameActivity does for 30 fps */
    interface Host {
        boolean can30();
        boolean set30(boolean on);
    }

    static int global(Context c) { return HeatPlan.mode(Prefs.of(c).getInt(KEY, HeatPlan.NONE)); }
    static boolean own(Context c, String id) { return Prefs.of(c).contains(Prefs.gameKey(KEY, id)); }
    static int mode(Context c, String id) { return own(c, id) ? HeatPlan.mode(Prefs.of(c).getInt(Prefs.gameKey(KEY, id), HeatPlan.NONE)) : global(c); }
    /** id null: every game; v null: the game follows the choice for every game again */
    static void set(Context c, String id, Integer v) {
        String k = id == null ? KEY : Prefs.gameKey(KEY, id);
        SharedPreferences.Editor e = Prefs.of(c).edit();
        if (v == null || id == null && v == HeatPlan.NONE) e.remove(k).commit(); else e.putInt(k, v).commit();
        plan.picked();
    }

    private static final HeatPlan plan = new HeatPlan();
    private static String id;
    private static Host host;
    private static Runnable tick;
    private static int from;              // the scale (quarters) before SMOOTH's step
    private static boolean told, noRoom;
    private static long gpuTop;           // the highest GPU clock limit seen in this run

    /** A new run: nothing lowered (a process plays one game) */
    static void newRun(String titleId) { id = titleId; }
    /** This run's game has a mode chosen, or something is still lowered: the Heat guard and AutoTune take no steps, and give back theirs */
    static boolean on(Context c) { return id != null && (plan.held() != HeatPlan.NONE || mode(c, id) != HeatPlan.NONE); }
    /** The player picked a resolution scale / a frame rate cap while the game runs */
    static void userRes() { plan.userSet(HeatPlan.SMOOTH); }
    static void userCap() { plan.userSet(HeatPlan.SHARP); }

    /** From GameActivity's start and resume, as ThermalGuard.start */
    static void start(Activity a, Handler ui, Host h, BooleanSupplier playing) {
        host = h;
        if (tick != null) ui.removeCallbacks(tick);
        Context app = a.getApplicationContext();
        PowerManager pm = app.getSystemService(PowerManager.class);
        Runnable[] self = {null};
        self[0] = () -> {
            if (a.isFinishing() || a.isDestroyed()) return;
            try { step(a, app, pm, playing.getAsBoolean()); } catch (RuntimeException e) { android.util.Log.w(dev.peanuts.LogTags.APP, "heat mode: " + e); }
            ui.postDelayed(self[0], HeatPlan.POLL_MS);
        };
        tick = self[0];
        ui.postDelayed(tick, HeatPlan.POLL_MS + 2_500);   // (between the Heat guard's reading and AutoTune's)
    }

    private static void step(Activity a, Context c, PowerManager pm, boolean playing) {
        if (id == null || ResScale.live() == 0) return;   // no run yet
        if (!playing) { plan.pause(); return; }
        int m = mode(c, id);
        if (plan.held() == HeatPlan.SHARP && !speedFree(c, id)) m = HeatPlan.NONE;   // Full game speed turned off meanwhile: 30 fps would be slow motion now
        if (m == HeatPlan.NONE && plan.held() == HeatPlan.NONE) return;
        if (ThermalGuard.holds()) return;   // the Heat guard or AutoTune still holds a step: it gives it back first
        float h = Compat.headroom(pm, 10), gpu = gpuLimit();
        int st = pm != null ? pm.getCurrentThermalStatus() : -1;
        for (int k = 0; k < 2; k++) {
            long t = SystemClock.elapsedRealtime();
            int r = plan.tick(t, m, can(c, m), h, st, gpu);
            if (r == 0) return;
            boolean done = apply(c, Math.abs(r), r > 0);
            if (!done) plan.failed(t, r);
            Native.note(String.format(Locale.ROOT, "[3decker-NX] heat mode: headroom %.2f, thermal status %d, GPU limit %.2f of its highest: %s %s%s", h, st, gpu,
                    Math.abs(r) == HeatPlan.SMOOTH ? "resolution" : "30 fps", r > 0 ? "lowered" : "back", done ? "" : " (could not be done)"));
            if (done && r > 0 && !told) {
                told = true;
                dev.peanuts.ui.Popups.info(a, Lang.any(a, r == HeatPlan.SMOOTH ? SAID_SMOOTH : SAID_SHARP), "heat-guard");
            }
            if (r > 0 || !done) return;
        }
    }

    private static boolean can(Context c, int m) {
        if (m == HeatPlan.SHARP) return host != null && host.can30();
        return m == HeatPlan.SMOOTH && smooth(c, id, ResScale.live()) != 0 && room(c);
    }
    /** Making the render targets again, smaller or larger, needs memory for both sizes for a while */
    private static boolean room(Context c) {
        ActivityManager.MemoryInfo i = new ActivityManager.MemoryInfo();
        ActivityManager am = c.getSystemService(ActivityManager.class);
        if (am != null) am.getMemoryInfo(i);
        boolean room = HeatPlan.room(i.availMem, i.threshold, i.lowMemory, NEED);
        if (!room && !noRoom) Native.note("[3decker-NX] heat mode: too little free memory to change the resolution now (" + (i.availMem >> 20) + " MB)");
        noRoom = !room;
        return room;
    }
    /** The scale SMOOTH goes to from now, 0 for a game with no scale or one there already */
    private static int smooth(Context c, String id, int now) { return ResScale.fixed(c, id) ? 0 : HeatPlan.scale(now, ScreenMode.mode(c, id) == 1); }

    private static boolean apply(Context c, int m, boolean down) {
        if (m == HeatPlan.SHARP) return host != null && host.set30(down);
        if (!down) return room(c) && ResScale.sendLive(c, from);
        int now = ResScale.live(), to = smooth(c, id, now);
        if (to == 0 || !ResScale.sendLive(c, to)) return false;
        from = now;
        return true;
    }

    /** The GPU's clock limit over the highest seen in this run, NaN where it cannot be read (not an Adreno). A run started hot sees a low one first: the headroom alone counts then */
    private static float gpuLimit() {
        try (BufferedReader r = new BufferedReader(new FileReader(new File("/sys/class/kgsl/kgsl-3d0/max_gpuclk")))) {
            long v = Long.parseLong(r.readLine().trim());
            if (v <= 0) return Float.NaN;
            gpuTop = Math.max(gpuTop, v);
            return (float) v / gpuTop;
        } catch (IOException | RuntimeException e) { return Float.NaN; }
    }

    /** What the chosen mode does in this game, for the rows: the note, or why it does nothing */
    static String note(Context c, String id) {
        int m = mode(c, id);
        if (m == HeatPlan.SMOOTH && smooth(c, id, ResScale.quarters(c, id)) == 0) return NO_SMOOTH;
        return m == HeatPlan.SHARP && !(plan.held() == m || can30(c, id)) ? NO_SHARP : NOTE;
    }
    /** A game whose speed does not follow its frame rate (fps_decouple with Full game speed on, fps_steps, a frame step), so 30 fps is not slow motion */
    static boolean speedFree(Context c, String id) {
        Profile p = Profile.of(id);
        return p != null && (p.decoupled && Prefs.decouple(c, id) || Prefs.steps(id) || p.elapsedFrameStep);
    }
    /** Such a game with a frame limit above 30 that offers 30 */
    static boolean can30(Context c, String id) {
        return speedFree(c, id) && Prefs.limited(id) && HeatPlan.above30(Prefs.paceCap(c, id)) && FrameRateCaps.contains(Prefs.offeredCaps(c, id), 30);
    }

    /** The game's choices: Settings' first, then each mode */
    static String[] labels(Context c) {
        String[] l = new String[NAMES.length + 1];
        l[0] = "Default (Settings: " + NAMES[global(c)] + ")";
        System.arraycopy(NAMES, 0, l, 1, NAMES.length);
        return l;
    }
    static int checked(Context c, String id) { return own(c, id) ? mode(c, id) + 1 : 0; }
    static void pick(Context c, String id, int w) { set(c, id, w == 0 ? null : w - 1); }

    /** The game's row in Game settings › Speed */
    static Ui.Setting row(MainActivity a, Game g, Runnable done) {
        String id = g.titleId;
        return new Ui.Setting(a, "🌡️", TITLE, v -> new Sheet(a).setTitle(TITLE).setSingleChoiceItems(labels(a), checked(a, id), (x, w) -> {
            pick(a, id, w);
            x.dismiss();
            done.run();
        }).setNegativeButton("Cancel", null).show()).value(NAMES[mode(a, id)]).chevron(a).note(note(a, id));
    }
    /** Settings › Performance and picture: the choice for every game, Switch 2's too */
    static Ui.Setting defaultRow(MainActivity a) {
        Ui.Setting[] s = new Ui.Setting[1];
        s[0] = new Ui.Setting(a, "🌡️", "When the phone gets hot", v -> new Sheet(a).setTitle(TITLE).setSingleChoiceItems(NAMES, global(a), (d, w) -> {
            set(a, null, w);
            s[0].value(NAMES[w]);
            d.dismiss();
        }).setNegativeButton("Cancel", null).show()).chevron(a);
        return s[0].value(NAMES[global(a)]).note(NOTE);
    }
}
