package dev.nxnative.android;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.Comparator;
import java.util.List;

/**
 * 3DECKER-NX: the one registry of the launcher's per-game settings ("&lt;key&gt;@&lt;title ID&gt;" in the launcher file, Prefs.gameKey) and of the settings adb's set
 * command takes. Each row says the stored type, the order a value is worked out in when the game has none of its own, and who uses the key:
 * <ul>
 * <li>REPORT: the report's settings list (ReportIssue) and Reset to defaults (Prefs.GAME_SETTINGS)</li>
 * <li>RESET: Game settings › Reset to defaults (Prefs.resetGame; the profile's opt_* rows, lp_mode and the Advanced rows are removed beside them)</li>
 * <li>SHARE: a shared settings code (SettingsCode.KEYS) with the type it is read as. Adding a key here makes older apps refuse new codes that carry it</li>
 * <li>rec: the recommendation (Recommend's setting) whose "Use recommended" removes this key (Recommend.prefKeys); dlss narrows the Upscaler's to a DLSS game or not</li>
 * <li>ctl: adb's set key (dev.peanuts.ctl.Settings.KEYS) and its place in that list</li>
 * <li>S2: the Switch 2 side's own Reset list (s2/…/Prefs.GAME_SETTINGS, its own s2_launcher file). That copy is vendored source built apart, so it is not read
 *     from here at run time: test_android_setting_keys.py checks it equals the S2 rows</li>
 * </ul>
 * Rows of scope GLOBAL are settings for every game only (adb's set takes them; no per-game key). No Android class here: the JVM tests drive it.
 */
public final class SettingKeys {
    private SettingKeys() {}

    public static final int REPORT = 1, RESET = 2, SHARE = 4, S2 = 8, S1 = 16;
    /** Where a key lives: GAME a per-game key with a default for every game, GAME_ONLY a per-game key with no global value, GLOBAL one value for every game */
    public static final char GAME = 'g', GAME_ONLY = 'o', GLOBAL = 'G';
    /** Recommend's DLSS narrowing: any game, only a game on the DLSS stand-in, only one that is not */
    public static final int ANY = 0, DLSS = 1, NOT_DLSS = 2;

    public static final class Key {
        public final String key;
        /** i int, b boolean, f float, s string; ? none read (an old key Reset clears) */
        public final char type;
        public final char scope;
        public final int flags;
        /** Who wins when the game has none of its own value, first to last */
        public final String order;
        public final String rec;
        public final int recDlss;
        public final String ctl;
        public final int ctlAt;
        Key(String key, char type, char scope, int flags, String order, String rec, int recDlss, String ctl, int ctlAt) {
            this.key = key; this.type = type; this.scope = scope; this.flags = flags; this.order = order; this.rec = rec; this.recDlss = recDlss; this.ctl = ctl; this.ctlAt = ctlAt;
        }
        public boolean has(int f) { return (flags & f) == f; }
    }

    private static Key k(String key, char type, char scope, int flags, String order) { return new Key(key, type, scope, flags, order, null, ANY, null, 0); }
    private static Key rec(Key b, String rec, int dlss) { return new Key(b.key, b.type, b.scope, b.flags, b.order, rec, dlss, b.ctl, b.ctlAt); }
    private static Key ctl(Key b, String name, int at) { return new Key(b.key, b.type, b.scope, b.flags, b.order, b.rec, b.recDlss, name, at); }

    private static final int RR = S1 | REPORT | RESET, RRS = RR | SHARE, R = S1 | RESET;

    /** The rows, in the order of the report's list, then the rest of Reset's, then the Switch 2 side's own, then adb's global-only keys */
    public static final List<Key> ALL = Collections.unmodifiableList(Arrays.asList(
            rec(k("window", 's', GAME, RR | S2, "own, the recommended Resolution preset, Settings' (when set), the profile's android_window, 1920x1080"), "res_preset", ANY),
            ctl(rec(k("fps_cap", 'i', GAME, RRS | S2, "own, recommended, the profile's fps_limit / fps_target, Settings', 60 (FrameCap's model)"), "fps_cap", ANY), "fps_cap", 4),
            ctl(rec(k("gpu_driver", 's', GAME, RR | S2, "own, recommended, Settings', the phone's own"), "driver", ANY), "gpu_driver", 7),
            k("gpu_ts", 's', GAME_ONLY, RR | S2, "own, none"),
            k("pause_return", 'b', GAME_ONLY, RR | S2, "own, on"),
            ctl(rec(k("ndsr_choice2", 'i', GAME, RRS | S2, "own, recommended (not a DLSS game), Settings', the built-in upscaler"), "upscaler", NOT_DLSS), "upscaler", 3),
            k("ndsr_sharp", 'f', GAME, RRS | S2, "own, Settings', 0.25"),
            rec(k("drs2", 'i', GAME, RRS | S2, "own, recommended, Settings', off"), "drs", ANY),
            k("ram_saver", 'b', GAME_ONLY, RRS | S2, "own, Light mode"),
            k("mem_level", 'i', GAME_ONLY, RRS, "own, Save memory with RAM saver on, Automatic"),   // 3DECKER-NX: MemLevelUi.KEY
            k("works_back", 's', GAME_ONLY, 0, "own, nothing to go back to"),   // 3DECKER-NX: WorksFor.BACK
            k("save_states", 'b', GAME_ONLY, RR, "own, off"),   // 3DECKER-NX: SaveStates
            k("decouple", 'b', GAME_ONLY, RRS | S2, "own, on"),
            ctl(rec(k("hold60", 'b', GAME_ONLY, RRS | S2, "own, recommended, off"), "hold60", ANY), "hold60", 9),
            rec(k("full_vegetation", 'b', GAME_ONLY, RRS | S2, "own, recommended, on"), "vegetation", ANY),
            k("gsr2_clarity", 'i', GAME_ONLY, RRS | S2, "own, DlssTune's default"),
            k("dlss_sharp", 'i', GAME_ONLY, RRS | S2, "own, DlssTune's default"),
            rec(k("dlss_mode", 'i', GAME_ONLY, RRS | S2, "own, recommended (a DLSS game), DlssTune's default"), "upscaler", DLSS),
            rec(k("scene_res", 's', GAME_ONLY, RRS | S2, "own, the Resolution preset's, the game's own palette"), "res_preset", ANY),
            rec(k("res_preset", 's', GAME_ONLY, RRS | S2, "own, recommended, the preset the stored window and scene match"), "res_preset", ANY),
            k("aspect", 's', GAME_ONLY, RR | S2, "own, the game's own"),
            k("cheats", 'b', GAME_ONLY, RR | S2, "own, on when a cheat source is, off"),
            ctl(k("console_mode", 'i', GAME, RRS, "own, Battery saver (handheld), Settings', the game's own mode"), "console_mode", 1),
            ctl(k("res_scale", 'i', GAME, RRS, "own, Settings', Light mode, 1x"), "res_scale", 2),
            k("lsfg", 'b', GAME, RR, "own, Settings' unless Battery saver"),
            k("tu_mode", 's', GAME_ONLY, RR, "own, none"),
            k("res_scale_image", 'b', GAME_ONLY, RR, "own, off"),   // 3DECKER-NX: ResScale.KEY_TRY
            k("battery_saver", 'b', GAME, RR, "battery_mode, own, Settings'"),
            k("battery_mode", 's', GAME_ONLY, R, "own, off"),   // 3DECKER-NX: BatteryMode: Battery on the Performance card, with its Battery saver
            k("own_rate", 'b', GAME_ONLY, R, "measured by the host (a game that picks its own rate)"),
            ctl(k("pin_threads", 'b', GAME, R, "own, Settings', off"), "fast_cores", 8),
            k("cores_saver", 'b', GAME, R, "own (with pin_threads), Settings', off"),   // 3DECKER-NX: Cores.SAVE
            k("rumble", 'b', GAME, R, "own, Settings', on"),
            ctl(k("stretch", 'b', GAME_ONLY, R, "own, Fit"), "display", 11),
            k("zoompct", 'i', GAME_ONLY, R, "own, the old zoom switch (100), 0"),
            k("zoom", 'b', GAME_ONLY, R, "the old Fill switch zoompct replaced"),
            k("picture_size", 'i', GAME_ONLY, R, "own, 100"),
            k("crt_mode", 'i', GAME, R, "own, Settings', off"),
            k("picture_fx", 's', GAME, R | S2, "own, Settings', off"),   // 3DECKER-NX: PictureFx
            k("distant_tex", 'i', GAME, R | S2, "own, Settings', the game's own"),   // 3DECKER-NX: PictureFx
            k("picture_preset", 's', GAME_ONLY, R | S2, "own, off"),   // 3DECKER-NX: PicturePresetUi: the pick and what it changed
            k("heat_mode", 'i', GAME, R | S2, "own, Settings', change nothing"),   // 3DECKER-NX: HeatMode
            k("auto_adjust_found", 's', GAME_ONLY, R, "what Automatic tuning found, nothing"),   // 3DECKER-NX: AutoAdjust.FOUND
            k("fps30", 'b', GAME, R, "own, Settings' (with fps30_all: all games), off"),   // 3DECKER-NX: Fps30
            k("fps30_state", 'i', GAME_ONLY, R, "Fps30Plan: tried, ran, told"),   // 3DECKER-NX
            rec(k("vk_skip_layers", 'b', GAME_ONLY, R, "own, recommended, off"), "skip_layers", ANY),
            rec(k("vk_pso_async", 'b', GAME_ONLY, R, "own, recommended, on"), "pso_async", ANY),
            k("vk_guest_pcache", 'b', GAME_ONLY, R, "own, on"),
            k("vk_instance", 'b', GAME_ONLY, R, "own, off"),
            k("vk_classic_rp", 'b', GAME_ONLY, R, "own, off"),
            k("mali_try", 'b', GAME_ONLY, R, "own, off"),   // 3DECKER-NX: MaliTry
            k("motion_pct", 'i', GAME_ONLY, R, "own, 50"),
            k("motion_invert", 's', GAME_ONLY, R, "own, none"),
            k("tilt_buttons", 'i', GAME_ONLY, R | S2, "own, off"),   // 3DECKER-NX: TiltButtons
            k("pad_map", 's', GAME, R, "own (\"\" = none), Settings', the app's own map"),
            k("lang", 's', GAME, R, "own, Settings' console language"),
            // the Switch 2 side's own (its s2_launcher file)
            k("npu_enabled", 'b', GAME_ONLY, S2, "S2"), k("npu_flow", 'i', GAME_ONLY, S2, "S2"), k("npu_fsr", 'i', GAME_ONLY, S2, "S2"), k("npu_mlfg", 'b', GAME_ONLY, S2, "S2"),
            k("op_mode", 'i', GAME_ONLY, S2, "S2"), k("render_pct", 'i', GAME_ONLY, S2, "S2"), k("gfx_quality", 'i', GAME_ONLY, S2, "S2"),
            k("tv_window", 's', GAME_ONLY, S2, "S2"), k("tv_render_pct", 'i', GAME_ONLY, S2, "S2"), k("tv_gfx_quality", 'i', GAME_ONLY, S2, "S2"),   // the same three while the game follows a TV
            k("fps_locker", 'b', GAME_ONLY, S2, "S2"), k("skip_query_waits", 'b', GAME_ONLY, S2, "S2"), k("gpu_diagnostics", 'b', GAME_ONLY, S2, "S2"),
            k("ram_saver_strong", '?', GAME_ONLY, S2, "S2: an old key, no reader"), k("ram_saver2", 'b', GAME_ONLY, S2, "S2"), k("ram_saver_level", 'i', GAME_ONLY, S2, "S2"),
            k("vk_adpf_span_any", 'b', GAME_ONLY, S2, "S2"), k("screen_scale", 'i', GAME_ONLY, S2, "S2"), k("quiet_lower_screen", 'b', GAME_ONLY, S2, "S2"),
            k("custom_card", 'b', GAME_ONLY, S2, "S2"),
            // adb's keys for every game only
            ctl(k("overlay", 'b', GLOBAL, 0, "Settings', on"), "overlay", 5),
            ctl(k("keep_screen_on", 'b', GLOBAL, 0, "Settings', on"), "keep_screen_on", 6),
            ctl(k("bottom_screen_games", 's', GLOBAL, 0, "in the peanuts file (PeanutsPrefs.bottomScreenInGames, bottomScreenGamesPage)"), "bottom_screen_games", 10),
            ctl(k("menu_layout", 'i', GLOBAL, 0, "in the peanuts file (PeanutsPrefs.menuLayout): the launcher's pick, the menu's own Layout"), "menu_layout", 12)));

    /** The keys of the rows that have every flag of f, in registry order */
    public static String[] keys(int f) { return keys(f, 0); }
    /** ... and none of not */
    public static String[] keys(int f, int not) {
        List<String> out = new ArrayList<>();
        for (Key r : ALL) if (r.has(f) && (r.flags & not) == 0) out.add(r.key);
        return out.toArray(new String[0]);
    }

    /** The keys Use recommended removes for a recommendation setting (Recommend's name); an option's ("option.<ENV>") is its opt_<ENV> */
    public static List<String> recKeys(String setting, boolean dlssGame) {
        if (setting.startsWith("option.")) return Collections.singletonList("opt_" + setting.substring("option.".length()));
        List<String> out = new ArrayList<>();
        for (Key r : ALL)
            if (setting.equals(r.rec) && r.has(S1) && (r.recDlss == ANY || (r.recDlss == DLSS) == dlssGame)) out.add(r.key);
        return out;
    }

    /** adb's set keys in their list's order */
    public static List<String> ctlKeys() {
        List<Key> rows = new ArrayList<>();
        for (Key r : ALL) if (r.ctl != null) rows.add(r);
        rows.sort(Comparator.comparingInt(r -> r.ctlAt));
        List<String> out = new ArrayList<>();
        for (Key r : rows) out.add(r.ctl);
        return Collections.unmodifiableList(out);
    }
}
