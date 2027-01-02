package dev.nxnative.android;

/** Frame limits for profiles checked with higher presentation targets. */
final class FrameRateCaps {
    static final int GAME_OWNED = -2;
    private FrameRateCaps() {}

    static int[] menu() { return FrameCap.limitMenu(); }   // 3DECKER-NX: cut from FrameCap.RATES, the one list
    static boolean contains(int[] values, int value) { for (int v : values) if (v == value) return true; return false; }

    static int[] rates(int maximum) {
        // 3DECKER-NX: the frame limit menu (FrameCap.limitMenu) up to the profile's maximum: 120, 90, else 60; fps_limit_max 30 keeps 30 and 20 only, a game that
        // only runs right at 30 (Life is Strange Remastered, Lollipop Chainsaw RePOP)
        int top = maximum >= 120 ? 120 : maximum >= 90 ? 90 : maximum > 0 && maximum <= 30 ? 30 : 60;
        int[] all = menu();
        int n = 0;
        for (int v : all) if (keep(v, top)) n++;
        int[] out = new int[n]; int i = 0;
        for (int v : all) if (keep(v, top)) out[i++] = v;
        return out;
    }
    private static boolean keep(int v, int top) { return v == GAME_OWNED || (v == 0 ? 60 : v) <= top; }

    static int[] rates(int maximum, int minimum) {
        int[] all = rates(maximum);
        if (minimum <= 20) return all;
        int count = 0;
        for (int v : all) if (v <= 0 || v >= minimum) count++;
        int[] allowed = new int[count]; int i = 0;
        for (int v : all) if (v <= 0 || v >= minimum) allowed[i++] = v;
        return allowed;
    }

    // Saved value 0 still means 60 fps; higher limits use their actual rate.
    static int normalize(int value, int maximum) {
        if (value == GAME_OWNED) return GAME_OWNED;
        if (maximum >= 120 && value >= 120) return 120;
        if (maximum >= 90 && value >= 90) return 90;
        if (maximum > 0 && maximum <= 30) return value >= 30 || value <= 0 ? 30 : 20;   // 3DECKER-NX: never above a 30 maximum
        return value <= 0 || value >= 60 ? 0 : value >= 45 ? 45 : value >= 40 ? 40 : value >= 30 ? 30 : 20;
    }

    /** 3DECKER-NX: whether a saved frame limit starts the game's own code (Profile.fpsOwned); without a profile Game owned alone */
    static boolean owned(Profile p, int saved) { return p == null ? saved == GAME_OWNED : p.fpsOwned(saved); }
    /** 3DECKER-NX: said beside every cap that is not the game's own rate in a game whose code plan for such caps may close it (fps_own_rate with may_close), null for every other game and cap */
    static final String MAY_CLOSE = "In this game it may close during fights. If it does, choose the game's own rate.";
    static String mayClose(Profile p, int saved) { return p != null && p.mayClose && !p.fpsOwned(saved) ? MAY_CLOSE : null; }

    /** 3DECKER-NX: whether a saved frame limit runs above fps (saved 0 is 60; GAME_OWNED is no limit of ours) */
    static boolean limitAbove(int saved, int fps) { return saved != GAME_OWNED && (saved <= 0 ? 60 : saved) > fps; }

    // PEANUTS begin: which caps a game offers, from its profile alone (Prefs, GameSettings, SidePanel, the stats page and adb all ask here; fps cap audit 2026-11-24)

    /** The frame limit list (the host's limiter, DM_FPS_LIMIT): paced games, a profile's fps_limit, and opt-in present pacing (fps_limit_present with no fps_limit) */
    static boolean limited(Profile p) { return p != null && (p.decoupled || p.fpsLimit > 0 || p.optInPresentRate() || p.ownedByDefault); }   // PEANUTS: fps_owned_default too, as a safety net (its Game owned default is a frame limit list choice; Hogwarts Legacy and Kirby are on the list through fps_limit_present and fps_limit)
    /** Which list a game was on before 0.1.8, when opt-in present pacing also needed fps_limit_max above 60: the list a saved cap with no list marker was written for (Prefs.capModel, through toModel) */
    static boolean legacyLimited(Profile p) { return p != null && (p.decoupled || p.fpsLimit > 0 || p.presentOnly && p.fpsLimit == 0 && p.fpsLimitMax > 60 && !p.decoupled); }
    /** A framework of whole steps a frame that Hold 60 fps keeps at one (fps_steps, or a frame step without an elapsed clock) */
    static boolean steps(Profile p) { return p != null && p.steps && !p.elapsedFrameStep && !p.fpsLocker.contains(",time_ratio_f32,") && !p.fpsLockerPlan.contains(",clock,-,1"); }
    /** The games that started Game owned until the player picked a rate before 0.1.8's release (opt-in present pacing, fps_owned_default): they start at defaultLimit
     *  now, and Game owned stays a choice (the owner's call for 0.1.8, 2026-11-24) */
    static boolean ownedBefore(Profile p) { return p != null && (p.optInPresentRate() || p.ownedByDefault); }
    /** Such a game's frame limit with no pick of the player's (a stored value): 60 fps (0) when its caps have it, else 30, else Game owned. 60 is on every display */
    static int defaultLimit(Profile p) {
        int[] caps = paceCaps(p);
        return contains(caps, 0) ? 0 : contains(caps, 30) ? 30 : GAME_OWNED;
    }
    /** The highest frame limit the profile allows: fps_limit_max for a limited game that is not paced, else 60 */
    static int paceMax(Profile p) { return p != null && !p.decoupled && (p.fpsLimit > 0 || p.optInPresentRate()) ? p.fpsLimitMax : 60; }
    /** The frame limits the profile allows (stored values: 0 = 60 fps, GAME_OWNED), whatever the display */
    static int[] paceCaps(Profile p) { return paceCaps(p, null); }
    /** 3DECKER-NX: the same for a pack whose main build is mainBuild (null: not known): a fps_modes rate under 60 only where the profile's FPSLocker rows name that build
     *  (Profile.fpsModesBelow60), so no build gets a cap that runs it slow */
    static int[] paceCaps(Profile p, String mainBuild) {
        if (p != null && !p.fpsModes.isEmpty()) {
            int[] caps = p.fpsModeCaps();
            if (p.fpsModesBelow60(mainBuild)) return caps;
            int n = 0;
            for (int v : caps) if (v <= 0 || v >= 60) n++;
            int[] out = new int[n]; int i = 0;
            for (int v : caps) if (v <= 0 || v >= 60) out[i++] = v;
            return out;
        }
        // PEANUTS: Whole-step games expose only their supported divisors.
        return p != null && (steps(p) || p.fpsLocker.contains(",vsync_u32,") || p.fpsLocker.contains(",vsync_owed_u32,")) ? new int[] {GAME_OWNED, 0, 30, 20} : rates(paceMax(p), p == null ? 20 : p.fpsLimitMin);
    }

    /** The display's highest refresh rate as the menus use it: never below 60 (every display shows 60 and the caps under it) */
    static int screenMax(int displayHz) { return Math.max(60, displayHz); }
    /** The caps a display can show: those above 60 only up to its highest refresh rate (Display.getSupportedModes), the rest as they are */
    static int[] onScreen(int[] caps, int displayHz) {
        int max = screenMax(displayHz), n = 0;
        for (int v : caps) if (v <= 60 || v <= max) n++;
        int[] out = new int[n]; int i = 0;
        for (int v : caps) if (v <= 60 || v <= max) out[i++] = v;
        return out;
    }
    /** The frame limit list's caps a game offers on a display */
    static int[] paceOffered(Profile p, int displayHz) { return onScreen(paceCaps(p), displayHz); }
    /** Whether the profile allows a cap the display cannot show (the menus then say why it is greyed) */
    static boolean hidesAbove(int[] caps, int displayHz) { for (int v : caps) if (v > screenMax(displayHz)) return true; return false; }
    /** Whether a list offers anything above 60 (the "Above 60 fps is experimental" note) */
    static boolean above60(int[] caps) { for (int v : caps) if (v > 60) return true; return false; }
    /** The limit a stored frame limit runs at on a display: a saved 90 or 120 stays saved, the game runs at the display's highest rate (GAME_OWNED and 0 as they are) */
    static int onScreen(int stored, int displayHz) { return stored > 60 && stored > screenMax(displayHz) ? (screenMax(displayHz) > 60 ? screenMax(displayHz) : 0) : stored; }
    /** The frames a second a stored frame limit holds the host's limiter to on a display (DM_FPS_LIMIT, Native.fpsLimitSet): 60 for the stored 0 */
    static int limitRate(int stored, int displayHz) { int v = onScreen(stored, displayHz); return v > 0 ? v : 60; }

    /** The fps_target list in menu order (Game settings, the in-game panel, the stats page): 0 is Game owned there */
    static int[] targetMenu() { return FrameCap.targetMenu(); }   // 3DECKER-NX: cut from FrameCap.RATES
    /** The host's rates mask (nxhost_fps_cap_status, hle_fpslock.c dm_fps_lock_rates): bit 0 15, 1 20, 2 30, 3 40, 4 45, 5 60 */
    static int rateBit(int fps) { return fps == 15 ? 0 : fps == 20 ? 1 : fps == 30 ? 2 : fps == 40 ? 3 : fps == 45 ? 4 : fps == 60 ? 5 : -1; }
    /**
     * The fps_target list's caps a game offers (0 = Game owned, always). hostRates: the rates the host holds (the mask above: its answer while the game runs, else the last
     * run's, else what it will hold by startRates), -1 when that is not known before a run: Game owned alone then, the menus say the others are unknown until the first run
     * (GitHub issue #2238: a cap offered before then could do nothing). 0: none, the game picks its own rate. Nothing above 60 on this list: the host's target takes 15 to
     * 60 only (hle_fpslock.c target_ok). A profile's fps_modes restricts the list as it does the frame limit list (Mega Man 11: 60 only, it steps one frame a 1/60 s; DRAGON
     * BALL: Sparking! ZERO: 30 and 60, 30 only on 2.0.76, paceCaps).
     */
    static int[] targetCaps(Profile p, int hostRates) {
        int[] menu = targetMenu();
        boolean[] on = new boolean[menu.length];
        int n = 0;
        for (int i = 0; i < menu.length; i++) {
            int v = menu[i];
            boolean ok;
            if (v == 0) ok = true;
            else if (v > 60) ok = false;
            else ok = hostRates >= 0 && (hostRates & 1 << rateBit(v)) != 0;
            if (ok && v > 0 && p != null && !p.fpsModes.isEmpty()) ok = ("," + p.fpsModes + ",").contains("," + v + ",");
            if (ok) { on[i] = true; n++; }
        }
        int[] out = new int[n]; int k = 0;
        for (int i = 0; i < menu.length; i++) if (on[i]) out[k++] = menu[i];
        return out;
    }
    /** 3DECKER-NX: said where the player set or looks for a limit (Game settings, the in-game panel, the stats page, a notice) in a game the host holds no rate of */
    static final String NO_LIMIT = "A frame rate limit does nothing in this game: it sets its own frame rate.";
    /**
     * 3DECKER-NX: whether the running game goes faster than the limit the player set because the host holds no rate of it (reports #4669, #6590): a game on the
     * fps_target list (neither limited nor steps), rates 0 while it presents (now > 0), a limit under 60 and a rate clearly above it. A game that runs at or
     * under the limit by itself is told nothing
     */
    static boolean limitIgnored(boolean limited, boolean steps, int cap, int rates, int now) { return !limited && !steps && rates == 0 && cap > 0 && cap < 60 && now > cap + 3; }
    /** 3DECKER-NX: the seventh native status field (input_android.c nxhost_fps_cap_status): a cap of 30 runs this game at full speed. Only the profile's rows for the running build give it (Mortal Kombat 1 and 11);
     *  a host without the field says no */
    static boolean full30(String[] status) { return status.length > 6 && status[6].equals("1"); }
    /**
     * 3DECKER-NX: whether a session asks for the question "Run at a steady 30 fps?" (AfterPlay.offer30): under 50 fps on average, with many drops, its median above 35 (a game already at
     * 30 is not slow). A game that steps 1/60 s a drawn frame and has a 30 fps form (full30) runs in slow motion whenever it draws fewer, so there a phone that stays near 30 is asked too
     */
    static boolean offer30(int avg, int median, boolean choppy, boolean full30) { return avg > 0 && avg < 50 && (full30 || median > 35 && choppy); }
    static final int VSYNC_RATES = 1 | 2 | 4 | 32, ALL_RATES = 63;   // 60, 30, 20 and 15 (divisors of 60); all six
    /** The fps_lock kinds that hold only divisors of 60 (hle_fpslock.c rate_ok: the vsync kinds and ticks_u32); every other kind holds any rate */
    private static final java.util.Set<String> VSYNC_KINDS = new java.util.HashSet<>(java.util.Arrays.asList(
            "vsyncs_i32", "min_vsyncs_i32", "extra_vsyncs_u8", "interval_i32", "interval_mode_u32", "ticks_u32", "nrs_mode_u8", "nrs_online_u8", "nrs_skip_u32", "nrs_state_u32"));
    /**
     * Before a game's first run (no answer from the host yet): the rates the host will hold (the mask above), from what it reads at the start (hle_fpslock.c lock_find,
     * dm_fps_lock_rates). fixups: the header of the pack's main.fixups.tsv (dev.peanuts.mods.MncfMain.header, names upper case), null without a pack. With it: the profile's
     * fps_lock rows of that main's build (BUILD_ID), a target frame rate the rewriter found (FPS_TARGET_PTR: any rate) and Unreal's frame limit or present interval
     * (UE_CVAR: 60, 30, 20 and 15). Without one: all six when every main the app builds has an fps_lock row of a rate kind (fps_rates). -1: not known before a run (none of
     * these: a game that keeps its own rate, or a Frostbite main, which the host finds only in the running game).
     */
    static int startRates(Profile p, java.util.Map<String, String> fixups) {
        if (fixups == null) return p != null && !p.fpsRates.isEmpty() ? ALL_RATES : -1;
        int m = 0;
        String build = fixups.get("BUILD_ID");
        if (p != null && build != null && !p.fpsLocks.isEmpty())
            for (String row : p.fpsLocks.split(";")) {
                String[] f = row.split(",");
                if (f.length > 1 && f[0].equalsIgnoreCase(build)) m |= VSYNC_KINDS.contains(f[1]) ? VSYNC_RATES : ALL_RATES;
            }
        if (fixups.containsKey("FPS_TARGET_PTR")) m |= ALL_RATES;
        // shortcut: Unreal's frame limit variable holds 40 and 45 too (the profile's ue_fps_cvar, which this table lacks), so those come with the first run's answer;
        // carry ue_fps_cvar in the profile table to offer them up front
        for (String k : new String[] {"T.MAXFPS", "PROJECT.FRAMERATELIMIT", "RHI.SYNCINTERVAL", "NVN.SYNCINTERVAL"})
            if (fixups.containsKey("UE_CVAR:" + k)) m |= VSYNC_RATES;
        return m > 0 ? m : -1;
    }
    /** A stored fps_target cap as one the list offers: -1 (Default) and 0 (Game owned) as they are, else the highest offered at or below it, else the lowest offered; a list
     *  of Game owned alone (a game that picks its own rate) leaves it as it is, the menus then show Game owned (Prefs.ownRate) */
    static int targetCap(int stored, int[] offered) {
        if (stored <= 0) return stored;
        int best = 0, low = 0;
        for (int v : offered) { if (v > 0 && v <= stored && v > best) best = v; if (v > 0 && (low == 0 || v < low)) low = v; }
        return best > 0 ? best : low > 0 ? low : stored;
    }
    /** A game's fps_target cap with no choice of its own and no recommended one: the main screen's when the player set one (null: never set), else the profile's own
     *  fps_target (-1: not passed, the host starts at it; EA SPORTS FC 27's 30) when it has one, else the main screen's default of 60 (fps cap audit B3) */
    static int targetDefault(Profile p, Integer mainScreen) { return mainScreen != null ? mainScreen : p != null && p.fpsTarget > 0 ? -1 : 60; }

    /**
     * A saved per-game cap moved between the two lists (their values differ: on the fps_target list -1 is Default, 0 Game owned, else the rate; on the frame limit list
     * GAME_OWNED is Game owned, 0 is 60 fps, else the rate), so the player's choice keeps its meaning. null: remove it (back to the game's default). Same list: as it is.
     */
    static Integer migrate(int stored, boolean wasLimited, boolean nowLimited) {
        if (wasLimited == nowLimited) return stored;
        if (nowLimited) {   // fps_target list -> frame limit list
            if (stored < 0) return null;   // Default: the frame limit list's own default (Game owned for opt-in pacing)
            if (stored == 0) return GAME_OWNED;
            if (stored >= 60) return 0;   // the fps_target list held nothing above 60 (Prefs.capOf)
            return stored >= 45 ? 45 : stored >= 40 ? 40 : stored >= 30 ? 30 : 20;
        }
        // frame limit list -> fps_target list
        if (stored == GAME_OWNED) return 0;
        if (stored == 0 || stored >= 60 || stored < 0) return 60;
        return stored;
    }
    /** PEANUTS: whether a SharedPreferences file's text (null: not read) holds key as the int v (its line: {@code <int name="key" value="v" />}); GameActivity.noteCapPick */
    static boolean savedIn(String xml, String key, int v) {
        String name = key.replace("&", "&amp;").replace("\"", "&quot;");
        return xml != null && java.util.regex.Pattern.compile("<int\\s+name=\"" + java.util.regex.Pattern.quote(name) + "\"\\s+value=\"" + v + "\"\\s*/>").matcher(xml).find();
    }
    /** What model 1's per-game move wrote (FrameRateCaps.toModel reads it): the list marker, and the cap (null: removed) when one is saved */
    static final class Saved {
        final String marker; final Integer cap;
        Saved(String marker, Integer cap) { this.marker = marker; this.cap = cap; }
    }
    /**
     * 3DECKER-NX: a game's cap as model 1 stored it (marker: its fps_cap_list@<title ID>, null for none) in FrameCap's model, for Prefs.capModel's one-time move:
     * first what model 1's reader made of it on the game's list now (migrateSaved, as its first read did), then that list value as stored. null: removed (the
     * game's default, as model 1's move between lists removed a Default)
     */
    static Integer toModel(Profile p, String marker, int stored) {
        Integer now = stored;
        Saved s = migrateSaved(p, marker, stored);
        if (s != null) now = s.cap;
        return now == null ? null : FrameCap.store(now, limited(p));
    }
    /**
     * 3DECKER-NX: Prefs.capModel's one-time move of a launcher file (all: its entries) to FrameCap's model, as edits: key → the int to write, null to remove. The
     * main screen's fps_cap by FrameCap.legacyGlobal, each fps_cap@<title ID> by toModel with its marker (profiles: Profile.of), every marker removed, and
     * fps_cap_model written. Empty when fps_cap_model says it was done: a second run changes nothing
     */
    static java.util.Map<String, Integer> modelEdits(java.util.Map<String, ?> all, java.util.function.Function<String, Profile> profiles) {
        java.util.Map<String, Integer> out = new java.util.TreeMap<>();
        Object done = all.get(FrameCap.MODEL_KEY);
        if (done instanceof Integer && (Integer) done >= FrameCap.MODEL) return out;
        Object g = all.get("fps_cap");
        if (g instanceof Integer) out.put("fps_cap", FrameCap.legacyGlobal((Integer) g));
        for (java.util.Map.Entry<String, ?> en : all.entrySet()) {
            String k = en.getKey();
            if (k.startsWith("fps_cap_list@")) { out.put(k, null); continue; }
            if (!k.startsWith("fps_cap@") || !(en.getValue() instanceof Integer)) continue;
            String id = k.substring("fps_cap@".length());
            Object m = all.get("fps_cap_list@" + id);
            out.put(k, toModel(profiles.apply(id), m instanceof String ? (String) m : null, (Integer) en.getValue()));
        }
        out.put(FrameCap.MODEL_KEY, FrameCap.MODEL);
        return out;
    }
    /** The game's list as its marker names it (Prefs' fps_cap_list@<title ID>) */
    static String list(Profile p) { return limited(p) ? "limit" : "target"; }
    /**
     * Model 1's per-game move (Prefs.capModel takes it through toModel, once for every game): marker is the list the saved cap was written for (null: none yet, written before the marker existed, so for the list of
     * the rule before 0.1.8, legacyLimited), stored the saved cap (null: none). null: nothing to write (the marker already names the game's list, or nothing is saved and
     * no marker needs moving); else the marker to write and, with a saved cap, the cap that keeps its meaning on the game's list now
     */
    static Saved migrateSaved(Profile p, String marker, Integer stored) {
        if (p == null || list(p).equals(marker)) return null;
        if (stored == null) return marker == null ? null : new Saved(list(p), null);
        return new Saved(list(p), migrate(stored, marker != null ? marker.equals("limit") : legacyLimited(p), limited(p)));
    }
    // PEANUTS end
}
