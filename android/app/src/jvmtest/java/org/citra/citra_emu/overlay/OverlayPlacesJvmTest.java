package org.citra.citra_emu.overlay;

import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;

/** 3DECKER-NX: the 3DS touch buttons' places (OverlayPlaces, in android/3dslib's buttons patch) on a list of screens: each whole, none on another, and the player's own kept */
public final class OverlayPlacesJvmTest {
    private static int n;
    private static void check(boolean ok, String what) { n++; if (!ok) throw new AssertionError(what); }

    static final int COMBO = 10010;
    /** Azahar 2127.1.1's res/values/integers.xml: id, x, y, upright x, y; and the size in short sides (InputOverlay.initializeOverlay*) */
    static final double[][] T = {
            {700, 930, 620, 810, 850, .11}, {701, 870, 720, 710, 905, .11}, {702, 870, 520, 710, 795, .11}, {703, 810, 620, 610, 850, .11}, {709, 15, 470, 10, 730, .22},
            {773, 13, 0, 10, 640, .18}, {707, 13, 110, 210, 640, .18}, {774, 895, 0, 810, 640, .18}, {708, 895, 110, 610, 640, .18}, {718, 740, 770, 800, 720, .1375},
            {713, 100, 670, 80, 850, .275}, {705, 470, 850, 400, 794, .08}, {704, 550, 850, 520, 794, .08}, {706, 510, 850, 460, 840, .08}, {800, 370, 850, 460, 675, .08},
            {801, 630, 850, 453, 720, .10}, {COMBO, 740, 480, 450, 925, .11}};
    /** Off until the player asks for them; L and ZL, R and ZR draw only the middle half of their height, so those of a pair cross by design */
    static boolean off(int id) { return id == 706 || id == 707 || id == 708 || id == 800 || id == 801 || id == COMBO; }
    static boolean shoulder(int id) { return id == 773 || id == 774 || id == 707 || id == 708; }

    static Map<Integer, int[]> defaults(boolean up) { Map<Integer, int[]> m = new HashMap<>(); for (double[] t : T) m.put((int) t[0], new int[] {(int) t[up ? 3 : 1], (int) t[up ? 4 : 2]}); return m; }
    static Map<Integer, int[]> sizes(int w, int h, double scale, boolean all) {
        Map<Integer, int[]> m = new HashMap<>();
        for (double[] t : T) if (all || !off((int) t[0])) { int s = (int) (OverlayPlaces.unit(w, h) * t[5] * scale); m.put((int) t[0], new int[] {s, s}); }
        return m;
    }
    /** What Azahar keeps at its first start on a screen: the places for the two ways of holding it, in pixels */
    static Map<String, Object> first(int w, int h) {
        Map<String, Object> m = new HashMap<>(); int l = Math.max(w, h), s = Math.min(w, h);
        for (double[] t : T) {
            m.put((int) t[0] + "-X", (float) t[1] / 1000 * l); m.put((int) t[0] + "-Y", (float) t[2] / 1000 * s);
            m.put((int) t[0] + "-Portrait-X", (float) t[3] / 1000 * s); m.put((int) t[0] + "-Portrait-Y", (float) t[4] / 1000 * l);
        }
        m.put("OverlayInit", true); m.put("controlScale", 50);
        return m;
    }
    static Map<Integer, int[]> places(Map<String, ?> saved, int w, int h, double scale, boolean all) { return OverlayPlaces.of(saved, h > w, w, h, defaults(h > w), sizes(w, h, scale, all)); }
    static void whole(Map<Integer, int[]> at, int w, int h, double scale, boolean all, String what) {
        Map<Integer, int[]> s = sizes(w, h, scale, all);
        check(at.keySet().equals(s.keySet()), what + ": every button");
        for (int id : at.keySet()) { int[] p = at.get(id), q = s.get(id); check(p[0] >= 0 && p[1] >= 0 && p[0] + q[0] <= w && p[1] + q[1] <= h, what + ": " + id + " at " + p[0] + "," + p[1] + " of " + w + "x" + h); }
    }
    static String crossed(Map<Integer, int[]> at, int w, int h, boolean all) {
        Map<Integer, int[]> s = sizes(w, h, 1, all); StringBuilder b = new StringBuilder(); double u = OverlayPlaces.unit(w, h);
        for (int i : new TreeMap<>(at).keySet()) for (int k : new TreeMap<>(at).keySet()) {
            if (i >= k || shoulder(i) && shoulder(k)) continue;
            double ri = s.get(i)[0] / 2.0, rk = s.get(k)[0] / 2.0, dx = Math.abs(at.get(i)[0] + ri - at.get(k)[0] - rk), dy = Math.abs(at.get(i)[1] + ri - at.get(k)[1] - rk), d = Math.hypot(dx, dy);
            if (shoulder(i) || shoulder(k)) {   // a button drawn 1 wide and half as high against a round one
                double a = shoulder(i) ? ri : rk, c = ri + rk - a;
                if (Math.hypot(Math.max(0, dx - a), Math.max(0, dy - a / 2)) < 0.93 * c) b.append(" " + i + "-" + k);
            } else if (d < 0.93 * (ri + rk)) b.append(String.format(java.util.Locale.ROOT, " %d-%d %.2f", i, k, d / (ri + rk)));
        }
        return b.toString();
    }

    /** Unfolded folds, outer screens, tablets 16:10 and 4:3, phones 16:9 to 21:9, handhelds down to a square */
    static final int[][] SCREENS = {{2160, 1856}, {2064, 1856}, {2208, 1840}, {2268, 2076}, {2280, 968}, {2376, 968}, {2316, 904}, {2092, 1080}, {2048, 1536}, {1600, 1200}, {640, 480}, {2560, 1600},
            {2800, 1752}, {1280, 800}, {2160, 1440}, {1920, 1080}, {1280, 720}, {2340, 1080}, {2400, 1080}, {3120, 1440}, {2520, 1080}, {1240, 1080}, {720, 720}, {1080, 1080}};

    public static void main(String[] args) {
        if (args.length > 0) { print(); return; }
        int[][] both = new int[SCREENS.length * 2][];
        for (int i = 0; i < SCREENS.length; i++) { both[2 * i] = SCREENS[i]; both[2 * i + 1] = new int[] {SCREENS[i][1], SCREENS[i][0]}; }
        // nothing moved, started first on any of them, shown on any other: this screen's places, whole, and the same wherever the first start was
        for (int[] s : both) {
            String want = null;
            for (int[] f : SCREENS) {
                Map<Integer, int[]> at = places(first(f[0], f[1]), s[0], s[1], 1, true);
                String what = "first " + f[0] + "x" + f[1] + ", now " + s[0] + "x" + s[1];
                whole(at, s[0], s[1], 1, true, what);
                StringBuilder b = new StringBuilder(); for (Map.Entry<Integer, int[]> e : new TreeMap<>(at).entrySet()) b.append(e.getKey()).append(' ').append(e.getValue()[0]).append(' ').append(e.getValue()[1]).append(' ');
                if (want == null) want = b.toString();
                check(want.contentEquals(b), what + ": another place than from another first start");
            }
            Map<Integer, int[]> at = places(first(s[0], s[1]), s[0], s[1], 1, false);
            check(crossed(at, s[0], s[1], false).isEmpty(), s[0] + "x" + s[1] + " one button on another:" + crossed(at, s[0], s[1], false));
            for (double z : new double[] {0.5, 1.5, 2.25}) whole(places(first(s[0], s[1]), s[0], s[1], z, true), s[0], s[1], z, true, "size " + z);
        }
        // the fault as it was (Fold 6, first start on the outer screen): R and A of the inner screen were outside
        Map<String, Object> fold = first(2280, 968);
        check((Float) fold.get("700-X") + 204 > 2160 + 150 && (Float) fold.get("774-X") + 334 > 2160 + 100, "the picture's fault");
        // where it was right nothing moves: 16:9 and wider, and upright from there on
        for (int[] s : SCREENS) if (s[0] >= 1.77 * s[1]) for (int up = 0; up < 2; up++) {
            int w = s[up], h = s[1 - up]; if (up == 1 && h < 1.84 * w) continue;
            Map<String, Object> f = first(w, h); Map<Integer, int[]> at = places(f, w, h, 1, true);
            for (int id : at.keySet()) check(at.get(id)[0] == (int) (float) (Float) f.get(id + (up == 1 ? "-Portrait-X" : "-X")) && at.get(id)[1] == (int) (float) (Float) f.get(id + (up == 1 ? "-Portrait-Y" : "-Y")), w + "x" + h + ": " + id + " moved");
        }

        // placed by the player before this (one set for every screen): each stays to the pixel where it is inside, on the same screen and on others
        Map<String, Object> old = first(2280, 968);
        old.put("773-X", 300f); old.put("773-Y", 200f); old.put("718-X", 2100f); old.put("718-Y", 700f);
        Map<Integer, int[]> at = places(old, 2280, 968, 1, false);
        check(at.get(773)[0] == 300 && at.get(773)[1] == 200 && at.get(718)[0] == 2100 && at.get(718)[1] == 700, "where the player put them");
        at = places(old, 2160, 1856, 1, false);
        whole(at, 2160, 1856, 1, false, "the player's, on the inner screen");
        check(at.get(773)[0] == 300 && at.get(773)[1] == 200, "L stays");
        check(at.get(718)[0] == 2160 - sizes(2160, 1856, 1, false).get(718)[0] && at.get(718)[1] == 700, "the C stick only comes inside");
        // one of the four round buttons moved: the four are the player's, and come in together
        old = first(2280, 968); old.put("700-X", 2000f); old.put("700-Y", 300f);
        at = places(old, 2280, 968, 1, false);
        check(at.get(700)[0] == 2000 && at.get(701)[0] == (int) (0.87f * 2280), "the other three as they were");
        at = places(old, 2160, 1856, 1, false); whole(at, 2160, 1856, 1, false, "the four");
        check(Math.abs(at.get(700)[0] - at.get(701)[0] - (2000 - 0.87 * 2280)) <= 1.5, "the four together");
        // every button moved: nothing to compare with, all stay
        old = new HashMap<>(); java.util.Random r = new java.util.Random(7);
        for (double[] t : T) { old.put((int) t[0] + "-X", (float) r.nextInt(2200)); old.put((int) t[0] + "-Y", (float) r.nextInt(900)); }
        at = places(old, 2160, 1856, 1, true); whole(at, 2160, 1856, 1, true, "all moved");
        for (int id : at.keySet()) { int z = sizes(2160, 1856, 1, true).get(id)[0]; float x = (Float) old.get(id + "-X"); if (!diamond(id) && x + z <= 2160) check(at.get(id)[0] == (int) x, "all moved: " + id); }

        // moved from now on: kept for that shape of screen, in place to the pixel; the fold's other screen and the upright places are not touched
        Map<String, Object> now = new LinkedHashMap<>(first(2280, 968)), before = new HashMap<>(now);
        move(now, 700, 1500, 900, 2160, 1856); move(now, 774, 1700, 40, 2160, 1856);
        for (String k : before.keySet()) check(before.get(k).equals(now.get(k)), "nothing saved before changes");
        at = places(now, 2160, 1856, 1, false);
        check(at.get(700)[0] == 1500 && at.get(700)[1] == 900 && at.get(774)[0] == 1700, "moved here");
        check(same(places(now, 2280, 968, 1, false), places(before, 2280, 968, 1, false)) && same(places(now, 1856, 2160, 1, false), places(before, 1856, 2160, 1, false)), "the other screen's are its own");
        // the same screen with a bar less, or in another resolution: still there, and one moved then does not lose the first
        at = places(now, 2100, 1856, 1, false); check(Math.abs(at.get(700)[0] - 1500 * 2100 / 2160) <= 1 && at.get(700)[1] == 900, "a bar");
        move(now, 701, 1000, 1000, 1080, 928);
        at = places(now, 2160, 1856, 1, false); whole(at, 2160, 1856, 1, false, "another resolution"); check(at.get(700)[0] == 1500 && at.get(774)[0] == 1700, "the first are kept");
        for (String k : OverlayPlaces.chosen(now, 2160, 1856)) now.remove(k);
        check(now.equals(before), "Reset clears this screen's");
        // one dragged half outside comes in alone
        move(now, 700, 2100, 900, 2160, 1856); at = places(now, 2160, 1856, 1, false); Map<Integer, int[]> def = places(before, 2160, 1856, 1, false);
        whole(at, 2160, 1856, 1, false, "dragged outside"); check(at.get(701)[1] == def.get(701)[1], "the others stay");
        // what else is in the preferences is no place
        now.put("x@y-X", 1f); now.put("700@0x0-X", 1f); now.put("700@axb-X", 1f); now.put("700-X", "a"); places(now, 2160, 1856, 1, true);
        System.out.println("ok " + n);
    }
    private static boolean diamond(int id) { return id >= 700 && id <= 703; }
    private static boolean same(Map<Integer, int[]> a, Map<Integer, int[]> b) { for (int id : a.keySet()) if (!java.util.Arrays.equals(a.get(id), b.get(id))) return false; return a.size() == b.size(); }
    private static void move(Map<String, Object> saved, int id, int x, int y, int w, int h) { Object[] k = OverlayPlaces.moved(saved, id, x, y, w, h); saved.put(k[0] + "-X", k[1]); saved.put(k[0] + "-Y", k[2]); }
    private static void print() {
        for (int[] s : SCREENS) for (int up = 0; up < 2; up++) { int w = s[up], h = s[1 - up];
            System.out.println(w + "x" + h + " shown:" + crossed(places(first(w, h), w, h, 1, false), w, h, false) + " | all:" + crossed(places(first(w, h), w, h, 1, true), w, h, true)); }
    }
}
