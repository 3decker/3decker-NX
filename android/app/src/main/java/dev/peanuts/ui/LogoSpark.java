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

    /** The whole logo in a w x h box with the current climbing it at t (0..1 of a CLIMB run; outside it, the logo still). False without the logo */
    public static boolean live(Canvas c, Context ctx, int w, int h, float t) {
        Bitmap bm = mark(ctx);
        if (bm == null || w <= 0 || h <= 0) return false;
        float size = Math.min(w, h) * 0.94f, s = size / 512f;
        c.save();
        c.translate((w - size) / 2f, (h - size) / 2f);
        c.scale(s, s);
        BMP.setAlpha(255);
        c.drawBitmap(bm, null, FULL, BMP);
        if (t >= 0f && t <= 1f) { runs(c, CLIMBS, t); dpad(c, bell(t, 0.74f, 1f)); }
        c.restore();
        return true;
    }

    /**
     * The setup's logo: dim and charging while steps are left (each step done lights a layer, a spark runs along the one charging), whole with the current
     * climbing it on the welcome and at the end. level 1 = whole
     */
    public static final class Level extends View {
        private float target = 1f, shown = 1f, phase = -1f, climb = -1f;
        private long climbAt;
        private ValueAnimator loop;
        private final int pad;

        public Level(Context c, int padPx) { super(c); pad = padPx; setImportantForAccessibility(IMPORTANT_FOR_ACCESSIBILITY_NO); }

        public void level(float p) {
            p = clamp(p);
            if (p >= 1f && target < 1f) climbAt = android.os.SystemClock.uptimeMillis();
            target = p;
            if (loop == null) shown = p;
            invalidate();
        }

        @Override protected void onAttachedToWindow() {
            super.onAttachedToWindow();
            climbAt = android.os.SystemClock.uptimeMillis() + 280;
            if (!Motion.on() || !ValueAnimator.areAnimatorsEnabled()) return;
            loop = ValueAnimator.ofFloat(0f, 1f);
            loop.setDuration(1600);
            loop.setRepeatCount(ValueAnimator.INFINITE);
            loop.setInterpolator(new LinearInterpolator());
            loop.addUpdateListener(v -> {
                phase = (float) v.getAnimatedValue();
                shown += (target - shown) * 0.12f;
                if (Math.abs(target - shown) < 0.002f) shown = target;
                long since = android.os.SystemClock.uptimeMillis() - climbAt;
                climb = shown >= 1f && since >= 0 && since <= 1700 ? since / 1700f : -1f;
                invalidate();
            });
            loop.start();
        }

        @Override protected void onDetachedFromWindow() { if (loop != null) { loop.cancel(); loop = null; } phase = -1f; climb = -1f; super.onDetachedFromWindow(); }

        /** 3DECKER-NX: the endless shimmer rests while the bar is not seen (its page covered, the app in the background, the view hidden), as Home's bananas do */
        @Override public void onVisibilityAggregated(boolean seen) {
            super.onVisibilityAggregated(seen);
            if (loop == null) return;
            if (seen && loop.isPaused()) loop.resume();
            else if (!seen && !loop.isPaused()) loop.pause();
        }

        @Override protected void onDraw(Canvas c) {
            int w = getWidth() - 2 * pad, h = getHeight() - 2 * pad;
            c.save();
            c.translate(pad, pad);
            if (shown >= 1f) {
                if (live(c, getContext(), w, h, climb)) {   // 3DECKER-NX: whole, with the season's decoration (Seasonal)
                    float size = Math.min(w, h) * 0.94f;
                    Seasonal.over(c, getContext(), Seasonal.now(getContext()), (w - size) / 2f, (h - size) / 2f, size);
                }
            } else charge(c, getContext(), w, h, shown, phase);
            c.restore();
        }
    }

    /** A spark once round a rounded rectangle (a game's cover when its build ends in front of the player), then the view takes itself away */
    public static final class Border extends View {
        private final float radius;
        private float f = -1f;
        private final Paint core = new Paint(CORE), glow = new Paint(GLOW);
        private final Path seg = new Path();
        private PathMeasure m;

        public Border(Context c, float radiusPx) {
            super(c);
            radius = radiusPx;
            float d = c.getResources().getDisplayMetrics().density;
            core.setStrokeWidth(2.5f * d);
            glow.setStrokeWidth(9f * d);
            glow.setColor(CYAN);
            glow.setAlpha(110);
            setImportantForAccessibility(IMPORTANT_FOR_ACCESSIBILITY_NO);
        }

        @Override protected void onAttachedToWindow() {
            super.onAttachedToWindow();
            if (!Motion.on() || !ValueAnimator.areAnimatorsEnabled()) { post(this::leave); return; }
            ValueAnimator a = ValueAnimator.ofFloat(0f, 1f);
            a.setDuration(1100);
            a.setInterpolator(new LinearInterpolator());
            a.addUpdateListener(v -> { f = (float) v.getAnimatedValue(); invalidate(); });
            a.addListener(new AnimatorListenerAdapter() { @Override public void onAnimationEnd(Animator x) { leave(); } });
            a.start();
        }

        private void leave() { if (getParent() instanceof android.view.ViewGroup) ((android.view.ViewGroup) getParent()).removeView(this); }

        @Override protected void onDraw(Canvas c) {
            if (f < 0f) return;
            if (m == null) {
                float in = glow.getStrokeWidth() / 4f;
                Path p = new Path();
                p.addRoundRect(new RectF(in, in, getWidth() - in, getHeight() - in), radius, radius, Path.Direction.CW);
                m = new PathMeasure(p, true);
            }
            float len = m.getLength(), dash = len * 0.22f, head = f * (len + dash);
            seg.reset();
            if (!m.getSegment(Math.max(0f, head - dash), Math.min(len, head), seg, true)) return;
            c.drawPath(seg, glow);
            c.drawPath(seg, core);
        }
    }

    /** Home while the library looks for games: a line of light sweeps down the library, a pass at a time, until the search ends */
    public static final class Scan extends Drawable {
        private static Scan now;
        private final View host;
        private ValueAnimator a;
        private float f;
        private boolean ending;
        private final Paint p = new Paint(Paint.ANTI_ALIAS_FLAG);

        private Scan(View host) { this.host = host; }

        public static void start(View host) {
            if (host == null || now != null || !Motion.on() || !ValueAnimator.areAnimatorsEnabled() || host.getWidth() == 0) return;
            Scan s = new Scan(host);
            now = s;
            s.setBounds(0, 0, host.getWidth(), host.getHeight());
            host.getOverlay().add(s);
            s.a = ValueAnimator.ofFloat(0f, 1f);
            s.a.setDuration(1600);
            s.a.setRepeatCount(ValueAnimator.INFINITE);
            s.a.setInterpolator(new android.view.animation.AccelerateDecelerateInterpolator());
            s.a.addUpdateListener(v -> { s.f = (float) v.getAnimatedValue(); s.invalidateSelf(); });
            s.a.addListener(new AnimatorListenerAdapter() {
                @Override public void onAnimationRepeat(Animator x) { if (s.ending) s.a.cancel(); }
                @Override public void onAnimationEnd(Animator x) { s.host.getOverlay().remove(s); if (now == s) now = null; }
            });
            s.a.start();
        }

        /** The search ended: the line finishes its pass, then goes */
        public static void stop() { if (now != null) now.ending = true; }

        @Override public void draw(Canvas c) {
            android.graphics.Rect b = getBounds(), vis = new android.graphics.Rect();
            if (!host.getLocalVisibleRect(vis)) return;   // the part of the library on screen
            float y = vis.top + vis.height() * f, d = host.getResources().getDisplayMetrics().density;
            float band = 28 * d;
            p.setShader(new LinearGradient(0, y - band, 0, y, 0x003FC8F5, 0x403FC8F5, Shader.TileMode.CLAMP));
            c.drawRect(b.left, y - band, b.right, y, p);
            p.setShader(new LinearGradient(b.left, 0, b.right, 0, new int[] {0x003FC8F5, 0xFF3FC8F5, 0xFFFFFFFF, 0xFF3FC8F5, 0x003FC8F5}, null, Shader.TileMode.CLAMP));
            c.drawRect(b.left, y - d, b.right, y + d, p);
        }
        @Override public void setAlpha(int alpha) {}
        @Override public void setColorFilter(ColorFilter cf) {}
        @Override public int getOpacity() { return PixelFormat.TRANSLUCENT; }
    }

    // ---- The 3decker theme's background (Backdrop.deck): pulses along the grid, sparks where it is tapped ----

    private static final Paint PULSE = new Paint(Paint.ANTI_ALIAS_FLAG);
    private static final java.util.List<float[]> TAPS = new java.util.ArrayList<>();

    /** Slow pulses along the grid's lines (field dp, the grid every step dp), at t seconds */
    static void pulses(Canvas c, float fw, float fh, float step, double t) {
        int cols = Math.max(1, (int) (fw / step)), rows = Math.max(1, (int) (fh / step));
        PULSE.setStyle(Paint.Style.STROKE);
        PULSE.setStrokeCap(Paint.Cap.ROUND);
        for (int i = 0; i < 5; i++) {
            double period = 6.5 + i * 1.7;
            long cycle = (long) Math.floor((t + i * 2.3) / period);
            float f = (float) (((t + i * 2.3) % period) / period);
            long seed = cycle * 7919L + i * 104729L;
            boolean across = ((seed >>> 3) & 1) == 0;
            int line = (int) (Math.abs(seed * 31L) % (across ? rows : cols)) + 1;
            float len = across ? fw : fh, tail = 90f, head = -tail + f * (len + 2 * tail);
            float a0 = Math.max(0f, head - tail), a1 = Math.min(len, head);
            if (a1 <= a0) continue;
            int col = i == 2 ? VIOLET : CYAN;
            PULSE.setShader(across
                    ? new LinearGradient(head - tail, 0, head, 0, col & 0x00FFFFFF, col, Shader.TileMode.CLAMP)
                    : new LinearGradient(0, head - tail, 0, head, col & 0x00FFFFFF, col, Shader.TileMode.CLAMP));
            PULSE.setStrokeWidth(1.6f);
            float at = line * step;
            if (across) c.drawLine(a0, at, a1, at, PULSE); else c.drawLine(at, a0, at, a1, PULSE);
            PULSE.setShader(null);
        }
    }

    /** A tap on the 3decker background: sparks run out along the grid from the nearest crossing (field dp); the view redraws for the sparks' time */
    static void tap(View v, float fx, float fy, float step) {
        if (!Motion.on() || !ValueAnimator.areAnimatorsEnabled()) return;
        synchronized (TAPS) {
            if (TAPS.size() > 8) TAPS.remove(0);
            TAPS.add(new float[] {Math.round(fx / step) * step, Math.round(fy / step) * step, android.os.SystemClock.uptimeMillis()});
        }
        ValueAnimator a = ValueAnimator.ofFloat(0f, 1f);
        a.setDuration(TAP_MS + 50);
        a.addUpdateListener(x -> v.invalidate());
        a.start();
    }

    private static final long TAP_MS = 650;

    static void taps(Canvas c, float step) {
        synchronized (TAPS) {
            if (TAPS.isEmpty()) return;
            long now = android.os.SystemClock.uptimeMillis();
            PULSE.setShader(null);
            PULSE.setStyle(Paint.Style.STROKE);
            PULSE.setStrokeCap(Paint.Cap.ROUND);
            for (int i = TAPS.size() - 1; i >= 0; i--) {
                float[] p = TAPS.get(i);
                float age = (now - (long) p[2]) / (float) TAP_MS;
                if (age > 1f || age < 0f) { TAPS.remove(i); continue; }
                float reach = step * 1.6f * age, tail = step * 0.5f, a = 1f - age;
                for (int k = 0; k < 4; k++) {
                    float dx = k == 0 ? 1 : k == 1 ? -1 : 0, dy = k == 2 ? 1 : k == 3 ? -1 : 0;
                    float r0 = Math.max(0f, reach - tail);
                    PULSE.setStrokeWidth(5f); PULSE.setColor(k % 2 == 0 ? CYAN : VIOLET); PULSE.setAlpha(Math.round(90 * a));
                    c.drawLine(p[0] + dx * r0, p[1] + dy * r0, p[0] + dx * reach, p[1] + dy * reach, PULSE);
                    PULSE.setStrokeWidth(1.8f); PULSE.setColor(0xFFFFFFFF); PULSE.setAlpha(Math.round(255 * a));
                    c.drawLine(p[0] + dx * r0, p[1] + dy * r0, p[0] + dx * reach, p[1] + dy * reach, PULSE);
                }
                PULSE.setStyle(Paint.Style.FILL);
                PULSE.setColor(0xFFFFFFFF); PULSE.setAlpha(Math.round(255 * a));
                c.drawCircle(p[0], p[1], 3f * a + 1f, PULSE);
                PULSE.setStyle(Paint.Style.STROKE);
            }
        }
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
