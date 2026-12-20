package dev.peanuts.ui;

import android.content.Context;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.graphics.Path;
import android.graphics.RectF;
import android.os.SystemClock;
import android.view.View;
import android.view.ViewGroup;

/**
 * 3DECKER-NX: Home's seasonal effects (Seasonal): {@link Snow} behind the page, {@link Lights} under the top bar, {@link Fireworks} over the screen. They
 * take no touch and draw nothing while Home is not on screen; Snow and Lights stand still with the background when nobody uses the app (Ambient), and are
 * still pictures when the decoration does not move (Seasonal.moving: Reduce motion, Android's animations off, battery saver unless Always on).
 */
final class SeasonFx {
    private SeasonFx() {}

    static final int[] BULBS = {0xFFE5484D, 0xFFF5C451, 0xFF3FB27F, 0xFF5AA9FF};

    /** A view that draws a frame every step ms while it shows, moves and someone uses the app; still otherwise */
    abstract static class Loop extends View implements Ambient.Sleeper {
        final boolean moving;
        private final long step;
        Loop(Context c, boolean moving, long step) {
            super(c);
            this.moving = moving;
            this.step = step;
            setClickable(false);
            setFocusable(false);
            setImportantForAccessibility(IMPORTANT_FOR_ACCESSIBILITY_NO);
        }
        @Override protected void onAttachedToWindow() { super.onAttachedToWindow(); if (moving) Ambient.gate(this, SystemClock.uptimeMillis()); }
        @Override public void wake() { invalidate(); }
        /** The time of the frame (ms): Ambient's clock, which stops while idle */
        long now() { return Ambient.clock(SystemClock.uptimeMillis()); }
        /** After a frame: the next one, while it shows and someone uses the app */
        void next() {
            if (moving && isShown() && getWindowVisibility() == VISIBLE && Ambient.awake(SystemClock.uptimeMillis())) postInvalidateDelayed(step);
        }
        @Override protected void onWindowVisibilityChanged(int v) { super.onWindowVisibilityChanged(v); if (v == VISIBLE) invalidate(); }
    }

    /** Christmas: about 40 flakes falling behind Home's page, 30 frames a second at most */
    static final class Snow extends Loop {
        private static final int N = 40;
        private final Paint p = new Paint(Paint.ANTI_ALIAS_FLAG);
        private final float dp;
        Snow(Context c, boolean moving) { super(c, moving, 33); dp = c.getResources().getDisplayMetrics().density; p.setColor(0xFFFFFFFF); }

        @Override protected void onDraw(Canvas c) {
            int w = getWidth(), h = getHeight();
            if (w <= 0 || h <= 0) return;
            double t = moving ? now() / 1000.0 : 0;
            for (int i = 0; i < N; i++) {
                float r = (1.5f + (i % 4) * 0.75f) * dp;
                double fall = 6 + (i % 5) * 1.4;   // seconds from the top to the bottom
                double y0 = ((i * 29) % 96) / 96.0;
                double y = ((y0 + t / fall) % 1.0) * (h + 4 * r) - 2 * r;
                double x = ((i * 37 + 7) % 98) / 98.0 * w + Math.sin(t * Math.PI * 2 / 3 + i) * 5 * dp;
                p.setAlpha(Math.round(255 * (0.45f + (i % 5) * 0.09f)));
                c.drawCircle((float) x, (float) y, r, p);
            }
            next();
        }
    }

    /** Christmas: a garland of red, gold, green and blue bulbs under Home's top bar, twinkling slowly */
    static final class Lights extends Loop {
        private final Paint wire = new Paint(Paint.ANTI_ALIAS_FLAG), bulb = new Paint(Paint.ANTI_ALIAS_FLAG), glow = new Paint(Paint.ANTI_ALIAS_FLAG);
        private final Path path = new Path();
        private final RectF oval = new RectF();
        private final float dp;
        Lights(Context c, boolean moving) {
            super(c, moving, 66);
            dp = c.getResources().getDisplayMetrics().density;
            wire.setStyle(Paint.Style.STROKE);
            wire.setStrokeWidth(1.5f * dp);
            wire.setColor(0xFF3B4A36);
        }

        @Override protected void onDraw(Canvas c) {
            int w = getWidth();
            if (w <= 0) return;
            int n = Math.max(6, Math.round(w / (34 * dp)));
            float gap = (float) w / n, top = 3 * dp;
            float[] dip = {7 * dp, 10 * dp, 8 * dp, 5 * dp};
            path.reset();
            path.moveTo(0, top);
            for (int i = 0; i < n; i++) path.quadTo(gap * i + gap / 2, top + 2 * dip[i % 4], gap * (i + 1), top);
            c.drawPath(path, wire);
            double t = moving ? now() / 1000.0 : -1;
            for (int i = 0; i < n; i++) {
                float x = gap * i + gap / 2, y = top + dip[i % 4];
                int col = BULBS[i % 4];
                float a = t < 0 ? 1f : (float) (0.675 + 0.325 * Math.cos((t - (i % 4) * 0.4) * Math.PI * 2 / 1.6));
                glow.setColor(col);
                glow.setAlpha(Math.round(70 * a));
                c.drawCircle(x, y + 7 * dp, 8 * dp, glow);
                bulb.setColor(col);
                bulb.setAlpha(Math.round(255 * (0.35f + 0.65f * a)));
                oval.set(x - 4 * dp, y + 1 * dp, x + 4 * dp, y + 13 * dp);
                c.drawOval(oval, bulb);
            }
            next();
        }
    }

    /** New Year: a few seconds of fireworks over the screen (big: the round at midnight, longer and fuller), then the view takes itself away */
    static final class Fireworks extends View {
        private static final int[] COLORS = {0xFFF5C451, 0xFFB9A4F5, 0xFF5AA9FF, 0xFF3CC8F0, 0xFFE5484D};
        private static final long BURST_MS = 1300;
        private final float[][] bursts;   // start (ms), x, y (0..1 of the view), radius (dp), colour index
        private final long end;
        private final Paint p = new Paint(Paint.ANTI_ALIAS_FLAG);
        private final float dp;
        private long start = -1;

        Fireworks(Context c, boolean big) {
            super(c);
            dp = c.getResources().getDisplayMetrics().density;
            setClickable(false);
            setFocusable(false);
            setImportantForAccessibility(IMPORTANT_FOR_ACCESSIBILITY_NO);
            int n = big ? 14 : 6;
            long span = big ? 6000 : 4000;
            bursts = new float[n][];
            java.util.Random r = new java.util.Random(big ? 2027 : 31);
            for (int i = 0; i < n; i++)
                bursts[i] = new float[] {i * (span - BURST_MS) / (float) Math.max(1, n - 1), 0.15f + 0.7f * r.nextFloat(), 0.12f + 0.45f * r.nextFloat(),
                        (big ? 70 : 52) + 30 * r.nextFloat(), i % COLORS.length};
            end = span;
        }

        @Override protected void onDraw(Canvas c) {
            long now = SystemClock.uptimeMillis();
            if (start < 0) start = now;
            long t = now - start;
            if (t > end || !isShown()) {
                post(() -> { if (getParent() instanceof ViewGroup) ((ViewGroup) getParent()).removeView(this); });
                return;
            }
            int w = getWidth(), h = getHeight();
            for (float[] b : bursts) {
                float f = (t - b[0]) / BURST_MS;
                if (f < 0f || f > 1f) continue;
                float grow = 1f - (1f - f) * (1f - f) * (1f - f);   // fast, then slow
                float rad = b[3] * dp * (0.15f + 0.85f * grow);
                float alpha = f < 0.15f ? f / 0.15f : f > 0.7f ? (1f - f) / 0.3f : 1f;
                p.setColor(COLORS[(int) b[4]]);
                float cx = b[1] * w, cy = b[2] * h + f * f * 14 * dp;   // the sparks fall a little as they fade
                for (int k = 0; k < 14; k++) {
                    double a = k * Math.PI * 2 / 14;
                    float x = cx + (float) Math.cos(a) * rad, y = cy + (float) Math.sin(a) * rad;
                    p.setAlpha(Math.round(60 * alpha));
                    c.drawCircle(x, y, 5 * dp, p);
                    p.setAlpha(Math.round(255 * alpha));
                    c.drawCircle(x, y, 2.4f * dp, p);
                }
            }
            postInvalidateOnAnimation();
        }
    }
}
