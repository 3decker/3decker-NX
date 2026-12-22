package dev.nxnative.android;

/**
 * 3DECKER-NX: the one frame rate cap model, for what the launcher file stores (fps_cap, the main screen's; fps_cap@<title ID>, a game's own).
 *
 * <p>A stored value has one meaning wherever it is read:
 * <ul>
 * <li>absent: nothing chosen (a game: its recommended cap, else its profile's, else the main screen's; the main screen: 60, or a profile's fps_target)</li>
 * <li>{@link #OWN} (-2): the game's own rate (Game owned)</li>
 * <li>{@link #DEFAULT} (-1): Default, each game's profile default (no cap passed to the host: its fps_target, else its own rate)</li>
 * <li>a rate of {@link #RATES}: that many frames a second</li>
 * </ul>
 * One application rule for the main screen's value: a game on the frame limit list (FrameRateCaps.limited) takes it only as a rate; its Game owned and Default
 * mean 60 fps there, as they always did (Game owned on such a game is its own pick only).
 *
 * <p>Before model 2 the same number meant different things by list: on the fps_target list (and the main screen) -1 Default, 0 Game owned; on the frame limit list
 * -2 Game owned and 0 60 fps, with a per-game marker (fps_cap_list@id) saying which list a value was written for. Prefs.capModel moves every stored value to this
 * model once (MODEL_KEY), keeping what each game ran with (legacyGlobal, FrameRateCaps.toModel).
 *
 * <p>The menus, the host and adb still speak the two list encodings (the frame limit list: GAME_OWNED, 0 = 60, a rate; the fps_target list: -1, 0 = Game owned, a
 * rate): store turns a list value into a stored one, toLimit / toTarget back. Every list the menus offer is cut from RATES here. No Android class here: the JVM
 * tests drive it.
 */
public final class FrameCap {
    private FrameCap() {}

    public static final int OWN = -2, DEFAULT = -1;
    /** The launcher file's int that says which model its fps_cap values are in (absent: the one before 3DECKER-NX's model 2) */
    public static final String MODEL_KEY = "fps_cap_model";
    public static final int MODEL = 2;
    /** Every frame rate a cap can hold, high to low: the one list */
    public static final int[] RATES = {120, 90, 60, 45, 40, 30, 20, 15};

    /** A frame limit list value as stored: GAME_OWNED is OWN, 0 (and any other value under 0) 60 fps, a rate as it is */
    public static int fromLimit(int v) { return v == OWN ? OWN : v <= 0 ? 60 : v; }
    /** A fps_target list (or main screen) value as stored: 0 is OWN, under 0 DEFAULT, a rate as it is */
    public static int fromTarget(int v) { return v == 0 ? OWN : v < 0 ? DEFAULT : v; }
    public static int store(int listValue, boolean limitList) { return limitList ? fromLimit(listValue) : fromTarget(listValue); }

    /** A game's stored value on the frame limit list: OWN is GAME_OWNED, 60 is 0; null for DEFAULT (the game's own default, as if nothing were stored) */
    public static Integer toLimit(int s) { return s == OWN ? Integer.valueOf(OWN) : s == DEFAULT ? null : Integer.valueOf(s == 60 ? 0 : s); }
    /** A stored value on the fps_target list: OWN is 0, DEFAULT (and any other value under 0) -1. A stray 0 reads as 0, the list's own meaning */
    public static int toTarget(int s) { return s == OWN ? 0 : s < 0 ? -1 : s; }
    /** The main screen's stored value for a game on the frame limit list (then FrameRateCaps.normalize): a rate only, Game owned and Default are 60 fps (0) */
    public static int toLimitGlobal(int s) { return s == OWN ? 0 : s < 0 ? -1 : s == 60 ? 0 : s; }

    /** The main screen's fps_cap when the player never set it: 60 fps, for both lists (the one default; absent still means "never set" to targetDefault) */
    public static final int GLOBAL_DEFAULT = 60;
    /** The main screen's stored value (null: never set) on the fps_target list's encoding: GLOBAL_DEFAULT when never set. Prefs.fpsCap's one reader */
    public static int globalTarget(Integer stored) { return toTarget(stored == null ? GLOBAL_DEFAULT : stored); }
    /** The same on the frame limit list (then FrameRateCaps.normalize): GLOBAL_DEFAULT when never set, a rate only. Prefs.paceCap's one reader. Before, a never-set
     *  value was read as -1 here and 60 on the other list; normalize makes -1 and 0 the same limit at every maximum (FrameCapJvmTest checks it) */
    public static int globalLimit(Integer stored) { return toLimitGlobal(stored == null ? GLOBAL_DEFAULT : stored); }

    /** The main screen's value as model 1 stored it (the fps_target list's encoding, MainActivity and adb) in this model */
    public static int legacyGlobal(int v) { return fromTarget(v); }

    // ---- the lists the menus offer, cut from RATES (each in the encoding of its list) ----

    /** The main screen's caps and a fps_target game's base list (Prefs.FPS_CAPS): Game owned (0), then the divisors of 60 */
    public static int[] targetBase() { return cut(true, false, 15, 60, true); }
    /** The frame limit list's base caps (Prefs.PACE_CAPS): 60 (0), 45, 40, 30, 20 */
    public static int[] paceBase() { return cut(false, true, 20, 60, false); }
    /** The fps_target list in menu order (FrameRateCaps.targetMenu): Game owned (0), then every rate */
    public static int[] targetMenu() { return cut(true, false, 15, 120, false); }
    /** The frame limit list's full menu (FrameRateCaps.menu): GAME_OWNED, then every rate from 20 up, 60 as 0 */
    public static int[] limitMenu() { int[] r = cut(false, true, 20, 120, false), out = new int[r.length + 1]; out[0] = OWN; System.arraycopy(r, 0, out, 1, r.length); return out; }
    /** What adb's set fps_cap takes for every game (ctl Settings): Default (-1), then the main screen's caps */
    public static int[] globalMenu() { int[] b = targetBase(), out = new int[b.length + 1]; out[0] = DEFAULT; System.arraycopy(b, 0, out, 1, b.length); return out; }

    /** A list's values in a recommend row's words (Recommend.CAPS, Recommend.PACE: the index is the stored value): 0 as zero ("own" on the fps_target list,
     *  "60" on the frame limit list), a rate as its number */
    public static String[] words(int[] list, String zero) {
        String[] out = new String[list.length];
        for (int i = 0; i < list.length; i++) out[i] = list[i] == 0 ? zero : String.valueOf(list[i]);
        return out;
    }

    private static int[] cut(boolean ownFirst, boolean sixtyAsZero, int min, int max, boolean divisorsOnly) {
        int n = ownFirst ? 1 : 0;
        for (int r : RATES) if (r >= min && r <= max && (!divisorsOnly || 60 % r == 0)) n++;
        int[] out = new int[n]; int i = 0;
        if (ownFirst) out[i++] = 0;
        for (int r : RATES) if (r >= min && r <= max && (!divisorsOnly || 60 % r == 0)) out[i++] = sixtyAsZero && r == 60 ? 0 : r;
        return out;
    }
}
