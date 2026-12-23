package dev.nxnative.android;

/**
 * 3DECKER-NX: the on-screen buttons of the Game Boy, Nintendo DS and Nintendo 64 screens (two round halves in the bottom corners): their size, how solid they are and
 * how far they sit from the bottom and the sides (report #468). The defaults are the places they always had. In dp; no Android classes (JVM test).
 */
final class RetroPadLook {
    static final int[] SIZES = {60, 70, 80, 90, 100, 110, 120, 130, 140}, OPACITIES = {20, 30, 40, 50, 60, 70, 80, 90, 100}, PLACES = {0, 10, 20, 30, 40, 50, 60, 70, 80, 90, 100};
    static final int BOTTOM = 16;   // dp under the halves at the lowest place

    /** Percent: of the usual size; of the ink; of the free room above the halves; of the free room between them */
    final int size, opacity, up, in;

    RetroPadLook(int size, int opacity, int up, int in) {
        this.size = clamp(size, 60, 140); this.opacity = clamp(opacity, 20, 100); this.up = clamp(up, 0, 100); this.in = clamp(in, 0, 100);
    }

    static RetroPadLook usual() { return new RetroPadLook(100, 100, 0, 0); }

    /** A half's side on a screen this big: at the usual size up to 240 and half the narrow side; never so large that the halves meet or leave the screen */
    int side(int w, int h) {
        int usual = Math.min(240, Math.min(w / 2, h / 2));
        return Math.max(1, Math.min(usual * size / 100, Math.min(w / 2, Math.max(1, h - BOTTOM))));
    }

    int bottom(int w, int h) { return BOTTOM + Math.max(0, h - BOTTOM - side(w, h)) * up / 100; }

    /** From each side of the screen: at 100 the halves meet in the middle */
    int edge(int w, int h) { return Math.max(0, w / 2 - side(w, h)) * in / 100; }

    /** The step of a list nearest to a value */
    static int step(int[] steps, int v) {
        int best = 0;
        for (int i = 1; i < steps.length; i++) if (Math.abs(steps[i] - v) < Math.abs(steps[best] - v)) best = i;
        return best;
    }

    /**
     * Where the DS's two screens go, clear of the halves: {left, top, right, bottom} in 0..1 of the view, and 1 when it is the part between the halves (0: above them).
     * w, h, pad, bottom, edge in one unit; aspect: the picture's width over its height. The halves may be moved up the screen: the part above keeps 40 % of the height
     */
    static float[] screens(float w, float h, float pad, float bottom, float edge, float aspect) {
        float wide = Math.max(0, w - 2 * (pad + edge)), high = Math.max(h * 0.4f, h - pad - bottom);
        float between = Math.min(wide, h * aspect), above = Math.min(w, high * aspect);   // the picture's width either way
        float x = (pad + edge) / w;
        return between >= above ? new float[] {x, 0, 1 - x, 1, 1} : new float[] {0, 0, 1, high / h, 0};
    }

    private static int clamp(int v, int lo, int hi) { return Math.max(lo, Math.min(hi, v)); }
}
