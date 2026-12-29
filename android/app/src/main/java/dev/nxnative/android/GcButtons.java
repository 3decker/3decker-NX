package dev.nxnative.android;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * 3DECKER-NX: where the touch buttons of GameCube and Wii games go, one set for each screen of the device. Dolphin (InputOverlay) writes each button's place once, in pixels of the
 * screen it first opened on, and uses it on every other: on a foldable the other screen got buttons off its edge and over each other. Its own places also lie over each other on a
 * near-square screen (GameOrientation.NEAR_SQUARE), whose landscape window is too narrow for them, so that shape has places of its own (TABLE).
 * <p>
 * GcButtonPlaces puts the set of the screen in use in Dolphin's file before the game's screen opens, and keeps the others. A set the player moved buttons in belongs to the screen
 * it was made on, and is never written over. Plain Java, so the rule is tested on the JVM (GcButtonsJvmTest).
 */
final class GcButtons {
    private GcButtons() {}

    /**
     * One line a button: its name in Dolphin's file (NativeLibrary.ButtonType; _H a sideways Wii Remote, _O one without a Nunchuk), then Dolphin's own places in thousandths of the
     * window (res/values/integers.xml): landscape x y, upright x y. Then the near-square landscape window's: the edge it hangs from (L left, C centre, R right) and x from there, y,
     * both in thousandths of the window's short side, by which Dolphin sizes its buttons. No two shown together touch at Dolphin's own size, from 1.03 : 1 on
     */
    private static final String[] TABLE = {
        "0     865 652  638 534  R -259 501",   // BUTTON_A
        "1     785 524  560 648  R -406 524",   // BUTTON_B
        "2     506 818  472 789  C    6 864",   // BUTTON_START
        "3     896 388  795 519  R -195 318",   // BUTTON_X
        "4     784 297  594 463  R -407 316",   // BUTTON_Y
        "5     131 431  357 560  L  254 384",   // BUTTON_Z
        "6     222 629   44 448  L  359 618",   // BUTTON_UP
        "10     17 620  134 687  L   35 622",   // STICK_MAIN
        "15    686 676  622 715  R -426 709",   // STICK_C
        "20     13 330   76 582  L   21 328",   // TRIGGER_L
        "21    845 133  739 629  R -294  83",   // TRIGGER_R
        "100   858 772  769 584  R -273 773",   // WIIMOTE_BUTTON_A
        "100_H 890 734  769 584  R -207 736",   // WIIMOTE_H_BUTTON_A
        "101   850 460  553 621  R -285 457",   // WIIMOTE_BUTTON_B
        "101_H 731 715  553 621  R -433 721",   // WIIMOTE_H_BUTTON_B
        "102   787 578  100 420  R -406 576",   // WIIMOTE_BUTTON_MINUS
        "103   701 630  400 420  R -566 543",   // WIIMOTE_BUTTON_PLUS
        "104   514 854  250 420  R -504 899",   // WIIMOTE_BUTTON_HOME
        "105   778 715  707 742  R -419 713",   // WIIMOTE_BUTTON_1
        "105_H 867 303  707 742  R -254 306",   // WIIMOTE_H_BUTTON_1
        "106   778 864  846 692  R -421 866",   // WIIMOTE_BUTTON_2
        "106_H 925 103  846 692  R -150 105",   // WIIMOTE_H_BUTTON_2
        "107   224 652  260 773  L  314 614",   // WIIMOTE_UP
        "107_O  48 652  260 773  L   91 654",   // WIIMOTE_O_UP
        "110    48 187   68 602  L  314 614",   // WIIMOTE_RIGHT
        "200   681 765  786 455  R -638 836",   // NUNCHUK_BUTTON_C
        "201   850 208  526 483  R -283 209",   // NUNCHUK_BUTTON_Z
        "202    51 681   68 602  L   31 684",   // NUNCHUK_STICK
        "300   860 688  820 481  R -235 683",   // CLASSIC_BUTTON_A
        "301   787 806  763 562  R -368 729",   // CLASSIC_BUTTON_B
        "302   932 523  665 476  R -136 524",   // CLASSIC_BUTTON_X
        "303   823 522  601 552  R -335 524",   // CLASSIC_BUTTON_Y
        "304   420 870  100 420  L  306 865",   // CLASSIC_BUTTON_MINUS
        "305   580 870  400 420  R -298 873",   // CLASSIC_BUTTON_PLUS
        "306   500 834  250 420  R -369 862",   // CLASSIC_BUTTON_HOME
        "307    19 223  301 613  L   39 159",   // CLASSIC_BUTTON_ZL
        "308   897 263  445 734  R -260 264",   // CLASSIC_BUTTON_ZR
        "309   203 680  101 752  L  378 710",   // CLASSIC_DPAD_UP
        "313    23 622   46 533  L   23 676",   // CLASSIC_STICK_LEFT
        "318   636 655  706 671  R -630 427",   // CLASSIC_STICK_RIGHT
        "323   124 429  342 458  L  139 418",   // CLASSIC_TRIGGER_L
        "324   737 311  650 360  R -528 169",   // CLASSIC_TRIGGER_R
    };

    /** The buttons Dolphin's Reset writes together: GameCube, Wii (Remote and Nunchuk), Classic Controller */
    static final int GC = 0, WII = 1, CLASSIC = 2, GROUPS = 3;

    private static final class Button {
        final String name; final int[] land, upright, near; final char edge; final int group;
        Button(String line) {
            String[] f = line.split(" +");
            name = f[0];
            land = new int[] {Integer.parseInt(f[1]), Integer.parseInt(f[2])};
            upright = new int[] {Integer.parseInt(f[3]), Integer.parseInt(f[4])};
            edge = f[5].charAt(0);
            near = new int[] {Integer.parseInt(f[6]), Integer.parseInt(f[7])};
            group = groupOf(name);
        }
    }

    private static final List<Button> BUTTONS = new ArrayList<>();
    static { for (String l : TABLE) BUTTONS.add(new Button(l)); }

    private static final Pattern KEY = Pattern.compile("(\\d{1,3})(_[HO])?(-Portrait)?-[XY]");

    /** The group of a place in Dolphin's file ("0-X", "107_O-Portrait-Y"), -1 for anything else there. The 3DS emulator keeps its own (700 and up) in the same file */
    static int group(String key) {
        Matcher m = KEY.matcher(key);
        return m.matches() && Integer.parseInt(m.group(1)) < 400 ? groupOf(m.group(1)) : -1;
    }

    private static int groupOf(String name) {
        int n = Integer.parseInt(name.replaceAll("_.*", ""));
        return n < 100 ? GC : n < 300 ? WII : CLASSIC;
    }

    /** A screen as its window's long and short side in pixels */
    static final class Screen {
        final int w, h;
        Screen(int a, int b) { w = Math.max(a, b); h = Math.min(a, b); }
        @Override public String toString() { return w + "x" + h; }
        static Screen of(String s) {
            Matcher m = Pattern.compile("(\\d{2,5})x(\\d{2,5})").matcher(s == null ? "" : s);
            return m.matches() ? new Screen(Integer.parseInt(m.group(1)), Integer.parseInt(m.group(2))) : null;
        }
        /** The same one: a window without the camera's cutout or the bars is a little smaller */
        boolean same(Screen o) { return o != null && Math.abs(w - o.w) <= .12 * Math.max(w, o.w) && Math.abs(h - o.h) <= .1 * Math.max(h, o.h); }
        /** The same shape in other pixels: the phone's resolution was changed in its settings */
        boolean shape(Screen o) { return o != null && Math.abs((float) w / h - (float) o.w / o.h) <= .03f * w / h; }
        boolean nearSquare() { return (float) w / h < GameOrientation.NEAR_SQUARE; }
    }

    /** Dolphin's own places of a group on a screen, landscape or upright, as it writes them */
    static Map<String, Float> dolphin(int group, Screen s, boolean upright) {
        Map<String, Float> m = new TreeMap<>();
        for (Button b : BUTTONS) if (b.group == group) {
            int[] at = upright ? b.upright : b.land;
            String key = b.name + (upright ? "-Portrait" : "");
            m.put(key + "-X", (float) at[0] / 1000 * (upright ? s.h : s.w));
            m.put(key + "-Y", (float) at[1] / 1000 * (upright ? s.w : s.h));
        }
        return m;
    }

    /** A group's places on a screen nobody moved a button on yet */
    static Map<String, Float> fresh(int group, Screen s) {
        Map<String, Float> m = dolphin(group, s, true);
        if (!s.nearSquare()) { m.putAll(dolphin(group, s, false)); return m; }
        for (Button b : BUTTONS) if (b.group == group) {
            float from = b.edge == 'L' ? 0 : b.edge == 'R' ? s.w : s.w / 2f;
            m.put(b.name + "-X", from + (float) b.near[0] / 1000 * s.h);
            m.put(b.name + "-Y", (float) b.near[1] / 1000 * s.h);
        }
        return m;
    }

    /** The places of a group, of all in the file */
    static Map<String, Float> only(int group, Map<String, Float> all) {
        Map<String, Float> m = new TreeMap<>();
        for (Map.Entry<String, Float> e : all.entrySet()) if (group(e.getKey()) == group) m.put(e.getKey(), e.getValue());
        return m;
    }

    /** The screen Dolphin wrote a group's places for: the size most of them are its own thousandths of (a moved button is not); null when none is left to tell */
    static Screen madeOn(int group, Map<String, Float> places) {
        float w = side(group, places, true), h = side(group, places, false);
        return w <= 0 || h <= 0 ? null : new Screen(Math.round(w), Math.round(h));
    }

    private static float side(int group, Map<String, Float> places, boolean wide) {
        List<Float> sizes = new ArrayList<>();
        for (Button b : BUTTONS) if (b.group == group) {
            add(sizes, places.get(b.name + (wide ? "-X" : "-Y")), b.land[wide ? 0 : 1]);
            add(sizes, places.get(b.name + "-Portrait" + (wide ? "-Y" : "-X")), b.upright[wide ? 1 : 0]);
        }
        float best = 0;
        int most = 2;   // three that agree
        for (float s : sizes) {
            int n = 0;
            for (float o : sizes) if (Math.abs(o - s) < .5f) n++;
            if (n > most) { most = n; best = s; }
        }
        return best;
    }
    private static void add(List<Float> sizes, Float at, int thousandths) { if (at != null && at > 0) sizes.add(at * 1000 / thousandths); }

    /** The group's landscape places are Dolphin's own for this screen, none moved */
    static boolean untouched(int group, Map<String, Float> places, Screen s) {
        for (Map.Entry<String, Float> e : dolphin(group, s, false).entrySet()) {
            Float at = places.get(e.getKey());
            if (at == null || Math.abs(at - e.getValue()) > 1.01f) return false;   // s is in whole pixels
        }
        return true;
    }

    /** What goes in Dolphin's file, and the sets kept beside it (screen to places) */
    static final class Step {
        final Map<String, Float> put = new TreeMap<>();
        final Map<String, Map<String, Float>> kept = new HashMap<>();
        boolean changed;
    }

    /**
     * The game's screen opens on a screen.
     * @param now  the places in Dolphin's file
     * @param mark the screen they are for, null when only Dolphin wrote there so far
     * @param kept the other screens' sets
     */
    static Step open(Map<String, Float> now, Screen mark, Screen here, Map<String, Map<String, Float>> kept) {
        Step r = new Step();
        for (Map.Entry<String, Map<String, Float>> e : kept.entrySet()) r.kept.put(e.getKey(), new TreeMap<>(e.getValue()));
        for (int g = 0; g < GROUPS; g++) {
            Map<String, Float> mine = only(g, now);
            Screen from = mark != null ? mark : madeOn(g, mine);
            if (mine.isEmpty()) r.put.putAll(fresh(g, here));
            else if (from == null || from.same(here)) {
                r.put.putAll(mine);
                if (mark == null && from != null && here.nearSquare() && untouched(g, mine, from)) r.put.putAll(fresh(g, here));   // Dolphin's own, over each other here
            } else {
                String at = find(r.kept, from);
                Map<String, Float> set = r.kept.computeIfAbsent(at == null ? from.toString() : at, k -> new TreeMap<>());
                set.keySet().removeAll(only(g, set).keySet());
                set.putAll(mine);
                r.put.putAll(back(g, here, r.kept));
            }
        }
        r.changed = !r.put.equals(all(now)) || mark == null || !mark.same(here);
        return r;
    }

    private static Map<String, Float> all(Map<String, Float> now) {
        Map<String, Float> m = new TreeMap<>();
        for (int g = 0; g < GROUPS; g++) m.putAll(only(g, now));
        return m;
    }

    private static String find(Map<String, Map<String, Float>> kept, Screen s) {
        if (kept.containsKey(s.toString())) return s.toString();
        for (String k : kept.keySet()) if (s.same(Screen.of(k))) return k;
        return null;
    }

    /** A group's kept places for this screen, else those of one of its shape in this one's pixels, else fresh ones */
    private static Map<String, Float> back(int group, Screen here, Map<String, Map<String, Float>> kept) {
        String at = find(kept, here);
        Map<String, Float> m = at == null ? new TreeMap<>() : only(group, kept.get(at));
        if (!m.isEmpty()) return m;
        for (Map.Entry<String, Map<String, Float>> e : kept.entrySet()) {
            Screen s = Screen.of(e.getKey());
            Map<String, Float> set = only(group, e.getValue());
            if (set.isEmpty() || !here.shape(s)) continue;
            for (Map.Entry<String, Float> p : set.entrySet()) m.put(p.getKey(), p.getValue() * here.h / s.h);
            return m;
        }
        return fresh(group, here);
    }

    /** Dolphin's menu put its own places back (Reset) on a near-square screen: ours instead; null when that is not what happened */
    static Map<String, Float> afterReset(int group, Map<String, Float> now) {
        Map<String, Float> mine = only(group, now);
        Screen s = madeOn(group, mine);
        if (s == null || !s.nearSquare() || !untouched(group, mine, s)) return null;
        Map<String, Float> m = fresh(group, s);
        m.keySet().removeIf(k -> k.contains("-Portrait"));   // the upright ones were not reset
        return m;
    }

    // ---- A set as one text ----

    static String text(Map<String, Float> places) {
        StringBuilder b = new StringBuilder();
        for (Map.Entry<String, Float> e : new TreeMap<>(places).entrySet()) b.append(b.length() == 0 ? "" : ";").append(e.getKey()).append('=').append(e.getValue());
        return b.toString();
    }

    static Map<String, Float> parse(String text) {
        Map<String, Float> m = new TreeMap<>();
        for (String e : text == null ? new String[0] : text.split(";")) {
            int i = e.indexOf('=');
            try { if (i > 0 && group(e.substring(0, i)) >= 0) m.put(e.substring(0, i), Float.parseFloat(e.substring(i + 1))); }
            catch (NumberFormatException ignored) { /* that button gets no place from here */ }
        }
        return m;
    }
}
