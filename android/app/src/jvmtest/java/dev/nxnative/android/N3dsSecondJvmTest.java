package dev.nxnative.android;

/** N3dsSecond on the JVM (dm/tools/tests/test_android_emu_screens.py). Prints "ok" or throws */
public final class N3dsSecondJvmTest {
    private static void check(boolean ok, String what) { if (!ok) throw new AssertionError(what); }

    public static void main(String[] args) {
        N3dsSecond t = new N3dsSecond();
        check(t.looked(true) == N3dsSecond.SHOWN, "Azahar's own window was taken: nothing more to do");
        t.begin();
        for (int i = 1; i < N3dsSecond.TRIES; i++) check(t.looked(false) == N3dsSecond.WAIT, "refused: asked again, " + i);
        check(t.looked(false) == N3dsSecond.GAVE_UP, "not for ever");
        t.begin();
        check(t.looked(false) == N3dsSecond.WAIT && t.asked() == 1, "back from the background: a new count");
        check(t.looked(true) == N3dsSecond.SHOWN, "the page before it went away");

        check(N3dsSecond.wanted(true, true, N3dsLayout.OPPOSITE) && N3dsSecond.wanted(true, true, N3dsLayout.BOTTOM), "Azahar's default, and the lower screen");
        check(!N3dsSecond.wanted(false, true, N3dsLayout.OPPOSITE), "a phone with one screen");
        check(!N3dsSecond.wanted(true, false, N3dsLayout.OPPOSITE), "turned off by the player");
        check(!N3dsSecond.wanted(true, true, 1) && N3dsSecond.opens(true, true, 1), "the top screen below: a window, but no touch screen there");
        check(!N3dsSecond.opens(true, true, 0) && !N3dsSecond.opens(true, false, 4) && !N3dsSecond.opens(false, true, 4), "no window");
        // every outcome has its words
        check(N3dsSecond.quiet(false, true, 4) != null && N3dsSecond.quiet(true, false, 4) != null && N3dsSecond.quiet(true, true, 0) != null, "a line when nothing is asked");
        check(N3dsSecond.quiet(true, true, 4) == null, "the line comes later then");
        check(N3dsSecond.main(N3dsLayout.of(0, null, false, true)).endsWith("alone") && N3dsSecond.main(N3dsLayout.of(1, 1, false, true)).endsWith("alone"), "ours");
        check(N3dsSecond.main(N3dsLayout.of(1, 1, false, false)).endsWith("again"), "given back");
        check(N3dsSecond.main(N3dsLayout.of(0, 2, false, true)).endsWith("chose"), "the player's");
        check(N3dsSecond.main(N3dsLayout.of(0, null, true, true)).startsWith("the main screen's"), "a game with its own");
        System.out.println("ok");
    }
}
