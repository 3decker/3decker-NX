package dev.nxnative.android;

import android.app.Activity;
import android.app.Presentation;
import android.content.Context;
import android.graphics.Bitmap;
import android.graphics.Canvas;
import android.graphics.Color;
import android.graphics.Paint;
import android.graphics.Rect;
import android.os.Bundle;
import android.os.Handler;
import android.os.HandlerThread;
import android.os.SystemClock;
import android.util.Log;
import android.view.Display;
import android.view.MotionEvent;
import android.view.PixelCopy;
import android.view.Surface;
import android.view.SurfaceHolder;
import android.view.SurfaceView;
import android.view.WindowManager;

/**
 * 3DECKER-NX: the lower picture of a Nintendo DS game on the device's second screen, with its touch (NdsTwo says where it is in the game's view). The idea of a DS screen on
 * each display is melonDS Android's (ExternalPresentation, GPL-3.0), no code of it. LibretroDroid draws to one surface only, so the picture is copied from there, up to 60 times a
 * second on a thread of its own: one or two frames later than the upper one. Drawing it straight to the second screen would need a change in LibretroDroid.
 */
final class NdsSecond {
    /** The game's side: its view, where the pictures are, and that the window is gone (both pictures belong on the main screen again) */
    interface Host { SurfaceView view(); NdsTwo place(); void gone(); }

    private static final String TAG = "NdsSecond";
    private static final long FRAME_MS = 16;
    private static final int TALLEST = 768;   // four times the DS's 192 lines

    private final Window window;
    private final Host host;
    private final HandlerThread thread = new HandlerThread("nds-second");
    private final Handler worker;
    private final Paint smooth = new Paint(Paint.FILTER_BITMAP_FLAG);
    private volatile boolean running = true;
    private volatile Surface to;    // the second screen's, null while it has none
    private volatile int toW, toH;
    private Bitmap picture;         // the worker's
    private boolean finger;

    /** The window shown on the device's second screen; null when there is none or Android refuses it */
    static NdsSecond open(Activity a, Host host) {
        Display d = EmuScreens.second(a);
        if (d == null) return null;
        NdsSecond s = new NdsSecond(a, d, host);
        try {
            s.window.show();
        } catch (WindowManager.InvalidDisplayException | WindowManager.BadTokenException e) {
            Log.w(TAG, "display " + d.getDisplayId() + " refused the window: " + e);
            s.close();
            return null;
        }
        s.window.setOnDismissListener(x -> { if (s.running) { s.close(); host.gone(); } });   // its display went away
        Log.i(TAG, "the lower DS picture is on display " + d.getDisplayId());
        return s;
    }

    private NdsSecond(Activity a, Display d, Host host) {
        this.host = host;
        window = new Window(a, d);
        thread.start();
        worker = new Handler(thread.getLooper());
        worker.post(this::copy);
    }

    void close() {
        if (!running) return;
        running = false;
        try { window.dismiss(); } catch (RuntimeException e) { Log.w(TAG, "close: " + e); }
        thread.quitSafely();
    }

    /** The worker: one picture, then the next */
    private void copy() {
        if (!running) return;
        long began = SystemClock.uptimeMillis();
        SurfaceView v = host.view();
        NdsTwo at = host.place();
        Surface from = v == null ? null : v.getHolder().getSurface();
        Rect size = v == null ? null : v.getHolder().getSurfaceFrame();
        // Only a surface that has the size the place was made for: the view takes it at its next layout
        if (to == null || at == null || from == null || !from.isValid() || size.height() != 2 * at.high) { again(began, 100); return; }
        int h = Math.min(TALLEST, NdsTwo.fit(toW, toH)[3]), w = h * 4 / 3;
        if (h < 3) { again(began, 100); return; }
        if (picture == null || picture.getWidth() != w || picture.getHeight() != h) picture = Bitmap.createBitmap(w, h, Bitmap.Config.ARGB_8888);
        try {
            PixelCopy.request(from, new Rect(at.left, at.high, at.left + at.wide, 2 * at.high), picture, r -> {
                if (r == PixelCopy.SUCCESS) draw();
                again(began, r == PixelCopy.SUCCESS ? FRAME_MS : 100);
            }, worker);
        } catch (IllegalArgumentException e) { again(began, 100); }   // the surface went away meanwhile
    }

    private void again(long began, long every) { if (running) worker.postDelayed(this::copy, Math.max(1, every - (SystemClock.uptimeMillis() - began))); }

    private void draw() {
        Surface s = to;
        if (!running || s == null) return;
        try {
            Canvas c = s.lockHardwareCanvas();
            try {
                int[] f = NdsTwo.fit(c.getWidth(), c.getHeight());
                c.drawColor(Color.BLACK);
                c.drawBitmap(picture, null, new Rect(f[0], f[1], f[0] + f[2], f[1] + f[3]), smooth);
            } finally { s.unlockCanvasAndPost(c); }
        } catch (IllegalArgumentException | IllegalStateException ignored) {}   // the surface went away meanwhile
    }

    /** A finger on the second screen is one on the game's view, where the picture was copied from. The first finger only: the DS has one stylus */
    private boolean touch(MotionEvent e, int w, int h) {
        int a = e.getActionMasked();
        SurfaceView v = host.view();
        NdsTwo at = host.place();
        if (v == null || at == null) return true;
        if (a != MotionEvent.ACTION_DOWN && !finger) return true;
        if (a == MotionEvent.ACTION_POINTER_DOWN || a == MotionEvent.ACTION_POINTER_UP && e.getActionIndex() != 0) return true;
        float[] p = at.touch(e.getX(0), e.getY(0), w, h, a == MotionEvent.ACTION_DOWN);
        if (p == null) return true;
        int as = a == MotionEvent.ACTION_POINTER_UP ? MotionEvent.ACTION_UP : a;
        finger = as == MotionEvent.ACTION_DOWN || as == MotionEvent.ACTION_MOVE;
        MotionEvent there = MotionEvent.obtain(e.getDownTime(), e.getEventTime(), as, p[0], p[1], e.getMetaState());
        v.dispatchTouchEvent(there);
        there.recycle();
        return true;
    }

    private final class Window extends Presentation {
        Window(Context c, Display d) { super(c, d); }

        @Override protected void onCreate(Bundle saved) {
            super.onCreate(saved);
            EmuScreens.window(getWindow());
            SurfaceView v = new SurfaceView(getContext());
            v.getHolder().addCallback(new SurfaceHolder.Callback() {
                @Override public void surfaceCreated(SurfaceHolder h) {}
                @Override public void surfaceChanged(SurfaceHolder h, int format, int w, int hi) { toW = w; toH = hi; to = h.getSurface(); }
                @Override public void surfaceDestroyed(SurfaceHolder h) { to = null; }
            });
            v.setOnTouchListener((x, e) -> touch(e, x.getWidth(), x.getHeight()));
            setContentView(v);
            dev.peanuts.ui.Rtl.window(getWindow(), false);
        }
    }
}
