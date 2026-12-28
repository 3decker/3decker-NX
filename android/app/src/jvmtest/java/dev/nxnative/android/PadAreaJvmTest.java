package dev.nxnative.android;

/** PadArea on the JVM (dm/tools/tests/test_android_emu_screens.py). Prints "ok" or throws */
public final class PadAreaJvmTest {
    private static void is(boolean ok, String what) { if (!ok) throw new AssertionError(what); }

    /** Cemu's LatteRenderTarget_getScreenImageArea (Keep aspect ratio) for a picture of 854 x 480 */
    private static int[] cemu(int w, int h) {
        int sx = w, sy = 480 * w / 854;
        if (sy > h) { sx = 854 * h / 480; sy = h; }
        return new int[] {(w - sx) / 2, (h - sy) / 2, sx, sy};
    }

    /** Cemu's VPADController::update_touch, turned from the touch panel's numbers into the GamePad's pixels */
    private static double[] gamePad(int[] at, int x, int y) {
        double u = Math.max(0, Math.min(x - at[0], at[2])) / (double) at[2], v = Math.max(0, Math.min(y - at[1], at[3])) / (double) at[3];
        int tx = (int) (u * 3883 + 92), ty = (int) (4095 - v * 3694 - 254);
        return new double[] {(tx - 92) / 3883.0 * 854, (3841 - ty) / 3694.0 * 480};
    }

    private static void lands(int w, int h, double px, double py) {
        PadArea a = PadArea.in(w, h, null, false);
        int[] c = cemu(w, h);
        is(a.left == c[0] && a.top == c[1] && a.wide == c[2] && a.high == c[3], w + "x" + h + ": not where Cemu draws it");
        float x = (float) (c[0] + px / 854 * c[2]), y = (float) (c[1] + py / 480 * c[3]);
        is(a.on(x, y), w + "x" + h + ": " + px + "," + py + " is on the picture");
        double[] g = gamePad(c, a.x(x), a.y(y));
        double near = 1 + 854.0 / c[2];   // a pixel of the window, and one of the GamePad
        is(Math.abs(g[0] - px) <= near && Math.abs(g[1] - py) <= near, w + "x" + h + ": " + px + "," + py + " landed on " + g[0] + "," + g[1]);
    }

    public static void main(String[] args) {
        // The Thor's lower screen, the same one turned, a wide phone, a clip-on 16:9 screen, the picture's own size, a small window
        for (int[] s : new int[][] {{1240, 1080}, {1080, 1240}, {2340, 1080}, {1920, 1080}, {854, 480}, {400, 700}})
            for (double[] p : new double[][] {{0, 0}, {854, 0}, {0, 480}, {854, 480}, {427, 240}, {100, 400}, {700, 33}}) lands(s[0], s[1], p[0], p[1]);
        PadArea thor = PadArea.in(1240, 1080, null, false);
        is(thor.top == 192 && thor.high == 696 && thor.left == 0 && thor.wide == 1240, "the Thor's bars");
        is(!thor.on(600, 60) && !thor.on(600, 1000), "the bars touch nothing");
        is(thor.on(600, 180) && thor.y(180) == 192, "just beside the edge is the edge");
        is(thor.x(-20) == 0 && thor.x(5000) == 1240 && thor.y(5000) == 888, "a finger that slides off stays at the edge");
        PadArea wide = PadArea.in(2340, 1080, null, false);
        is(!wide.on(100, 500) && wide.on(1170, 500), "bars at the sides");
        PadArea all = PadArea.in(1240, 1080, null, true);
        is(all.on(600, 5) && all.high == 1080 && all.top == 0, "stretched: no bars");
        PadArea said = PadArea.in(1240, 1080, new int[] {0, 75, 1240, 930}, false);
        is(said.on(600, 100) && said.high == 930, "Cemu's word goes first (a graphic pack of another shape)");
        is(PadArea.in(1240, 1080, new int[] {0, 0, 0, 0}, false).high == 696, "nothing drawn yet: the GamePad's own shape");
        System.out.println("ok");
    }
}
