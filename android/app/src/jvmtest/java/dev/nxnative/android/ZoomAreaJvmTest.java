package dev.nxnative.android;

import java.util.Arrays;

/** ZoomArea on the JVM (dm/tools/tests/test_android_second_window.py). Prints "ok" or throws */
public final class ZoomAreaJvmTest {
    private static void check(boolean ok, String what) { if (!ok) throw new AssertionError(what); }

    public static void main(String[] args) {
        check(Arrays.equals(ZoomArea.fit(1920, 1080, 1240, 1080), new int[] {0, 191, 1240, 697}), "a wide picture on the Thor's lower screen");
        check(Arrays.equals(ZoomArea.fit(100, 100, 1240, 1080), new int[] {80, 0, 1080, 1080}), "a square one");
        check(ZoomArea.fit(0, 5, 10, 10)[2] == 0, "no size yet");
        // the lower right quarter, drawn from its corner upwards
        ZoomArea a = ZoomArea.drag(1240, 191 + 697, 620, 191 + 348.5f, 1920, 1080, 1240, 1080);
        check(a != null && Math.abs(a.left - 0.5f) < 0.01f && Math.abs(a.top - 0.5f) < 0.01f && a.right == 1 && a.bottom == 1, "a quarter");
        check(Arrays.equals(a.in(1920, 1080), new int[] {960, 540, 1920, 1080}), "its pixels: " + Arrays.toString(a.in(1920, 1080)));
        check(ZoomArea.drag(600, 500, 610, 700, 1920, 1080, 1240, 1080) == null, "a tap or a slip is no part");
        check(ZoomArea.drag(0, 0, 100, 100, 0, 0, 1240, 1080) == null, "no picture yet");
        ZoomArea all = ZoomArea.drag(-50, -50, 5000, 5000, 1920, 1080, 1240, 1080);
        check(all != null && all.left == 0 && all.bottom == 1, "past the edges is the edge");
        ZoomArea p = ZoomArea.parse(a.text());
        check(p != null && Arrays.equals(p.in(1920, 1080), a.in(1920, 1080)), "kept and read: " + a.text());
        for (String s : new String[] {null, "", "1 2 3", "a b c d", "0.5 0.5 0.5 0.5", "NaN 0 1 1"}) check(ZoomArea.parse(s) == null, "not a part: " + s);
        for (int w = 1; w < 40; w++) { int[] in = a.in(w, w); check(in[0] >= 0 && in[0] < in[2] && in[2] <= w && in[1] < in[3] && in[3] <= w, "never empty in " + w); }
        System.out.println("ok");
    }
}
