package dev.nxnative.android;

import android.content.Context;
import android.view.View;

import java.util.List;
import java.util.function.BiConsumer;
import java.util.function.BiFunction;
import java.util.function.Consumer;
import java.util.function.Function;

/**
 * 3DECKER-NX: what the app around this launcher gives it, so Home looks like the app's own (android/s2lib; set by the app's S2.init through
 * reflection). Every field is null in Asterwake's own build, which keeps its starfield, drone and wordmark.
 */
public final class S2Hooks {
    private S2Hooks() {}

    /** Home's background in place of the starfield (the app's own BananaBackgroundView, in its chosen theme) */
    public static volatile Function<Context, View> background;
    /** The app's mark in place of the drone (its Themes.badge) */
    public static volatile Function<Context, View> badge;
    /** The title and the line under it beside the mark */
    public static volatile String title, subtitle;
    /** A game's start: the app's own lines for the run (Settings' GPU clock and Battery saver: DM_VK_GPU_FLOOR, DM_VK_GPU_FLOOR_AUTO), added in GameActivity.settingsEnv before env.txt's and the game's own lines */
    public static volatile BiConsumer<Context, List<String>> runEnv;
    /** A text this launcher makes in English (the log rules' sentences, the crash notice's "Likely cause: " line) in the app's language: its i18n tables (Lang.any) */
    public static volatile BiFunction<Context, String, String> text;
    /** A dialog's window, walked into the app's language as its own dialogs are (Lang.watch): PadFocus.Builder.show */
    public static volatile Consumer<android.view.Window> window;
    /** Send a report (the crash notice's button, the game page's Report this game): the app's report form with what this launcher knows (ExitWatch.reportFacts:
     *  title, name, version, gpu, driver, log, and kind=crash with the crash_* lines on the notice). Null in Asterwake's own build: Share log only */
    public static volatile BiConsumer<android.app.Activity, java.util.Map<String, String>> report;
    /** A game's card "What has been worked on in this game" (the app's HistoryCard, its history.tsv): the activity and {title ID, name, the game's Report
     *  it (a Runnable, or null)}; a null view for none. Null in Asterwake's own build */
    public static volatile BiFunction<android.app.Activity, Object[], View> history;
    /** The in-game drawer's icons by name (MenuSpec.ICON_*): the app's own, so the drawer shows the Switch 1 game menu's icons (its Look.icon); null for none
     *  of that name. Null in Asterwake's own build, which keeps its own icons */
    public static volatile BiFunction<Context, String, android.graphics.drawable.Drawable> menuIcon;
    /** Request this game (Switch 2): the app's request sheet (its GameRequestUi: sent with no account, or its GitHub form), from {the picked file's name, title ID,
     *  version or null, the file's path or document address or null}; with a file the app keeps the game as a Not supported yet card (All consoles). The app
     *  reads a version from the file name when none is given. Null in Asterwake's own build: no Request this game button */
    public static volatile java.util.function.BiConsumer<android.app.Activity, String[]> requestGame;

    /** The device's own second screen, on any handheld with two (the app's dev.peanuts.Screens: never a TV, a cast or a hidden copy of the first screen); null for none.
     *  Null in Asterwake's own build: the AYN Thor's only (ThorLowerScreen) */
    public static volatile Function<Context, android.view.Display> secondScreen;
    /** Whether that screen is built in below the first one (the Pocket DS), so a game started there belongs on the first; false for one that clips on */
    public static volatile java.util.function.Predicate<Context> secondBelow;

    /** A TV or monitor connected now (the app's dev.peanuts.Screens); null for none. Null in Asterwake's own build: Console mode has no Follow the TV */
    public static volatile Function<Context, android.view.Display> tv;

    /** How long the lower screen's page waits before it rests (GuardCover): {a page that stays the same, one that moves with the game} in ms, null when the app's
     *  setting is off. Null in Asterwake's own build: it never rests */
    public static volatile Function<Context, long[]> secondRest;

    /** The display mode of the running game's window, for a game that asks for the panel's 60 Hz mode (SteadyDisplay): the app's RunningDisplayMode with {Native.fpsCapStatus'
     *  text, the game's measured frames a second (Float), a log line's taker (Consumer of String)}; null takes the request back. Null in Asterwake's own build: no request */
    public static volatile BiConsumer<android.app.Activity, Object[]> runningDisplay;

    /** Before the player starts a Prepare: the app's message when this phone cannot run Switch 2 games (its ApkGate), then the Runnable; from {whether the game would
     *  load a driver the player picked (Boolean), what to go on with (Runnable)}. Null in Asterwake's own build: straight on */
    public static volatile BiConsumer<android.app.Activity, Object[]> prepare;

    /** The settings search (SettingsFind): the app's matching (dev.peanuts.ui.SettingsSearch, one for both consoles) over rows of {title, every text a row is found
     *  by}, and the words typed: the rows that match, best first, as indexes. Null in Asterwake's own build: no search button */
    public static volatile BiFunction<List<String[]>, String, List<Integer>> search;

    /** A play session starts (GameActivity.start, in the game's process; no Prepare step comes here): {title ID, the label of the driver it starts with, null for the
     *  phone's own}. The app counts the drivers tried with a game before a report (its SessionStats). Null in Asterwake's own build */
    public static volatile BiConsumer<Context, String[]> played;

    /** Settings › Saves › Automatic save backups, the app's one switch for all its games (its AutoBackup.on; AutoBackup here). Null in Asterwake's own build: none are made */
    public static volatile java.util.function.Predicate<Context> autoBackup;

    /** Settings › Graphics › Speed › When the phone gets hot, the app's choice for all its games (its HeatMode.global: 0 change nothing, 1 smooth, 2 sharp; HeatMode here). Null in
     *  Asterwake's own build: change nothing */
    public static volatile Function<Context, Integer> heatMode;

    /** The app's Button mapping for every game as the player saved it (DM_PAD_MAP's form), null when the player saved none; Prefs.padMap uses it while this side
     *  has none of its own. Null in Asterwake's own build */
    public static volatile Function<Context, String> padMap;

    /** The guide of the app's Windows program that prepares a game on a PC, in the browser: a row on a game's Storage tab. Null in Asterwake's own build, and until the app
     *  announces the program: no row */
    public static volatile Consumer<android.app.Activity> pcGuide;

    /** The app's game folders (its Settings › Library), where its scan finds this launcher's games too (FoundGames). Null in Asterwake's own build: no row */
    public static volatile Consumer<android.app.Activity> gameFolders;

    /** The app's Switch 1 profile of a title ID, as the versions it is made for ("1.0.15", or ""); null when it has none, or its Switch 1 side has the game
     *  already. Null in Asterwake's own build: no notice on a Switch 1 game's page (GameSettings.switch1Card) */
    public static volatile BiFunction<Context, String, String> switch1Profile;

    /** Whether a game of the app's Switch 1 side plays from the picked document of this key (PickedPath.key): its read permission is the app's one, so it stays
     *  (PickedNup.forget). Null in Asterwake's own build: no other side */
    public static volatile java.util.function.BiPredicate<Context, String> switch1Picked;

    /** {@link #switch1Profile} for a game that is a Switch 1 one and nothing else here (TitleProbe.switch1Only); null: nothing to say */
    static String switch1Profile(Context c, String titleId) {
        BiFunction<Context, String, String> f = switch1Profile;
        if (f == null || !TitleProbe.switch1Only(titleId) || Profile.curated(titleId) != null) return null;
        try { return f.apply(c, titleId); } catch (RuntimeException e) { android.util.Log.w("3decker-NX", "Switch 1 profile: " + e); return null; }
    }

    /** Which versions that profile is made for, as a sentence; "" when it says none */
    static String switch1Versions(Context c, String versions) { return versions == null || versions.isEmpty() ? "" : t(c, "Its profile there is for version " + versions + "."); }

    /** Say a play session's driver to {@link #played}, for the card's own ID too when a Switch 2 Edition plays from it (application: Pack.application, "" for any other
     *  game; the card reports by it); whatever happens there, the game starts */
    static void played(Context c, String titleId, String application) {
        BiConsumer<Context, String[]> p = played;
        if (p == null || titleId == null) return;
        try {
            GpuDriver.Info i = GpuDriver.selected(c, titleId);
            String driver = i == null ? null : i.label();
            p.accept(c, new String[] {titleId, driver});
            if (application != null && !application.isEmpty() && !application.equals(titleId)) p.accept(c, new String[] {application, driver});
        } catch (RuntimeException e) { android.util.Log.w("3decker-NX", "drivers tried: " + e); }
    }

    /** go through {@link #prepare}, at once when the app gave none. titleId: the game, null when it is not known yet */
    static void prepare(android.app.Activity a, String titleId, Runnable go) {
        BiConsumer<android.app.Activity, Object[]> p = prepare;
        if (p == null) { go.run(); return; }
        p.accept(a, new Object[] {(titleId == null ? GpuDriver.selected(a) : GpuDriver.selected(a, titleId)) != null, go});
    }

    /** The lines of the TV or monitor connected now, 0 for none */
    static int tvLines(Context c) {
        Function<Context, android.view.Display> f = tv;
        if (f == null) return 0;
        try {
            android.view.Display d = f.apply(c);
            return d == null ? 0 : Math.min(d.getMode().getPhysicalWidth(), d.getMode().getPhysicalHeight());
        } catch (RuntimeException e) { return 0; }
    }

    /** text, or s as it is when the app gave none (Asterwake's own build) */
    static String t(Context c, String s) {
        BiFunction<Context, String, String> f = text;
        if (f == null || s == null || s.isEmpty()) return s;
        try { String r = f.apply(c, s); return r == null || r.equals(s) ? s : Tx.keep(r, s); } catch (RuntimeException e) { return s; }
    }
}
