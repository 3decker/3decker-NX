package dev.nxnative.android;

import android.content.Context;   // PEANUTS: the page of a game without a build (openBuild)
import android.widget.LinearLayout;

import java.io.File;

/**
 * Peanuts-owned, in upstream's package (as CheatsBridge.java): a game's page in areas (dev.peanuts.ui.GamePage). Upstream's GameSettings and
 * MainActivity.gameTab still build every row, its value, its dialog and its switch; this builds the page once off the page (one column with every
 * section, Advanced too) and the Saves and Storage tabs when their area shows, and hands their views to GamePage, which lays them out in areas. The
 * hooks: GameSettings.build's first line ({@link #build}), its wide line and its sections line ({@link #harvesting}), stepTab ({@link #step}) and
 * openOn ({@link #at}). PEANUTS: a game the library found that has no build yet is in no list of upstream's: its page is made for it here
 * ({@link #openBuild}) with the areas it can have before its first build (Build, Files, Help) and none of upstream's rows.
 */
public final class GamePagePort {
    private GamePagePort() {}

    /** 3DECKER-NX: the cover the game's page shows, from the prepared game itself: for Home, when the file the game came from is gone or cannot be read. Off the main thread */
    public static android.graphics.Bitmap icon(String gameDir) { return gameDir == null || gameDir.isEmpty() ? null : GameMeta.iconNow(new File(gameDir)); }

    /** 3DECKER-NX: the title IDs the Switch 2 section lists, in upper case; null in an APK without it */
    public static java.util.Set<String> switch2Listed(Context c) {
        if (!S2.present()) return null;
        java.util.Set<String> out = new java.util.HashSet<>();
        for (AllGamesActivity.S2Game g : AllGamesActivity.s2Games(c)) out.add(g.titleId);
        return out;
    }

    /** 3DECKER-NX (issue #139): these Switch 2 games of the library's folders, {path, title ID}, into the Switch 2 section's list; gives the paths that got no card there */
    public static java.util.List<String> switch2Found(Context c, java.util.List<String[]> games) { return S2.found(c, games); }

    private static boolean harvesting;   // upstream's page is being built off the page for its rows: the hooks stand aside

    /** GameSettings.build's wide line (PEANUTS hook): while its rows are taken, upstream builds its narrow column, where every section is in the page */
    static boolean harvesting() { return harvesting; }

    /** GameSettings.build's first line (PEANUTS hook): the page in areas into content, true; false where GamePage is not used (upstream's page builds) */
    static boolean build(MainActivity a, LinearLayout content, Game g, Runnable again, Runnable close) {
        if (harvesting || !dev.peanuts.ui.GamePage.used(a)) return false;
        boolean listed = listed(a, g);   // PEANUTS: the Build area of a game without a build
        if (!listed) {   // a game without a build: its own page, until the build lists it (then upstream's page, with every area)
            Game now = byTitle(a, g.titleId);
            if (now != null) { content.post(() -> a.gameSettings(now)); return true; }   // (posted: this is inside the page's own build)
            scanned(a, content, g, again, close);
            return true;
        }
        dev.peanuts.ui.GamePage.Facts f = new dev.peanuts.ui.GamePage.Facts();
        f.titleId = g.titleId;
        f.name = g.name;
        f.gameDir = g.gameDir;
        f.packDir = g.packDir;
        f.missing = Profile.missing(g.titleId, g.name);
        f.again = again;
        f.close = close;
        f.top = a::gameSettingsTop;
        f.edition = Edition.offered(g) && Edition.on(a, g.titleId);
        f.built = g.packDir != null && new File(g.packDir, "pack.tsv").isFile();
        android.view.View[] failed = {null};   // 3DECKER-NX: the line in place of the settings' rows when they could not be made (PageGuard)
        if (f.missing == null) {
            try {
                java.util.List<Recommend.State> st = Prefs.recStates(a, g.titleId);
                if (Recommend.line(st, (s, v) -> Prefs.recCardName(a, g.titleId, s, v)) != null) f.recommended = Recommend.changedCount(st) == 0;
            } catch (RuntimeException e) { android.util.Log.e(dev.peanuts.LogTags.APP, "game page: recommended settings", e); }   // the cards below say it on the page
            f.recCard = () -> withAbout(a, g, again, -1, failed[0] != null ? failed[0] : PerfCard.page(a, g, again));   // 3DECKER-NX: About this game (GameAbout) over the recommended settings
        }
        f.savesLine = UserSaves.several(a, g) ? UserSaves.saveOf(a, g, "save").replace(" of " + g.name, "") : null;
        f.meta = done -> GameMeta.loadControl(new File(g.gameDir), Edition.control(a, g), m -> done.meta(m.icon, m.version, m.publisher));
        f.sheet = dev.peanuts.ui.GameSheet.forPage(a, g.titleId, g.name);   // PEANUTS: its Build area
        if (f.missing == null && (f.built || !f.sheet.toBuild())) f.play = () -> a.launch(g);   // 3DECKER-NX: its pack was cleared (BuildClean): Build, as for a game never built
        f.historyBadge = historyBadge(a, g);   // 3DECKER-NX
        String area = dev.peanuts.ui.GamePage.area(g.titleId);
        String was = tab();
        harvesting = true;
        try {
            if (f.missing == null) try {
                f.performance = off(a, g, GameSettings.PERFORMANCE, again, close);   // one build has every section's rows (the sections line's hook)
            } catch (RuntimeException e) { failed[0] = dev.peanuts.ui.PageGuard.line(a, e); }   // 3DECKER-NX: the page opens with Build, Saves, Files, Help and Mods, and this line
            if (dev.peanuts.ui.GamePage.SAVES_AREA.equals(area)) { f.saves = column(a); a.gameTab(f.saves, g, true); }
            if (dev.peanuts.ui.GamePage.storageWanted(area)) { f.storage = column(a); a.gameTab(f.storage, g, false); }
        } finally {
            harvesting = false;
            tab(was);
        }
        f.tab = saves -> {   // 3DECKER-NX: for the page's search, whose rows come from every area
            LinearLayout c = column(a);
            a.gameTab(c, g, saves);
            return c;
        };
        dev.peanuts.ui.GamePage.lay(a, content, f);
        return true;
    }

    // PEANUTS begin: a game without a build, the Builds page
    /** The page of a game the library found but that has no build yet: Build, Files and Help, none of upstream's rows (they need a game in its list) */
    private static void scanned(MainActivity a, LinearLayout content, Game g, Runnable again, Runnable close) {
        dev.peanuts.ui.GamePage.Facts f = new dev.peanuts.ui.GamePage.Facts();
        f.titleId = g.titleId;
        f.name = g.name;
        f.gameDir = g.gameDir;
        f.packDir = g.packDir;
        f.missing = Profile.missing(g.titleId, g.name);
        f.again = again;
        f.close = close;
        f.top = a::gameSettingsTop;
        f.scanned = true;
        f.built = false;
        f.sheet = dev.peanuts.ui.GameSheet.forPage(a, g.titleId, g.name);
        f.historyBadge = historyBadge(a, g);   // 3DECKER-NX
        dev.peanuts.ui.GameSheet sheet = f.sheet;
        if (f.missing == null) f.recCard = () -> withAbout(a, g, again, sheet.versionToBuild(), null);   // 3DECKER-NX: About this game (GameAbout) with the version a build takes
        dev.peanuts.ui.GamePage.lay(a, content, f);
    }

    /**
     * 3DECKER-NX: the game's About this game card (GameAbout), then what has been worked on in it (HistoryCard), over below, in one column; null when none
     * is there
     */
    private static android.view.View withAbout(MainActivity a, Game g, Runnable again, long have, android.view.View below) {
        android.view.View about = dev.peanuts.ui.PageGuard.part(a, () -> GameAbout.card(a, g, have));
        android.view.View history = dev.peanuts.ui.PageGuard.part(a, () -> Profile.of(g.titleId) != null || !HistoryStore.of(a, g.titleId).isEmpty()
                ? HistoryCard.card(a, g.titleId, g.name, "Switch 1", report(a, g)) : null);
        android.view.View works = dev.peanuts.ui.PageGuard.part(a, () -> WorksFor.card(a, g, again));   // first of all: what to try before anything else
        LinearLayout col = new LinearLayout(a);
        col.setOrientation(LinearLayout.VERTICAL);
        for (android.view.View v : new android.view.View[] {works, about, history, below}) if (v != null) Ui.add(col, v, col.getChildCount() == 0 ? 0 : 10);
        if (col.getChildCount() == 0) return null;
        return col.getChildCount() == 1 ? detach(col) : col;
    }

    private static android.view.View detach(LinearLayout col) {
        android.view.View v = col.getChildAt(0);
        col.removeView(v);
        return v;
    }

    /** 3DECKER-NX: a report of a preparation that stopped or failed, with the preparation's log (FeedbackFlow.build), for the build cards and a page without a build */
    public static void reportBuild(android.app.Activity act, String titleId, String name) { FeedbackFlow.build(act, titleId, name); }

    /** 3DECKER-NX: the report form for this game (the page's Report this game), for the history's Report it */
    private static Runnable report(MainActivity a, Game g) { return () -> FeedbackFlow.pick(a, g); }

    /** 3DECKER-NX: the header's "Improved in 1.5.5" (HistoryCard.badge) */
    private static java.util.function.Supplier<android.view.View> historyBadge(MainActivity a, Game g) {
        return () -> HistoryCard.badge(a, g.titleId, g.name, "Switch 1", report(a, g));
    }

    /** Whether the game is one of upstream's list (its page has upstream's rows) */
    private static boolean listed(MainActivity a, Game g) {
        for (Game x : Game.load(a)) if (x.gameDir.equals(g.gameDir) && !GameList.otherProgram(x.titleId, g.titleId, g.gameDir)) return true;   // not another game of a collection's .nup
        return false;
    }

    /** The games of upstream's list as {title ID, name, game folder, pack folder}, in its order, for a page outside MainActivity (dev.peanuts.mods.ModShareActivity) */
    public static java.util.List<String[]> games(Context c) {
        java.util.List<String[]> out = new java.util.ArrayList<>();
        for (Game g : Game.load(c)) out.add(new String[] {g.titleId, g.name, g.gameDir, g.packDir});
        return out;
    }

    private static Game byTitle(Context c, String titleId) {
        for (Game x : Game.load(c)) if (x.titleId.equalsIgnoreCase(titleId)) return x;
        return null;
    }

    /** The save folder the game's next start uses (Folders.save) and whether it was picked in Folders ("true" / "false"): the control interface's status file */
    public static String[] saveFolder(Context c, String titleId, String gameDir) {
        return new String[] {Folders.save(c, titleId, gameDir).getPath(), String.valueOf(Prefs.folder(c, "save_" + titleId) != null)};
    }

    /**
     * A game's page at its Build area (dev.peanuts.ui.GameSheet.open: a cover's tap on a game without a build, Update shaders, a stopped build's Open the game
     * page): the game in upstream's list, else a page made for the game the library found (its .nup, dump folder or base file as the game's folder until the
     * build lists it). Nothing when the library does not know the game
     */
    public static void openBuild(android.app.Activity act, String titleId) { open(act, titleId, dev.peanuts.ui.GameAreas.BUILD); }

    /** A game's page by its title ID, at an area (null: on its tiles): Settings › About › Games' Open game page opens a ready game on its tiles */
    public static void open(android.app.Activity act, String titleId, String area) {
        if (titleId == null || GamePageLink.open(act, titleId, area)) return;   // 3DECKER-NX: from All consoles nothing happened
        MainActivity a = (MainActivity) act;
        Game g = byTitle(a, titleId);
        if (g == null) {
            String[] t = dev.peanuts.ui.Library.scannedGame(titleId);   // {name, game file or folder}
            if (t == null) return;
            g = new Game(titleId.toUpperCase(java.util.Locale.ROOT), t[0], t[1], "");
        }
        dev.peanuts.ui.GamePage.openAt(area);
        dev.peanuts.ui.BottomScreen.page(a);   // off Home: the second screen explains the page, as from a held cover
        a.gameSettings(g);
    }

    /**
     * 3DECKER-NX (public issue 28): the page of a game whose build was cleared, drawn again where it is when it shows: Build in place of Play. When its .nup went
     * too it stands for the player's own file from now on, and Home shows when the library no longer has the game
     */
    public static void cleared(android.app.Activity act, String titleId) {
        if (!(act instanceof MainActivity) || act.isFinishing() || act.isDestroyed()) return;
        MainActivity a = (MainActivity) act;
        if (a.settingsGame == null || !a.settingsGame.titleId.equalsIgnoreCase(titleId)) return;
        Game g = byTitle(a, titleId);
        if (g == null) {
            String[] t = dev.peanuts.ui.Library.scannedGame(titleId);
            if (t == null) { showHome(a); return; }
            g = new Game(a.settingsGame.titleId, t[0], t[1], "");
        }
        a.settingsGame = g;
        a.gameSettingsAgainFor(g.titleId);
    }

    /**
     * dev.peanuts.ui.BuildsPage: Home's place drawn again (the Builds page opened or closed there, or from a game's page or Settings): MainActivity's page and
     * build, called as its Back and a rebuild would
     */
    public static void showHome(android.app.Activity act) {
        if (!(act instanceof MainActivity) || act.isFinishing() || act.isDestroyed()) return;
        MainActivity a = (MainActivity) act;
        try {
            a.page(false);   // from Settings or a game's page: Home's place (nothing on Home)
            a.build();
            if (!a.resumed) return;   // its onResume does it
            a.onResumeViews();   // as after its own rebuilds: the file access card only when the access is missing
        } catch (RuntimeException e) {
            android.util.Log.w("peanuts", "builds: Home's place was not drawn again: " + e);
        }
    }

    /** dev.peanuts.ui.BuildsPage's Settings: Settings at a section (SettingsPage.go: its name, or a group's); Back returns to the Builds page */
    public static void showSettings(android.app.Activity act, String section) {
        if (!(act instanceof MainActivity)) return;
        try {
            ((MainActivity) act).page(true);
        } catch (RuntimeException e) {
            android.util.Log.w("peanuts", "builds: Settings did not open: " + e);
            return;
        }
        if (section != null) act.getWindow().getDecorView().post(() -> dev.peanuts.ui.SettingsPage.go(act, section));
    }
    // PEANUTS end

    /** 3DECKER-NX: the Switch 1 games a page can open for, {title ID, name}: the ready ones, then those the library found (HelpAsk's "Which game?") */
    public static java.util.List<String[]> games(android.app.Activity act) {
        java.util.Map<String, String[]> out = new java.util.LinkedHashMap<>();
        for (Game g : Game.load(act)) out.put(g.titleId.toUpperCase(java.util.Locale.ROOT), new String[] {g.titleId, g.name});
        java.util.Set<String> s2 = switch2Listed(act);
        for (String[] t : dev.peanuts.ui.Library.scannedGames()) {
            String id = t[0].toUpperCase(java.util.Locale.ROOT);
            if (s2 == null || !s2.contains(id)) out.putIfAbsent(id, t);
        }
        return new java.util.ArrayList<>(out.values());
    }

    /** One of upstream's settings tabs, built off the page */
    private static LinearLayout off(MainActivity a, Game g, String t, Runnable again, Runnable close) {
        tab(t);
        LinearLayout c = column(a);
        GameSettings.build(a, c, g, again, close);
        return c;
    }

    private static LinearLayout column(MainActivity a) {
        LinearLayout c = new LinearLayout(a);
        c.setOrientation(LinearLayout.VERTICAL);
        return c;
    }

    /**
     * GameSettings.stepTab (PEANUTS hook, after Mods & Cheats' own): L1 / R1 on the page in areas: true when another area shows (the caller builds the
     * page again), false on the tiles (nothing to step); null where GamePage is not used (upstream's tabs step)
     */
    static Boolean step(Game g, int delta) { return dev.peanuts.ui.GamePage.step(g.titleId, delta); }

    /** GameSettings.openOn (Peanuts' line, #422): the page opens at the area of upstream's tab (Saves: a user's save in Settings › Users) */
    static void at(String upstreamTab) {
        dev.peanuts.ui.GamePage.openAt(GameSettings.SAVES.equals(upstreamTab) ? dev.peanuts.ui.GamePage.SAVES_AREA : GameSettings.STORAGE.equals(upstreamTab) ? "files" : null);
    }

    // GameSettings.tab: its tab is read and set here, as its own L1 / R1 would
    private static String tab() { return GameSettings.tab; }

    private static void tab(String t) { GameSettings.tab = t; }
}
