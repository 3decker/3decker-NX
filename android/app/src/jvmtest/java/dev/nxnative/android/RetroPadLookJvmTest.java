package dev.nxnative.android;

/** 3DECKER-NX: RetroPadLook, run by dm/tools/tests/test_android_usability.py */
public final class RetroPadLookJvmTest {
    private static void yes(boolean v, String why) { if (!v) throw new AssertionError(why); }

    public static void main(String[] a) {
        int[][] screens = {{360, 780}, {780, 360}, {411, 914}, {720, 619}, {1280, 800}, {320, 480}};
        for (int[] s : screens) {
            int w = s[0], h = s[1];
            RetroPadLook u = RetroPadLook.usual();
            // the defaults are the places the buttons had before: the corner, 16 dp up, up to 240 dp and half the narrow side
            yes(u.side(w, h) == Math.min(240, Math.min(w / 2, h / 2)) && u.bottom(w, h) == 16 && u.edge(w, h) == 0 && u.opacity == 100, "usual " + w + "x" + h);
            // and the DS's screens too: the same choice and place as the rule before (16 dp between the buttons and the picture)
            for (float aspect : new float[] {512f / 192f, 256f / 384f}) {
                float pad = u.side(w, h), hAbove = h - pad - 16, between = Math.min(Math.max(0, w - 2 * pad), h * aspect), above = Math.min(w, hAbove * aspect);
                float[] vp = RetroPadLook.screens(w, h, pad, 16, 0, aspect);
                yes((vp[4] == 1) == (between >= above), "side " + w + "x" + h);
                yes(vp[4] == 1 ? Math.abs(vp[0] - pad / w) < 1e-5 : Math.abs(vp[3] - hAbove / h) < 1e-5, "place " + w + "x" + h);
            }
            for (int size : RetroPadLook.SIZES) for (int up : RetroPadLook.PLACES) for (int in : RetroPadLook.PLACES) {
                RetroPadLook l = new RetroPadLook(size, 50, up, in);
                int side = l.side(w, h);
                yes(side > 0 && 2 * (side + l.edge(w, h)) <= w, "the halves overlap " + w + "x" + h + " " + size + " " + in);
                yes(side + l.bottom(w, h) <= h, "off the top " + w + "x" + h + " " + size + " " + up);
                float[] vp = RetroPadLook.screens(w, h, side, l.bottom(w, h), l.edge(w, h), 2f / 3);
                yes(vp[2] > vp[0] && vp[3] > vp[1] && vp[0] >= 0 && vp[2] <= 1 && vp[3] <= 1, "no room for the picture");
            }
        }
        RetroPadLook odd = new RetroPadLook(9999, -5, -1, 400);   // a damaged value
        yes(odd.size == 140 && odd.opacity == 20 && odd.up == 0 && odd.in == 100, "clamp");
        yes(RetroPadLook.SIZES[RetroPadLook.step(RetroPadLook.SIZES, 104)] == 100, "step");
        System.out.println("ok");
    }
}
