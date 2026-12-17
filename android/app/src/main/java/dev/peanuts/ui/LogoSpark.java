package dev.peanuts.ui;

import android.animation.Animator;
import android.animation.AnimatorListenerAdapter;
import android.animation.ValueAnimator;
import android.content.Context;
import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.graphics.Canvas;
import android.graphics.ColorFilter;
import android.graphics.LinearGradient;
import android.graphics.Matrix;
import android.graphics.Paint;
import android.graphics.Path;
import android.graphics.PathMeasure;
import android.graphics.PixelFormat;
import android.graphics.RadialGradient;
import android.graphics.RectF;
import android.graphics.Shader;
import android.graphics.drawable.Drawable;
import android.view.View;
import android.view.ViewTreeObserver;
import android.view.animation.DecelerateInterpolator;
import android.view.animation.LinearInterpolator;
import android.widget.ImageView;

import java.util.ArrayList;
import java.util.List;

/**
 * 3DECKER-NX: current running through the 3decker-NX logo's circuits (the logo is tdx_mark.png, 512 px; every point here is in its pixels).
 * <ul>
 * <li>{@link #attach}: over any ImageView that shows the logo, as its foreground. CLIMB: once when it shows, the current starts in the orange layer,
 * climbs the front corner through the violet one and lights the cyan top and its d-pad (about 1.7 s). FLASH: a spark round the top layer's edge when
 * it shows and when its window comes back to the front (Home's header).</li>
 * <li>{@link #charge}: the build's progress (PrepareCover): the logo dim, each third of the progress lights a layer, a spark runs along the layer charging.</li>
 * <li>{@link #sweep}: a primary button's light sweep on a tap.</li>
 * </ul>
 * Nothing moves when the system's animations are off or the app's motion is reduced (Motion.on).
 */
public final class LogoSpark extends Drawable {
    public static final int CLIMB = 0, FLASH = 1;

    static final int CYAN = 0xFF3FC8F5, VIOLET = 0xFFB79BFF, ORANGE = 0xFFFF8A5C;

    // the layers' traces, rims and the front corner's vias
    private static final float[] O_RIM = {60, 300, 256, 412, 452, 300}, V_RIM = {76, 236, 256, 338, 436, 236};
    private static final float[] RIM = {256, 72, 448, 170, 256, 268, 66, 170, 256, 72};
    private static final float[][] O = {{110, 340, 190, 386, 190, 404}, {300, 410, 390, 358, 420, 362}, {140, 318, 230, 368}};
    private static final float[][] V = {{130, 262, 210, 306}, {300, 320, 380, 276, 405, 280}};
    private static final float[][] VIA = {{256, 440, 256, 412}, {256, 412, 256, 338}, {256, 338, 256, 268}, {256, 268, 256, 200}};
    // each layer's outline (what the build's progress lights), the upper ones cut out of the lower
    private static final float[] SIL_O = {58, 300, 256, 200, 454, 300, 454, 338, 256, 448, 58, 338};
    private static final float[] SIL_V = {76, 232, 256, 138, 438, 232, 438, 264, 256, 364, 76, 264};
    private static final float[] SIL_C = {64, 170, 256, 70, 450, 170, 450, 198, 256, 298, 64, 198};

    private static Path path(float[] p, boolean close) {
        Path q = new Path();
        q.moveTo(p[0], p[1]);
        for (int i = 2; i < p.length; i += 2) q.lineTo(p[i], p[i + 1]);
        if (close) q.close();
        return q;
    }

    /** A spark along one path between two moments of the run (fractions), its tail a fraction of the path long */
    private static final class Run {
        final PathMeasure m; final float len, a, b, dash; final int col;
        Run(float[] p, int col, float a, float b, float dash) { m = new PathMeasure(path(p, false), false); len = m.getLength(); this.col = col; this.a = a; this.b = b; this.dash = dash; }
    }

    private static final List<Run> CLIMBS = new ArrayList<>(), FLASHES = new ArrayList<>();
    static {
        CLIMBS.add(new Run(O_RIM, ORANGE, 0f, 0.32f, 0.3f));
        for (int i = 0; i < O.length; i++) CLIMBS.add(new Run(O[i], ORANGE, 0.03f * i, 0.26f + 0.03f * i, 0.5f));
        CLIMBS.add(new Run(VIA[0], ORANGE, 0.14f, 0.24f, 0.8f));
        CLIMBS.add(new Run(VIA[1], VIOLET, 0.24f, 0.40f, 0.6f));
        CLIMBS.add(new Run(V_RIM, VIOLET, 0.36f, 0.64f, 0.3f));
        for (int i = 0; i < V.length; i++) CLIMBS.add(new Run(V[i], VIOLET, 0.40f + 0.04f * i, 0.62f + 0.04f * i, 0.5f));
        CLIMBS.add(new Run(VIA[2], CYAN, 0.58f, 0.70f, 0.6f));
        CLIMBS.add(new Run(RIM, CYAN, 0.66f, 0.94f, 0.18f));
        CLIMBS.add(new Run(VIA[3], CYAN, 0.68f, 0.80f, 0.8f));
        FLASHES.add(new Run(RIM, CYAN, 0f, 0.8f, 0.16f));
        FLASHES.add(new Run(RIM, CYAN, 0.08f, 0.88f, 0.08f));
    }

    private static final Paint CORE = new Paint(Paint.ANTI_ALIAS_FLAG), GLOW = new Paint(Paint.ANTI_ALIAS_FLAG), DPAD = new Paint(Paint.ANTI_ALIAS_FLAG);
    static {
        CORE.setStyle(Paint.Style.STROKE); CORE.setStrokeCap(Paint.Cap.ROUND); CORE.setStrokeJoin(Paint.Join.ROUND); CORE.setStrokeWidth(6f); CORE.setColor(0xFFFFFFFF);
        GLOW.setStyle(Paint.Style.STROKE); GLOW.setStrokeCap(Paint.Cap.ROUND); GLOW.setStrokeJoin(Paint.Join.ROUND); GLOW.setStrokeWidth(22f);
        DPAD.setShader(new RadialGradient(256, 168, 96, 0xE6BFF0FF, 0x003FC8F5, Shader.TileMode.CLAMP));
    }
    private static final Path SEG = new Path();

    private static void spark(Canvas c, Run r, float f) {
        float total = r.len * (1 + r.dash), head = f * total, start = head - r.len * r.dash;
        SEG.reset();
        if (!r.m.getSegment(Math.max(0f, start), Math.min(r.len, head), SEG, true)) return;
        GLOW.setColor(r.col);
        GLOW.setAlpha(110);
        c.drawPath(SEG, GLOW);
        c.drawPath(SEG, CORE);
    }

    private static void runs(Canvas c, List<Run> runs, float t) {
        for (Run r : runs) if (t >= r.a && t <= r.b) spark(c, r, (t - r.a) / (r.b - r.a));
    }

    /** The d-pad's light: a soft oval over the top layer, alpha 0..1 */
    private static void dpad(Canvas c, float alpha) {
        if (alpha <= 0f) return;
        DPAD.setAlpha(Math.round(255 * Math.min(1f, alpha)));
        c.save();
        c.scale(1f, 0.52f, 256, 168);
        c.drawCircle(256, 168, 96, DPAD);
        c.restore();
    }

    private static float bell(float t, float a, float b) {
        if (t <= a || t >= b) return 0f;
        return (float) Math.sin(Math.PI * (t - a) / (b - a));
    }

    // ---- Over an ImageView ----

    private final ImageView host;
    private final int mode;
    private float t = -1f;
    private ValueAnimator anim;
    private final RectF box = new RectF();

    private LogoSpark(ImageView host, int mode) { this.host = host; this.mode = mode; }

    /** The live logo over an ImageView that shows it (Themes.badge, Home's header, the setup's welcome) */
    public static void attach(ImageView v, int mode) {
        if (v == null || v.getForeground() instanceof LogoSpark) return;
        LogoSpark s = new LogoSpark(v, mode);
        v.setForeground(s);
        ViewTreeObserver.OnWindowFocusChangeListener focus = has -> { if (has) s.play(); };
        v.addOnAttachStateChangeListener(new View.OnAttachStateChangeListener() {
            @Override public void onViewAttachedToWindow(View x) {
                if (mode == FLASH) x.getViewTreeObserver().addOnWindowFocusChangeListener(focus);
                s.play();
            }
            @Override public void onViewDetachedFromWindow(View x) {
                if (mode == FLASH) x.getViewTreeObserver().removeOnWindowFocusChangeListener(focus);
                s.stop();
            }
        });
        if (v.isAttachedToWindow()) s.play();
    }

    void play() {
        if (!Motion.on() || !ValueAnimator.areAnimatorsEnabled() || anim != null) return;
        anim = ValueAnimator.ofFloat(0f, 1f);
        anim.setDuration(mode == CLIMB ? 1700 : 1300);
        anim.setStartDelay(mode == CLIMB ? 280 : 400);   // the screen first, then the current
        anim.setInterpolator(new LinearInterpolator());
        anim.addUpdateListener(v -> { t = (float) v.getAnimatedValue(); invalidateSelf(); });
        anim.addListener(new AnimatorListenerAdapter() {
            @Override public void onAnimationEnd(Animator a) { t = -1f; anim = null; invalidateSelf(); }
        });
        anim.start();
    }

    void stop() { if (anim != null) { anim.cancel(); anim = null; } t = -1f; }

    @Override public void draw(Canvas c) {
        if (t < 0f) return;
        Drawable d = host.getDrawable();
        if (d == null || d.getIntrinsicWidth() <= 0) return;
        box.set(0, 0, d.getIntrinsicWidth(), d.getIntrinsicHeight());
        Matrix m = host.getImageMatrix();
        if (m != null) m.mapRect(box);
        box.offset(host.getPaddingLeft(), host.getPaddingTop());
        float s = box.width() / 512f;
        if (s <= 0f) return;
        c.save();
        c.translate(box.left, box.top);
        c.scale(s, s);
        if (mode == CLIMB) {
            runs(c, CLIMBS, t);
            dpad(c, bell(t, 0.74f, 1f));
        } else {
            runs(c, FLASHES, t);
            dpad(c, 0.7f * bell(t, 0.45f, 1f));
        }
        c.restore();
    }

    @Override public void setAlpha(int alpha) {}
    @Override public void setColorFilter(ColorFilter cf) {}
    @Override public int getOpacity() { return PixelFormat.TRANSLUCENT; }

    // ---- The build's progress ----

    private static Bitmap mark;
    private static final Paint BMP = new Paint(Paint.FILTER_BITMAP_FLAG | Paint.ANTI_ALIAS_FLAG);
    private static final RectF FULL = new RectF(0, 0, 512, 512);
    private static Path silO, silV, silC;
    private static Run[] rims;

    private static Bitmap mark(Context c) {
        if (mark == null) {
            int id = c.getResources().getIdentifier("tdx_mark", "drawable", c.getPackageName());
            if (id != 0) mark = BitmapFactory.decodeResource(c.getResources(), id);
            silO = path(SIL_O, true); silV = path(SIL_V, true); silC = path(SIL_C, true);
            rims = new Run[] {new Run(O_RIM, ORANGE, 0, 1, 0.3f), new Run(V_RIM, VIOLET, 0, 1, 0.3f), new Run(RIM, CYAN, 0, 1, 0.18f)};
        }
        return mark;
    }

    private static float clamp(float x) { return Math.max(0f, Math.min(1f, x)); }

    private static void layer(Canvas c, Bitmap bm, Path in, Path out1, Path out2, float lit) {
        if (lit <= 0f) return;
        c.save();
        c.clipPath(in);
        if (out1 != null) c.clipOutPath(out1);
        if (out2 != null) c.clipOutPath(out2);
        BMP.setAlpha(Math.round(255 * lit));
        c.drawBitmap(bm, null, FULL, BMP);
        c.restore();
    }

    /**
     * The build's progress (0..1) on the logo in a w x h box: dim, each third lights a layer (orange, violet, cyan), a spark runs along the layer charging
     * (phase 0..1, the caller's clock; -1 draws none). False when the app has no logo (then the caller draws its own art)
     */
    public static boolean charge(Canvas c, Context ctx, int w, int h, float p, float phase) {
        Bitmap bm = mark(ctx);
        if (bm == null || w <= 0 || h <= 0) return false;
        float size = Math.min(w, h) * 0.94f, s = size / 512f;
        c.save();
        c.translate((w - size) / 2f, (h - size) / 2f);
        c.scale(s, s);
        BMP.setAlpha(80);
        c.drawBitmap(bm, null, FULL, BMP);
        float lo = clamp(p / 0.33f), lv = clamp((p - 0.33f) / 0.33f), lc = clamp((p - 0.66f) / 0.34f);
        layer(c, bm, silO, silV, silC, lo);
        layer(c, bm, silV, silC, null, lv);
        layer(c, bm, silC, null, null, lc);
        if (phase >= 0f) {
            if (p < 1f) spark(c, rims[p < 0.33f ? 0 : p < 0.66f ? 1 : 2], phase);
            else dpad(c, 0.35f + 0.35f * (float) Math.sin(Math.PI * 2 * phase));
        }
        c.restore();
        return true;
    }

    // ---- A primary button's sweep ----

    /** A light that crosses the button once (about half a second), clipped to its rounded outline */
    public static void sweep(View b) {
        if (b == null || !Motion.on() || !ValueAnimator.areAnimatorsEnabled() || b.getWidth() == 0) return;
        Sweep s = new Sweep();
        b.setClipToOutline(true);
        b.setForeground(s);
        ValueAnimator a = ValueAnimator.ofFloat(0f, 1f);
        a.setDuration(520);
        a.setInterpolator(new DecelerateInterpolator());
        a.addUpdateListener(v -> { s.f = (float) v.getAnimatedValue(); s.invalidateSelf(); });
        a.addListener(new AnimatorListenerAdapter() {
            @Override public void onAnimationEnd(Animator x) { if (b.getForeground() == s) b.setForeground(null); }
        });
        a.start();
    }

    private static final class Sweep extends Drawable {
        float f;
        private final Paint p = new Paint(Paint.ANTI_ALIAS_FLAG);
        @Override public void draw(Canvas c) {
            android.graphics.Rect r = getBounds();
            float w = r.width(), band = Math.max(w * 0.35f, r.height() * 1.2f);
            float x = r.left - band + (w + 2 * band) * f;
            p.setShader(new LinearGradient(x - band / 2, r.top, x + band / 2, r.bottom, new int[] {0x00FFFFFF, 0xB3FFFFFF, 0x00FFFFFF}, null, Shader.TileMode.CLAMP));
            c.drawRect(r, p);
        }
        @Override public void setAlpha(int alpha) {}
        @Override public void setColorFilter(ColorFilter cf) {}
        @Override public int getOpacity() { return PixelFormat.TRANSLUCENT; }
    }
}
