package dev.nxnative.android;

/**
 * 3DECKER-NX: where the two pictures of a Nintendo DS game go when each has a screen of its own (NdsSecond). The core draws both in one picture, one above the other. The
 * game's view is made twice as high as the upper picture, so that one fills the main screen and the lower one falls below its edge, in the view's surface but not in
 * sight; it is copied from there to the second screen, and a touch there is told to the view at the place it was copied from.
 * <p>
 * Plain Java, tested on the JVM (NdsTwoJvmTest). Whole pixels; a DS screen is 4:3.
 */
final class NdsTwo {
    /** One picture's size and its left edge in the view; the view is 2 x high and starts at top on the main screen. The lower picture is at y = high in the view */
    final int wide, high, left, top;

    private NdsTwo(int wide, int high, int left, int top) { this.wide = wide; this.high = high; this.left = left; this.top = top; }

    /** On a main screen (or window) of w x h; null when there is no size yet. Held upright the picture is at the top, clear of the buttons */
    static NdsTwo in(int w, int h) {
        int high = Math.min(h, w * 3 / 4);
        if (high < 3) return null;
        int wide = Math.min(w, Math.round(high * 4f / 3f));
        return new NdsTwo(wide, high, (w - wide) / 2, h > w ? 0 : (h - high) / 2);
    }

    /** {left, top, width, height} of a 4:3 picture as large as it goes in the middle of w x h */
    static int[] fit(int w, int h) {
        int fw = Math.min(w, Math.round(h * 4f / 3f)), fh = Math.min(h, Math.round(w * 3f / 4f));
        return new int[] {(w - fw) / 2, (h - fh) / 2, fw, fh};
    }

    /** A finger at x, y on a second screen of w x h, as a place in the view: {x, y}; null: it began beside the picture. One that slides off (began false) stays at its edge */
    float[] touch(float x, float y, int w, int h, boolean began) {
        int[] f = fit(w, h);
        if (f[2] <= 0 || f[3] <= 0) return null;
        float u = (x - f[0]) / f[2], v = (y - f[1]) / f[3];
        if (began && (u < 0 || u > 1 || v < 0 || v > 1)) return null;
        // Not the very edge: there the view reads the other picture, or none
        float in = 0.002f;
        u = Math.max(in, Math.min(1 - in, u));
        v = Math.max(in, Math.min(1 - in, v));
        return new float[] {left + u * wide, high + v * high};
    }
}
