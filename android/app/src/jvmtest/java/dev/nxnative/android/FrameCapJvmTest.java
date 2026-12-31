package dev.nxnative.android;

import java.util.Arrays;
import java.util.HashMap;
import java.util.Map;

/**
 * FrameCap's model and Prefs.capModel's one-time move (FrameRateCaps.modelEdits): for every value model 1 could have stored, on every list a game is on now and
 * every list it was written for, what the readers make of it after the move is what they made of it before (test_android_frame_cap.py). The two readers are
 * Prefs.paceCap (the frame limit list: FrameRateCaps.normalize) and Prefs.fpsCap (the fps_target list: FrameRateCaps.targetCap), each for a game's own value
 * and for the main screen's. Prints the lists cut from FrameCap.RATES and the number of cases checked.
 */
public final class FrameCapJvmTest {
    static int cases;
    static void check(boolean ok, String what) { cases++; if (!ok) throw new AssertionError(what); }

    static Profile profile(String fps) {   // the frame rate columns of a NX_PROFILES line (test_android_frame_rate_caps.py's helper)
        String[] c = new String[56]; Arrays.fill(c, ""); c[0] = "0100000000001000"; c[2] = "0";
        for (String kv : fps.split(";")) if (!kv.isEmpty()) c[Integer.parseInt(kv.substring(0, kv.indexOf('=')))] = kv.substring(kv.indexOf('=') + 1);
        return Profile.parse(String.join("\t", c)).get(0);
    }

    static final int[] LEGACY = {-5, -3, -2, -1, 0, 15, 20, 30, 40, 45, 60, 90, 120, 144};
    static final String DEFAULT = "default";

    /** Model 1's frame limit reader of a game's own value (after its first read moved it: migrateSaved) */
    static String oldGame(Profile p, String marker, int stored) {
        FrameRateCaps.Saved s = FrameRateCaps.migrateSaved(p, marker, stored);
        Integer now = s == null ? Integer.valueOf(stored) : s.cap;
        if (now == null) return DEFAULT;
        return FrameRateCaps.limited(p) ? "limit " + FrameRateCaps.normalize(now, FrameRateCaps.paceMax(p)) : "target " + target(now);
    }
    static String newGame(Profile p, String marker, int stored) {
        Integer v = FrameRateCaps.toModel(p, marker, stored);
        if (v == null) return DEFAULT;
        if (FrameRateCaps.limited(p)) { Integer l = FrameCap.toLimit(v); return l == null ? DEFAULT : "limit " + FrameRateCaps.normalize(l, FrameRateCaps.paceMax(p)); }
        return "target " + target(FrameCap.toTarget(v));
    }
    /** The fps_target reader: what GameActivity passes (a value under 0 passes no DM_FPS_TARGET: one outcome) on two offered lists */
    static String target(int v) {
        int a = FrameRateCaps.targetCap(v, new int[] {0, 60, 30, 20, 15}), b = FrameRateCaps.targetCap(v, new int[] {0, 60, 45, 40, 30});
        return (a < 0 ? "none" : String.valueOf(a)) + "/" + (b < 0 ? "none" : String.valueOf(b));
    }
    /** Prefs.capOf (Android class), as the main screen's value is read for a fps_target game */
    static int capOf(int v) {
        if (v <= 0) return v;
        int best = 0;
        for (int k : FrameCap.targetBase()) if (k > 0 && k <= v && k > best) best = k;
        return best;
    }

    public static void main(String[] a) {
        Map<String, Profile> games = new HashMap<>();
        games.put("plain", profile("41=60"));                    // fps_target list
        games.put("target30", profile("41=30"));                 // fps_target list, its profile's own 30
        games.put("trails1", profile("17=1"));                   // frame limit list now, fps_target list before 0.1.8 (legacyLimited)
        games.put("ycw", profile("17=1;35=20,30,45,60"));
        games.put("dave", profile("17=1;31=120"));               // frame limit list before and now, up to 120
        games.put("limit", profile("15=60;31=120"));             // fps_limit
        games.put("paced", profile("13=1"));                     // decoupled
        games.put("max30", profile("15=30;31=30"));              // fps_limit_max 30
        games.put("unknown", null);                              // a title the app has no profile for

        // a game's own value: every legacy value, every marker, every game
        for (Map.Entry<String, Profile> g : games.entrySet())
            for (String marker : new String[] {null, "limit", "target"})
                for (int v : LEGACY) {
                    String o = oldGame(g.getValue(), marker, v), n = newGame(g.getValue(), marker, v);
                    check(o.equals(n), g.getKey() + " marker " + marker + " stored " + v + ": before " + o + ", after " + n);
                }

        // the main screen's value: both readers
        for (Profile p : games.values()) {
            int max = FrameRateCaps.paceMax(p);
            for (int v : LEGACY) {
                int s = FrameCap.legacyGlobal(v);
                int oldLimit = FrameRateCaps.normalize(v, max), newLimit = FrameRateCaps.normalize(FrameCap.toLimitGlobal(s), max);
                // the one change: a stored -2, which no screen and no adb command ever wrote for every game, was Game owned on the frame limit list; it is Default now (60, or 30 where 30 is the most)
                if (v == -2) check(oldLimit == FrameCap.OWN && newLimit == FrameRateCaps.normalize(-1, max), "main screen -2 on the frame limit list");
                else check(oldLimit == newLimit, "main screen " + v + " on the frame limit list (max " + max + "): before " + oldLimit + ", after " + newLimit);
                int oldTarget = FrameRateCaps.targetDefault(p, capOf(v)), newTarget = FrameRateCaps.targetDefault(p, capOf(FrameCap.toTarget(s)));
                check(target(oldTarget).equals(target(newTarget)), "main screen " + v + " on the fps_target list: before " + oldTarget + ", after " + newTarget);
            }
        }

        // the main screen's one reader and one default (FrameCap.globalLimit / globalTarget, GLOBAL_DEFAULT): never set reads as model 2's two readers did
        // (Prefs.paceCap's -1 on the frame limit list, Prefs.fpsCap's 60 on the fps_target list), and a stored value as it did, on every maximum
        for (int max : new int[] {0, 20, 30, 45, 60, 90, 120, 144}) {
            check(FrameRateCaps.normalize(FrameCap.globalLimit(null), max) == FrameRateCaps.normalize(-1, max), "never set on the frame limit list, max " + max);
            for (int s : LEGACY) check(FrameCap.globalLimit(s) == FrameCap.toLimitGlobal(s), "stored " + s + " on the frame limit list");
        }
        for (int v : new int[]{0, 45, 90, 120}) check(FrameRateCaps.limitAbove(v, 40), "limit " + v + " leaves room for the 40 fps step");
        for (int v : new int[]{40, 30, 20, FrameRateCaps.GAME_OWNED}) check(!FrameRateCaps.limitAbove(v, 40), "limit " + v + " does not");
        check(capOf(FrameCap.globalTarget(null)) == 60, "never set on the fps_target list: 60");
        for (int s : LEGACY) check(FrameCap.globalTarget(s) == FrameCap.toTarget(s), "stored " + s + " on the fps_target list");
        for (Profile p : games.values()) check(FrameRateCaps.targetDefault(p, null) == (p != null && p.fpsTarget > 0 ? -1 : FrameCap.GLOBAL_DEFAULT), "never set: the profile's target, else the default");

        // what the menus write now reads back as it was picked, on both lists
        for (int v : FrameCap.limitMenu()) check(FrameCap.toLimit(FrameCap.store(v, true)) == v, "limit pick " + v);
        for (int v : FrameCap.targetMenu()) check(FrameCap.toTarget(FrameCap.store(v, false)) == v, "target pick " + v);
        check(FrameCap.toTarget(FrameCap.store(-1, false)) == -1, "target Default");
        for (int v : FrameCap.globalMenu()) check(FrameCap.toTarget(FrameCap.store(v, false)) == v, "main screen pick " + v);
        // a value keeps its meaning when its game moves list: Game owned stays Game owned, 60 stays 60, 30 stays 30
        check(FrameCap.toTarget(FrameCap.store(FrameCap.OWN, true)) == 0 && FrameCap.toLimit(FrameCap.store(0, false)) == FrameCap.OWN, "Game owned across lists");
        check(FrameCap.toTarget(FrameCap.store(0, true)) == 60 && FrameCap.toLimit(FrameCap.store(60, false)) == 0, "60 across lists");
        check(FrameCap.toLimit(FrameCap.store(-1, false)) == null, "a fps_target Default is none of its own on the frame limit list");

        // the move over a whole file, then again: nothing more
        Map<String, Object> file = new HashMap<>();
        file.put("fps_cap", 0);                                  // Settings: The game's own
        file.put("fps_cap@AAAAAAAAAAAAAAAA", 0); file.put("fps_cap_list@AAAAAAAAAAAAAAAA", "limit");   // dave's 60 fps
        file.put("fps_cap@BBBBBBBBBBBBBBBB", 0);                 // plain's Game owned (no marker)
        file.put("fps_cap@CCCCCCCCCCCCCCCC", -1); file.put("fps_cap_list@CCCCCCCCCCCCCCCC", "target");   // ycw's Default from the fps_target list: removed
        file.put("fps_cap_list@DDDDDDDDDDDDDDDD", "target");    // a marker alone
        file.put("fps_cap@EEEEEEEEEEEEEEEE", 30);               // a game with no profile
        file.put("hold60@AAAAAAAAAAAAAAAA", true);
        Map<String, Profile> ids = new HashMap<>();
        ids.put("AAAAAAAAAAAAAAAA", games.get("dave")); ids.put("BBBBBBBBBBBBBBBB", games.get("plain")); ids.put("CCCCCCCCCCCCCCCC", games.get("ycw"));
        ids.put("DDDDDDDDDDDDDDDD", games.get("plain"));
        Map<String, Integer> edits = FrameRateCaps.modelEdits(file, ids::get);
        System.out.println("edits\t" + edits);
        for (Map.Entry<String, Integer> e : edits.entrySet()) { if (e.getValue() == null) file.remove(e.getKey()); else file.put(e.getKey(), e.getValue()); }
        check(FrameRateCaps.modelEdits(file, ids::get).isEmpty(), "a second move changes nothing");
        System.out.println("file\t" + new java.util.TreeMap<>(file));

        // 3DECKER-NX: a limit the running game goes over because the host holds none of its rates is said (FIFA 23, reports #4669 and #6590); nothing else is
        check(FrameRateCaps.limitIgnored(false, false, 30, 0, 60) && FrameRateCaps.limitIgnored(false, false, 20, 0, 30), "a limit that does nothing");
        check(!FrameRateCaps.limitIgnored(false, false, 30, 0, 30) && !FrameRateCaps.limitIgnored(false, false, 30, 0, 0), "a game within the limit, or not presenting yet");
        check(!FrameRateCaps.limitIgnored(false, false, 60, 0, 60) && !FrameRateCaps.limitIgnored(false, false, 0, 0, 60) && !FrameRateCaps.limitIgnored(false, false, -1, 0, 60), "no limit under 60 set");
        check(!FrameRateCaps.limitIgnored(false, false, 30, 4, 60) && !FrameRateCaps.limitIgnored(true, false, 30, 0, 60) && !FrameRateCaps.limitIgnored(false, true, 30, 0, 60), "a game the host limits");

        System.out.println("targetBase\t" + Arrays.toString(FrameCap.targetBase()));
        System.out.println("paceBase\t" + Arrays.toString(FrameCap.paceBase()));
        System.out.println("targetMenu\t" + Arrays.toString(FrameCap.targetMenu()));
        System.out.println("limitMenu\t" + Arrays.toString(FrameCap.limitMenu()));
        System.out.println("globalMenu\t" + Arrays.toString(FrameCap.globalMenu()));
        System.out.println("rates\t" + Arrays.toString(FrameRateCaps.rates(120)) + " " + Arrays.toString(FrameRateCaps.rates(90)) + " " + Arrays.toString(FrameRateCaps.rates(60))
                + " " + Arrays.toString(FrameRateCaps.rates(30)) + " " + Arrays.toString(FrameRateCaps.rates(0)));
        System.out.println("capsWords\t" + Arrays.toString(FrameCap.words(FrameCap.targetBase(), "own")));
        System.out.println("paceWords\t" + Arrays.toString(FrameCap.words(FrameCap.paceBase(), "60")));
        System.out.println("cases\t" + cases);
    }
}
