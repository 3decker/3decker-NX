package dev.peanuts;

/**
 * Every SharedPreferences file the app keeps or reads (shared_prefs/&lt;name&gt;.xml), in one list, with the classes that open it. These names are on the
 * players' phones: never rename one (a renamed file loses what it held). A new file gets its line here; peanuts/tests/test_prefs_files.py checks that the
 * code opens no file this list lacks and that the list names no file the code no longer opens. The modes stay with their classes: a file the game's or the
 * Prepare process writes too is read again from the disk and written under a lock. 3DECKER-NX: every one of them through SafePrefs
 */
public final class PrefsFiles {
    private PrefsFiles() {}

    // ---- Upstream's launcher (dev.nxnative.android) ----
    /** Prefs.of: the launcher's settings, per game and global (also Hud, HudSettings, ControllersBridge, ctl.Up; GameActivity reads the XML itself) */
    public static final String LAUNCHER = "launcher";
    /** Game: the library's list of games (also FrontendFolder, SetupPage) */
    public static final String GAMES = "games";
    /** GameArt, AllGamesActivity: All consoles' sort, favourites and cover downloads */
    public static final String ALL_GAMES = "all_games";
    /** ConsoleShortcuts, ShortcutLaunch: what each home-screen shortcut of another console's game starts (its place, kept here and never in the shortcut) */
    public static final String CONSOLE_SHORTCUTS = "console_shortcuts";
    /** BundledDrivers: which bundled drivers were installed */
    public static final String BUNDLED_DRIVERS = "bundled_drivers";
    /** DriverFetch: the newest of our own test drivers seen in the download list */
    public static final String OWN_DRIVER = "own_driver";
    /** FollowUp: report follow-ups already shown */
    public static final String FOLLOWUP = "followup";
    /** GameRequestUi: the games asked for with Request this game, so a game is asked for once */
    public static final String GAME_REQUESTS = "tdx_game_requests";
    /** GcPanel (the GameCube and Wii process): the second screen's buttons */
    public static final String GC_SECOND = "tdx_gc_second";
    /** PackCheck: the pack check's stored verdicts */
    public static final String PACKCHECK = "packcheck";
    /** PickedNup: the picked .nup documents */
    public static final String PICKED = "picked";
    /** TouchControls, TouchPage, TouchColors, TouchSkins, EditorBackdrop: the touch controls' layouts and choices */
    public static final String TOUCH_CONTROLS = "touch_controls";
    /** Ondevice, Job (the Prepare process), build.Upstream, BuildLogShare: the build job; left out of Android's backups (res/xml/backup_rules.xml) */
    public static final String ONDEVICE = "ondevice";
    /** PackService (the Prepare process), BuildService: the heat warning's "go on anyway" */
    public static final String PEANUTS_HEAT = "peanuts_heat";

    // ---- The fork's own settings (dev.peanuts) ----
    /** PeanutsPrefs.of: the setup and each game's choices (also CompanionSection, Cracked, LocalStart, OnlineAccount, Popups). MODE_MULTI_PROCESS: the game's process reads it and Cracked writes it there */
    public static final String PEANUTS = "peanuts";
    /** PeanutsPrefs.panel: the in-game menus' own file, which the game's process writes and the launcher too (also SaveGuard, Power, ShaderWatch, MenuFeel, Sounds). MODE_MULTI_PROCESS, commit() */
    public static final String PANEL = "peanuts_panel";
    /** PeanutsPrefs: the second screen beside the game */
    public static final String BESIDE = "peanuts_beside";
    /** AmiiboSwitch */
    public static final String AMIIBO = "peanuts_amiibo";
    /** BuildLogShare, BuildLogUi: the build logs to share */
    public static final String BUILDLOG = "peanuts_buildlog";
    /** CustomTheme */
    public static final String CUSTOM = "peanuts_custom";
    /** DevView */
    public static final String DEVVIEW = "peanuts_devview";
    /** DriverActivity */
    public static final String DRIVERS = "peanuts_drivers";
    /** GameReturn: the game to go back to. MODE_MULTI_PROCESS: Companion.toTv writes it from the game's process */
    public static final String GAME_RETURN = "peanuts_game_return";
    /** OnlineArea */
    public static final String ONLINE = "peanuts_online";
    /** Nextendo: the online choices */
    public static final String ONLINE_CHOICES = "peanuts_online_choices";
    /** NextendoStore: the online files' versions */
    public static final String ONLINE_VERSIONS = "peanuts_online_versions";
    /** PackUpgrade */
    public static final String PACK = "peanuts_pack";
    /** PcWatch: the PC link */
    public static final String PC = "peanuts_pc";
    /** ShaderUpgradeUi */
    public static final String SHADER_UPGRADE = "peanuts_shader_upgrade";
    /** SmallerApp */
    public static final String SMALLER_APP = "peanuts_smaller_app";
    /** Themes: the themes unlocked */
    public static final String UNLOCKS = "peanuts_unlocks";
    /** Updates */
    public static final String UPDATE = "peanuts_update";
    /** UsersPrefs */
    public static final String USERS = "peanuts_users";
    /** PadPrefs: each controller model's setup */
    public static final String CONTROLLERS = "controllers";
    /** Lang: the app's language. MODE_MULTI_PROCESS: every process's start writes it (Lang.syncLocale) */
    public static final String APP_LANGUAGE = "app_language";

    // ---- Written by the other consoles' sides, read here ----
    /** The Switch 2 side's launcher settings (its import renames "launcher"; ConsoleDrivers, PeanutsPrefs write a few keys) */
    public static final String S2_LAUNCHER = "s2_launcher";
    /** The Switch 2 side's games (AllGamesActivity reads them) */
    public static final String S2_GAMES = "s2_games";
    /** The Switch 2 side's play time (AllGamesActivity reads it) */
    public static final String S2_PLAY_TIME = "s2_play_time";
    /** Azahar's own settings (OtherGames reads them) */
    public static final String AZAHAR = "azahar_preferences";
    public static final String N3DS_SCREENS = "tdx_3ds_screens";   // 3DECKER-NX: who chose the 3DS layout on two screens (EmuScreens; the :n3ds process)
    public static final String GC_BUTTONS = "tdx_gc_buttons";   // 3DECKER-NX: GcButtonPlaces (the GameCube and Wii process): the touch buttons' places on the device's other screens
    public static final String GC_PADS = "gc_pads";   // 3DECKER-NX: what GcPads wrote for a connected controller
    public static final String PHONE_ROOM = "phone_room";   // 3DECKER-NX: MainActivity: what the storage check of Play already said for a game
    public static final String PREPARE_STRIP = "prepare_strip";   // 3DECKER-NX: PrepareStrip: the last stop it told the player about
    public static final String PIECES = "pieces";   // 3DECKER-NX: PieceStore: the consoles asked for in the last step, and the installed APKs' SHA-256
}
