package dev.peanuts.update;
// 3DECKER-NX: new file

import android.app.Activity;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.pm.PackageManager;
import android.os.Handler;
import android.os.Looper;
import android.util.Log;

import java.io.File;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Map;
import java.util.TreeSet;
import java.util.function.Consumer;
import java.util.zip.ZipFile;

/**
 * Adds and takes out the consoles that are an APK of their own (android/app/pieces.tsv), in one step that Android asks about once: all of it is done or nothing changes. The saves
 * are copied before every step (UpdateSavesUi), and no step touches a folder of saves, games or prepared games. The files come with an index (tools/release/cut_pieces.py): each one's
 * size and SHA-256 are checked, and Android itself asks that each has the base's package, version code and signer. The app ends with the step; what was asked is kept, so that the
 * next start can say how it went ({@link #outcome}).
 */
public final class PieceStore {
    private PieceStore() {}

    private static final String TAG = "nxpieces", PREFS = "pieces", ASKED = "asked";
    public static final String BASE = "base", INDEX = "pieces.tsv";
    /** In the cut base only (cut_pieces.py): the full APK and the base with no console beside it look alike otherwise */
    static final String MARK = "assets/3decker-nx/base.txt";

    public static Map<String, PieceList.Piece> index(File dir, long versionCode) throws IOException {
        return PieceList.index(new String(Files.readAllBytes(new File(dir, INDEX).toPath()), StandardCharsets.UTF_8), versionCode);
    }

    /** The consoles installed as pieces; none in the full app */
    public static TreeSet<String> installed(Context c) {
        try {
            String[] s = c.getPackageManager().getApplicationInfo(c.getPackageName(), 0).splitNames;   // asked anew: this process may be older than a piece
            return new TreeSet<>(s == null ? new ArrayList<>() : Arrays.asList(s));
        } catch (PackageManager.NameNotFoundException e) { return new TreeSet<>(); }
    }

    /** Whether the app is the one APK with every console. An APK that cannot be read is an error: no step goes over it as if it were either */
    private static boolean full(Context c) throws IOException {
        if (!installed(c).isEmpty()) return false;
        try (ZipFile z = new ZipFile(c.getApplicationInfo().sourceDir)) { return z.getEntry(MARK) == null; }
    }

    /** Whether the app is known to be a base, with or without consoles beside it; an APK that cannot be read is taken for the full one, so that its updates go on */
    public static boolean inPieces(Context c) {
        try { return !full(c); } catch (IOException e) { Log.w(TAG, "the app's own APK: " + e); return false; }
    }

    /** Leaves the app with the consoles of want, from the files in dir. said gets a Problem, or null when it is done and the app still runs (mostly Android ends it) */
    public static void change(Activity a, File dir, TreeSet<String> want, Consumer<Problem> said) {
        Context app = a.getApplicationContext();
        Handler ui = new Handler(Looper.getMainLooper());
        dev.nxnative.android.UpdateSavesUi.beforeInstall(a, "pieces-" + System.nanoTime(), () -> new Thread(() -> {   // a name of its own: the saves are copied again at every step
            Consumer<Problem> failed = p -> {
                prefs(app).edit().remove(ASKED).commit();
                Log.w(TAG, "not done: " + p);
                ui.post(() -> said.accept(p));
            };
            try {
                step(app, dir, want, new Install.Told() {
                    @Override public void ask(Intent confirm) {
                        ui.post(() -> { if (a.isDestroyed() || a.isFinishing()) app.startActivity(confirm.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)); else a.startActivity(confirm); });
                    }
                    @Override public void done() { ui.post(() -> said.accept(null)); }
                    @Override public void failed(Problem p) { failed.accept(p); }
                });
            } catch (Problem p) { failed.accept(p); }
            catch (IOException | RuntimeException e) { failed.accept(new Problem(Problem.Why.INVALID, e.toString())); }
        }, "nx-pieces").start());
    }

    private static void step(Context app, File dir, TreeSet<String> want, Install.Told told) throws IOException {
        PieceList.Plan plan = new PieceList.Plan(full(app), installed(app), want);
        if (plan.nothing()) { told.done(); return; }
        if (!app.getPackageManager().canRequestPackageInstalls()) throw new Problem(Problem.Why.NOT_ALLOWED, "");
        List<Install.Part> parts = new ArrayList<>();
        if (plan.full || !plan.add.isEmpty()) {
            long code;
            try { code = app.getPackageManager().getPackageInfo(app.getPackageName(), 0).getLongVersionCode(); }
            catch (PackageManager.NameNotFoundException e) { throw new Problem(Problem.Why.INSTALLER, e.toString()); }
            Map<String, PieceList.Piece> index = index(dir, code);
            if (plan.full) {
                Install.Part b = part(dir, index, BASE, "base.apk");
                Install.check(app, b.file);
                parts.add(b);
            }
            for (String k : plan.add) parts.add(part(dir, index, k, "split_" + k + ".apk"));
            long need = 64L << 20, free = app.getFilesDir().getUsableSpace();
            for (Install.Part p : parts) need += p.file.length();
            if (free < need) throw Problem.space(need, free);
        }
        prefs(app).edit().putString(ASKED, String.join(",", want)).commit();   // the process may end at the yes
        Log.i(TAG, plan.full ? "the full app to the base with " + want : "add " + plan.add + ", remove " + plan.remove);
        Install.commit(app, plan.full, parts, new ArrayList<>(plan.remove), told);
    }

    private static Install.Part part(File dir, Map<String, PieceList.Piece> index, String key, String name) throws Problem {
        PieceList.Piece p = index.get(key);
        if (p == null) throw new Problem(Problem.Why.GONE, key + " is not in the index");
        File f = new File(dir, p.file);
        if (!f.isFile() || f.length() != p.size) throw new Problem(Problem.Why.MISMATCH, p.file + ": " + f.length() + " bytes, not " + p.size);
        return new Install.Part(name, f, p.sha256);   // the SHA-256 is taken as the installer gets the bytes (Install.commit)
    }

    /** What the last step was to leave and what there is, {asked, installed}, each joined by commas; null when none was asked since the last call */
    public static String[] outcome(Context c) {
        String w = prefs(c).getString(ASKED, null);
        if (w == null) return null;
        prefs(c).edit().remove(ASKED).apply();
        return new String[] {w, String.join(",", installed(c))};
    }

    private static SharedPreferences prefs(Context c) { return c.getSharedPreferences(PREFS, Context.MODE_PRIVATE); }
}
