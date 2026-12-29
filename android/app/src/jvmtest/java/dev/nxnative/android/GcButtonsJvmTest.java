package dev.nxnative.android;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;

/**
 * GcButtons: the touch buttons of GameCube and Wii games on a foldable's two screens (a Galaxy Z Fold 6's), first as Dolphin leaves them, then cured; and that a set the
 * player made is kept. Prints "ok"
 */
public final class GcButtonsJvmTest {
    private static final GcButtons.Screen OPEN = new GcButtons.Screen(1856, 2160), CLOSED = new GcButtons.Screen(968, 2376);
    // What Dolphin shows together (InputOverlay.kt): each button's name in its file and its size, in shares of the window's short side
    private static final String[] SHOWN = {
        "0 .2 1 .125 2 .075 3 .175 4 .175 5 .225 6 .2375 10 .275 15 .275 20 .225 21 .225",                                              // GameCube
        "100 .125 101 .2 102 .0625 103 .0625 104 .0625 105 .0875 106 .0875 107 .2125 200 .125 201 .2 202 .275",                         // Wii Remote and Nunchuk
        "100 .125 101 .2 102 .0625 103 .0625 104 .0625 105 .0875 106 .0875 107_O .275",                                                 // Wii Remote
        "100_H .125 101_H .2 102 .0625 103 .0625 104 .0625 105_H .14 106_H .14 107 .275",                                               // held sideways
        "300 .125 301 .125 302 .125 303 .125 304 .0625 305 .0625 306 .0625 307 .25 308 .25 309 .275 313 .275 318 .275 323 .25 324 .25"  // Classic Controller
    };

    private static void check(boolean ok, String what) { if (!ok) throw new AssertionError(what); }

    /** What is wrong in landscape: buttons off the edge, and pairs over each other by more than a share of the smaller one (their pictures have clear corners) */
    private static List<String> wrong(Map<String, Float> at, GcButtons.Screen s, float share) {
        List<String> bad = new ArrayList<>();
        for (String shown : SHOWN) {
            String[] f = shown.split(" ");
            for (int i = 0; i < f.length; i += 2) {
                float x = at.get(f[i] + "-X"), y = at.get(f[i] + "-Y"), a = Float.parseFloat(f[i + 1]) * s.h;
                if (x < -1 || y < -1 || x + a > s.w + 1 || y + a > s.h + 1) bad.add(f[i] + " off");
                for (int j = i + 2; j < f.length; j += 2) {
                    float u = at.get(f[j] + "-X"), v = at.get(f[j] + "-Y"), b = Float.parseFloat(f[j + 1]) * s.h;
                    float w = Math.min(x + a, u + b) - Math.max(x, u), h = Math.min(y + a, v + b) - Math.max(y, v);
                    if (w > 1 && h > 1 && w * h > share * Math.min(a * a, b * b)) bad.add(f[i] + "/" + f[j]);
                }
            }
        }
        return bad;
    }

    /** Dolphin's file after it first opened on a screen */
    private static Map<String, Float> dolphin(GcButtons.Screen s) {
        Map<String, Float> m = new TreeMap<>();
        for (int g = 0; g < GcButtons.GROUPS; g++) for (boolean up : new boolean[] {false, true}) m.putAll(GcButtons.dolphin(g, s, up));
        return m;
    }

    private static GcButtons.Step open(Map<String, Float> now, GcButtons.Screen mark, GcButtons.Screen here) { return GcButtons.open(now, mark, here, new HashMap<>()); }

    public static void main(String[] args) {
        // The fault: one set of pixels for both screens
        check(wrong(dolphin(CLOSED), OPEN, .2f).size() >= 10, "made closed, opened: " + wrong(dolphin(CLOSED), OPEN, .2f));
        check(wrong(dolphin(OPEN), CLOSED, .2f).stream().filter(x -> x.endsWith("off")).count() >= 10, "made open, closed: " + wrong(dolphin(OPEN), CLOSED, .2f));
        check(wrong(dolphin(OPEN), OPEN, .1f).size() >= 10, "and Dolphin's own places do not fit the open screen: " + wrong(dolphin(OPEN), OPEN, .1f));

        // The cure, whichever screen Dolphin first opened on, and when it never did
        for (Map<String, Float> before : List.of(dolphin(CLOSED), dolphin(OPEN), new TreeMap<String, Float>())) {
            GcButtons.Step s = open(before, null, OPEN);
            check(wrong(s.put, OPEN, 0).isEmpty(), "open: " + wrong(s.put, OPEN, 0));
            GcButtons.Step t = GcButtons.open(s.put, OPEN, CLOSED, s.kept);
            check(wrong(t.put, CLOSED, .1f).isEmpty(), "closed: " + wrong(t.put, CLOSED, .1f));
            for (Map.Entry<String, Float> e : dolphin(CLOSED).entrySet()) check(Math.abs(e.getValue() - t.put.get(e.getKey())) < .01f, "closed is Dolphin's own: " + e.getKey());
            check(GcButtons.open(t.put, CLOSED, OPEN, t.kept).put.equals(s.put), "and open again, the same as before");
            check(!GcButtons.open(s.put, OPEN, new GcButtons.Screen(2160, 1840), s.kept).changed, "a bar's height is no other screen");
        }
        for (int w : new int[] {1030, 1076, 1110, 1164, 1200, 1249}) {
            GcButtons.Screen s = new GcButtons.Screen(w * 2, 2000);
            check(wrong(open(new TreeMap<>(), null, s).put, s, 0).isEmpty(), "near-square " + s + ": " + wrong(open(new TreeMap<>(), null, s).put, s, 0));
        }

        // Moved by hand, before this and since: kept for its screen, to the pixel
        for (GcButtons.Screen made : List.of(CLOSED, OPEN)) {
            GcButtons.Screen other = made == OPEN ? CLOSED : OPEN;
            Map<String, Float> mine = dolphin(made);
            mine.put("0-X", 700f); mine.put("0-Y", 300f); mine.put("105_H-X", 41f);
            check(made.same(GcButtons.madeOn(GcButtons.GC, mine)), "one button moved: the others still tell the screen");
            GcButtons.Step s = open(mine, null, other);
            check(wrong(s.put, other, .1f).isEmpty() && s.put.get("0-X") != 700f, "the other screen gets its own");
            GcButtons.Step t = GcButtons.open(s.put, other, made, s.kept);
            check(GcButtons.only(GcButtons.GC, t.put).equals(GcButtons.only(GcButtons.GC, mine)), "back on " + made + ": as the player left it");
            check(t.put.get("105_H-X") == 41f, "the Wii set too");
            GcButtons.Step u = open(mine, null, made);   // the first start after the update, on the screen it was made on
            check(GcButtons.only(GcButtons.GC, u.put).equals(GcButtons.only(GcButtons.GC, mine)), "the update leaves it alone");
            Map<String, Float> later = new TreeMap<>(t.put);
            later.put("15-Y", 5f);
            GcButtons.Step v = GcButtons.open(later, made, other, t.kept);
            check(GcButtons.open(v.put, other, made, v.kept).put.get("15-Y") == 5f, "moved again later: the newest is kept");
        }
        Map<String, Float> all = dolphin(CLOSED);   // every GameCube button moved: nothing tells the screen, so it stays where it is
        for (String k : new ArrayList<>(all.keySet())) if (GcButtons.group(k) == GcButtons.GC) all.put(k, (float) (k.hashCode() & 511));
        check(GcButtons.only(GcButtons.GC, open(all, null, OPEN).put).equals(GcButtons.only(GcButtons.GC, all)), "never thrown away");

        // The phone's resolution changed: the same shape, so the same set in the new pixels
        Map<String, Float> full = open(new TreeMap<>(), null, new GcButtons.Screen(3088, 1440)).put;
        full.put("0-X", 1000f);
        GcButtons.Step half = open(full, new GcButtons.Screen(3088, 1440), new GcButtons.Screen(2316, 1080));
        check(Math.abs(half.put.get("0-X") - 750) < .5f, "scaled: " + half.put.get("0-X"));

        // Reset in Dolphin's menu
        Map<String, Float> now = open(new TreeMap<>(), null, OPEN).put;
        check(GcButtons.afterReset(GcButtons.GC, now) == null, "ours are no reset");
        now.putAll(GcButtons.dolphin(GcButtons.GC, OPEN, false));
        Map<String, Float> ours = GcButtons.afterReset(GcButtons.GC, now);
        check(ours != null && !ours.containsKey("0-Portrait-X"), "reset while open: ours");
        now.putAll(ours);
        check(wrong(now, OPEN, 0).isEmpty() && GcButtons.afterReset(GcButtons.GC, now) == null, "and that ends it");
        check(GcButtons.afterReset(GcButtons.GC, dolphin(CLOSED)) == null, "closed: Dolphin's own stay");

        check(GcButtons.group("700-X") < 0 && GcButtons.group("OverlayInitV3") < 0 && GcButtons.group("107_O-Portrait-Y") == GcButtons.WII, "only Dolphin's places");
        check(GcButtons.parse(GcButtons.text(full)).equals(full) && GcButtons.parse("x;0-X=q;700-X=1").isEmpty(), "kept as text");
        System.out.println("ok");
    }
}
