package dev.nxnative.android;

import android.annotation.SuppressLint;
import android.content.Context;
import android.graphics.Bitmap;
import android.graphics.Canvas;
import android.graphics.Color;
import android.graphics.Paint;
import android.graphics.Rect;
import android.os.Handler;
import android.os.HandlerThread;
import android.os.SystemClock;
import android.view.MotionEvent;
import android.view.PixelCopy;
import android.view.Surface;
import android.view.SurfaceHolder;
import android.view.SurfaceView;

/**
 * 3DECKER-NX: the magnifier of the second screen: a part of the game's picture (a map, a score), larger. The idea is PPSSPP Duo's (GPL), no code of it. As NdsSecond, the picture is
 * copied from the game's surface on a thread of its own, here 30 times a second and only the part shown, so any emulator that draws to a SurfaceView has it and none of them changes.
 * With no part chosen it shows the whole picture, and a finger drawn over it chooses the part.
 */
@SuppressLint("ViewConstructor")
final class SecondZoom extends SurfaceView implements SurfaceHolder.Callback {
    /** The page around it */
    interface Host { SurfaceView picture(); boolean playing(); void chosen(ZoomArea area); }

    private static final long FRAME_MS = 33, STILL_MS = 250;   // a game that waits in a menu does not move
    private static final int TALLEST = 1080;

    private final Host host;
    private final Paint smooth = new Paint(Paint.FILTER_BITMAP_FLAG), line = new Paint();
    private HandlerThread thread;
    private volatile Handler worker;
    private volatile Surface to;
    private volatile ZoomArea area;
    private volatile float[] drag;          // {x0, y0, x1, y1} while the finger is down
    private volatile int gameW, gameH;
    private Bitmap picture;                 // the worker's

    SecondZoom(Context c, ZoomArea area, Host host) {
        super(c);
        this.area = area;
        this.host = host;
        line.setStyle(Paint.Style.STROKE);
        line.setColor(Color.YELLOW);
        line.setStrokeWidth(3 * c.getResources().getDisplayMetrics().density);
        getHolder().addCallback(this);
    }

    /** null: the whole picture, to choose from */
    void area(ZoomArea a) { area = a; drag = null; }

    @Override public void surfaceCreated(SurfaceHolder h) {
        thread = new HandlerThread("second-zoom");
        thread.start();
        worker = new Handler(thread.getLooper());
        worker.post(this::copy);
    }

    @Override public void surfaceChanged(SurfaceHolder h, int format, int w, int high) { to = h.getSurface(); }

    @Override public void surfaceDestroyed(SurfaceHolder h) {
        to = null;
        worker = null;
        thread.quitSafely();
    }

    private void again(Handler on, long began, long every) {
        if (worker == on) on.postDelayed(this::copy, Math.max(1, every - (SystemClock.uptimeMillis() - began)));
    }

    /** The worker: one picture, then the next */
    private void copy() {
        Handler on = worker;
        if (on == null || on.getLooper() != android.os.Looper.myLooper()) return;
        long began = SystemClock.uptimeMillis();
        SurfaceView v = host.picture();
        Surface from = v == null ? null : v.getHolder().getSurface();
        Rect size = v == null ? null : v.getHolder().getSurfaceFrame();
        if (to == null || from == null || !from.isValid() || size.width() < 2 || size.height() < 2) { again(on, began, STILL_MS); return; }
        ZoomArea a = area;
        int[] part = a == null ? new int[] {0, 0, size.width(), size.height()} : a.in(size.width(), size.height());
        int w = part[2] - part[0], h = part[3] - part[1];
        float k = Math.min(1, (float) TALLEST / Math.max(w, h));
        w = Math.max(1, Math.round(w * k));
        h = Math.max(1, Math.round(h * k));
        gameW = size.width();
        gameH = size.height();
        if (picture == null || picture.getWidth() != w || picture.getHeight() != h) picture = Bitmap.createBitmap(w, h, Bitmap.Config.ARGB_8888);
        try {
            PixelCopy.request(from, new Rect(part[0], part[1], part[2], part[3]), picture, r -> {
                if (r == PixelCopy.SUCCESS && a == area) draw();
                again(on, began, r == PixelCopy.SUCCESS && (host.playing() || drag != null) ? FRAME_MS : STILL_MS);
            }, on);
        } catch (IllegalArgumentException e) { again(on, began, STILL_MS); }   // the surface went away meanwhile
    }

    private void draw() {
        Surface s = to;
        if (s == null) return;
        try {
            Canvas c = s.lockHardwareCanvas();
            try {
                int[] f = ZoomArea.fit(picture.getWidth(), picture.getHeight(), c.getWidth(), c.getHeight());
                c.drawColor(Color.BLACK);
                c.drawBitmap(picture, null, new Rect(f[0], f[1], f[0] + f[2], f[1] + f[3]), smooth);
                float[] d = drag;
                if (d != null) c.drawRect(Math.min(d[0], d[2]), Math.min(d[1], d[3]), Math.max(d[0], d[2]), Math.max(d[1], d[3]), line);
            } finally { s.unlockCanvasAndPost(c); }
        } catch (IllegalArgumentException | IllegalStateException ignored) {}   // the surface went away meanwhile
    }

    /** Only while a part is being chosen: a part already shown takes no touch */
    @SuppressLint("ClickableViewAccessibility")
    @Override public boolean onTouchEvent(MotionEvent e) {
        if (area != null) return true;
        float[] d = drag;
        switch (e.getActionMasked()) {
            case MotionEvent.ACTION_DOWN: drag = new float[] {e.getX(), e.getY(), e.getX(), e.getY()}; break;
            case MotionEvent.ACTION_MOVE: if (d != null) drag = new float[] {d[0], d[1], e.getX(), e.getY()}; break;
            case MotionEvent.ACTION_UP: {
                drag = null;
                ZoomArea a = d == null ? null : ZoomArea.drag(d[0], d[1], e.getX(), e.getY(), gameW, gameH, getWidth(), getHeight());
                if (a != null) host.chosen(a);
                break;
            }
            case MotionEvent.ACTION_CANCEL: drag = null; break;
            default: break;
        }
        return true;
    }
}
