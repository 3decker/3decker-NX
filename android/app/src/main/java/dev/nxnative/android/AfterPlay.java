package dev.nxnative.android;

import android.app.ActivityManager;
import android.content.Context;

import java.io.File;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;

/**
 * 3DECKER-NX: two questions around a game's start.
 * <ul>
 * <li>{@link #ask}: back on Home after a session of 2 minutes or more (SessionStats' file, ended in the last 2 minutes), once a session: "How did it run?" with
 *     It ran well / It had problems, which open the report form (ReportIssue) with the session in it, Not now, and Don't ask again (Settings has nothing to undo it
 *     but clearing the app's data: a player who says so is not asked again).</li>
 * <li>WorksNow.ask: in place of that question, when the player reported a problem of this game with an older app and it now ran about ten minutes.</li>
 * <li>{@link #offer30}: in place of that question once a game, after a slow session of a game that offers a 30 fps cap (sooner in one that is in slow motion below 60 and runs 30 at full speed): Run at a steady 30 fps?</li>
 * <li>{@link #memoryAsk}: before a start, when the game's readiness rows need 8 GiB or more (ram_gib) and the phone has less than 40 % of that free now: close other
 *     apps first, or Play anyway (once a game per launcher process).</li>
 * </ul>
 */
final class AfterPlay {
    private AfterPlay() {}

    private static final Set<String> memoryOk = new HashSet<>();

    /** True when it asked */
    static boolean ask(MainActivity a, List<Game> games) {
        if (Prefs.of(a).getBoolean("after_play_off", false)) return false;
        File dir = new File(a.getFilesDir(), "perf");
        File[] fs = dir.listFiles((d, n) -> n.endsWith(".tsv") && !n.contains("@"));
        if (fs == null) return false;
        File newest = null;
        for (File f : fs) if (newest == null || f.lastModified() > newest.lastModified()) newest = f;
        if (newest == null) return false;
        String id = newest.getName().substring(0, newest.getName().length() - 4);
        Map<String, String> m = SessionStats.read(a, id);
        if (m == null) return false;
        long ended;
        try { ended = Long.parseLong(m.getOrDefault("ended", "0")); } catch (NumberFormatException e) { return false; }
        if (SessionStats.num(m, "seconds") < 120 || Math.abs(System.currentTimeMillis() - ended) > 120_000) return false;
        if (String.valueOf(ended).equals(Prefs.of(a).getString("after_play_asked", ""))) return false;
        if (SessionStats.Compare.state(a, id) != null) return false;   // Compare drivers shows its own results on the game's page
        Game g = null;
        for (Game x : games) if (id.equalsIgnoreCase(x.titleId)) { g = x; break; }
        if (g == null) return false;
        Prefs.of(a).edit().putString("after_play_asked", String.valueOf(ended)).commit();
        if (WorksNow.ask(a, g, m)) return true;
        if (offer30(a, g, m)) return true;
        final Game game = g;
        new dev.peanuts.ui.Sheet(a).setTitle(dev.peanuts.ui.Lang.any(a, "How did {} run?").replace("{}", g.name))
                .setMessage(PerfCard.lastLine(a, m) + "\n\n" + dev.peanuts.ui.Lang.any(a, "A report helps others with your phone, and helps recommend settings for it. You see everything before it is sent."))
                .setItems(new String[] {"It ran well: report it", "It had problems: report them", "Not now", "Don't ask again"}, (d, w) -> {
                    if (w == 0) FeedbackFlow.rate(a, game, Feedback.Kind.WORKS);   // 3DECKER-NX: the reports repository (FeedbackFlow)
                    else if (w == 1) FeedbackFlow.pick(a, game, false);
                    else if (w == 3) Prefs.of(a).edit().putBoolean("after_play_off", true).commit();
                }).show();
        return true;
    }

    /**
     * After a slow session (under 50 fps on average, with many drops, at a 60 fps cap) of a game that offers a 30 fps cap: "Run at a steady 30 fps?", once a game. Use 30 fps
     * sets the game's frame rate cap to 30 as Game settings does (Prefs.fpsCap); it applies at the next start. True when it asked
     */
    static boolean offer30(MainActivity a, Game g, Map<String, String> m) {
        String id = g.titleId, key = "offer30@" + id.toUpperCase(Locale.ROOT);
        if (Prefs.of(a).getBoolean(key, false) || !slow(m, Prefs.full30(a, id)) || !PerfCard.can30(a, id) || !at60(a, id)) return false;
        Prefs.of(a).edit().putBoolean(key, true).commit();
        // ("should": measured in two versions only, and which version this is is not known here)
        String msg = dev.peanuts.ui.Lang.any(a, Prefs.full30(a, id) ? "{} averaged {} fps. Below 60 fps this game runs in slow motion. With a 30 fps limit it should run at its normal speed as long as the phone holds 30. You can change it later in the game's page › Graphics."
                : "{} averaged {} fps with many drops. A 30 fps cap gives steadier frames and keeps the phone cooler. You can change it later in the game's page › Graphics.")
                .replaceFirst("\\{\\}", java.util.regex.Matcher.quoteReplacement(g.name)).replaceFirst("\\{\\}", String.valueOf(SessionStats.num(m, "avg")));
        new dev.peanuts.ui.Sheet(a).setTitle("Run at a steady 30 fps?").setMessage(msg)
                .setPositiveButton("Use 30 fps", (d, w) -> Prefs.fpsCap(a, id, 30))
                .setNegativeButton("Not now", null).show();
        return true;
    }
    /** A session that ran under about 50 fps with many drops while trying for 60; full30: FrameRateCaps.offer30 */
    static boolean slow(Map<String, String> m, boolean full30) {
        int avg = SessionStats.num(m, "avg"), low = SessionStats.num(m, "low1"), drops = SessionStats.num(m, "drops"), median = SessionStats.num(m, "median"), secs = Math.max(1, SessionStats.num(m, "seconds"));
        boolean choppy = drops * 2 > secs / 30 || (avg > 0 && low < avg * 0.6);   // PerfCard.tip's rule
        return FrameRateCaps.offer30(avg, median, choppy, full30);
    }
    /** Whether the game's frame rate cap is 60 fps or more now (not already 45, 40, 30 or Game owned) */
    private static boolean at60(MainActivity a, String id) {
        if (Prefs.limited(id)) { int v = Prefs.paceCap(a, id); return v == 0 || v >= 60; }
        int v = Prefs.fpsCap(a, id);
        Profile p = Profile.of(id);
        return v >= 60 || v == -1 && (p == null || p.fpsTarget == 0 || p.fpsTarget >= 60);
    }

    /** True when it asked (the start waits for the answer) */
    static boolean memoryAsk(MainActivity a, Game g) {
        if (g == null || memoryOk.contains(g.titleId)) return false;
        double need = 0;
        Profile p = Profile.of(g.titleId);
        if (p != null) for (Readiness.Req r : Readiness.parseReqs(p.reqs))
            if ("ram_gib".equals(r.fact)) try { need = Math.max(need, Double.parseDouble(r.min)); } catch (NumberFormatException ignored) { }
        if (need < 8) return false;
        ActivityManager am = (ActivityManager) a.getSystemService(Context.ACTIVITY_SERVICE);
        if (am == null) return false;
        ActivityManager.MemoryInfo mi = new ActivityManager.MemoryInfo();
        am.getMemoryInfo(mi);
        double free = mi.availMem / (1024.0 * 1024 * 1024);
        if (free >= need * 0.4 && !mi.lowMemory) return false;
        String msg = dev.peanuts.ui.Lang.any(a, "This game needs a lot of memory, and only {} GB is free now. Close other apps first so Android does not stop the game.")
                .replace("{}", String.format(Locale.ROOT, "%.1f", free));
        new dev.peanuts.ui.Sheet(a).setTitle("Little free memory").setMessage(msg)
                .setPositiveButton("Play anyway", (d, w) -> { memoryOk.add(g.titleId); a.launch(g); })
                .setNegativeButton("Cancel", null).show();
        return true;
    }
}
