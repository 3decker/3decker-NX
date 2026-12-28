package dev.nxnative.android;

/** SwipeLook on the JVM: dm/tools/tests/test_android_swipe_look.py runs it */
public final class SwipeLookJvmTest {
    static void eq(Object want, Object got) { if (!want.equals(got)) throw new AssertionError("want " + want + ", got " + got); }

    public static void main(String[] a) {
        // left stick, right stick, a button on the right
        int[] kind = {1, 1, 0}, stick = {0, 1, 0};
        float[] cx = {100, 900, 900}, cy = {400, 500, 200}, r = {60, 50, 25};
        eq(1, SwipeLook.pick(3, kind, stick, cx, cy, r, 700, 300, 500));
        eq(-1, SwipeLook.pick(3, kind, stick, cx, cy, r, 300, 300, 500));   // the left half
        eq(-1, SwipeLook.pick(3, kind, stick, cx, cy, r, 910, 210, 500));   // a button
        eq(-1, SwipeLook.pick(3, kind, stick, cx, cy, r, 960, 500, 500));   // the stick itself, within its grab
        eq(-1, SwipeLook.pick(1, kind, stick, cx, cy, r, 700, 300, 500));   // no right stick (hidden by the player)
        eq(SwipeLook.WAIT, SwipeLook.settle(3, 0, 20, false, 8, 400));
        eq(SwipeLook.LOOK, SwipeLook.settle(9, 0, 20, false, 8, 400));
        eq(SwipeLook.TAP, SwipeLook.settle(3, 0, 100, true, 8, 400));
        eq(SwipeLook.NONE, SwipeLook.settle(3, 0, 900, true, 8, 400));
        float[] slow = SwipeLook.tilt(4, 0, 16, 50), fast = SwipeLook.tilt(2, 0, 8, 50), full = SwipeLook.tilt(-300, 0, 16, 50);
        eq(true, Math.abs(slow[0] - fast[0]) < 0.001 && slow[0] > 0.4 && slow[0] < 0.7);
        eq(-1f, full[0]);
        eq(true, SwipeLook.tilt(0, 5, 16, 50)[1] > 0);   // down stays down
        System.out.println("ok");
    }
}
