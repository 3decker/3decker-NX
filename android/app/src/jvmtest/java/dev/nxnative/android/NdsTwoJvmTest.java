package dev.nxnative.android;

/** NdsTwo on the JVM (dm/tools/tests/test_android_emu_screens.py). Prints "ok" or throws */
public final class NdsTwoJvmTest {
    private static void check(boolean ok, String what) { if (!ok) throw new AssertionError(what); }

    public static void main(String[] args) {
        NdsTwo t = NdsTwo.in(1920, 1080);   // the Thor's upper screen
        check(t.high == 1080 && t.wide == 1440 && t.left == 240 && t.top == 0, "the upper picture fills the height, in the middle");
        t = NdsTwo.in(1080, 1920);
        check(t.high == 810 && t.wide == 1080 && t.left == 0 && t.top == 0, "upright: the full width, at the top");
        t = NdsTwo.in(1240, 1080);
        check(t.high == 930 && t.wide == 1240 && t.top == 75, "an almost square one: the full width, in the middle");
        check(NdsTwo.in(0, 0) == null && NdsTwo.in(0, 500) == null, "no size yet");
        for (int w = 300; w < 2600; w += 37) for (int h = 300; h < 2600; h += 41) {
            NdsTwo a = NdsTwo.in(w, h);
            check(a.wide <= w && a.high <= h && a.left >= 0 && a.left + a.wide <= w && a.top >= 0 && a.top + a.high <= h, "inside " + w + " x " + h);
            check(Math.abs(a.wide * 3 - a.high * 4) <= 4, "4:3 in " + w + " x " + h);
        }
        int[] f = NdsTwo.fit(1240, 1080);
        check(f[0] == 0 && f[1] == 75 && f[2] == 1240 && f[3] == 930, "the lower screen");
        // a touch on the lower screen lands on the lower picture in the view
        t = NdsTwo.in(1920, 1080);
        float[] p = t.touch(620, 540, 1240, 1080, true);
        check(Math.abs(p[0] - 960) < 1 && Math.abs(p[1] - 1620) < 1, "the middle: " + p[0] + ", " + p[1]);
        p = t.touch(0, 75, 1240, 1080, true);
        check(p[0] >= 240 && p[0] < 250 && p[1] > 1080 && p[1] < 1090, "the corner stays inside the lower picture");
        check(t.touch(620, 20, 1240, 1080, true) == null, "a finger that begins beside the picture is none");
        p = t.touch(620, 1079, 1240, 1080, false);
        check(p[1] < 2160 && p[1] > 2150, "one that slides off stays at its edge");
        check(t.touch(5, 5, 0, 0, true) == null, "no size yet");
        System.out.println("ok");
    }
}
