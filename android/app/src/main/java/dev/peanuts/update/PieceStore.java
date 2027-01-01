package dev.peanuts.update;
// 3DECKER-NX: new file

import android.app.Activity;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.pm.ApplicationInfo;
import android.content.pm.PackageManager;
import android.os.Handler;
import android.os.Looper;
import android.util.Log;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collection;
import java.util.Enumeration;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.TreeSet;
import java.util.concurrent.CopyOnWriteArrayList;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.zip.ZipEntry;
import java.util.zip.ZipFile;

/**
 * Which consoles the app has, as APKs beside its base, and the change of them: what is new is downloaded (PieceList), then one step puts it in and takes out what is not wanted
 * any more. Android asks about the step once, and all of it is done or nothing changes. The saves are copied before every step (UpdateSavesUi), and no step touches a folder of
 * saves, games or prepared games. Android asks that each piece has the base's package, version code and signer. The app ends with the step; what was asked is kept, so that the
 * next start can say how it went ({@link #outcome}). One state the screens draw, as Updates; main thread, except where a method says otherwise.
 */
public final class PieceStore {
    private PieceStore() {}

    private static final String TAG = "nxpieces", ASKED = "asked", HAD = "had";
    /** In the cut base only (cut_pieces.py), with the release's consoles and their sizes: the full APK and a base with no console beside it look alike otherwise */
    static final String MARK = "assets/3decker-nx/base.txt";
    private static final String TABLE = "assets/3decker-nx/pieces.tsv";
    private static final Handler UI = new Handler(Looper.getMainLooper());

    /** Before a console's key in Android's name for its piece, which cannot begin with a digit (cut_pieces.py writes it) */
    private static final String SPLIT = "c_";

    // ---- What is installed

    /** The consoles installed as pieces; none in the full app */
    public static TreeSet<String> pieces(Context c) {
        ApplicationInfo i = info(c);
        TreeSet<String> t = new TreeSet<>();
        if (i.splitNames != null) for (String n : i.splitNames) if (n.startsWith(SPLIT)) t.add(n.substring(SPLIT.length()));
        return t;
    }

    /** Asked anew: this process may be older than a piece */
    private static ApplicationInfo info(Context c) {
        try { return c.getPackageManager().getApplicationInfo(c.getPackageName(), 0); } catch (PackageManager.NameNotFoundException e) { return c.getApplicationInfo(); }
    }

    /** Whether the app is the one APK with every console. An APK that cannot be read is an error: no step goes over it as if it were either */
    private static boolean full(Context c) throws IOException {
        if (!pieces(c).isEmpty()) return false;
        try (ZipFile z = new ZipFile(info(c).sourceDir)) { return z.getEntry(MARK) == null; }
    }

    /** Whether the app is known to be a base, with or without consoles beside it; an APK that cannot be read is taken for the full one, so that its updates go on */
    public static boolean inPieces(Context c) {
        try { return !full(c); } catch (IOException e) { Log.w(TAG, "the app's own APK: " + e); return false; }
    }

    /** The consoles the player can have in this version, each with what it weighs (off the UI thread: it reads the APK's list of files); and those there now */
    public static final class State {
        public final Map<String, Long> all;
        public final TreeSet<String> have;
        public final boolean full;
        State(Map<String, Long> all, TreeSet<String> have, boolean full) { this.all = all; this.have = have; this.full = full; }
    }

    public static State state(Context c) throws IOException {
        ApplicationInfo i = info(c);
        try (ZipFile z = new ZipFile(i.sourceDir)) {
            ZipEntry mark = z.getEntry(MARK);
            if (mark != null) {
                Map<String, Long> all = PieceList.listed(text(z, mark));
                if (i.splitNames != null) for (int k = 0; k < i.splitNames.length; k++) if (i.splitNames[k].startsWith(SPLIT)) all.put(i.splitNames[k].substring(SPLIT.length()), new File(i.splitSourceDirs[k]).length());
                return new State(all, pieces(c), false);
            }
            ZipEntry table = z.getEntry(TABLE);
            if (table == null) return new State(new LinkedHashMap<>(), new TreeSet<>(), true);
            Map<String, Long> files = new HashMap<>();
            for (Enumeration<? extends ZipEntry> e = z.entries(); e.hasMoreElements(); ) { ZipEntry x = e.nextElement(); files.put(x.getName(), x.getCompressedSize()); }
            Map<String, Long> all = PieceList.weigh(text(z, table), files);
            return new State(all, new TreeSet<>(all.keySet()), true);
        }
    }

    private static String text(ZipFile z, ZipEntry e) throws IOException {
        try (InputStream in = z.getInputStream(e)) {
            ByteArrayOutputStream o = new ByteArrayOutputStream();
            byte[] b = new byte[8192];
            for (int n; (n = in.read(b)) > 0; ) { o.write(b, 0, n); if (o.size() > 1 << 20) throw new IOException(e.getName() + " is too large"); }
            return new String(o.toByteArray(), StandardCharsets.UTF_8);
        }
    }

    /** The installed APKs by their SHA-256, each read once and kept by its path, size and time (off the UI thread) */
    static Map<String, File> installed(Context c) throws IOException {
        ApplicationInfo i = info(c);
        List<File> l = new ArrayList<>();
        l.add(new File(i.sourceDir));
        if (i.splitSourceDirs != null) for (String s : i.splitSourceDirs) l.add(new File(s));
        Map<String, File> out = new LinkedHashMap<>();
        SharedPreferences.Editor e = prefs(c).edit();
        for (String k : prefs(c).getAll().keySet()) if (k.startsWith("sha|")) e.remove(k);
        for (File f : l) {
            String k = "sha|" + f.getPath() + "|" + f.length() + "|" + f.lastModified(), sha = prefs(c).getString(k, null);
            if (sha == null) sha = ApkDownload.sha(f, f.length(), null, () -> false);
            e.putString(k, sha);
            out.put(sha, f);
        }
        e.apply();
        return out;
    }

    static File dir(Context c) { return new File(c.getCacheDir(), "app-pieces"); }

    /** Deletes what was downloaded into root (off the UI thread) */
    static void clear(File root) { File[] l = root.listFiles(); if (l != null) for (File d : l) { ApkDownload.clear(d); d.delete(); } }

    /** keys of a release's pieces, for this app as it is installed (off the UI thread) */
    static List<PieceList.Item> items(Context c, Collection<String> keys, Offer o, File root, boolean small) throws IOException { return PieceList.items(keys, o.pieces, installed(c), root, small); }

    // ---- The change

    public enum Phase { IDLE, RUNNING, /** downloaded and checked: Android is next */ READY, INSTALLING, FAILED }

    private static Phase phase = Phase.IDLE;
    private static TreeSet<String> want = new TreeSet<>();
    private static List<PieceList.Item> items = new ArrayList<>();
    private static boolean whole;
    private static Problem problem;
    private static long done, total;
    private static AtomicBoolean job = new AtomicBoolean();
    private static final CopyOnWriteArrayList<Runnable> LISTENERS = new CopyOnWriteArrayList<>();

    public static Phase phase() { return phase; }
    public static TreeSet<String> want() { return want; }
    public static Problem problem() { return problem; }
    public static long done() { return done; }
    public static long total() { return total; }
    public static void listen(Runnable r) { LISTENERS.addIfAbsent(r); }
    public static void unlisten(Runnable r) { LISTENERS.remove(r); }

    private static void set(Phase p, Problem why) {
        phase = p;
        problem = why;
        for (Runnable r : LISTENERS) r.run();
    }

    private static void fail(Context app, Problem p) {
        prefs(app).edit().remove(ASKED).remove(HAD).apply();
        Log.w(TAG, "not done: " + p);
        set(Phase.FAILED, p);
    }

    /** Nothing runs that a change would end: a game, or a game being prepared */
    public static boolean free(Context c) { try { Install.free(c); return true; } catch (Problem p) { return false; } }

    /** Gets ready to leave the app with the consoles of w: downloads what is new, then READY. metered: the player said yes to this network's cost */
    public static void start(Context c, Collection<String> w, Updates.Source src, boolean metered) {
        if (phase == Phase.RUNNING || phase == Phase.INSTALLING) return;
        Context app = c.getApplicationContext();
        want = new TreeSet<>(w);
        AtomicBoolean mine = new AtomicBoolean();
        job = mine;
        done = total = 0;
        set(Phase.RUNNING, null);
        new Thread(() -> {
            Problem bad = null;
            List<PieceList.Item> got = new ArrayList<>();
            boolean all = false;
            try {
                all = full(app);
                PieceList.Plan plan = new PieceList.Plan(all, pieces(app), want);
                if (!plan.add.isEmpty()) {
                    ApkDownload.Device phone = Updates.phone(app, metered, mine);
                    phone.network();
                    Offer own = src.own();
                    if (own == null || own.pieces.isEmpty()) throw new Problem(Problem.Why.GONE, "no pieces of this version");
                    got = items(app, plan.add, own, dir(app), !own.tag.equals(prefs(app).getString("whole", null)));
                    List<PieceList.Item> l = got;
                    UI.post(() -> { if (job == mine) { total = PieceList.size(l); done = PieceList.have(l); set(phase, problem); } });
                    try {
                        PieceList.run(got, own.apkHost, Updates.web(), phone, (n, t) -> UI.post(() -> { if (job == mine && phase == Phase.RUNNING) { done = n; set(phase, null); } }), mine::get);
                    } catch (Problem p) { if (p.why == Problem.Why.PATCH) prefs(app).edit().putString("whole", own.tag).apply();   /* whole pieces from here on */ throw p; }
                }
            } catch (Throwable e) { bad = Problem.of(e, true); }
            Problem p = bad;
            List<PieceList.Item> l = got;
            boolean over = all;
            UI.post(() -> {
                if (job != mine || phase != Phase.RUNNING) return;
                items = l;
                whole = over;
                if (p == null) set(Phase.READY, null); else fail(app, p);
            });
        }, "nx-pieces").start();
    }

    /** Stops, and forgets the change; what was downloaded stays for another try */
    public static void cancel() {
        if (phase == Phase.INSTALLING) return;
        job.set(true);
        job = new AtomicBoolean();
        set(Phase.IDLE, null);
    }

    /** READY: the copy of the saves, then Android's question. Nothing runs after the player's yes: the app ends */
    public static void install(Activity a) {
        if (phase == Phase.INSTALLING) { Updates.askAgain(a); return; }
        if (phase != Phase.READY || Updates.phase() == Updates.Phase.INSTALLING) return;
        Context app = a.getApplicationContext();
        try { Install.free(app); } catch (Problem p) { set(Phase.READY, p); return; }
        if (!app.getPackageManager().canRequestPackageInstalls()) { set(Phase.READY, new Problem(Problem.Why.NOT_ALLOWED, "")); return; }
        dev.nxnative.android.UpdateSavesUi.beforeInstall(a, "pieces-" + System.nanoTime(), () -> {   // a name of its own: the saves are copied again at every step
            if (phase != Phase.READY) return;
            set(Phase.INSTALLING, null);
            new Thread(() -> step(app), "nx-pieces").start();
        });
    }

    /** Off the UI thread */
    private static void step(Context app) {
        try { Install.free(app); } catch (Problem p) { UI.post(() -> set(Phase.READY, p)); return; }   // again: a game may have been opened while the saves were copied
        Problem bad = null;
        try {
            PieceList.Plan plan = new PieceList.Plan(whole, pieces(app), want);
            List<Install.Part> parts = parts(app, items);
            prefs(app).edit().putString(ASKED, String.join(",", want)).putString(HAD, String.join(",", whole ? state(app).have : pieces(app))).commit();   // the process may end at the yes
            Log.i(TAG, (whole ? "from the full app: " : "") + "add " + plan.add + ", remove " + plan.remove);
            List<String> gone = new ArrayList<>();
            for (String k : plan.remove) gone.add(SPLIT + k);
            Install.commit(app, whole, parts, gone, new Install.Told() {
                @Override public void ask(Intent confirm) { Updates.ask(confirm, e -> fail(app, e)); }
                @Override public void done() { Updates.answered(); set(Phase.IDLE, null); }   // only where Android leaves the app running
                @Override public void failed(Problem p) { Updates.answered(); if (p.why == Problem.Why.ABORTED) { prefs(app).edit().remove(ASKED).remove(HAD).apply(); set(Phase.READY, p); } else fail(app, p); }
            });
        } catch (Throwable e) { bad = Problem.of(e, false); }
        Problem p = bad;
        if (p != null) UI.post(() -> fail(app, p));
    }

    /** The files of l for one installer session; throws when one is gone (Android may empty the cache). Their SHA-256 is taken as the installer gets the bytes (Install.commit) */
    static List<Install.Part> parts(Context app, List<PieceList.Item> l) throws Problem {
        List<Install.Part> out = new ArrayList<>();
        for (PieceList.Item i : l) {
            if (!i.here()) throw new Problem(Problem.Why.MISMATCH, i.key + ": the file is gone");
            if (PieceList.BASE.equals(i.key)) Install.check(app, ApkDownload.apk(i.dir));
            out.add(new Install.Part(i.apk(), ApkDownload.apk(i.dir), i.whole.sha256));
        }
        return out;
    }

    /** How the last step ended, told once: what came and what left, or that nothing changed; null when none was asked. Deletes the downloaded files when it was done */
    public static final class Outcome {
        public final boolean good;
        public final TreeSet<String> came, left, asked;
        Outcome(boolean good, TreeSet<String> came, TreeSet<String> left, TreeSet<String> asked) { this.good = good; this.came = came; this.left = left; this.asked = asked; }
    }

    public static Outcome outcome(Context c) {
        String w = prefs(c).getString(ASKED, null), h = prefs(c).getString(HAD, "");
        if (w == null || phase != Phase.IDLE) return null;
        prefs(c).edit().remove(ASKED).remove(HAD).apply();
        TreeSet<String> asked = set(w), had = set(h), have = pieces(c), came = new TreeSet<>(have), left = new TreeSet<>(had);
        came.removeAll(had);
        left.removeAll(have);
        boolean good = inPieces(c) && have.equals(asked);
        if (good) new Thread(() -> clear(dir(c)), "nx-pieces").start();
        return new Outcome(good, came, left, asked);
    }

    private static TreeSet<String> set(String s) { TreeSet<String> t = new TreeSet<>(Arrays.asList(s.split(","))); t.remove(""); return t; }
    private static SharedPreferences prefs(Context c) { return c.getSharedPreferences(dev.peanuts.PrefsFiles.PIECES, Context.MODE_PRIVATE); }
}
