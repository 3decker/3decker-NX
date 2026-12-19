package dev.nxnative.android;

import android.app.ActivityManager;
import android.content.Context;
import android.os.Build;
import android.view.View;

import java.util.LinkedHashMap;
import java.util.Map;

/**
 * 3DECKER-NX: "Send a report" for the reports repository (Feedback), in three steps a player without any debugging knowledge can follow:
 * <ol>
 * <li>what happened (Feedback.Kind: it closed, it did not build, it draws wrong, it runs slowly, it works well); skipped when the caller knows it (a crash);</li>
 * <li>a rating of 1 to 5 stars (skipped for a crash);</li>
 * <li>"This is what will be sent": every line, then Open GitHub, which opens that category's form with the lines filled in.</li>
 * </ol>
 * Called from the game page (Performance's "How did it run? Report it" and the page's "Report this game"), from the question after a session (AfterPlay) and from
 * the notice of a game that stopped unexpectedly (ExitWatch, with its cause). The app collects the facts; the player only answers and sends.
 */
final class FeedbackFlow {
    private FeedbackFlow() {}

    private static String t(Context c, String en) { return dev.peanuts.ui.Lang.any(c, en); }

    /** Step 1: what happened, then the rest */
    static void pick(MainActivity a, Game g) { pick(a, g, true); }

    static void pick(MainActivity a, Game g, boolean withWorks) {
        Feedback.Kind[] all = Feedback.Kind.values();
        int n = withWorks ? all.length : all.length - 1;   // WORKS is the last
        String[] items = new String[n];
        for (int i = 0; i < n; i++) items[i] = t(a, all[i].words);
        new dev.peanuts.ui.Sheet(a).setTitle(t(a, "What happened with {}?").replace("{}", g.name))
                .setItems(items, (d, w) -> rate(a, g, all[w]))
                .setNegativeButton("Cancel", null).show();
    }

    /** Step 2: the rating, then the preview */
    static void rate(MainActivity a, Game g, Feedback.Kind k) {
        String[] items = new String[5];
        for (int i = 0; i < 5; i++) items[i] = Feedback.stars(5 - i) + "  " + t(a, Feedback.STARS[4 - i]);
        new dev.peanuts.ui.Sheet(a).setTitle(t(a, "How did it run overall?"))
                .setItems(items, (d, w) -> preview(a, g, k, 5 - w, null))
                .setNegativeButton("Cancel", null).show();
    }

    /** A crash's report from the notice (ExitWatch): the game's facts and the cause the app found, straight to the preview */
    static void crash(MainActivity a, Map<String, String> rec, ExitWatch.End end, LogDigest.Verdict v) {
        String id = rec.get("title");
        Game g = a.gameById(id);
        if (g == null) g = new Game(id, rec.get("name") == null ? id : rec.get("name"), null, null);
        Map<String, String> c = new LinkedHashMap<>();
        if (v != null && v.error != null) c.put("crash_id", v.error.id);
        if (v != null && v.rule != null) c.put("crash_rule", v.rule);
        if (v != null && v.label != null) c.put("crash_kind", v.label);
        if (end != null) {
            c.put("crash_cause", end.why);
            c.put("crash_android", "reason " + end.reason + ", status " + end.status + (end.background ? ", in the background" : "") + (end.desc == null ? "" : ", " + end.desc));
        }
        if (v != null && v.cause != null) c.put("crash_line", v.cause);
        preview(a, g, Feedback.Kind.CRASH, 0, c);
    }

    /** The button under the notice of a game that stopped */
    static View crashButton(MainActivity a, Map<String, String> rec, ExitWatch.End end, LogDigest.Verdict v, Runnable close) {
        return Ui.button(a, "Send a report", Ui.Kind.TONAL, x -> { if (close != null) close.run(); crash(a, rec, end, v); });
    }

    /** Step 3: every line that will be sent, then GitHub's form */
    static void preview(MainActivity a, Game g, Feedback.Kind k, int rating, Map<String, String> extra) {
        Map<String, String> f = facts(a, g);
        if (extra != null) f.putAll(extra);
        String report = Feedback.report(k, rating, f);
        String title = Feedback.title(k, g.name, f.get("gpu"), f.get("driver"), rating);
        dev.peanuts.ui.Sheet.Body box = new dev.peanuts.ui.Sheet.Body(a);
        box.text(t(a, "GitHub opens with this filled in. Sign in, add what happened if you like, and press Create. Reports are public: they help others with your phone and help improve the settings."));
        android.widget.TextView lines = box.group(Ui.small(a, report));
        lines.setTypeface(android.graphics.Typeface.MONOSPACE);
        lines.setTextIsSelectable(true);
        box.note(t(a, "No file names, folders or accounts are in it."));
        new dev.peanuts.ui.Sheet(a).setTitle(t(a, "This is what will be sent")).setView(box)
                .setPositiveButton("Open GitHub", (d, w) -> a.openLink(Feedback.url(k, title, report)))
                .setNegativeButton("Cancel", null).show();
    }

    /** What the app knows about the game, this phone and the last session */
    static Map<String, String> facts(Context c, Game g) {
        String id = g.titleId;
        Map<String, String> f = new LinkedHashMap<>();
        f.put("game", g.name + " (" + id + ")");
        String ver = null;
        try { ver = ReportIssue.version(g); } catch (RuntimeException e) { /* a game known only by its crash record: no pack to read */ }
        if (ver != null) f.put("game_version", ver);
        f.put("app", "3decker-NX " + BuildConfig.VERSION_NAME + " " + BuildConfig.NX_FLAVOR);
        f.put("device", Build.MANUFACTURER + " " + Build.MODEL);
        String gpu = ReportIssue.gpu(c, id);
        if (gpu == null) gpu = GpuGl.name();
        if (gpu != null) f.put("gpu", gpu.replace("Qualcomm ", "").replace("(TM) ", ""));
        f.put("soc", Compat.socModel());
        f.put("ram_gb", Feedback.ramGb(totalRam(c)));
        f.put("android", Build.VERSION.RELEASE + " (SDK " + Build.VERSION.SDK_INT + ")");
        GpuDriver.Info drv = GpuDriver.selected(c, id);
        f.put("driver", drv == null ? "System driver" : drv.label());
        f.put("settings", ReportIssue.settings(c, id).replace("\n", "; "));
        Map<String, String> last = SessionStats.read(c, id);
        if (last != null) {
            f.put("session_min", String.valueOf(SessionStats.num(last, "seconds") / 60));
            f.put("fps_avg", last.get("avg"));
            f.put("fps_low1", last.get("low1"));
            f.put("drops", last.get("drops"));
            f.put("thermal", thermal(last.get("thermal")));
        }
        return f;
    }

    /** PowerManager's thermal status in words, with its number */
    static String thermal(String n) {
        String[] w = {"none", "light", "moderate", "severe", "critical", "emergency", "shutdown"};
        try { int i = Integer.parseInt(n.trim()); return i >= 0 && i < w.length ? i + " " + w[i] : n; } catch (RuntimeException e) { return n; }
    }

    private static long totalRam(Context c) {
        ActivityManager am = (ActivityManager) c.getSystemService(Context.ACTIVITY_SERVICE);
        ActivityManager.MemoryInfo mi = new ActivityManager.MemoryInfo();
        if (am != null) am.getMemoryInfo(mi);
        return mi.totalMem;
    }
}
