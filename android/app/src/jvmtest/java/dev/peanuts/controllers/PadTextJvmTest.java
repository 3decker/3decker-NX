package dev.peanuts.controllers;

import java.util.Arrays;
import java.util.HashMap;
import java.util.LinkedHashSet;
import java.util.Map;
import java.util.Set;

/** 3DECKER-NX: a controller's own name and what is kept under its other names; then every line PadText makes, one per line, for JoinedLinesJvmTest (peanuts/tests/test_controllers_text.py) */
public final class PadTextJvmTest {
    private static final String PAD = "Wireless Controller", LEFT = "8BitDo Pro 2", RIGHT = "Xbox 360 Pad";
    private static final int V = 0x054c, P = 0x09cc;

    public static void main(String[] a) {
        names();
        kept();
        Set<String> out = new LinkedHashSet<>();
        lines(out);
        for (String s : out) System.out.println(s);
    }

    private static void names() {
        for (String part : new String[] {"", " Touchpad", " Motion Sensors"}) eq(PadText.name(PAD + part), PAD);
        eq(PadText.name("Nintendo Switch Pro Controller IMU"), "Nintendo Switch Pro Controller");
        eq(PadText.name("Touchpad"), "Touchpad");
        eq(PadText.name(" Touchpad"), "Touchpad");
        eq(PadText.name(null), "");
        eq(PadSetup.key(V, P, PAD + " Touchpad"), PadSetup.key(V, P, PAD));
    }

    private static void kept() {
        String old = "setup:054c:09cc:" + PAD + " Touchpad", own = "setup:054c:09cc:" + PAD;
        for (String now : new String[] {PAD, PAD + " Touchpad", PAD + " Motion Sensors"}) {
            Map<String, String> file = new HashMap<>();
            eq(PadSetup.kept(file::get, "setup:", V, P, now), null);
            file.put(old, "before");   // what 2.0.7 and older wrote
            eq(PadSetup.kept(file::get, "setup:", V, P, now), "before");
            eq(PadSetup.kept(file::get, "setup:", V, 0x0ce6, now), null);   // another model
            eq(PadSetup.kept(file::get, "parts:", V, P, now), null);
            file.putAll(PadSetup.keep(file::get, "setup:", V, P, now, "after"));
            eq(file.get(own), "after");
            for (String then : new String[] {PAD, PAD + " Touchpad", PAD + " Motion Sensors"}) eq(PadSetup.kept(file::get, "setup:", V, P, then), "after");
            eq(file.containsKey("setup:054c:09cc:" + PAD + " Motion Sensors"), false);
        }
        Map<String, String> file = new HashMap<>();   // the name alone, older still
        file.put("setup:" + PAD + " Touchpad", "oldest");
        eq(PadSetup.kept(file::get, "setup:", V, P, PAD), "oldest");
        // both kept: the one Android names now, as before
        file.put(old, "touchpad"); file.put(own, "pad");
        eq(PadSetup.kept(file::get, "setup:", V, P, PAD + " Touchpad"), "touchpad");
        eq(PadSetup.kept(file::get, "setup:", V, P, PAD), "pad");
        // a pad sent on by AYN's service, and the same one direct: the last change of either counts for both
        file.clear();
        file.putAll(PadSetup.keep(file::get, "setup:", V, P, PAD, "direct"));
        eq(PadSetup.kept(file::get, "setup:", PadKind.AYN, 1, PAD), "direct");
        file.putAll(PadSetup.keep(file::get, "setup:", PadKind.AYN, 1, PAD, "sent"));
        eq(PadSetup.kept(file::get, "setup:", V, P, PAD), "sent");
        eq(PadSetup.kept(file::get, "setup:", V, 0x05c4, PAD), null);   // not another model of that name
    }

    private static void lines(Set<String> o) {
        boolean[] is = {false, true};
        int[] layouts = {PadSetup.UNKNOWN, PadSetup.NINTENDO, PadSetup.XBOX, PadSetup.PLAYSTATION};
        String[] drawings = {"generic", "thor"};
        o.add(PadText.player(1, null)); o.add(PadText.player(3, PAD)); o.add(PadText.everyGame(2, PAD));
        o.add(PadText.tab(4, null)); o.add(PadText.tab(1, PAD));
        for (int n = 0; n < 8; n++) o.add(PadText.connected(n));
        String[] names = {PAD, LEFT, RIGHT, PAD, LEFT};
        for (int n = 0; n <= names.length; n++) o.add(PadText.summary(Arrays.asList(names).subList(0, n)));
        for (int b : new int[] {-1, 5, 100}) for (int s = 0; s < 3; s++) o.add(PadText.status(b, s));
        for (int l : layouts) for (boolean u : is) { o.add(PadText.layout(l, u)); for (boolean g : is) o.add(PadText.buttons(l, u, g)); }
        for (boolean i : is) o.add(PadText.sticks(0.1f, 0.25f, i));
        String[] parts = {"north", "east", "south", "west", "l", "r", "zl", "zr", "plus", "minus", "ls", "rs", "dup", "ddown", "dleft", "dright", "home"};
        for (int i = 0; i < PadSetup.SWITCH_ROWS.length; i++) {
            String sw = PadSetup.SWITCH_ROWS[i];
            o.add(PadText.button(i));
            o.add(PadText.capture(sw));
            o.add(PadText.pressedBy(sw, true, null, 0, "generic"));
            for (int l : layouts) for (String d : drawings) for (String p : parts) { o.add(PadText.pressedBy(sw, false, p, l, d)); o.add(PadSetup.partName(p, l, d)); }
        }
        for (int l : layouts) for (String d : drawings) { String t = PadText.leave(l, d); o.add(PadText.testHint(t)); o.add(PadText.testHalf(t)); }
        o.add(PadText.setUp(PAD)); o.add(PadText.next(PAD));
        o.add(PadText.found(14, 0)); o.add(PadText.found(1, 13));
        for (int l = 0; l < 3; l++) for (int r = 0; r < 3; r++) o.add(PadText.sticksFound(l, r));
        for (boolean r : is) for (boolean m : is) o.add(PadText.rumbleMotion(r, m));
        for (String n : new String[] {null, PAD}) for (String t : new String[] {null, "Needed", "Optional"}) for (boolean g : is) if (n == null || t == null) o.add(PadText.place(2, n, t, g));
        // the set-up's own lines, in every layout's words
        for (int l = 0; l < 3; l++) for (boolean thor : is) {
            SetupSteps s = new SetupSteps();
            s.thor = thor;
            while (true) {
                o.add(s.prompt());
                for (int g = 0; g < SetupSteps.GROUP_START.length; g++) o.add(s.groupName(g));
                if (s.done()) break;
                if (s.at() == SetupSteps.LAYOUT_STEP) { if (l == 0) s.symbols(); else s.take(l == 1 ? "BUTTON_A" : "BUTTON_B"); }
                else if (s.at() == 0) s.take("BUTTON_A"); else if (s.at() == 1) s.take("BUTTON_B"); else s.skip();
            }
        }
        for (String s : new String[] {"D-pad", "Home", "Layout", "Buttons", "Sticks", "Rumble and motion", "Found", "Skipped", "In games, A is", "The button labelled A", "The bottom one", "The right one, like a Switch"}) o.add(s);
        o.add(PadText.of(1, 19));
        for (String s : new String[] {"A to change it, then press the button you want.", "A button the drawing does not have", "A is at the bottom or on the right. Press the one that says A.", "Rumble to find"}) o.add(s);
        o.remove("");
    }

    private static void eq(Object got, Object want) { if (got == null ? want != null : !got.equals(want)) throw new AssertionError(got + " instead of " + want); }
}
