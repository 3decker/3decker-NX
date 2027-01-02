package dev.nxnative.android;

import android.app.Activity;
import android.app.Application;
import android.content.Intent;
import android.util.Log;

/**
 * 3DECKER-NX: the Switch 2 side, Asterwake's launcher (GPL-3.0, android/s2lib), in the package dev.nxnative.android.s2. An APK built without it
 * (no android/s2lib/src/main) has no such classes: everything here asks first, by reflection, so this side compiles either way.
 * This class is the app's only reflection into the module (ConsoleDrivers and GameFinder ask here). It stays reflection on purpose: the module is
 * optional at compile time (settings.gradle includes :s2 only when import_s2.py made its sources, never in the Legacy and Mali flavors) and its
 * generated sources may be older than this app (a module made before S2Hooks.history / menuIcon or S2Dirs.SHARED_GPU_DRIVERS has no such field, and
 * each hook is then left out alone). :s2 cannot implement an interface of :app (it does not depend on :app). R8 keeps the module whole
 * (proguard-rules.pro: dev.nxnative.android.s2.**), so the names asked for here stay as they are.
 */
final class S2 {
    private static final String APP = "dev.nxnative.android.s2.NxApp", MAIN = "dev.nxnative.android.s2.MainActivity",
            HOOKS = "dev.nxnative.android.s2.S2Hooks";
    private S2() {}

    static boolean present() { return code() && Pieces.has("libnxhost_generic.so"); }

    /** Whether this app can have the Switch 2 side: its code stays in the base when its engine is a piece that can be added (Pieces); never in the Legacy and Mali apps */
    static boolean code() {
        try { Class.forName(MAIN); return true; } catch (ClassNotFoundException e) { return false; }
    }

    /**
     * Try without a profile (GameRequestUi): its Add game takes this Switch 1 game, and does not offer the Switch 1 side again, which has just said that it has no profile. That
     * word goes by a call (its tryHere), not in the intent: its activity is exported, so an intent's extras could come from any app. file: a path or a picked document
     */
    static void tryHere(Activity from, String titleId, String name, String file) {
        try { Class.forName(MAIN).getMethod("tryHere", String.class, String.class).invoke(null, titleId, name); }
        catch (ReflectiveOperationException | RuntimeException e) { Log.w(dev.peanuts.LogTags.APP, "Switch 2 side asks about a Switch 1 game again: " + e); }
        Intent i = new Intent().setClassName(from, MAIN);
        if (file.startsWith("content:")) i.putExtra("tdx_add_switch2_uri", file).addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
        else i.putExtra("tdx_add_switch2_path", file);
        from.startActivity(i);
    }

    /** Its settings files opened as the app's own (SafePrefs), set before anything of it runs: the launcher, its games and its Prepare write them from several processes */
    static void files() {
        try {
            java.util.function.BiFunction<android.content.Context, String, android.content.SharedPreferences> open = dev.peanuts.SafePrefs::open;
            Class.forName("dev.nxnative.android.s2.S2Dirs").getField("prefs").set(null, open);
        } catch (ClassNotFoundException e) { /* no Switch 2 side in this APK */ }
        catch (ReflectiveOperationException | RuntimeException e) { Log.e(dev.peanuts.LogTags.APP, "[RED] Switch 2 side opens its settings its own way: make its module again", e); }
    }

    /** Asterwake's Application setup, in every process (its components run in this app's processes and in its own :*_s2 ones) */
    static void init(Application a) {
        ConsoleDrivers.importS2(a);   // its old driver folder taken into the app's one driver store once, before it reads that store (a module that reads it only)
        try { Class.forName(APP).getMethod("init", Application.class).invoke(null, a); }
        catch (ClassNotFoundException e) { return; /* no Switch 2 side in this APK */ }
        catch (ReflectiveOperationException e) { Log.e(dev.peanuts.LogTags.APP, "[RED] Switch 2 side's setup failed", e); }
        look();
        gameFolders();
        pcGuide();
    }

    /** Its Home in this app's look (its S2Hooks): this app's background, mark and title, "Switch 2" under it */
    private static void look() {
        try {
            Class<?> h = Class.forName(HOOKS);
            java.util.function.Function<android.content.Context, android.view.View> bg = BananaBackgroundView::new;
            java.util.function.Function<android.content.Context, android.view.View> mark = c -> dev.peanuts.ui.Themes.badge(c, 44);
            h.getField("background").set(null, bg);
            h.getField("badge").set(null, mark);
            h.getField("title").set(null, "3decker-NX");
            h.getField("subtitle").set(null, "Switch 2");
            // A Switch 2 game's start (its GameActivity.settingsEnv): Settings › GPU clock and Battery saver, as for a Switch 1 game (GpuClock.env; Battery saver's
            // Settings value, a Switch 2 game has no own choice). The game's process is the app's too (:game_s2), so NxApp ran S2.init there and this is set.
            java.util.function.BiConsumer<android.content.Context, java.util.List<String>> run = (c, env) -> { GpuClock.env(c, null, env); BatterySaver.power(BatterySaver.global(c), AutoTune.pref(c), env); };
            h.getField("runEnv").set(null, run);
            // Its texts made in English in code (the crash notice's likely cause and What it means, dialogs' hard-coded words): this app's i18n tables
            java.util.function.BiFunction<android.content.Context, String, String> text = dev.peanuts.ui.Lang::any;
            java.util.function.Consumer<android.view.Window> window = dev.peanuts.ui.Lang::watch;
            h.getField("text").set(null, text);
            h.getField("window").set(null, window);
            // Send a report on its crash notice and game page: this app's report form (FeedbackFlow.switch2), console Switch 2, with the run's log excerpt
            java.util.function.BiConsumer<Activity, java.util.Map<String, String>> report = FeedbackFlow::switch2;
            h.getField("report").set(null, report);
        } catch (ReflectiveOperationException | RuntimeException e) { Log.e(dev.peanuts.LogTags.APP, "[RED] Switch 2 side's look", e); }
        try {   // What has been worked on in this game, on a Switch 2 game's page (HistoryCard, the same history.tsv); a module made before it has no such field
            java.util.function.BiFunction<Activity, Object[], android.view.View> history =
                    (act, x) -> withStatesNote(act, HistoryCard.card(act, (String) x[0], (String) x[1], "Switch 2", (Runnable) x[2]));
            Class.forName(HOOKS).getField("history").set(null, history);
        } catch (ReflectiveOperationException | RuntimeException e) { Log.w(dev.peanuts.LogTags.APP, "Switch 2 side has no history hook: " + e); }
        try {   // Its in-game drawer in the Switch 1 game menu's icons (dev.peanuts.ingame.MenuSpec: one layout for the in-game menus); a module made before it has no such field
            java.util.function.BiFunction<android.content.Context, String, android.graphics.drawable.Drawable> icon =
                    (c, name) -> dev.peanuts.ingame.Look.icon(c, name, dev.peanuts.ingame.Look.Ink.MENU);
            Class.forName(HOOKS).getField("menuIcon").set(null, icon);
        } catch (ReflectiveOperationException | RuntimeException e) { Log.w(dev.peanuts.LogTags.APP, "Switch 2 side has no menu icon hook: " + e); }
        try {   // Request this game on its Not a tested game sheet and for Add game's game with no profile: this app's request sheet (GameRequestUi); a module made before it has no such field
            java.util.function.BiConsumer<Activity, String[]> request = S2::requestGame;
            Class.forName(HOOKS).getField("requestGame").set(null, request);
        } catch (ReflectiveOperationException | RuntimeException e) { Log.w(dev.peanuts.LogTags.APP, "Switch 2 side has no request hook: " + e); }
        try {   // Its lower-screen page on any handheld with two screens, not only the AYN Thor (dev.peanuts.Screens says which display); a module made before it has no such fields
            java.util.function.Function<android.content.Context, android.view.Display> second = dev.peanuts.Screens::second;
            java.util.function.Predicate<android.content.Context> below = c -> !dev.peanuts.Screens.clipOn(c);
            Class.forName(HOOKS).getField("secondScreen").set(null, second);
            Class.forName(HOOKS).getField("secondBelow").set(null, below);
        } catch (ReflectiveOperationException | RuntimeException e) { Log.w(dev.peanuts.LogTags.APP, "Switch 2 side has no second screen hook: " + e); }
        try {   // Its Console mode's Follow the TV (dev.peanuts.Screens says which display is a TV or monitor); a module made before it has no such field
            java.util.function.Function<android.content.Context, android.view.Display> tv = dev.peanuts.Screens::anyTv;
            Class.forName(HOOKS).getField("tv").set(null, tv);
        } catch (ReflectiveOperationException | RuntimeException e) { Log.w(dev.peanuts.LogTags.APP, "Switch 2 side has no TV hook: " + e); }
        try {   // Settings › Screens › Rest the second screen, for its lower-screen page; a module made before it has no such field
            java.util.function.Function<android.content.Context, long[]> rest = c -> dev.peanuts.PeanutsPrefs.screenRest(c) ? dev.peanuts.Screens.restTimes() : null;
            Class.forName(HOOKS).getField("secondRest").set(null, rest);
        } catch (ReflectiveOperationException | RuntimeException e) { Log.w(dev.peanuts.LogTags.APP, "Switch 2 side has no second screen rest hook: " + e); }
        try {   // The 60 Hz mode for a game of its that asks for it (display_slow), by this app's rule for Switch 1 games; a module made before it has no such field
            java.util.function.BiConsumer<Activity, Object[]> display = new dev.peanuts.display.RunningDisplayMode()::switch2;
            Class.forName(HOOKS).getField("runningDisplay").set(null, display);
        } catch (ReflectiveOperationException | RuntimeException e) { Log.w(dev.peanuts.LogTags.APP, "Switch 2 side has no display mode hook: " + e); }
        try {   // Before a Prepare there: this phone cannot run Switch 2 games (ApkGate); a module made before it has no such field
            java.util.function.BiConsumer<Activity, Object[]> prepare = (act, x) -> ApkGate.ask(act, (Boolean) x[0], true, (Runnable) x[1]);
            Class.forName(HOOKS).getField("prepare").set(null, prepare);
        } catch (ReflectiveOperationException | RuntimeException e) { Log.w(dev.peanuts.LogTags.APP, "Switch 2 side has no prepare hook: " + e); }
        try {   // The driver of each play session there, so a report says how many were tried with the game, as for Switch 1 (SessionStats); a module made before it has no such field
            java.util.function.BiConsumer<android.content.Context, String[]> played = (c, x) -> { SessionStats.started(c, x[0], x[1]); LastGame.played2(c, x[0]); };
            Class.forName(HOOKS).getField("played").set(null, played);
        } catch (ReflectiveOperationException | RuntimeException e) { Log.w(dev.peanuts.LogTags.APP, "Switch 2 side has no play hook: " + e); }
        try {   // Settings › Saves › Automatic save backups, for its games too (its own AutoBackup, by the same rules); a module made before it has no such field
            java.util.function.Predicate<android.content.Context> auto = AutoBackup::on;
            Class.forName(HOOKS).getField("autoBackup").set(null, auto);
        } catch (ReflectiveOperationException | RuntimeException e) { Log.w(dev.peanuts.LogTags.APP, "Switch 2 side has no save backup hook: " + e); }
        try {   // Settings' "When the phone gets hot" for its games without a choice of their own (its HeatMode); a module made before it has no such field
            java.util.function.Function<android.content.Context, Integer> heat = HeatMode::global;
            Class.forName(HOOKS).getField("heatMode").set(null, heat);
        } catch (ReflectiveOperationException | RuntimeException e) { Log.w(dev.peanuts.LogTags.APP, "Switch 2 side has no heat mode hook: " + e); }
        try {   // Controllers' Button mapping for every game, as the player saved it, for its games while its own Settings has none; a module made before it has no such field
            java.util.function.Function<android.content.Context, String> map = Prefs::savedPadMap;
            Class.forName(HOOKS).getField("padMap").set(null, map);
        } catch (ReflectiveOperationException | RuntimeException e) { Log.w(dev.peanuts.LogTags.APP, "Switch 2 side has no button mapping hook: " + e); }
        try {   // A Switch 1 game on its list that has a profile here: its page says so and offers this side; a module made before it has no such field
            java.util.function.BiFunction<android.content.Context, String, String> profile = S2::switch1Profile;
            Class.forName(HOOKS).getField("switch1Profile").set(null, profile);
            java.util.function.BiPredicate<android.content.Context, String> picked = (c, key) -> names(Prefs.open(c, "games").getString("list", ""), key);
            Class.forName(HOOKS).getField("switch1Picked").set(null, picked);
        } catch (ReflectiveOperationException | RuntimeException e) { Log.w(dev.peanuts.LogTags.APP, "Switch 2 side has no Switch 1 profile hook: " + e); }
        try {   // Its settings search matches as this app's own (SettingsSearch: any order, no accents, no case); a module made before it has no such field, and no search
            java.util.function.BiFunction<java.util.List<String[]>, String, java.util.List<Integer>> search = (rows, query) -> {
                java.util.List<String> titles = new java.util.ArrayList<>(), texts = new java.util.ArrayList<>();
                for (String[] r : rows) { titles.add(r[0]); texts.add(r[1]); }
                return dev.peanuts.ui.SettingsSearch.find(titles, texts, query);
            };
            Class.forName(HOOKS).getField("search").set(null, search);
        } catch (ReflectiveOperationException | RuntimeException e) { Log.w(dev.peanuts.LogTags.APP, "Switch 2 side has no search hook: " + e); }
    }

    /** The versions this app's profile of a Switch 1 title is made for; null without a profile, or with the game on this side's list already */
    static String switch1Profile(android.content.Context c, String id) {
        Profile p = Profile.of(id);
        if (p == null) return null;
        for (Game g : Game.load(c)) if (g.titleId.equalsIgnoreCase(id)) return null;
        return p.supportedList();
    }

    /** Whether a game of the Switch 2 side's list plays from the picked document of this key (PickedPath.key: one key for both sides) */
    static boolean picked(android.content.Context c, String key) {
        return names(Prefs.open(c, "s2_games").getString("list", ""), key);
    }

    /** Whether a side's saved list has a game at a stand-in path of this key (picked/&lt;key&gt;/; JSON may write its slashes as \\/) */
    static boolean names(String list, String key) { return key != null && !key.isEmpty() && list.replace("\\/", "/").contains("/picked/" + key + "/"); }

    /** Game folders in its Settings: this app's own, in Settings › Library; a module made before it has no such field */
    private static void gameFolders() {
        try {
            java.util.function.Consumer<Activity> folders = MainActivity::gameFolders;
            Class.forName(HOOKS).getField("gameFolders").set(null, folders);
        } catch (ReflectiveOperationException | RuntimeException e) { Log.w(dev.peanuts.LogTags.APP, "Switch 2 side has no game folders hook: " + e); }
    }

    /** The way to the guide of 3decker-NX PC on a Switch 2 game's page (PcGuide: no hook and no row until it is announced); a module made before it has no such field */
    private static void pcGuide() {
        if (!PcGuide.ANNOUNCED) return;
        try {
            java.util.function.Consumer<Activity> guide = PcTip::open;
            Class.forName(HOOKS).getField("pcGuide").set(null, guide);
        } catch (ReflectiveOperationException | RuntimeException e) { Log.w(dev.peanuts.LogTags.APP, "Switch 2 side has no PC guide hook: " + e); }
    }

    /**
     * Request this game for a Switch 2 game (S2Hooks.requestGame): {the picked file's name, title ID, version or null (then the one its file name gives,
     * GameSearch.fileVersion), the file's path or document address or null}. With a file: Add game found no profile, so it is kept as a Not supported yet
     * card (GameRequestUi.added); without: the Not a tested game sheet's button, the request sheet only
     */
    static void requestGame(Activity a, String[] x) {
        String name = x.length > 0 ? x[0] : null, id = x.length > 1 ? x[1] : null, version = x.length > 2 && x[2] != null ? x[2] : dev.peanuts.ui.GameSearch.fileVersion(name),
                file = x.length > 3 ? x[3] : null;
        if (!GameRequest.validId(id)) return;
        GameRequestUi.added(a, new GameRequest.Entry(id, GameRequest.SWITCH2, name, version, file, System.currentTimeMillis(), false), null);
    }

    /** The module's word that its GpuDriver.root is the app's one driver store (S2Dirs.SHARED_GPU_DRIVERS, import_s2.py writes it); false without it or for an older module */
    static boolean sharedGpuDrivers() {
        try { return Class.forName("dev.nxnative.android.s2.S2Dirs").getField("SHARED_GPU_DRIVERS").getBoolean(null); }
        catch (ReflectiveOperationException | RuntimeException e) { return false; }
    }

    /** The Switch 2 games whose last automatic save backup failed, by name (the module's AutoBackup.TROUBLE in its settings file); "" for none */
    static String backupTrouble(android.content.Context c) { return dev.peanuts.SafePrefs.open(c, "s2_launcher").getString("auto_backup_trouble", ""); }

    /**
     * The games whose preparation ended while no Switch 2 page showed go into its list (its FinishedJobs.collect; launcher's process only). Reads files: off the main
     * thread. Nothing without a Switch 2 side or with an older module
     */
    static void finished(android.content.Context c) {
        if (!present()) return;
        try { Class.forName("dev.nxnative.android.s2.FinishedJobs").getMethod("collect", android.content.Context.class).invoke(null, c); }
        catch (ReflectiveOperationException | RuntimeException e) { Log.w(dev.peanuts.LogTags.APP, "Switch 2 side's finished games: " + e); }
    }

    /** Its packer's service, for Home's strip (PrepareStrip), which only listens: a bind without BIND_AUTO_CREATE starts nothing */
    static android.content.Intent packer(android.content.Context c) { return new android.content.Intent().setClassName(c.getPackageName(), "dev.nxnative.android.s2.PackService"); }

    /**
     * Its job as its own notification counts it (its PrepareState.of): {name, state, reason, percent, seconds left or -1, games waiting after it, when it changed};
     * file and json as its service told them, both null: the last job from its file. Null without a job, a Switch 2 side or in a module made before it
     */
    static String[] prepareState(android.content.Context c, String file, String json) {
        try { return (String[]) Class.forName("dev.nxnative.android.s2.PrepareState").getMethod("of", android.content.Context.class, String.class, String.class).invoke(null, c, file, json); }
        catch (ReflectiveOperationException | RuntimeException e) { return null; }
    }

    /** Its list with the sheet of the game being prepared open (its MainActivity.fromIntent, tdx_prepare) */
    static void openPrepare(Activity from) { from.startActivity(new Intent().setClassName(from, MAIN).putExtra("tdx_prepare", true)); }

    /**
     * The Switch 2 games the library scan found ({path, title ID}; issue #139) go into the module's list (its FoundGames). Gives the paths without a card: all of them with an
     * older module. Off the main thread, in the launcher's process
     */
    @SuppressWarnings("unchecked")
    static java.util.List<String> found(android.content.Context c, java.util.List<String[]> games) {
        try { return (java.util.List<String>) Class.forName("dev.nxnative.android.s2.FoundGames").getMethod("take", android.content.Context.class, java.util.List.class).invoke(null, c, games); }
        catch (ReflectiveOperationException | RuntimeException e) { Log.w(dev.peanuts.LogTags.APP, "Switch 2 side's found games: " + e); }
        java.util.List<String> all = new java.util.ArrayList<>();
        for (String[] g : games) all.add(g[0]);
        return all;
    }

    /** The module's games (its BuildConfig.NX_PROFILES: one line per game, title ID then name, tab-separated); "" without a Switch 2 side */
    static String profiles() {
        try { Object t = Class.forName("dev.nxnative.android.s2.BuildConfig").getField("NX_PROFILES").get(null); return t == null ? "" : t.toString(); }
        catch (ReflectiveOperationException | RuntimeException e) { return ""; }
    }

    static void open(Activity from) {
        from.startActivity(new Intent().setClassName(from, MAIN));
    }

    /** A Switch 2 game's page says that it has no save states (Switch 1 games do, SaveStates), over its history card, the one view of ours there */
    private static android.view.View withStatesNote(Activity a, android.view.View card) {
        if (card == null) return null;
        android.widget.LinearLayout col = new android.widget.LinearLayout(a);
        col.setOrientation(android.widget.LinearLayout.VERTICAL);
        col.addView(Ui.small(a, dev.peanuts.ui.Lang.any(a, "Switch 2 games have no save states yet: save inside the game.")));
        Ui.add(col, card, 8);
        return col;
    }
}
