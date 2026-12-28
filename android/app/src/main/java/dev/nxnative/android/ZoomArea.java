package dev.nxnative.android;

import java.util.Locale;

/**
 * 3DECKER-NX: the part of a game's picture the magnifier shows on the second screen (SecondZoom), in parts of the whole (0 to 1), so it stays right when the picture changes size.
 * Plain Java, tested on the JVM (ZoomAreaJvmTest)
 */
final class ZoomArea {
    static final float LEAST = 0.05f;   // a smaller drag is a slip of the finger, and a smaller part is only a blur

    final float left, top, right, bottom;

    private ZoomArea(float l, float t, float r, float b) { left = l; top = t; right = r; bottom = b; }

    private static float in(float v) { return Math.max(0, Math.min(1, v)); }

    /** null: too small, or no numbers */
    static ZoomArea of(float l, float t, float r, float b) {
        l = in(l); t = in(t); r = in(r); b = in(b);
        return r - l >= LEAST && b - t >= LEAST ? new ZoomArea(l, t, r, b) : null;   // false for a NaN too
    }

    /** Where a picture of pw x ph goes in w x h: whole, in the middle. {left, top, wide, high}, all 0 while something has no size */
    static int[] fit(int pw, int ph, int w, int h) {
        if (pw <= 0 || ph <= 0 || w <= 0 || h <= 0) return new int[4];
        int wide = w, high = (int) Math.min(h, (long) w * ph / pw);
        if ((long) w * ph > (long) h * pw) { high = h; wide = (int) Math.min(w, (long) h * pw / ph); }
        return new int[] {(w - wide) / 2, (h - high) / 2, wide, high};
    }

    /** A finger drawn from (x0, y0) to (x1, y1) over the whole picture of pw x ph, shown in a view of w x h; any direction. null when it is too small a part */
    static ZoomArea drag(float x0, float y0, float x1, float y1, int pw, int ph, int w, int h) {
        int[] f = fit(pw, ph, w, h);
        if (f[2] == 0 || f[3] == 0) return null;
        return of((Math.min(x0, x1) - f[0]) / f[2], (Math.min(y0, y1) - f[1]) / f[3], (Math.max(x0, x1) - f[0]) / f[2], (Math.max(y0, y1) - f[1]) / f[3]);
    }

    /** The part in a picture of w x h: {left, top, right, bottom}, inside it and never empty */
    int[] in(int w, int h) {
        int l = Math.min(w - 1, (int) (left * w)), t = Math.min(h - 1, (int) (top * h));
        return new int[] {l, t, Math.max(l + 1, Math.min(w, Math.round(right * w))), Math.max(t + 1, Math.min(h, Math.round(bottom * h)))};
    }

    String text() { return String.format(Locale.ROOT, "%.4f %.4f %.4f %.4f", left, top, right, bottom); }

    /** What text() wrote; null for anything else */
    static ZoomArea parse(String s) {
        String[] c = s == null ? new String[0] : s.trim().split(" ");
        if (c.length != 4) return null;
        try { return of(Float.parseFloat(c[0]), Float.parseFloat(c[1]), Float.parseFloat(c[2]), Float.parseFloat(c[3])); }
        catch (NumberFormatException e) { return null; }
    }
}
