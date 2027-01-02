package dev.nxnative.android;

import android.app.Activity;
import android.app.ActivityManager;
import android.app.AlertDialog;
import android.app.ApplicationExitInfo;
import android.content.Context;
import android.os.Handler;
import android.os.Looper;
import android.text.SpannableString;
import android.text.Spanned;
import android.text.style.RelativeSizeSpan;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.PrintWriter;
import java.io.RandomAccessFile;
import java.io.StringWriter;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.text.SimpleDateFormat;
import java.util.Date;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.concurrent.atomic.AtomicBoolean;

/**
 * How the game's process ended, told to the player (android/README.md, "When the game stops unexpectedly"). The game's process keeps the run's exit record,
 * &lt;app files&gt;/last-exit.txt (ExitNotice has its keys): written at the start, "state=stopped" appended on Stop, "state=java" by the uncaught-exception handler
 * installed here, "state=native" by nxlaunch.c's signal handler (NX_EXIT_RECORD), "state=host_exit" when the host returns. The launcher reads it when it comes to the
 * front, and every 2 s while it shows and the record says a game is running (so a game that dies while the launcher shows is noticed at once); once the game's process is
 * gone it adds Android's ApplicationExitInfo for that process and the end of the run's log, and shows "The game stopped unexpectedly" with the cause, Share log and OK,
 * once per exit ("shown=1" is appended). LogDigest reads the end of that log with dm/tools/log_digest.py's rules: the notice adds the likely cause and "What it means"
 * (the rule's doc) when a rule matched, and Share log sends the digest's text beside the log.
 */
public final class ExitWatch {
    private ExitWatch() {}

    static File record(Context c) { return new File(c.getFilesDir(), "last-exit.txt"); }

    private static void append(File f, String text) {
        try (FileOutputStream o = new FileOutputStream(f, true)) { o.write(text.getBytes(StandardCharsets.UTF_8)); }
        catch (IOException ignored) { /* no record: no notice */ }
    }

    static Map<String, String> read(Context c) {
        File f = record(c);
        try { return ExitNotice.parse(f.isFile() ? new String(Files.readAllBytes(f.toPath()), StandardCharsets.UTF_8) : null); }
        catch (IOException e) { return ExitNotice.parse(null); }
    }

    /** 3DECKER-NX: when the record's run began (System.currentTimeMillis in the game's process), -1 without one or when that is still to come (the clock was moved back since) */
    static long began(Map<String, String> rec) {
        long at = num(rec.get("start"));
        return at > System.currentTimeMillis() ? -1 : at;
    }

    // ---- The game's process ----
    private static volatile File recordFile, runLog, logDir;
    private static volatile String runId, runName;
    private static volatile boolean owned;   // this process wrote the record (a screen restored into a new process did not)

    /** GameActivity.onCreate, first: the handler; fresh: a new run starts (not a screen created again, not one restored into a new process), so the record is new */
    static void game(Context c, String id, String name, boolean fresh) {
        recordFile = record(c);
        logDir = LogProvider.dir(c);
        runId = id; runName = name;
        Thread.UncaughtExceptionHandler prev = Thread.getDefaultUncaughtExceptionHandler();
        if (!(prev instanceof OnCrash)) Thread.setDefaultUncaughtExceptionHandler(new OnCrash(prev));
        if (fresh && !owned) begin();
    }

    /** 3DECKER-NX: this run is a preparation's own start (ShaderCapture), not the player's: its end is told as that (report #1384: the 32-bit memory notice
     *  came at the last step of a preparation that had finished, and read as if the game could not run) */
    static void preparing() { if (owned && recordFile != null) append(recordFile, "prep=1\n"); }

    /** 3DECKER-NX: the readiness check failed and the player chose Try anyway (ExitCause.tooLittleMemory). Stays on the phone */
    static void unfit() { if (owned && recordFile != null) append(recordFile, "unfit=1\n"); }

    private static synchronized void begin() {
        owned = true;
        try {
            Files.write(recordFile.toPath(), ("v=1\ntitle=" + runId + "\nname=" + oneLine(runName) + "\npid=" + android.os.Process.myPid() + "\nstart=" + System.currentTimeMillis()
                    + "\nstate=running\n").getBytes(StandardCharsets.UTF_8));
        } catch (IOException ignored) { /* no record: no notice */ }
    }

    private static String oneLine(String s) { return String.valueOf(s).replace('\n', ' '); }

    /** The run's log (GameActivity.start) */
    /** 3DECKER-NX: this run's log's name (the :game process), null before it has one */
    static String logName() { File l = runLog; return l == null ? null : l.getName(); }

    static void log(File log) {
        runLog = log;
        if (owned) append(recordFile, "log=" + log.getName() + "\n");
    }

    /** 3DECKER-NX: whether the packer's process ended for memory (ExitNotice.reducePackWorkers): the build then goes on with fewer workers. abort: its tombstone's abort message; desc: Android's description */
    public static boolean packMemoryEnd(int reason, int status, String abort, String desc) {
        return android.os.Build.VERSION.SDK_INT >= 30 && ExitNotice.reducePackWorkers(reason, status, ActivityManager.isLowMemoryKillReportSupported(), abort, desc);
    }

    /** The player stopped the game (Stop, Back at a start that cannot go on): no notice */
    public static void stopped() { if (owned && recordFile != null) append(recordFile, "state=stopped\n"); Fps30.stopped(); AutoAdjust.unmark(); }   // 3DECKER-NX: Fps30, AutoAdjust

    /** An end the game's screen told the player about itself (a screen restored into a new process): the launcher does not tell it again */
    static void shown(Context c) { append(record(c), "shown=1\n"); }

    /** An uncaught exception on any thread of the game's process: its trace into the run's log ([RED] crash: lines; a log of its own when none was started) and the
     *  record, then the handler before (Android's: logcat's crash buffer, the process ends) */
    private static final class OnCrash implements Thread.UncaughtExceptionHandler {
        private final Thread.UncaughtExceptionHandler prev;
        private final AtomicBoolean once = new AtomicBoolean();
        OnCrash(Thread.UncaughtExceptionHandler prev) { this.prev = prev; }

        @Override public void uncaughtException(Thread t, Throwable e) {
            try {
                if (once.compareAndSet(false, true) && recordFile != null) {
                    if (!owned) begin();
                    StringWriter w = new StringWriter();
                    e.printStackTrace(new PrintWriter(w));
                    File log = runLog;
                    if (log == null) {
                        log = new File(logDir, runId + "-" + new SimpleDateFormat("yyyyMMdd-HHmmss", Locale.ROOT).format(new Date()) + ".log");
                        append(log, "[nxlaunch] build " + BuildConfig.VERSION_NAME + " (" + BuildConfig.NX_COMMIT + "): the game process crashed before its log started\n");
                        append(recordFile, "log=" + log.getName() + "\n");
                    }
                    append(log, ExitNotice.crashBlock(t.getName(), w.toString(), 60));   // the log is opened O_APPEND by nxlaunch too: whole lines, no overlap
                    append(recordFile, "state=java\nexception=" + ExitNotice.exceptionLine(e.getClass().getName(), e.getMessage()) + "\nthread=" + oneLine(t.getName()) + "\n");
                }
            } catch (Throwable ignored) {
                // nothing more can be written: the process ends as before
            } finally {
                if (prev != null) prev.uncaughtException(t, e);
                else { android.os.Process.killProcess(android.os.Process.myPid()); System.exit(10); }
            }
        }
    }

    /** DM_TEST_CRASH=java (the test app only, GameActivity.start): an exception on the main thread 10 s after the start */
    static void testCrash(Handler ui) {
        ui.postDelayed(() -> { throw new IllegalStateException("DM_TEST_CRASH=java: a test crash on purpose"); }, 10000);
    }

    // ---- Android's side and the cause ----
    /** The game's process with this pid still runs */
    static boolean alive(Context c, int pid) {
        ActivityManager am = c.getSystemService(ActivityManager.class);
        List<ActivityManager.RunningAppProcessInfo> l = am == null ? null : am.getRunningAppProcesses();
        if (l != null) for (ActivityManager.RunningAppProcessInfo p : l) if (p.pid == pid && p.processName != null && p.processName.endsWith(":game")) return true;
        return false;
    }

    /** PEANUTS: shared by game exit notices and pack retries. A PID can be reused, so take the first matching exit since the saved run. */
    static ApplicationExitInfo exitInfo(Context c, String process, int pid, long start) {
        ActivityManager am = c.getSystemService(ActivityManager.class);
        if (am == null || pid <= 0 || start <= 0 || android.os.Build.VERSION.SDK_INT < 30) return null;   // 3DECKER-NX: Android 10 keeps no exit info
        try {
            ApplicationExitInfo first = null;
            for (ApplicationExitInfo e : am.getHistoricalProcessExitReasons(c.getPackageName(), pid, 0)) {
                if (e.getTimestamp() < start) break;   // Android returns the newest exit first
                if (process.equals(e.getProcessName())) first = e;
            }
            return first;
        } catch (RuntimeException ignored) { /* not available: the record alone */ }
        return null;
    }

    /**
     * 3DECKER-NX: a report's app_stopped line (AppStop): why the app's own process, not a game's, stopped the last time it did so by itself, in the last days and with this version;
     * null when it did not, or Android does not say
     */
    static String appStop(Context c) {
        ActivityManager am = c.getSystemService(ActivityManager.class);
        if (am == null || android.os.Build.VERSION.SDK_INT < 30) return null;   // Android 10 keeps no exit info
        try {
            long now = System.currentTimeMillis(), updated = c.getPackageManager().getPackageInfo(c.getPackageName(), 0).lastUpdateTime;
            for (ApplicationExitInfo e : am.getHistoricalProcessExitReasons(c.getPackageName(), 0, 0)) {   // the newest first
                if (!c.getPackageName().equals(e.getProcessName()) || !AppStop.recent(e.getTimestamp(), now, updated)) continue;
                String kind = AppStop.kind(e.getReason(), e.getDescription(), e.getImportance() > ActivityManager.RunningAppProcessInfo.IMPORTANCE_VISIBLE);
                if (kind == null) continue;
                if (!AppStop.hasStack(kind)) return AppStop.line(kind, null, null);
                try (InputStream in = e.getTraceInputStream()) { return AppStop.line(kind, in, ExitWatch::isOurs); }
                catch (IOException x) { return AppStop.line(kind, null, null); }
            }
        } catch (android.content.pm.PackageManager.NameNotFoundException | RuntimeException x) { /* not available on this phone: left out */ }
        return null;
    }

    /** The app has a class of this name (found, not started) */
    private static boolean isOurs(String cls) {
        try { Class.forName(cls, false, ExitWatch.class.getClassLoader()); return true; }
        catch (ClassNotFoundException | LinkageError e) { return false; }
    }

    /**
     * 3DECKER-NX: where the run's native crash happened, from Android's tombstone of it (Android 12+ keeps one with the exit record): the crashed thread, the
     * signal and fault address, the first frames (BuildWatch.crashWhere). A report carries it as crash_native, so a crash whose log has no CRASH line still says
     * where it was (Breath of the Wild reports #51, #56, #77). null for another end, before Android 12, or when the tombstone cannot be read
     */
    static String nativeWhere(Context c, Map<String, String> rec) {
        if (c == null || rec == null || android.os.Build.VERSION.SDK_INT < 31) return null;
        ApplicationExitInfo e = exitInfo(c, c.getPackageName() + ":game", (int) num(rec.get("pid")), num(rec.get("start")) - 1000);
        if (e == null || e.getReason() != ApplicationExitInfo.REASON_CRASH_NATIVE) return null;
        try { return dev.peanuts.build.BuildWatch.crashWhere(e.getTraceInputStream(), 16 << 20); }
        catch (IOException | RuntimeException x) { return null; }
    }

    static File logOf(Context c, Map<String, String> rec) {
        String n = rec.get("log");
        if (n == null || n.contains("/")) return null;
        File f = new File(LogProvider.dir(c), n);
        return f.isFile() ? f : null;
    }

    static String tail(File log, int bytes) {
        if (log == null) return "";
        try (RandomAccessFile r = new RandomAccessFile(log, "r")) {
            long n = r.length(), from = Math.max(0, n - bytes);
            byte[] b = new byte[(int) (n - from)];
            r.seek(from);
            r.readFully(b);
            return new String(b, StandardCharsets.UTF_8);
        } catch (IOException e) { return ""; }
    }

    private static long num(String s) { try { return Long.parseLong(s); } catch (RuntimeException e) { return -1; } }

    /** A run's end as the notice tells it: the cause sentence and Android's exit info it came from (reason ExitNotice.NONE without one) */
    static final class End {
        final String why, desc; final int reason, status; final boolean background;
        ExitCause cause; boolean alignedBlocks;   // 3DECKER-NX: from the log's digest (digest): who or what failed, and whether MemLevel.ROOM changes something in this game; null without one
        End(String why, int reason, int status, String desc, boolean background) { this.why = why; this.reason = reason; this.status = status; this.desc = desc; this.background = background; }
    }

    /** The record's end, or null (nothing to tell, or the process still runs). waitForAndroid: a run the app did not see end has no cause until Android has its exit info */
    static End end(Context c, Map<String, String> rec, boolean waitForAndroid) {
        if (!ExitNotice.pending(rec)) return null;
        int pid = (int) num(rec.get("pid"));
        if (pid == android.os.Process.myPid() || pid > 0 && alive(c, pid)) return null;
        ApplicationExitInfo e = exitInfo(c, c.getPackageName() + ":game", pid, num(rec.get("start")) - 1000);   // PEANUTS: process-specific lookup
        // 3DECKER-NX: Android 10 has no exit info to wait for: the record alone
        if (e == null && waitForAndroid && android.os.Build.VERSION.SDK_INT >= 30 && !ExitNotice.selfExplained(rec)) return null;
        boolean bg = false; int reason = ExitNotice.NONE, status = 0; String desc = null;
        if (e != null && android.os.Build.VERSION.SDK_INT >= 30) {
            bg = e.getImportance() > ActivityManager.RunningAppProcessInfo.IMPORTANCE_VISIBLE;
            reason = e.getReason(); status = e.getStatus();
            desc = e.getDescription();
        }

        String why = ExitNotice.cause(rec, reason, status, desc, bg, tail(logOf(c, rec), 32 * 1024));
        return why == null ? null : new End(why, reason, status, desc, bg);
    }

    /** The record's cause sentence, or null (as end) */
    static String cause(Context c, Map<String, String> rec, boolean waitForAndroid) {
        End e = end(c, rec, waitForAndroid);
        return e == null ? null : e.why;
    }

    /** 3DECKER-NX: whether the last run was this game's own play and ended by a fault of the game (ExitNotice.fault), told to the player already or not */
    static boolean fault(Context c, String id) {
        Map<String, String> rec = new java.util.HashMap<>(read(c));
        if (!id.equals(rec.get("title")) || "1".equals(rec.get("prep"))) return false;
        rec.remove("shown");
        return ExitNotice.fault(cause(c, rec, false));
    }

    // ---- The log's digest (LogDigest, with dm/tools/log_rules.tsv and log_noise.tsv from the APK's assets) ----
    private static List<LogDigest.Row> rules, noise;
    private static List<Errors.Row> errors;

    private static String asset(Context c, String name) throws IOException {
        try (InputStream in = c.getAssets().open(name); ByteArrayOutputStream o = new ByteArrayOutputStream()) {
            byte[] b = new byte[16384];
            for (int k; (k = in.read(b)) > 0; ) o.write(b, 0, k);
            return o.toString("UTF-8");
        }
    }

    /** The digest of the run's log for this end, its text written beside the log (<log name without .log>.digest.txt, for Share log); null when it cannot be made */
    static LogDigest.Verdict digest(Context c, File log, Map<String, String> rec, End end) {
        if (log == null) return null;
        try {
            synchronized (ExitWatch.class) {
                if (rules == null) { rules = LogDigest.rules(asset(c, LogDigest.RULES_ASSET)); noise = LogDigest.noise(asset(c, LogDigest.NOISE_ASSET)); }
                if (errors == null) errors = Errors.table(asset(c, Errors.ASSET));
            }
            LogDigest d = new LogDigest(rules, noise);
            d.errors = errors;
            d.readTail(log, LogDigest.TAIL_BYTES);
            LogDigest.Verdict v = d.verdict(rec, end.reason, end.status, end.desc, end.background);
            end.cause = ExitCause.of(v, d, rec.get("state"), end.reason, end.desc);
            end.alignedBlocks = d.alignedBlocks;
            Files.write(digestOf(log).toPath(), d.render(v).getBytes(StandardCharsets.UTF_8));
            return v;
        } catch (IOException | RuntimeException e) {
            return null;   // no digest: the notice keeps its sentence
        }
    }

    /** The digest file beside a run's log */
    static File digestOf(File log) { return new File(log.getParentFile(), log.getName().replaceFirst("\\.log$", "") + LogProvider.DIGEST); }

    static final String PREP_SHORT_32 = "{}: in the last step of the preparation (Finishing graphics setup) the game closed because this phone is short of 32-bit memory. "
            + "That is not free storage or RAM you can clear. The preparation goes on with what it already got: if it finishes, you can play, though some text or graphics may be missing. "
            + "If it stops instead, send a report.";

    // ---- The launcher ----
    private static final Handler UI = new Handler(Looper.getMainLooper());
    private static Runnable poll;
    private static int waits;
    private static AlertDialog showing;
    private static android.app.Activity showingOn;   // the screen the notice is on
    private static boolean digesting;   // a notice's digest is being made (off the main thread): no second check meanwhile

    /** 3DECKER-NX: the launcher's file and process look-ups that need no screen (this watch's 2 s look, Home's list on resume), one after another */
    static final java.util.concurrent.ExecutorService BG = java.util.concurrent.Executors.newSingleThreadExecutor(r -> { Thread t = new Thread(r, "nx-exitwatch"); t.setDaemon(true); return t; });

    /**
     * MainActivity.onResume: a check now, and every 2 s while it shows and a game runs. 3DECKER-NX: the look that only says "a game still runs" (the record
     * read, the process list asked) is made on BG; the UI thread runs the check only when there may be something to tell
     */
    static void resume(MainActivity a) {
        pause();
        waits = 0;
        poll = new Runnable() {
            @Override public void run() {
                if (a.isFinishing() || a.isDestroyed() || poll != this) return;
                if (noticeUp(a) || digesting) return;   // as check(): no second look while a notice shows or is made
                Runnable me = this;
                BG.execute(() -> {
                    int look = look(a);
                    UI.post(() -> {
                        if (poll != me || a.isFinishing() || a.isDestroyed()) return;   // paused or resumed again meanwhile
                        if (look == STILL_RUNNING) UI.postDelayed(me, 2000);
                        else if (look == TELL && check(a)) UI.postDelayed(me, 2000);
                    });
                });
            }
        };
        UI.post(poll);
    }

    private static final int NOTHING = 0, STILL_RUNNING = 1, TELL = 2;

    /** Off the UI thread: nothing to tell (no driver offer, no run ended), the game still running, or a check to make on the UI thread (check()) */
    private static int look(MainActivity a) {
        try {
            if (DriverGuard.pending(a)) return TELL;   // its offer and its wait are check()'s
            Map<String, String> rec = read(a);
            if (!ExitNotice.pending(rec)) return NOTHING;
            int pid = (int) num(rec.get("pid"));
            return pid > 0 && alive(a, pid) ? STILL_RUNNING : TELL;
        } catch (RuntimeException e) {
            return TELL;   // not known here: check() as before
        }
    }

    static void pause() {
        if (poll != null) UI.removeCallbacks(poll);
        poll = null;
    }

    /** Whether a notice is up on this screen. One left on a screen made again (folding, the dark theme) went with it, though its isShowing() stays true:
     *  it is forgotten, or no later notice would show (peanuts-native #4167) */
    private static boolean noticeUp(android.app.Activity a) {
        if (showingOn != a) { showing = null; showingOn = null; }
        return showing != null && showing.isShowing();
    }

    /** One check; true: look again later (a game runs, or its end is not known to Android yet) */
    private static boolean check(MainActivity a) {
        if (noticeUp(a) || digesting) return false;
        if (DriverGuard.check(a)) return false;   // a picked GPU driver took its process down: the offer of the System driver instead (it marks this notice shown)
        if (DriverGuard.pending(a)) return true;   // its process is still ending
        Map<String, String> rec = read(a);
        if (!ExitNotice.pending(rec)) return false;
        int pid = (int) num(rec.get("pid"));
        if (pid > 0 && alive(a, pid)) return true;   // still running
        // Gone: Android writes its exit info as the process dies; a run the app did not see end waits for it up to about 6 s, then is told without it
        boolean wait = waits++ < 3;
        End end = end(a, rec, wait);
        if (end != null) { show(a, rec, end); return false; }
        if (wait) return true;
        shown(a);   // nothing to tell (the player swiped it away, an update, the game's own exit): not read again
        return false;
    }

    /** The notice, once the log's digest is made on a thread of its own (the end of a log of many MB is read): its likely cause and doc link when a rule matched.
     *  Marked shown only when it shows (a launcher gone meanwhile tells it at its next resume) */
    private static void show(MainActivity a, Map<String, String> rec, End end) {
        File log = logOf(a, rec);
        digesting = true;
        new Thread(() -> {
            LogDigest.Verdict v = digest(a, log, rec, end);
            String room = PhoneRoom.full(log);   // 3DECKER-NX: something found the storage full
            ExitCause found = v != null ? end.cause : ExitCause.of(null, null, rec.get("state"), end.reason, end.desc);   // 3DECKER-NX: who or what failed, and the setting that can help
            if (found == ExitCause.UNKNOWN && end.reason == ExitNotice.CRASH_NATIVE && (v == null || v.error != null && v.error.id.equals("crash"))) found = ExitCause.tombstone(nativeWhere(a, rec));
            ExitCause cause = found;
            ExitCause.Fix open = fixFor(a, rec.get("title"), cause, end);
            String apk = v == null || v.error == null ? null : ApkFit.ofError(v.error.id);   // 3DECKER-NX: this phone's Android needs another APK: nothing else to try
            boolean modded = apk == null && moddedGame(a, rec.get("title"));   // 3DECKER-NX: Play without mods is offered when the game has mods on
            int cheats = apk != null ? 0 : cheatsOn(a, rec.get("title"));   // 3DECKER-NX: or cheats (reports #405, #407, #408: five on)
            UI.post(() -> {
                digesting = false;
                if (a.isFinishing() || a.isDestroyed()) return;
                shown(a);
                File dg = log == null ? null : digestOf(log);
                Errors.Error err = v == null ? null : v.error;   // the catalogue's words for this end (dm/tools/errors.tsv), when the digest named one
                if (err != null && Errors.fallback(err.id)) err = null;   // a fallback row: ExitNotice's sentence from Android's reason is more exact
                String url = err != null && !err.doc.isEmpty() ? LogDigest.DOCS_BASE + err.doc : v == null ? null : v.docUrl();
                String likely = LogDigest.likely(v, end.why);
                boolean unfit = cause.tooLittleMemory(rec, end.background);   // 3DECKER-NX: then no driver or setting to try
                FixFinder.Fix fix = apk != null || unfit ? null : FixOffer.find(a, v, rec);   // "Try: <row>" for this end (FixFinder), on the notice and on What it means
                String because = cause.line.isEmpty() ? "" : "\n\n" + dev.peanuts.ui.Lang.any(a, cause.line);
                String text = cause == ExitCause.GAME_MEMORY ? ExitNotice.errorMessage(rec.get("name"), dev.peanuts.ui.Lang.any(a, ExitCause.GAME_MEMORY_TEXT) + because,
                                dev.peanuts.ui.Lang.any(a, open == ExitCause.Fix.MEMORY ? "In Memory, pick More room for the game and start it again." : "Share log helps fix it."), err != null ? err.id : "game-memory")
                        : err != null ? ExitNotice.errorMessage(rec.get("name"), dev.peanuts.ui.Lang.any(a, err.player) + because, dev.peanuts.ui.Lang.any(a, err.todo), err.id)   // 3DECKER-NX: the catalogue's words in the app's language (i18n tables), not by the walk: "Name: sentence" splits at a game name's own ": "
                        : ExitNotice.message(rec.get("name"), dev.peanuts.ui.Lang.any(a, end.why) + because, likely);
                // 3DECKER-NX: a preparation's start short of 32-bit memory: say where it happened and what it means for the game, not the game's advice
                boolean prepShort = "1".equals(rec.get("prep")) && cause == ExitCause.SPACE_32;
                if (prepShort) text = dev.peanuts.ui.Lang.format(a, PREP_SHORT_32, String.valueOf(rec.get("name")));
                if (unfit) text = ExitNotice.message(rec.get("name"), dev.peanuts.ui.Lang.any(a, ExitNotice.TOO_LITTLE));
                String tip = unfit ? null : turnipTip(a, rec, end);   // 3DECKER-NX: a crash after a while on Turnip (Mesa issue 7033: closes every 15-20 min, not on the system driver)
                if (tip != null) text = text + "\n\n" + tip;
                if (room != null) text = text + "\n\n" + dev.peanuts.ui.Lang.any(a, room);
                AlertDialog.Builder b = new dev.peanuts.ui.Sheet(a).setTitle(ExitNotice.TITLE).setMessage(text)
                        .setPositiveButton("OK", null);
                AlertDialog[] self = new AlertDialog[1];
                android.view.View report = FeedbackFlow.crashButton(a, rec, end, v, () -> { if (self[0] != null) self[0].dismiss(); });   // 3DECKER-NX: the reports repository (FeedbackFlow)
                if (modded || cheats > 0) {   // 3DECKER-NX: a mod is a common cause (report #9: a romfs mod on another version of the game): one start without any, above Send a report
                    android.widget.LinearLayout both = new android.widget.LinearLayout(a);
                    both.setOrientation(android.widget.LinearLayout.VERTICAL);
                    android.widget.TextView why = Ui.small(a, ReportHints.extras(cheats, modded));
                    both.addView(why);
                    both.addView(Ui.button(a, ReportHints.extrasButton(cheats, modded), Ui.Kind.TONAL, x -> { if (self[0] != null) self[0].dismiss(); a.playWithoutMods(rec.get("title"), null); }));
                    if (report != null) both.addView(report);
                    report = both;
                }
                if (open != ExitCause.Fix.NONE && !unfit) {   // 3DECKER-NX: the setting that can help, one tap away
                    String tid = rec.get("title");
                    boolean mem = open == ExitCause.Fix.MEMORY;
                    android.widget.LinearLayout box = new android.widget.LinearLayout(a);
                    box.setOrientation(android.widget.LinearLayout.VERTICAL);
                    box.addView(Ui.small(a, cause == ExitCause.GAME_MEMORY ? "More room for the game can help here." : mem ? "In Memory you can make this game use less of the phone's memory."
                            : cause == ExitCause.DRIVER ? "Another GPU driver can help here." : "This game's GPU driver is made for another GPU: another one can help."));
                    box.addView(Ui.button(a, mem ? "Open Memory" : "Change GPU driver", Ui.Kind.TONAL, x -> {
                        if (self[0] != null) self[0].dismiss();
                        if (mem) MemLevelUi.openForGame(a, tid);
                        else { GamePagePort.open(a, tid, dev.peanuts.ui.GameAreas.GRAPHICS); dev.peanuts.ui.DriverActivity.openForGame(a, tid, rec.get("name")); }
                    }));
                    if (report != null) box.addView(report);
                    report = box;
                }
                if (apk != null) {   // 3DECKER-NX: the APK that runs Switch games here, above Send a report
                    android.widget.LinearLayout box = new android.widget.LinearLayout(a);
                    box.setOrientation(android.widget.LinearLayout.VERTICAL);
                    box.addView(Ui.button(a, "Open the release page", Ui.Kind.TONAL, x -> { if (self[0] != null) self[0].dismiss(); a.openLink(UpdateCheck.latestPage()); }));
                    if (report != null) box.addView(report);
                    report = box;
                }
                FixOffer.add(a, b, fix, rec, report);
                if (log != null) b.setNeutralButton("Share log", (d, w) -> dev.peanuts.ui.BuildLogUi.shareLog(a, rec.get("title"), rec.get("name"), log, () -> a.shareLog(log, dg != null && dg.isFile() ? dg : null)));   // PEANUTS: asks between this run and the game's build when it has one (dev.peanuts.ui.BuildLogUi.shareLog)
                if (!prepShort && !unfit && v != null && (v.rule != null || err != null)) {   // the catalogue's words there are about playing
                    // What it means: the catalogue's cause with the technical line below it (small), or the log rule's meaning with its cause
                    String meaning = dev.peanuts.ui.Lang.any(a, err != null ? err.cause : v.meaning), detail = err != null ? err.tech : dev.peanuts.ui.Lang.any(a, v.cause);   // 3DECKER-NX: in the app's language (a styled text: the walk leaves it)
                    b.setNegativeButton("What it means", (d, w) -> {
                        CharSequence msg = ExitNotice.meaningMessage(meaning, detail);
                        if (detail != null && !detail.isEmpty() && meaning != null && !meaning.isEmpty()) {
                            SpannableString ss = new SpannableString(msg);
                            int start = meaning.length() + 2;
                            if (start < ss.length()) {
                                ss.setSpan(new RelativeSizeSpan(0.85f), start, ss.length(), Spanned.SPAN_EXCLUSIVE_EXCLUSIVE);
                                msg = ss;
                            }
                        }
                        AlertDialog.Builder mb = new dev.peanuts.ui.Sheet(a).setTitle(ExitNotice.MEANING_TITLE).setMessage(msg)
                                .setPositiveButton("OK", null);
                        FixOffer.add(a, mb, fix, rec);
                        if (url != null) mb.setNegativeButton("More details", (d2, w2) -> a.openLink(url));
                        showing = mb.show(); showingOn = a;
                    });
                }
                showing = self[0] = b.show(); showingOn = a;
                showing.setCanceledOnTouchOutside(false);   // 3DECKER-NX: it opens by itself, some seconds after the screen: a tap meant for Play under it does not close it unread
            });
        }, "exit-digest").start();
    }

    /** 3DECKER-NX: the setting this end's button opens (ExitCause.fix), from the game's driver, its GPU and its Memory level */
    private static ExitCause.Fix fixFor(Context c, String id, ExitCause why, End end) {
        if (id == null) return ExitCause.Fix.NONE;
        try {
            GpuDriver.Info drv = GpuDriver.launchesSystem(c, id) ? null : GpuDriver.selected(c, id);
            return why.fix(drv != null || Readiness.customDriversFit(Prefs.facts(c, Recommend.SYSTEM)), drv != null && GpuDriver.madeForOther(c, drv) != null,
                    MemLevelUi.level(c, id), MemLevel.roomFits(id), end.alignedBlocks, end.reason == ExitNotice.SIGNALED && end.status == 9);
        } catch (RuntimeException e) { return ExitCause.Fix.NONE; }
    }

    /**
     * 3DECKER-NX: the notice's line for a game that ran 10 minutes or more on a Turnip driver before it stopped (not a memory kill): Turnip builds have closed games
     * after 15-20 minutes where the system driver did not, so it names the system driver to try. Null otherwise
     */
    /** 3DECKER-NX: whether the game of this title on Home has a mod on (ModRuntime.anyEnabled), read off the main thread */
    private static boolean moddedGame(MainActivity a, String titleId) {
        if (titleId == null) return false;
        try {
            for (Game g : Game.load(a))
                if (titleId.equals(g.titleId) && dev.peanuts.mods.ModRuntime.anyEnabled(dev.peanuts.build.NspDirect.gameHome(new File(g.gameDir)), titleId)) return true;
        } catch (RuntimeException e) { /* no answer: not offered */ }
        return false;
    }

    /** 3DECKER-NX: how many cheats the game starts with (0 while its Cheats switch is off) */
    static int cheatsOn(Context c, String titleId) {
        try { return titleId != null && Prefs.cheatsGame(titleId) && Prefs.cheats(c, titleId) ? Prefs.cheatsOn(c, titleId).size() : 0; }
        catch (RuntimeException e) { return 0; }
    }

    static String turnipTip(Context c, Map<String, String> rec, End end) {
        if (end == null || ExitNotice.memoryKill(end.reason, end.desc) || end.background) return null;
        Map<String, String> last = SessionStats.read(c, rec.get("title"));
        if (last == null) return null;
        String drv = String.valueOf(last.get("driver"));
        long ended = num(last.get("ended")), start = num(rec.get("start"));   // milliseconds: ExitWatch.num (a long)
        if (!drv.toLowerCase(Locale.ROOT).contains("turnip") || SessionStats.num(last, "seconds") < 600 || start <= 0 || ended < start) return null;   // this run's session, on Turnip, 10 min or more
        return dev.peanuts.ui.Lang.any(c, "It ran {} minutes on Turnip before it closed. If it keeps closing after a while, try the system driver: the game's page, GPU driver.")
                .replace("{}", String.valueOf(SessionStats.num(last, "seconds") / 60));
    }

    /** The game's screen restored into a new process (GameActivity.onCreate): the cause of the end before, when the record has one, else null; marked shown */
    static String restoredCause(Activity a) {
        Map<String, String> rec = read(a);
        String why = cause(a, rec, false);
        if (ExitNotice.pending(rec)) shown(a);
        return why;
    }
}
