package dev.nxnative.android;

import android.app.Activity;
import android.app.ActivityManager;
import android.content.Context;
import android.os.Build;
import android.view.View;

import java.util.LinkedHashMap;
import java.util.Map;

/**
 * 3DECKER-NX: "Send a report" for the reports repository (Feedback), in four steps a player without any debugging knowledge can follow:
 * <ol>
 * <li>what happened (Feedback.Kind: it closed, it did not build, it draws wrong, it runs slowly, the sound is wrong, it works well); skipped when the caller knows it (a crash);</li>
 * <li>a rating of 1 to 5 stars (skipped for a crash);</li>
 * <li>one question with answers to tap, or Skip (ReportHints: when it closes, what is drawn wrong, when it is slow);</li>
 * <li>the report: what happened in the player's words, the log, whether it is the problem of an earlier report of theirs, and Send. Every line that goes is one tap away
 *     (See everything that is sent), and so is GitHub's own form (Other ways), which takes no log.</li>
 * </ol>
 * Called from the game page (Performance's "How did it run? Report it" and the page's "Report this game"), from the question after a session (AfterPlay) and from
 * the notice of a game that stopped unexpectedly (ExitWatch, with its cause). The app collects the facts; the player only answers and sends.
 * The in-game menu's Send a report comes here too (inGame, in the game's process). A Switch 2 game's notice, game page and in-game menu come here too (switch2, through the Switch 2 side's S2Hooks.report, set by S2.look).
 */
final class FeedbackFlow {
    private FeedbackFlow() {}

    private static String t(Context c, String en) { return dev.peanuts.ui.Lang.any(c, en); }

    /** The kinds whose report offers the run's log */
    private static boolean withLog(Feedback.Kind k) { return k == Feedback.Kind.CRASH || k == Feedback.Kind.GRAPHICS || k == Feedback.Kind.PERFORMANCE || k == Feedback.Kind.SOUND; }

    /** Step 1: what happened, then the rest */
    static void pick(MainActivity a, Game g) { pick(a, g, true); }

    static void pick(MainActivity a, Game g, boolean withWorks) { ask(a, g.name, withWorks, (k, r) -> preview(a, g, k, r, null)); }

    /** Step 2: the rating, then the preview */
    static void rate(MainActivity a, Game g, Feedback.Kind k) { stars(a, k, r -> preview(a, g, k, r, null)); }

    /** Steps 1 and 2 for any screen: what happened, then the rating, then (kind, rating) to the caller */
    private static void ask(Activity a, String name, boolean withWorks, java.util.function.BiConsumer<Feedback.Kind, Integer> then) {
        Feedback.Kind[] all = Feedback.Kind.values();
        ask(a, name, withWorks ? all : java.util.Arrays.copyOf(all, all.length - 1), then);   // WORKS is the last
    }

    /** As ask, with the answers offered: all, in their order */
    private static void ask(Activity a, String name, Feedback.Kind[] all, java.util.function.BiConsumer<Feedback.Kind, Integer> then) {
        int n = all.length;
        String[] items = new String[n];
        for (int i = 0; i < n; i++) items[i] = t(a, all[i].words);
        new dev.peanuts.ui.Sheet(a).setTitle(t(a, "What happened with {}?").replace("{}", name))
                .setItems(items, (d, w) -> stars(a, all[w], r -> then.accept(all[w], r)))
                .setNegativeButton("Cancel", null).show();
    }

    private static void stars(Activity a, Feedback.Kind k, java.util.function.IntConsumer then) {
        String[] items = new String[5];
        for (int i = 0; i < 5; i++) items[i] = Feedback.stars(5 - i) + "  " + t(a, Feedback.STARS[4 - i]);
        new dev.peanuts.ui.Sheet(a).setTitle(t(a, "How did it run overall?"))
                .setItems(items, (d, w) -> then.accept(5 - w))
                .setNegativeButton("Cancel", null).show();
    }

    /**
     * The in-game menu's Send a report (InGamePanel, in the game's own process over the paused game): the two questions, then the preview with this game's facts
     * (facts: Context only, no launcher state) and the running game's log (log: this run's file so far, its excerpt as for the game page; null: none offered)
     */
    static void inGame(Activity a, Game g, java.io.File log) {
        if (a == null || g == null || a.isFinishing() || a.isDestroyed()) return;
        java.io.File runLog = log != null && log.isFile() ? log : null;
        ask(a, g.name, true, (k, r) -> show(a, g.titleId, g.name, k, r, facts(a, g),
                k == Feedback.Kind.BUILD ? buildLog(a, g.titleId) : withLog(k) ? runLog : null));
    }

    /**
     * 3DECKER-NX: a preparation that stopped or failed (the failed build card on Home, Builds, the Help of a game page without a build): "It did not build" is
     * known, so the rating, then the sheet with "What happened?" and the preparation's log. Reports #112/#128: there only Share build log was offered (a zip
     * file to send some other way), and a report sent from elsewhere carried no log of the preparation
     */
    static void build(Activity a, String titleId, String name) {
        if (a == null || a.isFinishing() || a.isDestroyed() || dev.peanuts.build.BuildLog.title(titleId) == null) return;
        Game known = null;
        try { for (Game x : Game.load(a)) if (x.titleId.equalsIgnoreCase(titleId)) { known = x; break; } }
        catch (RuntimeException e) { /* no library yet: the title alone */ }
        Game g = known != null ? known : new Game(titleId, name == null || name.trim().isEmpty() ? titleId : name, null, null);
        stars(a, Feedback.Kind.BUILD, r -> show(a, g.titleId, g.name, Feedback.Kind.BUILD, r, facts(a, g), buildLog(a, titleId)));
    }

    /** 3DECKER-NX: the game's preparation log (dev.peanuts.build.BuildLog: what the import and the build did, its last runs), or null when it has none */
    static java.io.File buildLog(Context c, String titleId) {
        if (c == null || dev.peanuts.build.BuildLog.title(titleId) == null) return null;
        java.io.File f = dev.peanuts.build.BuildLog.file(dev.peanuts.build.BuildLogShare.dir(c), titleId);
        return f.isFile() ? f : null;
    }

    /** The keys a Switch 2 report's input may carry from the launcher's crash notice, copied as they are */
    private static final String[] CRASH_KEYS = {"crash_id", "crash_rule", "crash_kind", "crash_cause", "crash_android", "crash_line"};

    /**
     * A Switch 2 game's report (the Switch 2 side's S2Hooks.report: its crash notice and its game page). in: title, name, version, gpu, driver and log (the run's log,
     * a file of files/s2/logs: its excerpt goes as for Switch 1, the path itself is never sent), kind=crash for the notice with its crash_* lines (straight to the
     * preview), else the two questions first. A preparation that failed adds prepare (the step and why) and prepare_log (that step's log, for "It did not build or import");
     * kind=build, from its card, goes straight to the preview. The report says console: Switch 2
     */
    static void switch2(Activity a, Map<String, String> in) {
        if (in == null || a == null || a.isFinishing() || a.isDestroyed()) return;
        String id = in.get("title"), name = in.get("name");
        if (id == null) id = "";
        if (name == null || name.trim().isEmpty()) name = id;
        Map<String, String> f = new LinkedHashMap<>();
        f.put("game", name + " (" + id + ")");
        f.put("console", "Switch 2");
        if (in.get("version") != null) f.put("game_version", in.get("version"));
        f.put("app", "3decker-NX " + BuildConfig.VERSION_NAME + " " + BuildConfig.NX_FLAVOR);
        f.put("device", Build.MANUFACTURER + " " + Build.MODEL);
        String gpu = in.get("gpu");
        if (gpu == null) gpu = GpuGl.name();
        if (gpu != null) f.put("gpu", gpu.replace("Qualcomm ", "").replace("(TM) ", ""));
        f.put("soc", Compat.socModel());
        f.put("ram_gb", Feedback.ramGb(totalRam(a)));
        f.put("android", Build.VERSION.RELEASE + " (SDK " + Build.VERSION.SDK_INT + ")");
        String ran = RunDriver.of(in.get("log") == null ? null : new java.io.File(in.get("log")));   // as for Switch 1 (facts)
        f.put("driver", ran != null ? ran : in.get("driver") == null ? RunDriver.SYSTEM : in.get("driver"));
        int tried = SessionStats.driversTried(a, id);   // how many different drivers this game was played with (the number only), as for Switch 1: S2Hooks.played
        if (tried > 0) f.put("drivers_tried", String.valueOf(tried));
        if (in.get("settings") != null) f.put("settings", in.get("settings"));
        for (String k : CRASH_KEYS) if (in.get(k) != null) f.put(k, in.get(k));
        // reports #316, #339, #389: Prepare shaders stopped at the same point for every player, and no report could carry the log of it
        if (in.get("prepare") != null) f.put("prepare", in.get("prepare"));
        java.io.File step = in.get("prepare_log") == null ? null : new java.io.File(in.get("prepare_log"));
        java.io.File stepLog = step != null && step.isFile() ? step : null;
        java.io.File log = in.get("log") == null ? null : new java.io.File(in.get("log"));
        java.io.File runLog = log != null && log.isFile() ? log : null;
        if (!"build".equals(in.get("kind"))) f.putAll(LongFrames.of(runLog).facts());   // what caused the stutters (stutter_*), as for Switch 1
        String shown = name + " (Switch 2)";
        if ("crash".equals(in.get("kind"))) show(a, null, shown, Feedback.Kind.CRASH, 0, f, runLog);
        else if ("build".equals(in.get("kind"))) show(a, null, shown, Feedback.Kind.BUILD, 0, f, stepLog);
        else ask(a, name, true, (k, r) -> show(a, null, shown, k, r, f, k == Feedback.Kind.BUILD ? stepLog :
                withLog(k) ? runLog : null));
    }

    /** 3DECKER-NX: what a GameCube, Wii, Wii U or 3DS report offers: no "It did not build or import" (those games are played as they are, never built) */
    static final Feedback.Kind[] OTHER_KINDS = {Feedback.Kind.CRASH, Feedback.Kind.GRAPHICS, Feedback.Kind.PERFORMANCE, Feedback.Kind.SOUND, Feedback.Kind.WORKS};

    /**
     * 3DECKER-NX: a GameCube, Wii, Wii U or 3DS game's report (All consoles › the game's page › Report this game): the two questions, then the preview. console:
     * the console as the page names it ("GameCube / Wii", "Wii U", "Nintendo 3DS"); core: the emulator inside the app and its version. The game is named by its
     * name only (these games have no title ID the app reads, and the file's name is never sent). Their emulators keep their own driver and settings, and their
     * logs stay inside them, so the report carries neither; but a Wii U game's can carry a part of Cemu's log, by a list of the lines that may go (WiiULog), when
     * the player leaves its box ticked. The emulators' pause menus come here too (EmuReportActivity). path: a Wii U game's file as Cemu's list has it (never
     * sent: it picks the log of that game); null: the game that is running
     */
    static void otherConsole(Activity a, String console, String name, String core, String path) {
        if (a == null || a.isFinishing() || a.isDestroyed() || name == null) return;
        Map<String, String> f = new LinkedHashMap<>();
        f.put("game", name);
        f.put("console", console);
        if (core != null) f.put("core", core);
        f.put("app", "3decker-NX " + BuildConfig.VERSION_NAME + " " + BuildConfig.NX_FLAVOR);
        f.put("device", Build.MANUFACTURER + " " + Build.MODEL);
        String gpu = GpuGl.name();
        if (gpu != null) f.put("gpu", gpu.replace("Qualcomm ", "").replace("(TM) ", ""));
        f.put("soc", Compat.socModel());
        f.put("ram_gb", Feedback.ramGb(totalRam(a)));
        f.put("android", Build.VERSION.RELEASE + " (SDK " + Build.VERSION.SDK_INT + ")");
        f.put("driver", "Set in the emulator");
        String shown = name + " (" + console + ")";
        java.util.concurrent.FutureTask<java.io.File> log = OtherGames.consoleWord(OtherGames.WIIU).equals(console) ? wiiuLog(a, path) : null;
        ask(a, name, OTHER_KINDS, (k, r) -> show(a, null, shown, k, r, f, log != null && withLog(k) ? ready(log) : null));
    }

    /** The Wii U game's log, cleaned while the player answers the two questions */
    private static java.util.concurrent.FutureTask<java.io.File> wiiuLog(Activity a, String path) {
        java.io.File ext = a.getExternalFilesDir(null), cache = a.getCacheDir();
        java.util.concurrent.FutureTask<java.io.File> t = new java.util.concurrent.FutureTask<>(() ->
                ext == null ? null : WiiULog.forReport(new java.io.File(ext, "cemu"), cache, path, Feedback.LOG_MAX));
        new Thread(t, "report-wiiu-log").start();
        return t;
    }

    /** It, or null (the report is offered without a log) when there is none, or it is still not ready */
    private static java.io.File ready(java.util.concurrent.FutureTask<java.io.File> t) {
        try { return t.get(1500, java.util.concurrent.TimeUnit.MILLISECONDS); }
        catch (InterruptedException | java.util.concurrent.ExecutionException | java.util.concurrent.TimeoutException e) { return null; }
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
        String where = ExitWatch.nativeWhere(a, rec);   // 3DECKER-NX: the tombstone's thread, signal and first frames (reports #51, #56, #77 had no crash line)
        if (where != null) c.put("crash_native", where);
        java.io.File ext = a.getExternalFilesDir(null), log = null;
        String name = rec.get("log");
        if (ext != null && name != null && !name.contains("/") && !name.contains("..")) log = new java.io.File(new java.io.File(ext, "logs"), name);
        preview(a, g, Feedback.Kind.CRASH, 0, c, log != null && log.isFile() ? log : lastLog(a, g.titleId));
    }

    /** The newest log of a play session of the game (files/logs/<title id>-<date>.log; none of a preparation boot: Feedback.preparationLog), or null */
    static java.io.File lastLog(Context c, String titleId) {
        java.io.File ext = c.getExternalFilesDir(null);
        if (ext == null || titleId == null) return null;
        java.io.File[] l = new java.io.File(ext, "logs").listFiles((d, n) -> n.endsWith(".log") && n.toUpperCase(java.util.Locale.ROOT).startsWith(titleId.toUpperCase(java.util.Locale.ROOT) + "-"));
        java.io.File best = null;
        if (l != null) for (java.io.File f : l) if ((best == null || f.lastModified() > best.lastModified()) && !Feedback.preparationLog(f)) best = f;
        return best;
    }

    /** The button under the notice of a game that stopped */
    static View crashButton(MainActivity a, Map<String, String> rec, ExitWatch.End end, LogDigest.Verdict v, Runnable close) {
        return Ui.button(a, "Send a report", Ui.Kind.TONAL, x -> { if (close != null) close.run(); crash(a, rec, end, v); });
    }

    /** Step 3: every line that will be sent, then GitHub's form */
    static void preview(MainActivity a, Game g, Feedback.Kind k, int rating, Map<String, String> extra) {
        preview(a, g, k, rating, extra, k == Feedback.Kind.BUILD ? buildLog(a, g.titleId)   // 3DECKER-NX: a build report with the preparation's log (reports #112/#128)
                : withLog(k) ? lastLog(a, g.titleId) : null);
    }

    /** log: the run's log a Send may carry (a part of it, cleaned: Feedback.logExcerpt), offered with "Attach the log", on by default; null: none offered */
    static void preview(MainActivity a, Game g, Feedback.Kind k, int rating, Map<String, String> extra, java.io.File log) {
        Map<String, String> f = facts(a, g);
        if (extra != null) f.putAll(extra);
        String ran = k == Feedback.Kind.BUILD ? null : RunDriver.of(log);   // 3DECKER-NX: of the run this log is of (a crash notice's)
        if (ran != null) f.put("driver", ran);
        show(a, g.titleId, g.name, k, rating, f, log);
    }

    /** Step 3, the kind's first question with answers to tap (ReportHints; Skip leaves it out), then every line that will be sent. id: the Switch game, null for another
     *  console's; f, every fact; name, the game's name in the title */
    private static void show(Activity a, String id, String name, Feedback.Kind k, int rating, Map<String, String> f, java.io.File log) {
        String missed = withLog(k) ? Feedback.missingFiles(log) : null;   // 3DECKER-NX: the game's own files it did not find (Mortal Kombat 1, report #3126)
        if (missed != null) f.put(Feedback.MISSING, missed);
        if (withLog(k)) f.putAll(Feedback.fromLog(log));   // 3DECKER-NX: the last, as the first ones to go from a link that is too long
        String stop = log != null && (k == Feedback.Kind.CRASH || k == Feedback.Kind.BUILD) ? ExitWatch.appStop(a) : null;   // 3DECKER-NX: why the app itself stopped, outside a game; only with the log's box, which leaves it out too
        if (stop != null) f.put(Feedback.APP_STOPPED, stop);
        if (triedFirst(a, id, name, k, f, () -> questions(a, id, name, k, rating, f, log))) return;
        questions(a, id, name, k, rating, f, log);
    }

    /**
     * 3DECKER-NX: before a report of a crash, a wrong picture or a slow game: many of those go away with another GPU driver, so the player is asked to try at least
     * DriversTried.ENOUGH first. Never in the way: Send it anyway goes on, and is remembered for this game. True when it asks (send: the rest of the report).
     * Switch 1 and Switch 2 only (the other consoles' emulators keep their own driver)
     */
    private static boolean triedFirst(Activity a, String id, String name, Feedback.Kind k, Map<String, String> f, Runnable send) {
        boolean s2 = id == null && "Switch 2".equals(f.get("console"));
        if (id == null && !s2) return false;
        String key = Prefs.gameKey("drivers_told", id != null ? id : String.valueOf(f.get("game")));
        int tried = DriversTried.count(f.get("drivers_tried"));
        if (!DriversTried.ask(k, tried, Prefs.of(a).getBoolean(key, false))) return false;
        String text = t(a, "Many problems go away with another GPU driver. Try the game with at least 3 different drivers first: that way we know it is a real fault. You can change it on the game's page, under GPU driver.");
        if (tried > 0) text += "\n\n" + t(a, "Different drivers tried with this game: {}").replace("{}", String.valueOf(tried));
        dev.peanuts.ui.DriverAdvice.Advice adv = s2 ? null : FirstSteps.advice(a, id);   // the advice comes from reports of Switch 1 games: none is named for Switch 2
        if (adv != null && !SessionStats.triedAdvised(a, id, adv)) text += "\n\n" + t(a, "Recommended for this phone, and not tried with this game yet: {}").replace("{}", dev.peanuts.ui.Lang.pick(a, adv.en, adv.es));
        dev.peanuts.ui.Sheet s = new dev.peanuts.ui.Sheet(a);
        s.setTitle(t(a, "Did you try other drivers?")).setMessage(text)
                .setNeutralButton(t(a, "Send it anyway"), (d, w) -> { Prefs.of(a).edit().putBoolean(key, true).apply(); send.run(); })
                .setNegativeButton("Cancel", null);
        if (!a.getClass().getSimpleName().endsWith("GameActivity"))   // over a paused game the driver cannot change
            s.setPositiveButton(t(a, "Choose another driver"), (d, w) -> { if (s2) dev.peanuts.ui.DriverActivity.openForConsole(a, "s2"); else dev.peanuts.ui.DriverActivity.openForGame(a, id, name); });
        s.show();
        return true;
    }

    private static void questions(Activity a, String id, String name, Feedback.Kind k, int rating, Map<String, String> f, java.io.File log) {
        Map<String, String> answers = new LinkedHashMap<>();
        java.util.List<ReportHints.Question> qs = ReportHints.questions(k);
        if (qs.isEmpty()) { show(a, id, name, k, rating, f, log, answers); return; }
        answer(a, qs.get(0), "Skip", v -> { if (v != null) answers.put(qs.get(0).key, v); show(a, id, name, k, rating, f, log, answers); });
    }

    /** One question, its answers in the app's language: then gets the English one, or null for the last button when it is Skip (Cancel: nothing happens) */
    private static void answer(Activity a, ReportHints.Question q, String no, java.util.function.Consumer<String> then) {
        String[] items = new String[q.answers.length];
        for (int i = 0; i < items.length; i++) items[i] = t(a, q.answers[i]);
        new dev.peanuts.ui.Sheet(a).setTitle(t(a, q.words)).setItems(items, (d, w) -> then.accept(q.answers[w]))
                .setNegativeButton(no, (d, w) -> { if ("Skip".equals(no)) then.accept(null); }).show();
    }

    private static void show(Activity a, String id, String name, Feedback.Kind k, int rating, Map<String, String> f, java.io.File log, Map<String, String> answers) {
        String base = Feedback.report(k, rating, f);
        boolean[] low = new boolean[ReportList.REASONS.length];   // 3DECKER-NX: a game that works with 3 stars or fewer: what was wrong, to tap
        boolean[] noLog = {Feedback.SEND_URL.isEmpty()};   // 3DECKER-NX: the player left the log out, or there is no box to leave it out with (GitHub's form alone): nothing read from it goes
        // 3DECKER-NX: whether the game works in another emulator (with its version and fps when it does): a lead to a fix; one report line, works_elsewhere
        String[] other = {null};
        android.widget.EditText otherVer = new android.widget.EditText(a), otherFps = new android.widget.EditText(a);
        java.util.function.Supplier<String> report = () -> { String why = ReportList.reasons(low); return withElsewhere(ReportHints.with(noLog[0] ? Feedback.withoutLog(base) : base, k, answers)
                + (why.isEmpty() ? "" : "\nlow_reasons: " + why), other[0], otherVer.getText().toString(), otherFps.getText().toString()); };
        String title = Feedback.title(k, name, f.get("gpu"), f.get("driver"), rating);
        dev.peanuts.ui.Sheet.Body box = new dev.peanuts.ui.Sheet.Body(a);
        boolean auto = !Feedback.SEND_URL.isEmpty();
        box.text(t(a, auto ? "Tap Send: no account is needed. Reports are public: they help others with your phone and help improve the settings."
                : "GitHub opens with this filled in. Sign in, add what happened if you like, and press Create. Reports are public: they help others with your phone and help improve the settings."));
        android.widget.TextView lines = Ui.small(a, "");   // everything that goes, as it is now: the title, the lines and (logPart) the log
        Runnable paint = () -> lines.setText(dev.peanuts.ui.Lang.exact(title + "\n\n" + report.get()));
        paint.run();
        SentLog sent = auto ? SentLog.of(log) : null;
        SentLogUi logPart = new SentLogUi(a, sent);
        newerVersion(a, k, box);
        fixesOff(a, id, k, box);
        WorksFor.hint(a, id, name, k, box);   // 3DECKER-NX: how it runs for others with this phone, before a report
        for (ReportHints.Question q : ReportHints.questions(k)) {   // 3DECKER-NX: each can be answered or changed here too
            String had = answers.get(q.key);
            android.widget.Button b = Ui.button(a, t(a, had == null ? q.words : had), Ui.Kind.TONAL, null);
            b.setOnClickListener(v -> answer(a, q, "Cancel", x -> { answers.put(q.key, x); b.setText(t(a, x)); paint.run(); }));
            box.group(b);
        }
        if (auto && k == Feedback.Kind.WORKS && rating > 0 && rating <= ReportList.LOW) {
            box.group(dev.peanuts.ui.Sheet.heading(a, t(a, "What could be better? (tap all that apply)")));
            for (int i = 0; i < low.length; i++) {
                int n = i;
                String word = t(a, ReportList.REASON_WORDS[i]);
                android.widget.Button b = Ui.button(a, word, Ui.Kind.TONAL, null);
                b.setOnClickListener(v -> { low[n] = !low[n]; b.setText(low[n] ? "✓ " + word : word); b.setContentDescription(word); b.setSelected(low[n]); paint.run(); });
                box.under(b);
            }
        }
        android.widget.EditText what = new android.widget.EditText(a);
        what.setHint(t(a, "What happened? (optional)"));
        what.setMinLines(2);
        what.setMaxLines(5);
        what.setInputType(android.text.InputType.TYPE_CLASS_TEXT | android.text.InputType.TYPE_TEXT_FLAG_MULTI_LINE | android.text.InputType.TYPE_TEXT_FLAG_CAP_SENTENCES);
        if (auto) box.group(what);
        if (auto) box.note(t(a, "Don't write personal data (email, phone) in the description."));   // 3DECKER-NX: the description is public
        // 3DECKER-NX: this phone's earlier report of the same game (ReportList: the list stays on the phone): the Worker links the two, so the developer reads them together
        int[] cont = {0};
        java.util.regex.Matcher tid = java.util.regex.Pattern.compile("\\(([0-9A-Fa-f]{16})\\)$").matcher(String.valueOf(f.get("game")));
        ReportList.Entry before = auto && tid.find() ? ReportList.earlier(FollowUp.kept(a), tid.group(1), k.key) : null;
        if (before != null) {
            String ask = t(a, "Is this the same problem as your report #{}?").replace("{}", before.n);
            android.widget.Button same = Ui.button(a, ask, Ui.Kind.TONAL, null);
            same.setSingleLine(false);
            same.setOnClickListener(v -> new dev.peanuts.ui.Sheet(a).setTitle(ask)
                    .setItems(new String[] {t(a, "Yes, the same problem"), t(a, "No, another problem")}, (d, w) -> {
                        cont[0] = w == 0 ? Integer.parseInt(before.n) : 0;
                        same.setText(w == 0 ? "✓ " + t(a, "The same problem as report #{}").replace("{}", before.n) : t(a, "No, another problem"));
                    }).setNegativeButton("Cancel", null).show());
            box.group(same);
        }
        if (auto && k != Feedback.Kind.WORKS) {
            otherVer.setHint(t(a, "Its version (for example 1.2.0)")); otherVer.setSingleLine(true); otherVer.setVisibility(View.GONE);
            otherFps.setHint(t(a, "fps there (optional)")); otherFps.setSingleLine(true); otherFps.setVisibility(View.GONE);
            otherFps.setInputType(android.text.InputType.TYPE_CLASS_NUMBER);
            android.widget.Button pick = Ui.button(a, t(a, "Works in another emulator?"), Ui.Kind.TONAL, null);
            pick.setOnClickListener(v -> {
                String[] words = ELSEWHERE.clone();
                for (int i = 0; i < words.length; i++) words[i] = t(a, words[i]);
                new dev.peanuts.ui.Sheet(a).setTitle(t(a, "Does it work in another emulator?")).setItems(words, (d, w) -> {
                    other[0] = ELSEWHERE[w];
                    pick.setText(words[w]);
                    int there = w == 0 ? View.VISIBLE : View.GONE;   // version and fps only for "Yes"
                    otherVer.setVisibility(there); otherFps.setVisibility(there);
                    paint.run();
                }).setNegativeButton("Cancel", null).show();
            });
            fold(a, box, "More details (optional)", pick, otherVer, otherFps);
            for (android.widget.EditText e : new android.widget.EditText[] {otherVer, otherFps}) e.addTextChangedListener(new android.text.TextWatcher() {
                @Override public void beforeTextChanged(CharSequence s, int st, int c, int af) {}
                @Override public void onTextChanged(CharSequence s, int st, int b, int c) {}
                @Override public void afterTextChanged(android.text.Editable s) { paint.run(); }
            });
        }
        android.widget.CheckBox attach = new android.widget.CheckBox(a);
        attach.setText(t(a, k == Feedback.Kind.BUILD ? "Attach the preparation log (its first and last lines and some from between, without file names, folders or keys): it shows where it stopped"
                : "Attach the game's log (its first and last lines and some from between, without file names, folders or keys): it shows what went wrong"));
        attach.setChecked(true);
        attach.setOnCheckedChangeListener((v, on) -> { noLog[0] = !on; paint.run(); logPart.show(on ? sent : null); });
        if (auto && log != null) {
            box.group(attach);
            android.widget.TextView marked = Ui.small(a, "");   // 3DECKER-NX: how many times the player marked a moment in this log
            marked.setVisibility(View.GONE);
            box.under(marked);
            new Thread(() -> {
                int n = Feedback.marks(log);
                if (n > 0) a.runOnUiThread(() -> { marked.setText(t(a, "Marks in this log: {}").replace("{}", String.valueOf(n))); marked.setVisibility(View.VISIBLE); });
            }, "report-marks").start();
        }
        lines.setTypeface(android.graphics.Typeface.MONOSPACE);
        lines.setTextIsSelectable(true);
        boolean missed = f.containsKey(Feedback.MISSING), more = auto && !java.util.Collections.disjoint(f.keySet(), Feedback.FROM_LOG);
        android.widget.TextView none = Ui.small(a, (more ? t(a, FROM_LOG_NOTE) + "\n" : "") + (auto && f.containsKey(Feedback.APP_STOPPED) ? t(a, APP_STOP_NOTE) + "\n" : "") + (missed ? t(a, MISSING_NOTE) + "\n" : "")
                + (missed || auto && f.containsKey(Feedback.LAST_FILES) ? t(a, MISSING_NONE) : t(a, "No file names, folders or accounts are in it.")));
        android.widget.TextView stutter = f.containsKey("stutter_count") ? Ui.small(a, t(a, STUTTER_NOTE)) : null;
        if (auto) fold(a, box, "See everything that is sent", stutter != null ? new View[] {lines, stutter, none, logPart} : new View[] {lines, none, logPart}); else { box.group(lines); if (stutter != null) box.under(stutter); box.under(none); }
        android.app.AlertDialog[] self = {null};
        if (auto) {   // 3DECKER-NX (reports #668, #702): GitHub's form takes no log, so it is not beside Send
            android.widget.TextView needs = Ui.small(a, t(a, log != null ? "GitHub's page needs an account and does not take the log: with Send it goes." : "GitHub's page needs an account."));
            android.widget.Button github = Ui.button(a, t(a, "Open GitHub"), Ui.Kind.QUIET, v -> { if (self[0] != null) self[0].dismiss(); openLink(a, Feedback.url(k, title, report.get())); });
            fold(a, box, "Other ways", needs, github);
        }
        // 3DECKER-NX: what is sent, kept and for how long (PRIVACY.md, in the APK)
        android.widget.Button privacy = Ui.button(a, t(a, "Privacy"), Ui.Kind.QUIET, v -> dev.peanuts.ui.LegalText.privacy(a));
        privacy.setLayoutParams(new android.widget.LinearLayout.LayoutParams(android.view.ViewGroup.LayoutParams.WRAP_CONTENT, android.view.ViewGroup.LayoutParams.WRAP_CONTENT));
        box.add(privacy, dev.peanuts.ui.Sheet.NOTE);
        dev.peanuts.ui.Sheet sh = new dev.peanuts.ui.Sheet(a);
        sh.setTitle(t(a, auto ? "Send a report" : "This is what will be sent")).setView(box);
        if (auto) {
            sh.setPositiveButton("Send", (d, w) -> send(a, k, title, report.get(), what.getText().toString(), attach.isChecked() ? sent : null, cont[0]));
        } else sh.setPositiveButton("Open GitHub", (d, w) -> openLink(a, Feedback.url(k, title, report.get())));
        self[0] = sh.setNegativeButton("Cancel", null).show();
    }

    /** 3DECKER-NX: parts of a sheet behind one quiet line: a tap shows them, another hides them (a part made GONE later by its own rule stays so until the next tap) */
    static void fold(Activity a, dev.peanuts.ui.Sheet.Body box, String name, View... parts) {
        String word = t(a, name);
        boolean[] on = {false};
        android.widget.Button b = Ui.button(a, word + "  ▾", Ui.Kind.QUIET, null);
        b.setContentDescription(word);
        b.setLayoutParams(new android.widget.LinearLayout.LayoutParams(android.view.ViewGroup.LayoutParams.WRAP_CONTENT, android.view.ViewGroup.LayoutParams.WRAP_CONTENT));
        int[] was = new int[parts.length];
        box.group(b);
        for (int i = 0; i < parts.length; i++) { was[i] = parts[i].getVisibility(); parts[i].setVisibility(View.GONE); box.under(parts[i]); }
        b.setOnClickListener(v -> {
            for (int i = 0; i < parts.length; i++) {
                if (on[0]) was[i] = parts[i].getVisibility();
                parts[i].setVisibility(on[0] ? View.GONE : was[i]);
            }
            on[0] = !on[0];
            b.setText(word + (on[0] ? "  ▴" : "  ▾"));
        });
    }

    /**
     * 3DECKER-NX: a Prepare that stopped, and a newer version of the app is out: said before the report is sent, with a button to the update's page. What the
     * app's own check found at its start (Updates.offer), so nothing is asked of the network here, and nothing about it goes in the report
     */
    private static void newerVersion(Activity a, Feedback.Kind k, dev.peanuts.ui.Sheet.Body box) {
        dev.peanuts.update.Offer o = dev.peanuts.update.Updates.offer();
        String v = ReportHints.newer(k, o == null ? null : o.version);
        if (v == null) return;
        box.text(dev.peanuts.ui.Lang.format(a, "A newer version of the app is out: {}. This may already be different there: you can update and try Prepare again before you report it.", v));
        box.group(Ui.button(a, t(a, "See the update"), Ui.Kind.TONAL, x -> dev.peanuts.ui.UpdatePage.open(a)));
    }

    /**
     * 3DECKER-NX: a recommended option of the game's profile that the player has off (report #362: the picture fix for the phone's GPU, then a bad picture): said on
     * the report's sheet with one tap to follow the recommendation again, at the next start. The report says it was off (facts: recommended_off)
     */
    private static void fixesOff(Activity a, String id, Feedback.Kind k, dev.peanuts.ui.Sheet.Body box) {
        if (id == null || k == Feedback.Kind.WORKS || k == Feedback.Kind.BUILD || k == Feedback.Kind.SOUND) return;
        java.util.List<Recommend.State> off = ReportHints.off(Prefs.recStates(a, id));
        if (off.isEmpty()) return;
        StringBuilder names = new StringBuilder();
        for (Recommend.State s : off) names.append(names.length() > 0 ? ", " : "").append(t(a, s.label));
        box.text(dev.peanuts.ui.Lang.format(a, "Recommended for this phone, but off: {}. That may be the cause. Turn it on and play again before you report it.", names));
        android.widget.Button[] on = new android.widget.Button[1];
        on[0] = Ui.button(a, t(a, "Turn it on"), Ui.Kind.TONAL, v -> {
            Prefs.followAgain(a, id, off);
            on[0].setText(t(a, "On from the next start"));
            on[0].setEnabled(false);
        });
        box.group(on[0]);
    }

    /** 3DECKER-NX: the answers to "Does it work in another emulator?", as the report line says them (the Worker reads them: worker.js, compat.js). No app names */
    static final String[] ELSEWHERE = {"Yes, in another emulator", "No, it does not work in another emulator either", "I did not try"};

    /** The report with its works_elsewhere line ("Yes, in another emulator 1.2.0, 60 fps"), or as it was when nothing was picked; version and fps only with Yes */
    static String withElsewhere(String report, String app, String ver, String fps) {
        if (app == null) return report;
        if (!app.equals(ELSEWHERE[0])) return report + "\nworks_elsewhere: " + app;
        String v = ver == null ? "" : ver.replaceAll("[\\r\\n|]", " ").trim(), f = fps == null ? "" : fps.replaceAll("[^0-9]", "");
        if (v.length() > 40) v = v.substring(0, 40);
        if (f.length() > 3) f = f.substring(0, 3);
        return report + "\nworks_elsewhere: " + app + (v.isEmpty() ? "" : " " + v) + (f.isEmpty() ? "" : ", " + f + " fps");
    }

    /** Send: the report to the Worker off the main thread; then a thank-you with the report's number, or Open GitHub when it could not be sent */
    /** A web page in the phone's browser (MainActivity.openLink's, for any screen) */
    static void openLink(Activity a, String url) {
        if (a instanceof MainActivity) { ((MainActivity) a).openLink(url); return; }
        try { a.startActivity(new android.content.Intent(android.content.Intent.ACTION_VIEW, android.net.Uri.parse(url))); }
        catch (android.content.ActivityNotFoundException e) { error(a, "No app can open " + url); }
    }

    private static void error(Activity a, String msg) { new dev.peanuts.ui.Sheet(a).setMessage(msg).setPositiveButton("OK", null).show(); }

    /** 3DECKER-NX: reports being sent now (EmuReportActivity stays while one is, for its thank-you) */
    private static final java.util.concurrent.atomic.AtomicInteger SENDING = new java.util.concurrent.atomic.AtomicInteger();

    static boolean sending() { return SENDING.get() > 0; }

    /** 3DECKER-NX: Send on a report kept because it could not be sent (UnsentOffer): the same request, with the log's excerpt that was kept */
    static void sendKept(Activity a, Unsent.One o, boolean withLog) {
        SentLog log = withLog ? SentLog.kept(o.log) : null;
        send(a, Feedback.Kind.valueOf(o.kind), o.title, log == null ? Feedback.withoutLog(o.report) : o.report, o.what, log, o.cont);
    }

    /** log: the part of the log that goes, the one its window showed; null: none */
    static void send(Activity a, Feedback.Kind k, String title, String report, String what, SentLog log, int cont) {
        android.widget.Toast.makeText(a, t(a, "Sending…"), android.widget.Toast.LENGTH_SHORT).show();
        String once = SendOnce.key("report", title, report, what, log == null ? "null" : log.name, String.valueOf(cont));
        if (!SendOnce.begin(once)) return;   // 3DECKER-NX: this very report is on its way (a second tap: reports #512 and #513)
        SENDING.incrementAndGet();
        Context app = a.getApplicationContext();
        new Thread(() -> {
            String full = log == null ? null : log.text();
            String[] ex = {full};
            UnsentOffer.keep(app, k, title, report, what, full, cont, true);   // 3DECKER-NX (report #1179): on the phone until it is sent, also when the app closes meanwhile
            int[] got0 = {-1}; String[] body0 = {""};
            post(Feedback.sendBody(k, title, report, what, ex[0], cont), got0, body0);
            if (ex[0] != null && got0[0] == 413) {   // 3DECKER-NX: too big: a smaller part of that same text before giving the log up
                String small = Unsent.part(full, 16_000);
                if (small != null) { post(Feedback.sendBody(k, title, report, what, small, cont), got0, body0); if (got0[0] / 100 == 2) ex[0] = small; }
            }
            if (ex[0] != null && (got0[0] == 400 || got0[0] == 413)) post(Feedback.sendBody(k, title, report, what, null, cont), got0, body0);   // a Worker without logs yet: the report alone
            int got = got0[0]; String reply = body0[0]; String excerpt = ex[0];
            boolean kept = false;
            if (number(got, reply) != null) UnsentOffer.forget(app, title, report, what);
            else kept = UnsentOffer.keep(app, k, title, report, what, full, cont, false);
            boolean offered = kept;
            SendOnce.end(once);
            a.runOnUiThread(() -> { SENDING.decrementAndGet(); done(a, k, title, report, what, excerpt, got, reply, offered); });
        }, "report-send").start();
    }

    /** One POST of the report to the Worker: its HTTP code (-1: none) and reply */
    private static void post(String json, int[] got, String[] reply) {
        int code = -1; String body = "";
        try {
            java.net.HttpURLConnection c = (java.net.HttpURLConnection) new java.net.URL(Feedback.SEND_URL).openConnection();
            c.setConnectTimeout(15_000); c.setReadTimeout(30_000);
            c.setRequestMethod("POST"); c.setDoOutput(true);
            c.setRequestProperty("Content-Type", "application/json; charset=utf-8");
            c.setRequestProperty("X-3decker-NX", "1");
            c.setRequestProperty("User-Agent", "3decker-NX/" + BuildConfig.VERSION_NAME);
            byte[] bytes = json.getBytes(java.nio.charset.StandardCharsets.UTF_8);
            c.setFixedLengthStreamingMode(bytes.length);   // 3DECKER-NX: as the other forms: a body kept whole is sent again without a word when the connection drops
            try (java.io.OutputStream o = c.getOutputStream()) { o.write(bytes); }
            code = c.getResponseCode();
            java.io.InputStream in = code < 400 ? c.getInputStream() : c.getErrorStream();
            if (in != null) try (java.io.InputStream i = in) {   // readAllBytes is Android 13+
                java.io.ByteArrayOutputStream out = new java.io.ByteArrayOutputStream(); byte[] buf = new byte[4096]; int r;
                while ((r = i.read(buf)) > 0 && out.size() < 65536) out.write(buf, 0, r);
                body = new String(out.toByteArray(), java.nio.charset.StandardCharsets.UTF_8);
            }
            c.disconnect();
        } catch (java.io.IOException | RuntimeException e) { body = String.valueOf(e); }
        got[0] = code; reply[0] = body;
    }

    /** The report's number in the Worker's reply; null: it was not sent */
    private static String number(int got, String reply) {
        java.util.regex.Matcher m = java.util.regex.Pattern.compile("\"number\":(\\d+)").matcher(reply);
        return got == 200 && m.find() ? m.group(1) : null;
    }

    /** The thank-you with the report's number, or Open GitHub when it could not be sent. kept: it is on the phone, and UnsentOffer offers it */
    private static void done(Activity a, Feedback.Kind k, String title, String report, String what, String excerpt, int got, String reply, boolean kept) {
            String n = number(got, reply);
            boolean ok = n != null;
            java.util.regex.Matcher km = java.util.regex.Pattern.compile("\"key\":\"([0-9a-f]{32})\"").matcher(reply);
            if (ok && km.find()) FollowUp.remember(a.getApplicationContext(), n, km.group(1), report);   // 3DECKER-NX: so the developer can ask about it later (FollowUp); also when the screen is gone (a fold)
            if (a.isFinishing() || a.isDestroyed()) return;
            if (ok) {
                new dev.peanuts.ui.Sheet(a).setTitle(t(a, "Thank you!"))
                        .setMessage(t(a, k == Feedback.Kind.WORKS ? "Report #{} was sent. It shows players with a phone like yours how this game runs."
                                : "Report #{} was sent. If the developer has a question or news about it, it shows here, in the app.").replace("{}", n))
                        .setPositiveButton("OK", null)
                        .setNeutralButton("See it", (d, w) -> openLink(a, "https://github.com/" + Feedback.REPO + "/issues/" + n))
                        .setOnDismissListener(d -> FollowUp.askNotifications(a)).show();   // 3DECKER-NX: then, once, the notification permission for the developer's questions
            } else {
                new dev.peanuts.ui.Sheet(a).setTitle(t(a, "Could not send it"))
                        .setMessage(t(a, got == 429 ? "Too many reports today. Try again tomorrow, or send it with GitHub." : "Check the internet connection and try again, or send it with GitHub.")
                                + (kept ? "\n\n" + t(a, "The report stays on this phone, and the app offers it again when you open it. Nothing is sent until you press Send.") : ""))
                        .setPositiveButton("Open GitHub", (d, w) -> openLink(a, Feedback.url(k, title, report)))
                        .setNeutralButton("Save to Downloads", (d, w) -> saveToDownloads(a, title, report, what, excerpt))   // 3DECKER-NX: without a browser
                        .setNegativeButton(kept ? "Close" : "Cancel", null).show();
            }
    }

    /**
     * 3DECKER-NX: the report that could not be sent, as a text file in Downloads (MediaStore, no permission needed): the report, what the player wrote and the
     * log excerpt it would have carried (Feedback.logExcerpt: already without file names, folders or keys), to attach on GitHub or send another way later
     */
    static void saveToDownloads(Activity a, String title, String report, String what, String excerpt) {
        StringBuilder text = new StringBuilder(title).append("\n\n").append(report);
        if (what != null && !what.trim().isEmpty()) text.append("\n\nWhat happened:\n").append(what.trim());
        if (excerpt != null && !excerpt.isEmpty()) text.append("\n\nLog:\n").append(excerpt);
        String name = "3decker-NX-report-" + new java.text.SimpleDateFormat("yyyyMMdd-HHmmss", java.util.Locale.ROOT).format(new java.util.Date()) + ".txt";
        android.content.ContentValues v = new android.content.ContentValues();
        v.put(android.provider.MediaStore.MediaColumns.DISPLAY_NAME, name);
        v.put(android.provider.MediaStore.MediaColumns.MIME_TYPE, "text/plain");
        v.put(android.provider.MediaStore.MediaColumns.RELATIVE_PATH, android.os.Environment.DIRECTORY_DOWNLOADS);
        android.content.ContentResolver cr = a.getContentResolver();
        android.net.Uri uri = null;
        try {
            uri = cr.insert(android.provider.MediaStore.Downloads.EXTERNAL_CONTENT_URI, v);
            if (uri == null) throw new java.io.IOException("no place in Downloads");
            try (java.io.OutputStream o = cr.openOutputStream(uri)) {
                if (o == null) throw new java.io.IOException("Downloads cannot be written");
                o.write(text.toString().getBytes(java.nio.charset.StandardCharsets.UTF_8));
            }
            dev.peanuts.ui.Toasts.makeText(a, t(a, "Saved in Downloads: {}").replace("{}", name), android.widget.Toast.LENGTH_LONG).show();
        } catch (java.io.IOException | RuntimeException e) {
            if (uri != null) try { cr.delete(uri, null, null); } catch (RuntimeException ignored) { }
            error(a, t(a, "The report could not be saved in Downloads: {}").replace("{}", String.valueOf(e.getMessage())));
        }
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
        String ran = RunDriver.of(lastLog(c, id));   // 3DECKER-NX: the driver of the run, not one picked since (report #7919)
        GpuDriver.Info drv = ran == null ? GpuDriver.selected(c, id) : null;
        f.put("driver", ran != null ? ran : drv == null ? RunDriver.SYSTEM : drv.label());
        int tried = SessionStats.driversTried(c, id);   // 3DECKER-NX: how many different drivers this game was played with (the number only)
        if (tried > 0) f.put("drivers_tried", String.valueOf(tried));
        f.put("settings", ReportIssue.settings(c, id).replace("\n", "; "));
        String code = Prefs.settingsCode(c, id);   // 3DECKER-NX: the same settings as a code, for "works for others" (CommunitySettings)
        if (code != null) f.put("settings_code", code);
        String fixes = ReportHints.names(ReportHints.off(Prefs.recStates(c, id)));   // 3DECKER-NX: a recommended fix the player has off, cheats and mods: common causes
        if (!fixes.isEmpty()) f.put("recommended_off", fixes);
        int cheats = ExitWatch.cheatsOn(c, id);
        if (cheats > 0) f.put("cheats_on", String.valueOf(cheats));
        if (g.gameDir != null && dev.peanuts.mods.ModRuntime.anyEnabled(dev.peanuts.build.NspDirect.gameHome(new java.io.File(g.gameDir)), id)) f.put("mods_on", "yes");
        Map<String, String> last = SessionStats.readNewest(c, id);   // none of an earlier run (report #518)
        if (last != null) {
            f.put("session_min", String.valueOf(SessionStats.num(last, "seconds") / 60));
            f.put("fps_avg", last.get("avg"));
            f.put("fps_low1", last.get("low1"));
            f.put("drops", last.get("drops"));
            f.put("thermal", thermal(last.get("thermal")));
            f.putAll(LongFrames.of(SessionStats.logOf(c, last)).facts());   // 3DECKER-NX: what caused the stutters (stutter_*), numbers only
        } else if (SessionStats.read(c, id) != null) f.put("session", "too short for figures (about a minute of play)");
        return f;
    }

    /** What the report's stutter_* lines are (LongFrames.Sum.facts), under them */
    static final String STUTTER_NOTE = "The stutter_ lines say how the game stuttered after its first minute: how many long frames, the longest one (ms), the seconds lost, and how much of that came from preparing graphics (shaders), textures, the graphics chip (gpu), files, the processor (cpu) or an unknown cause, in percent.";

    /** 3DECKER-NX: what the report's missing_files line is (Feedback.missingFiles), under it */
    static final String MISSING_NOTE = "The missing_files line has the names of the game's own files that it asked for and did not find, 5 at most.";
    static final String MISSING_NONE = "No other file names are in it, and no folders of your phone or accounts.";

    /** 3DECKER-NX: what the lines of Feedback.fromLog are, under them */
    static final String FROM_LOG_NOTE = "These lines come from the game's log, and do not go if you leave the log out: last_files, the game's own files it read just before it closed; not_drawn, what was left out of the picture; missing_shaders, the graphics (shaders) the game did not find; graphics_memory, how much graphics memory was used, free and allowed.";

    /** 3DECKER-NX: what the app_stopped line is (AppStop), under it */
    static final String APP_STOP_NOTE = "The app_stopped line says why the app itself, not a game, stopped the last time, in the last 7 days: the kind of reason Android gives and, if it was not responding, where it was in the app's own code. It does not go if you leave the log out.";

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
