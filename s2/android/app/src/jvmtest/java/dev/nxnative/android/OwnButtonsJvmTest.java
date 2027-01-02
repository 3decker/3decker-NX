package dev.nxnative.android;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

/** OwnButtons on the JVM: what is stored and read back, the room in the host, a macro played once by a tap, which touch is a macro's. Prints "ok" or throws */
public final class OwnButtonsJvmTest {
    private static void check(boolean c, String what) { if (!c) throw new AssertionError(what); }

    private static ControlsDoc.Step step(int hold, int pause, String... p) { ControlsDoc.Step s = new ControlsDoc.Step(Arrays.asList(p)); s.hold = hold; s.pause = pause; return s; }

    public static void main(String[] args) {
        // ---- Nothing stored, or a text that is not ours: no buttons, no error
        for (String t : new String[] {null, "", "x", "{}", "{\"format\":\"peanuts-controls\",\"version\":2}", "{\"format\":\"peanuts-controls\",\"version\":1,\"screens\":{\"20x9\":{\"controls\":[{\"id\":\"extra1\"}]}}}"})
            check(OwnButtons.parse(t, "20x9").isEmpty(), "nothing of " + t);
        List<ControlsDoc.Control> own = new ArrayList<>();
        check(OwnButtons.encode(own, "20x9") == null && OwnButtons.timedBits(own) == 0 && OwnButtons.fits(own), "none: nothing is stored, the host gets what it always got");

        // ---- Several at once, and a macro, kept and read back
        check(OwnButtons.add(own, Arrays.asList("a", "b")) && own.get(0).bits() == 3 && !own.get(0).timed() && ControlsDoc.label(own.get(0)).equals("A+B"), "A and B together, for the host");
        check(own.get(0).x == 0.5f && own.get(0).y == 0.5f, "in the middle");
        check(OwnButtons.add(own, Arrays.asList("x")) && own.get(1).x != 0.5f && !own.get(1).id.equals(own.get(0).id), "the next one beside it");
        check(OwnButtons.setMacro(own, 1, Arrays.asList(step(80, 50, "down"), step(100, 0, "a", "b"))) && own.get(1).timed(), "a macro");
        check(OwnButtons.timedBits(own) == (1L << 15 | 3), "its buttons need controls of their own: " + OwnButtons.timedBits(own));
        own.get(1).size = 1.5f; own.get(1).y = 0.25f;
        String text = OwnButtons.encode(own, "20x9");
        check(OwnButtons.parse(text, "20x9").equals(own), "read back: " + text);
        check(OwnButtons.parse(text, "9x20").isEmpty(), "each screen shape its own");
        String foreign = text.replace("\"extra1\"", "\"zl\"");
        check(OwnButtons.parse(foreign, "20x9").size() == 1, "only added buttons, never one of the layout's");

        // ---- One tap plays it once, to its end
        TimedButtons t = new TimedButtons();
        t.press(1, own.get(1), 1000);
        check(t.tick(1000) == 1L << 15, "the first step at once");
        t.release(1);
        t.press(1, own.get(1), 1010);
        check(t.tick(1080) == 0 && t.tick(1130) == 3 && t.on(1), "then the next, with the finger gone; a second tap meanwhile does not start it again");
        check(t.tick(1230) == 0 && !t.on(1) && t.next() == -1, "and once only");

        // ---- The room: 24 controls with the layout's 15
        own.clear();
        for (int i = 0; i < 9; i++) check(OwnButtons.add(own, Arrays.asList("a", "b")), "button " + i);
        check(!OwnButtons.add(own, Arrays.asList("a")) && own.size() == 9, "no room for a tenth, nothing added");
        check(!OwnButtons.setMacro(own, 0, Arrays.asList(step(80, 0, "a"), step(80, 0, "b"))) && own.get(0).macro == null, "no room for its two, nothing changed");
        check(OwnButtons.setMacro(own, 0, Arrays.asList(step(80, 0, "a"))), "room for one");
        own.clear();
        for (int i = 0; i < OwnButtons.MAX; i++) { check(OwnButtons.add(own, Arrays.asList("a")), "macro " + i); check(OwnButtons.setMacro(own, i, Arrays.asList(step(80, 0, "a"))), "the same button needs room once"); }
        check(!OwnButtons.add(own, Arrays.asList("a")), "at most " + OwnButtons.MAX);
        List<ControlsDoc.Control> many = new ArrayList<>();
        for (int i = 1; i <= 15; i++) { ControlsDoc.Control c = ControlsDoc.control("extra" + i, 0.5f, 0.5f); c.presses = new ArrayList<>(Arrays.asList("a")); many.add(c); }
        check(OwnButtons.parse(OwnButtons.encode(many, "20x9"), "20x9").size() == 9, "a stored layout with too many: what fits");

        // ---- A touch: the host's (button 0, stick 1, D-pad 2) or a macro's (from nHost on)
        int[] kind = {0, 1, 0};
        float[] cx = {100, 300, 180}, cy = {100, 100, 100}, r = {50, 50, 50};
        check(OwnButtons.hit(3, 2, kind, cx, cy, r, 200, 100) == 2, "on the macro");
        check(OwnButtons.hit(3, 2, kind, cx, cy, r, 110, 100) == -1 && OwnButtons.hit(3, 2, kind, cx, cy, r, 138, 100) == -1, "on the host's, also where both reach and it is nearer");
        check(OwnButtons.hit(3, 2, kind, cx, cy, r, 142, 100) == 2, "and the macro where it is nearer");
        check(OwnButtons.hit(3, 2, kind, cx, cy, r, 235, 100) == -1 && OwnButtons.hit(3, 2, kind, cx, cy, r, 180, 400) == -1, "a stick's ring, and nothing at all");
        System.out.println("ok");
    }
}
