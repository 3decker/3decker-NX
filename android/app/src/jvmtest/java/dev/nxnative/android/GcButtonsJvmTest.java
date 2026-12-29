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

        // The first opening since 2.0.5, with a Fold's real layout: Dolphin wrote it closed, the player moved all GameCube buttons but X on the open screen (GcButtonsReplay)
        Map<String, Float> real = GcButtonsReplay.like205();
        check(CLOSED.same(GcButtons.madeOn(GcButtons.GC, real)), "the places not moved tell the closed screen, where these were not moved");
        GcButtons.Step first = open(real, null, OPEN);
        for (String k : real.keySet()) if (GcButtons.group(k) == GcButtons.GC && !k.startsWith("3-") && !k.contains("Portrait")) check(first.put.get(k).equals(real.get(k)), "moved, so it stays: " + k);
        check(real.get("3-X") > OPEN.w - 40 && first.put.get("3-X") + .175f * OPEN.h <= OPEN.w, "X was off the edge, and is not now");
        check(wrong(first.put, OPEN, 0).stream().noneMatch(x -> x.matches("(1\\d\\d|2\\d\\d|3\\d\\d).*")), "the Wii ones, not moved, fit the open screen: " + wrong(first.put, OPEN, 0));
        check(first.kept.get("before-1").equals(real) && first.kept.size() == 1, "the whole layout is kept");
        check(!GcButtons.open(first.put, OPEN, OPEN, first.kept).changed, "a second opening changes nothing");
        GcButtons.Step fold = GcButtons.open(first.put, OPEN, CLOSED, first.kept);
        check(wrong(fold.put, CLOSED, .1f).isEmpty(), "closed: START's place is not on that screen, so its own places: " + wrong(fold.put, CLOSED, .1f));
        fold.put.put("1-X", 333f);
        GcButtons.Step unfold = GcButtons.open(fold.put, CLOSED, OPEN, fold.kept);
        check(unfold.put.equals(first.put) && unfold.kept.get("before-1").equals(real), "open again: as before");
        check(GcButtons.open(unfold.put, OPEN, CLOSED, unfold.kept).put.equals(fold.put), "closed again: with the button moved there");
        GcButtons.Step shut = open(real, null, CLOSED);   // the first opening closed instead
        check(wrong(shut.put, CLOSED, .1f).isEmpty() && shut.kept.get("before-1").equals(real), "first closed");
        check(GcButtons.open(shut.put, CLOSED, OPEN, shut.kept).put.equals(first.put), "then open: the moved ones are there");

        // One button of each kind moved to a place both screens have: nothing tells on which, so it stays on both, and all others fit
        for (GcButtons.Screen made : List.of(CLOSED, OPEN)) for (GcButtons.Screen start : List.of(CLOSED, OPEN)) {
            GcButtons.Screen other = start == OPEN ? CLOSED : OPEN;
            Map<String, Float> mine = dolphin(made);
            for (String[] at : new String[][] {{"0-X", "700"}, {"0-Y", "300"}, {"105_H-X", "41"}, {"300-Y", "7"}, {"5-Portrait-X", "3"}, {"202-Portrait-Y", "9"}}) mine.put(at[0], Float.parseFloat(at[1]));
            GcButtons.Step s = open(mine, null, start), t = GcButtons.open(s.put, start, other, s.kept);
            for (Map<String, Float> put : List.of(s.put, t.put)) {
                check(put.get("0-X") == 700 && put.get("0-Y") == 300 && put.get("105_H-X") == 41 && put.get("300-Y") == 7, made + " " + start + ": moved ones stay");
                check(put.get("5-Portrait-X") == 3 && put.get("202-Portrait-Y") == 9, made + " " + start + ": upright too");
                check(put.keySet().equals(mine.keySet()), "every button has a place");
            }
            Map<String, Float> on = made == start ? s.put : t.put, off = made == start ? t.put : s.put;
            check(GcButtons.only(GcButtons.GC, on).equals(GcButtons.only(GcButtons.GC, mine)), "on " + made + " to the pixel");
            check(wrong(off, made == OPEN ? CLOSED : OPEN, .1f).stream().allMatch(x -> x.matches("(.*/)?(0|105_H|300)([/ ].*)?")), "the others fit: " + wrong(off, made == OPEN ? CLOSED : OPEN, .1f));
            check(s.kept.get("before-1").equals(mine) && t.kept.get("before-1").equals(mine), "kept whole");
            Map<String, Float> later = new TreeMap<>(t.put);
            later.put("15-Y", 5f);
            GcButtons.Step v = GcButtons.open(later, other, start, t.kept);
            check(v.put.equals(s.put) && GcButtons.open(v.put, start, other, v.kept).put.equals(later), "moved since: for its screen alone");
        }
        // Moved where only the open screen has a place, or only the closed one
        Map<String, Float> low = dolphin(CLOSED), far = dolphin(OPEN);
        low.put("0-Y", 1500f); far.put("0-X", 2250f); far.put("0-Y", 300f);
        check(open(low, null, CLOSED).put.get("0-Y") < 968 && open(low, null, OPEN).put.get("0-Y") == 1500, "low: the open screen's");
        check(open(far, null, OPEN).put.get("0-X") < 2160 && open(far, null, CLOSED).put.get("0-X") == 2250, "far right: the closed screen's");
        // Reset on the open screen in 2.0.5 wrote its landscape places alone
        Map<String, Float> reset = dolphin(CLOSED);
        reset.putAll(GcButtons.dolphin(GcButtons.GC, OPEN, false));
        for (GcButtons.Screen s : List.of(OPEN, CLOSED)) check(wrong(open(reset, null, s).put, s, .1f).isEmpty(), "reset, " + s + ": " + wrong(open(reset, null, s).put, s, .1f));
        Map<String, Float> again = new TreeMap<>(first.put);
        again.putAll(GcButtons.dolphin(GcButtons.GC, OPEN, false));
        for (Map.Entry<String, Float> e : dolphin(CLOSED).entrySet()) if (e.getKey().contains("Portrait")) again.put(e.getKey(), e.getValue());
        check(GcButtons.afterReset(GcButtons.GC, again) != null, "reset while open, the upright places another screen's");

        // One screen: every place as it was, moved or not, whatever the phone's cutout takes
        GcButtons.Screen one = new GcButtons.Screen(2400, 1080);
        for (boolean moved : new boolean[] {false, true}) {
            Map<String, Float> mine = dolphin(one);
            if (moved) { mine.put("0-X", 2390f); mine.put("0-Y", 1070f); mine.put("10-X", -60f); }
            for (GcButtons.Screen s : List.of(one, new GcButtons.Screen(2280, 1080), new GcButtons.Screen(2400, 1000))) {
                GcButtons.Step t = open(mine, null, s);
                check(t.put.equals(mine) && !GcButtons.open(t.put, s, one, t.kept).changed, "one screen " + s + ", moved " + moved);
            }
        }
        // Only places: sizes, opacity, hidden buttons and the 3DS's are not in what is written
        Map<String, Float> more = new TreeMap<>(real);
        for (String k : List.of("ControlScale", "ControlOpacity", "buttonToggleGc0", "700-X", "0-Scale")) more.put(k, 1f);
        check(open(more, null, OPEN).put.equals(first.put) && open(more, null, OPEN).kept.equals(first.kept), "only places");
        // Dolphin's file lost while ours is there: nothing kept is written over
        GcButtons.Step lost = GcButtons.open(dolphin(OPEN), null, OPEN, unfold.kept);
        check(lost.kept.get("before-1").equals(real) && lost.kept.containsValue(dolphin(OPEN)), "lost: " + lost.kept.keySet());
        GcButtons.Step gone = GcButtons.open(dolphin(OPEN), null, CLOSED, unfold.kept);
        check(gone.kept.containsValue(fold.put), "this screen's kept set too");
        check(GcButtons.open(new TreeMap<>(), null, OPEN, new HashMap<>()).kept.isEmpty(), "a new install keeps nothing");

        // The test app's replay
        check(GcButtonsReplay.before(first.kept).equals("before-1") && GcButtonsReplay.before(Map.of("2376x968", real, "2160x1856", dolphin(OPEN))).equals("2376x968")
            && GcButtonsReplay.before(new HashMap<>()) == null, "the layout from before");
        check(GcButtons.state(real, null, first.kept).equals("mark null; gc made on null / 2376x968, moved 10; wii made on 2376x968 / 2376x968, moved 0; classic made on 2376x968 / 2376x968, moved 0;"
            + " A at 895.0,135.0; kept [before-1]"), GcButtons.state(real, null, first.kept));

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
