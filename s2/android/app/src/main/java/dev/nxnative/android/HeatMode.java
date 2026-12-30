package dev.nxnative.android;

import android.app.Activity;
import android.app.ActivityManager;
import android.content.Context;
import android.content.SharedPreferences;
import android.os.Handler;
import android.os.SystemClock;

import java.io.BufferedReader;
import java.io.File;
import java.io.FileReader;
import java.io.FileWriter;
import java.io.IOException;
import java.util.List;
import java.util.Locale;
import java.util.function.BooleanSupplier;
import java.util.function.Consumer;
import java.util.function.Function;
import java.util.function.IntSupplier;

/**
 * 3DECKER-NX: "When the phone gets hot" for a Switch 2 game, as the app's Switch 1 side has it (its HeatMode: the same key, numbers and words; change one, change the other).
 * HeatPlan says when. Smooth: the profile's own 1280x720 graphics_scale row, live as the panel's Resolution (Native.graphicsSet), only with enough free RAM (a change of size
 * takes about 0.75 GB more for a while in Mario Kart World), and from docked to handheld only where the player did not choose Docked and plays alone. Sharp: 30 fps through the
 * host's own cap, only where the game keeps its speed there. The choice for every game is the app's Settings (S2Hooks.heatMode). No setting of the player's is written.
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
    private static final String SIZE = "1280x720";
    private static final long NEED = 1280L << 20;   // free RAM over Android's mark: both sizes' images are held for a while

    /** The choice for every game: the app's Settings (0 in Asterwake's own build) */
    static int global(Context c) {
        Function<Context, Integer> f = S2Hooks.heatMode;
        if (f == null) return HeatPlan.NONE;
        try { Integer v = f.apply(c); return v == null ? HeatPlan.NONE : HeatPlan.mode(v); } catch (RuntimeException e) { return HeatPlan.NONE; }
    }
    static boolean own(Context c, String id) { return Prefs.of(c).contains(Prefs.gameKey(KEY, id)); }
    static int mode(Context c, String id) { return own(c, id) ? HeatPlan.mode(Prefs.of(c).getInt(Prefs.gameKey(KEY, id), HeatPlan.NONE)) : global(c); }
    /** v null: the choice for every game again */
    static void set(Context c, String id, Integer v) {
        SharedPreferences.Editor e = Prefs.of(c).edit();
        if (v == null) e.remove(Prefs.gameKey(KEY, id)).commit(); else e.putInt(Prefs.gameKey(KEY, id), v).commit();
        plan.picked();
    }

    private static final HeatPlan plan = new HeatPlan();
    private static String id;
    private static IntSupplier pads;      // the controllers connected
    private static Runnable tick;
    private static int capBefore;         // a steps game's cap before SHARP
    private static boolean told, noRoom, envOwn;
    private static long gpuTop;           // the highest GPU clock limit seen in this run

    /** The player picked a resolution / a frame rate cap while the game runs */
    static void userRes() { plan.userSet(HeatPlan.SMOOTH); }
    static void userCap() { plan.userSet(HeatPlan.SHARP); }
    /** The run's environment as it starts: a DM_VK_IMG_RESIZED line of the player's stays */
    static void env(List<String> env) { envOwn = false; for (String l : env) if (l.startsWith("DM_VK_IMG_RESIZED=")) envOwn = true; }

    /** From GameActivity's start and its return on another screen */
    static void start(Activity a, Handler ui, String titleId, IntSupplier controllers, BooleanSupplier playing, Consumer<String> say) {
        id = titleId; pads = controllers;
        if (tick != null) ui.removeCallbacks(tick);
        Runnable[] self = {null};
        self[0] = () -> {
            if (a.isFinishing() || a.isDestroyed()) return;
            try { step(a, playing.getAsBoolean(), say); } catch (RuntimeException e) { android.util.Log.w("3decker-NX", "heat mode: " + e); }
            ui.postDelayed(self[0], HeatPlan.POLL_MS);
        };
        tick = self[0];
        ui.postDelayed(tick, HeatPlan.POLL_MS);
    }

    private static void step(Context c, boolean playing, Consumer<String> say) {
        if (id == null) return;
        if (!playing) { plan.pause(); return; }
        int m = mode(c, id);
        if (plan.held() == HeatPlan.SHARP && !speedFree(c, id)) m = HeatPlan.NONE;   // Full game speed turned off meanwhile: 30 fps would be slow motion now
        if (m == HeatPlan.NONE && plan.held() == HeatPlan.NONE) return;
        float h = LayerWatch.headroom(c), gpu = gpuLimit();
        int st = LayerWatch.thermal(c);
        for (int k = 0; k < 2; k++) {
            long t = SystemClock.elapsedRealtime();
            int r = plan.tick(t, m, can(c, m), h, st, gpu);
            if (r == 0) return;
            boolean done = apply(c, Math.abs(r), r > 0);
            if (!done) plan.failed(t, r);
            Native.note(String.format(Locale.ROOT, "[3decker-NX] heat mode: headroom %.2f, thermal status %d, GPU limit %.2f of its highest: %s %s%s", h, st, gpu,
                    Math.abs(r) == HeatPlan.SMOOTH ? "resolution" : "30 fps", r > 0 ? "lowered" : "back", done ? "" : " (could not be done)"));
            if (done && r > 0 && !told) { told = true; say.accept(S2Hooks.t(c, r == HeatPlan.SMOOTH ? SAID_SMOOTH : SAID_SHARP)); }
            if (r > 0 || !done) return;
        }
    }

    private static boolean can(Context c, int m) {
        return m == HeatPlan.SHARP ? sharp(c, id) && HeatPlan.above30(capNow()) : m == HeatPlan.SMOOTH && smooth(c, id, pads == null ? 0 : pads.getAsInt()) != null && room(c);
    }
    private static boolean room(Context c) {
        ActivityManager.MemoryInfo i = new ActivityManager.MemoryInfo();
        ActivityManager am = c.getSystemService(ActivityManager.class);
        if (am != null) am.getMemoryInfo(i);
        boolean room = HeatPlan.room(i.availMem, i.threshold, i.lowMemory, NEED);
        if (!room && !noRoom) Native.note("[3decker-NX] heat mode: too little free memory to change the resolution now (" + (i.availMem >> 20) + " MB)");
        noRoom = !room;
        return room;
    }

    /** What the game is drawn at by its settings (GameActivity.settingsEnv, the panel's applyResolution) */
    private static String choice(Context c, String id, Profile p) { return p.inMode(Prefs.startWindow(c, id), Prefs.opMode(c, id)); }
    /** Native.graphicsSet's values for SMOOTH; null where the game has no 720p of its own, is there already, or would leave a dock the player chose or shares */
    private static int[] smooth(Context c, String id, int controllers) {
        Profile p = Profile.of(id);
        if (p == null || !p.resolutionLive()) return null;
        String now = choice(c, id, p);
        return p.larger(now, SIZE) && (p.startMode(now) == 0 || Prefs.opMode(c, id) != 1 && controllers < 2) ? p.resolutionLive(SIZE) : null;
    }

    /** Fixed steps the host runs two of a frame at 30 fps, or a speed that follows the frame rate measured: no slow motion */
    static boolean speedFree(Context c, String id) { return !Prefs.fpsProfile(id) && (Prefs.steps(id) || Prefs.paced(id) && Prefs.decouple(c, id)); }
    /** Such a game with a cap above 30 */
    private static boolean sharp(Context c, String id) { return speedFree(c, id) && HeatPlan.above30(Math.max(0, Prefs.limited(id) ? Prefs.paceCap(c, id) : Prefs.fpsCap(c, id))); }
    /** The cap in effect in the running game (0: none); 30 where it does not take 30 now, so nothing is done */
    private static int capNow() {
        if (Prefs.limited(id)) return 0;   // (sharp read the saved one, which is the one running)
        try {
            String[] f = Native.fpsCapStatus().split(" ");
            return (Integer.parseInt(f[1]) & 1 << 2) != 0 ? Math.max(0, Integer.parseInt(f[0])) : 30;
        } catch (RuntimeException e) { return 30; }
    }

    private static boolean apply(Context c, int m, boolean down) {
        if (m == HeatPlan.SHARP) {
            if (Prefs.limited(id)) { int v = down ? 30 : Prefs.paceCap(c, id); Native.fpsLimitSet(v > 0 ? v : 60); return true; }
            if (down) capBefore = capNow();
            Native.fpsCapSet(down ? 30 : capBefore);
            return true;
        }
        Profile p = Profile.of(id);
        int[] to = down ? smooth(c, id, 0) : p.resolutionLive(choice(c, id, p));
        if (to == null || !down && !room(c)) return false;
        if (!envOwn) live(c, "DM_VK_IMG_RESIZED=1");   // the images of the old size go sooner
        return Native.graphicsSet(to);
    }
    /** A switch for the running game: GameActivity's DM_CTL, &lt;app files&gt;/ctl.txt */
    private static void live(Context c, String line) {
        File ext = c.getExternalFilesDir(null);
        if (ext == null) return;
        try (FileWriter w = new FileWriter(new File(ext, "ctl.txt"), true)) { w.write("env " + line + "\n"); }
        catch (IOException e) { Native.note("[3decker-NX] heat mode: " + line + " could not be sent (" + e.getMessage() + ")"); }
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

    /** The note under the rows, or why the chosen mode does nothing in this game */
    static String note(Context c, String id) {
        int m = mode(c, id);
        return S2Hooks.t(c, m == HeatPlan.SMOOTH && smooth(c, id, 0) == null ? NO_SMOOTH : m == HeatPlan.SHARP && !sharp(c, id) ? NO_SHARP : NOTE);
    }
    static String label(Context c, String id) { return S2Hooks.t(c, NAMES[mode(c, id)]); }

    /** The choices, the app's Settings' first; over a running game too (its next reading, within 10 s, takes it) */
    static void show(Activity a, String id, Runnable done) {
        String[] l = new String[NAMES.length + 1];
        l[0] = S2Hooks.t(a, "Default (Settings: {})").replace("{}", S2Hooks.t(a, NAMES[global(a)]));
        for (int i = 0; i < NAMES.length; i++) l[i + 1] = S2Hooks.t(a, NAMES[i]);
        new PadFocus.Builder(a).setTitle(S2Hooks.t(a, TITLE)).setSingleChoiceItems(l, own(a, id) ? mode(a, id) + 1 : 0, (d, w) -> {
            set(a, id, w == 0 ? null : w - 1);
            d.dismiss();
            done.run();
        }).setNegativeButton(Tx.s(R.string.common_cancel), null).show();
    }
    /** The game's row in Speed */
    static Ui.Setting row(MainActivity a, String id, Runnable done) {
        return new Ui.Setting(a, "🌡️", S2Hooks.t(a, TITLE), v -> show(a, id, done)).value(label(a, id)).note(note(a, id)).chevron(a);
    }
}
