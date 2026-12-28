package dev.nxnative.android;

/** N3dsLayout on the JVM (dm/tools/tests/test_android_emu_screens.py). Prints "ok" or throws */
public final class N3dsLayoutJvmTest {
    private static void check(N3dsLayout l, int act, int state, String what) { if (l.act != act || l.state != state) throw new AssertionError(what + ": " + l.act + ", " + l.state); }

    public static void main(String[] args) {
        final int N = N3dsLayout.NEVER, O = N3dsLayout.OURS, P = N3dsLayout.PLAYERS, KEEP = N3dsLayout.KEEP;
        check(N3dsLayout.of(N, null, false, false), KEEP, N, "a phone with one screen: nothing, ever");
        check(N3dsLayout.of(N, null, false, true), N3dsLayout.SINGLE, O, "two screens, no layout chosen: the top screen alone");
        check(N3dsLayout.of(O, 1, false, true), KEEP, O, "the next starts leave it");
        check(N3dsLayout.of(O, 1, false, false), N3dsLayout.CLEAR, N, "the second screen is gone: the usual layout, or the touch screen is nowhere");
        check(N3dsLayout.of(O, 1, true, false), N3dsLayout.CLEAR, N, "the same with a game that has its own");
        check(N3dsLayout.of(N, null, true, true), KEEP, N, "a game with its own layout: left, and the next game is looked at");
        for (boolean touch : new boolean[] {false, true}) {
            check(N3dsLayout.of(N, 2, false, touch), KEEP, P, "a layout the player chose before");
            check(N3dsLayout.of(O, 5, false, touch), KEEP, P, "a layout the player chose after ours");
            check(N3dsLayout.of(O, null, false, touch), KEEP, P, "settings the player reset");
            check(N3dsLayout.of(P, null, false, touch), KEEP, P, "and it stays the player's");
            check(N3dsLayout.of(P, 1, false, touch), KEEP, P, "also the top screen alone");
        }
        System.out.println("ok");
    }
}
