package dev.nxnative.android;

/** MotionFixed on the JVM (dm/tools/tests/test_motion_fixed.py): who is asked about Invert motion. Prints "ok" or throws */
public final class MotionFixedJvmTest {
    private static void is(boolean want, String what, boolean got) { if (want != got) throw new AssertionError(what); }

    public static void main(String[] args) {
        for (int pad : new int[] {PadFrame.SONY, PadFrame.NINTENDO}) {
            is(true, "an inversion made up for this controller", MotionFixed.asks("gx,ay", false, false, pad, 2));
            is(true, "also one that only tilts", MotionFixed.asks("ax", false, false, pad, 1));
            is(false, "nothing inverted", MotionFixed.asks("", false, false, pad, 2));
            is(false, "asked once", MotionFixed.asks("gx", true, false, pad, 2));
            is(false, "the player's own axes stay as they were", MotionFixed.asks("gx", false, true, pad, 2));
            is(false, "a controller without motion", MotionFixed.asks("gx", false, false, pad, 0));
        }
        is(false, "another maker's axes did not change", MotionFixed.asks("gx", false, false, 0x2dc8, 2));
        System.out.println("ok");
    }
}
