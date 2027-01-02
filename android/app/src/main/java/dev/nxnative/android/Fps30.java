package dev.nxnative.android;

import android.app.Activity;
import android.content.Context;
import android.content.SharedPreferences;
import android.os.Handler;

import dev.peanuts.ui.Sheet;

import java.util.function.BooleanSupplier;

/**
 * 3DECKER-NX: Run at 30 fps, in any Switch 1 game, and "30 fps in your games" (Settings › Performance and picture): Off (the default), the games known to keep their speed
 * (Profile.speed30), or all games. All games leaves out those known to be slow at 30, and in each whose speed is not known the first time says how to turn it off; that answer
 * is the game's own (fps30@&lt;title ID&gt;) and wins from then on. Fps30Plan decides:
 * <ul>
 * <li>a game whose Frame rate cap has 30 keeps that one place: the setting starts it there, and the player's own cap wins</li>
 * <li>any other game gets a switch of its own, the host's frame limiter at 30 (hle_fpslock.c fps_limit_wait), live</li>
 * </ul>
 * A start for online or local play leaves out the games whose speed is not known, unless the player turned 30 on in that game: then it says not to use it online.
 * A game that closes by a fault soon after it started at 30 starts without it the next time and says so. Not run on a phone yet.
 */
final class Fps30 {
    private Fps30() {}

    static final String KEY = "fps30", KEY_ALL = "fps30_all", STATE = "fps30_state";
    static final String TITLE = "Run at 30 fps", TITLE_ALL = "30 fps in your games";
    static final String ON = "At most 30 fps, cooler and steadier", OFF = "The game's own frame rate";
    static final String KEEPS = "This game keeps its speed at 30 fps.";
    static final String UNKNOWN = "Not known yet whether this game keeps its speed at 30 fps. If it moves in slow motion, turn it off. Do not use it online.";
    static final String SLOW = "This game counts frames: at 30 fps it moves in slow motion. Do not use it online.";
    static final String[] NAMES = {"Off", "Games known to keep their speed (recommended)", "All games"};   // Fps30Plan.OFF, KNOWN, EVERY
    static final String ALL_NOTE = "For Switch 1 games only, for now. A frame rate cap you picked for a game comes first. In online or local play, games whose speed is not known stay without it.";
    static final String WARN = "Some games will move in slow motion at 30 fps. You can turn it off in each of them, and the app says how the first time. Games known to go slow stay as they are.", USE = "Use it";
    static final String FIRST = "30 fps is on. If it moves in slow motion, turn it off here.", TURN_OFF = "Turn it off";
    static final String OTHERS = "30 fps is on and may slow this game down. Do not use it online.";
    static final String CLOSED = "30 fps is off for this game: it closed soon after it started at 30. You can turn it on again in the game's settings.";
    static final String STAY_OFF = "This phone runs this game slower with the 30 fps limit, so the limit is off until you close the game.";
    static final String TOO_SLOW = "This phone does not reach 30 fps here. A lower resolution may help.";

    /** The running game's 30 fps (GameActivity.fps30Host): live, nothing is saved. Automatic settings use it too */
    interface Host {
        /** 30 can be put on now with the speed known to stay right, the player did not turn it off for this game, and the game is not held at 30 or less */
        boolean can();
        /** false puts back what the host held before */
        boolean set(boolean on);
    }
    /** What Fps30 needs of the screen */
    interface Says { void notice(String text, String button, Runnable action); }

    /** The setting for every game (Fps30Plan.OFF, KNOWN, EVERY) */
    static int every(Context c) {
        SharedPreferences sp = Prefs.of(c);
        return Fps30Plan.every(sp.getBoolean(KEY, false), sp.getBoolean(KEY_ALL, false));
    }
    static void every(Context c, int v) {
        SharedPreferences.Editor e = Prefs.of(c).edit();
        if (v == Fps30Plan.OFF) e.remove(KEY); else e.putBoolean(KEY, true);
        if (v == Fps30Plan.EVERY) e.putBoolean(KEY_ALL, true); else e.remove(KEY_ALL);
        e.commit();
    }
    /** The same for this run: All games does not reach a game of unknown speed while it plays online or with others nearby */
    private static int now(Context c) { return Fps30Plan.together(every(c), others); }
    private static Boolean own(Context c, String id) {
        SharedPreferences sp = Prefs.of(c);
        String k = Prefs.gameKey(KEY, id);
        return sp.contains(k) ? Boolean.valueOf(sp.getBoolean(k, false)) : null;
    }
    /** The player (or a game that closed) turned 30 off for this game: nothing puts it on by itself */
    static boolean refused(Context c, String id) { return Boolean.FALSE.equals(own(c, id)) || Fps30Plan.isOut(state(c, id)); }
    static void set(Context c, String id, boolean on) {
        Prefs.of(c).edit().putBoolean(Prefs.gameKey(KEY, id), on).commit();
        state(c, id, on ? Fps30Plan.again(state(c, id)) : 0);   // off: the next time it is turned on, the line and the guard are new
    }
    private static int state(Context c, String id) { return Prefs.of(c).getInt(Prefs.gameKey(STATE, id), 0); }
    private static void state(Context c, String id, int v) {
        if (v == state(c, id)) return;
        SharedPreferences.Editor e = Prefs.of(c).edit();
        if (v == 0) e.remove(Prefs.gameKey(STATE, id)).commit(); else e.putInt(Prefs.gameKey(STATE, id), v).commit();
    }

    static int kind(Context c, String id) {
        if (runKind != 0 && id.equals(Fps30.id)) return runKind;   // the run keeps what it started with: its host may find rates for the list meanwhile
        Profile p = Profile.of(id);
        int[] caps = Prefs.limited(id) ? Prefs.paceCaps(c, id) : Prefs.offeredCaps(c, id);
        return Fps30Plan.kind(p, FrameRateCaps.contains(caps, 30), Prefs.decouple(c, id));
    }
    /** The game's cap starts at 30 by the setting for every game (Prefs.paceCap, Prefs.fpsCap) */
    static boolean cap(Context c, String id) {
        if (id == null) return false;
        Boolean own = own(c, id);
        int every = now(c);
        return (own != null ? own : every != Fps30Plan.OFF) && !Fps30Plan.isOut(state(c, id)) && Fps30Plan.cap(kind(c, id), own, every, Prefs.ownFpsCap(c, id));
    }
    /** The player picked in Frame rate cap's list: where 30 is in it, that is the game's one place for 30 */
    static void picked(Context c, String id) { if (own(c, id) != null && !Fps30Plan.row(kind(c, id))) Prefs.of(c).edit().remove(Prefs.gameKey(KEY, id)).commit(); }
    /** The host's limiter holds this game at 30 (GameActivity.settingsEnv) */
    static boolean limiter(Context c, String id) {
        if (id == null) return false;
        Boolean own = own(c, id);
        int every = now(c);
        return (own != null ? own : every != Fps30Plan.OFF) && !Fps30Plan.isOut(state(c, id)) && Fps30Plan.limiter(kind(c, id), own, every, Prefs.ownFpsCap(c, id));
    }
    /** Run at 30 fps, or the setting for every game, holds this game at 30 */
    static boolean on(Context c, String id) { return limiter(c, id) || cap(c, id); }

    /** 30 is on in this run in a way the line and the guard below cover: the host's limiter, or a cap of 30 whose speed nobody has checked */
    private static boolean tried(Context c, String id) { return limiter(c, id) || cap(c, id) && kind(c, id) != Fps30Plan.CAP; }

    // ---- a run ----
    private static Context app;
    private static String id;
    private static boolean others;   // this run is for online or local play; once true, for the whole run
    private static boolean left;     // 30 was left out for that: the log says so once the game draws
    private static int runKind;   // this run's kind, 0 in the launcher
    private static boolean closed;
    private static Fps30Plan.Watch watch;
    private static long since = -1;   // SessionStats.playedMs() when 30 came on in this run
    private static Runnable tick;

    /** The last run began with 30 and did not get far: only then is it worth asking how it ended */
    static boolean trying(Context c, String titleId) { return (state(c, titleId) & Fps30Plan.TRYING) != 0; }
    /** A new run, before its settings are read. fault: the last run ended by a fault of the game (ExitWatch.fault, asked before this run's record replaces that one's) */
    static void begin(Context c, String titleId, boolean fault) {
        app = c.getApplicationContext();
        runKind = 0;
        others = left = false;
        id = titleId;
        runKind = kind(c, titleId);
        watch = null;
        since = -1;
        closed = tried(c, id) && Fps30Plan.closed(state(c, id), fault);
        if (closed) state(c, id, Fps30Plan.out(state(c, id)));
        else state(c, id, tried(c, id) ? Fps30Plan.starts(state(c, id)) : Fps30Plan.stopped(state(c, id)));   // not on: an old end is not blamed on it later
    }
    /** GameActivity.start, before its settings are read for the host: whether this start is for online or local play (Fps30Plan.others) */
    static void others(Context c, boolean on) {
        boolean was = on(c, id);
        others = on;
        left = was && !on(c, id);
        if (left) state(c, id, Fps30Plan.stopped(state(c, id)));   // this run does not try it
    }
    static boolean withOthers() { return others; }
    /** The player stopped the game (ExitWatch.stopped) */
    static void stopped() { if (app != null && id != null) state(app, id, Fps30Plan.stopped(state(app, id))); }

    /** The player turned it on or off while the game runs */
    static void live(Context c, String titleId, boolean on, Host h) {
        AutoAdjust.userCap();   // theirs from now on
        set(c, titleId, on);
        watch = null;
        since = -1;
        if (on) state(c, titleId, Fps30Plan.starts(state(c, titleId)));
        if (h != null) h.set(on);
    }

    /** From GameActivity's start and resume, as HeatMode.start */
    static void start(Activity a, Handler ui, Host h, Says says, BooleanSupplier playing) {
        if (tick != null) ui.removeCallbacks(tick);
        Runnable[] self = {null};
        self[0] = () -> {
            if (a.isFinishing() || a.isDestroyed()) return;
            try { if (playing.getAsBoolean()) step(a, h, says); } catch (RuntimeException e) { android.util.Log.w(dev.peanuts.LogTags.APP, "30 fps: " + e); }
            ui.postDelayed(self[0], 1000);
        };
        tick = self[0];
        ui.postDelayed(tick, 1000);
    }

    private static void step(Activity a, Host h, Says says) {
        if (id == null) return;
        String[] f = Native.fpsCapStatus().split(" ");
        int now = f.length > 2 ? Integer.parseInt(f[2]) : 0;
        if (now <= 0) return;   // no picture yet
        if (closed) { closed = false; says.notice(CLOSED, null, null); }
        if (left) { left = false; Native.note("[3decker-NX] 30 fps: not on in online or local play, speed not known"); }
        if (!on(a, id)) { watch = null; return; }
        if (!Fps30Plan.sure(kind(a, id))) {
            if (!others && dev.peanuts.local.LocalStart.active()) {   // an ordinary start whose game went into a local room
                others = true;
                if (!on(a, id)) {
                    state(a, id, Fps30Plan.stopped(state(a, id)));
                    watch = null;
                    since = -1;
                    Native.note("[3decker-NX] 30 fps: in a local room, speed not known: " + (h.set(false) ? "off for this run" : "it ends with this run"));
                    return;
                }
            }
            if (others && (state(a, id) & Fps30Plan.TOLD_OTHERS) == 0) {   // the player's own choice here
                state(a, id, state(a, id) | Fps30Plan.TOLD | Fps30Plan.TOLD_OTHERS);
                String game = id;
                says.notice(OTHERS, TURN_OFF, () -> live(a, game, false, h));
            }
        }
        if (tried(a, id)) {
            long played = SessionStats.playedMs();
            int s = state(a, id);
            if (since < 0) {
                since = played;
                int k = kind(a, id);
                Native.note("[3decker-NX] 30 fps: " + (Fps30Plan.row(k) ? "the frame limit, " : "the game's cap, ") + (k == Fps30Plan.KEEPS ? "the game keeps its speed" : k == Fps30Plan.SLOW || k == Fps30Plan.CAP_SLOW ? "the game is slow at 30" : "speed not known"));
                if (k != Fps30Plan.KEEPS && (s & Fps30Plan.TOLD) == 0) {
                    state(a, id, s |= Fps30Plan.TOLD);
                    String game = id;
                    says.notice(FIRST, TURN_OFF, () -> live(a, game, false, h));
                }
            } else if ((s & Fps30Plan.TRYING) != 0 && played - since >= Fps30Plan.RAN_MS) state(a, id, Fps30Plan.ran(s));
        }
        if (watch == null) watch = new Fps30Plan.Watch();
        int w = watch.tick(now);
        if (w == Fps30Plan.Watch.NONE) return;
        if (w == Fps30Plan.Watch.OFF || w == Fps30Plan.Watch.STAY_OFF) h.set(false);
        else if (w == Fps30Plan.Watch.ON) h.set(true);
        Native.note("[3decker-NX] 30 fps: " + (w == Fps30Plan.Watch.OFF ? "under 95 % of 30: the limit is off for a moment to compare" : w == Fps30Plan.Watch.ON ? "the limit is back to compare"
                : watch.said() + (w == Fps30Plan.Watch.STAY_OFF ? ": off for this run" : ": the phone is too slow here, the limit stays")));
        if (w == Fps30Plan.Watch.STAY_OFF) says.notice(STAY_OFF, null, null);
        else if (w == Fps30Plan.Watch.TOO_SLOW) says.notice(TOO_SLOW, null, null);
    }

    /** What 30 fps does in this game, for its switch */
    static String note(int kind) { return kind == Fps30Plan.KEEPS ? KEEPS : kind == Fps30Plan.SLOW ? SLOW : UNKNOWN; }

    /** Game settings › Speed; null where Frame rate cap has 30 */
    static Ui.Setting row(MainActivity a, Game g) {
        String t = g.titleId;
        int k = kind(a, t);
        if (!Fps30Plan.row(k)) return null;
        return new Ui.Setting(a, "⏲️", TITLE, null).toggle(a, limiter(a, t), (b, on) -> set(a, t, on)).says(ON, OFF).note(note(k));
    }
    /** Settings › Performance and picture */
    static Ui.Setting defaultRow(MainActivity a) {
        Ui.Setting[] s = new Ui.Setting[1];
        s[0] = new Ui.Setting(a, "⏲️", TITLE_ALL, v -> new Sheet(a).setTitle(TITLE_ALL).setSingleChoiceItems(NAMES, every(a), (d, w) -> {
            d.dismiss();
            Runnable set = () -> { every(a, w); s[0].value(NAMES[w]); };
            if (w != Fps30Plan.EVERY || every(a) == w) { set.run(); return; }
            new Sheet(a).setTitle(NAMES[w]).setMessage(WARN).setPositiveButton(USE, (x, y) -> set.run()).setNegativeButton("Cancel", null).show();
        }).setNegativeButton("Cancel", null).show()).chevron(a);
        return s[0].value(NAMES[every(a)]).note(ALL_NOTE);
    }
}
