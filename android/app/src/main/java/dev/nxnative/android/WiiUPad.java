package dev.nxnative.android;

import android.app.Activity;
import android.app.Presentation;
import android.content.Context;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.util.Log;
import android.view.Display;
import android.view.MotionEvent;
import android.view.SurfaceHolder;
import android.view.SurfaceView;
import android.view.View;
import android.view.WindowManager;
import android.widget.FrameLayout;

import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.util.Map;

/**
 * 3DECKER-NX: the Wii U GamePad's picture and touch on the device's second screen (Settings › Screens › Wii U GamePad on the second screen; off by default). The idea is
 * WatermelonU's PadPresentation (SapphireRhodonite, MPL-2.0), no code of it. Cemu for Android already draws the GamePad to a surface of its own, for its Show PAD, which splits
 * the one screen; its view model hands out the callback that surface needs (padHolderCallback) and keeps the order with the main one, so a window on the other display is
 * enough and the engine stays as it is.
 * <p>
 * The window never takes the focus: the controller stays with the game. It comes once the game runs (before that there is no renderer to give a surface to), goes while
 * the game is in the background, and is tried again a few times where Android refuses it (Android 17: one window a display).
 */
final class WiiUPad {
    private static final String TAG = "WiiUPad", MODEL = "info.cemu.cemu.emulation.EmulationViewModel", INPUT = "info.cemu.cemu.nativeinterface.NativeInput";
    private static final long EVERY_MS = 500;
    private static final int TRIES = 20;

    private final Activity a;
    private final Handler ui = new Handler(Looper.getMainLooper());
    private Object model;
    private Pad shown;
    private int refused;
    private boolean started;
    private final Runnable look = this::look;

    WiiUPad(Activity a) { this.a = a; }

    void start() { started = true; refused = 0; ui.removeCallbacks(look); ui.post(look); }

    void stop() { started = false; ui.removeCallbacks(look); close(); }

    private void look() {
        if (!started || a.isFinishing() || a.isDestroyed()) return;
        try {
            if (model == null) model = model(a);
            if (shown != null && !shown.isShowing()) shown = null;   // its display went away
            if (model != null && shown == null && ready()) show();
            else if (shown != null && padVisible()) {
                // Show PAD in Cemu's menu: its split view and this window would share one surface. The GamePad stays here, and its surface is given anew
                padHidden();
                close();
                dev.peanuts.ui.Toasts.makeText(a, dev.peanuts.ui.Lang.any(a, "The GamePad is on the second screen."), android.widget.Toast.LENGTH_SHORT).show();
            }
        } catch (ReflectiveOperationException | RuntimeException | LinkageError e) {
            Log.w(TAG, "the GamePad's window: " + e + (e.getCause() == null ? "" : ", " + e.getCause()));
            close();
            return;   // this Cemu is not the one this was written for: it does as it did
        }
        if (refused < TRIES) ui.postDelayed(look, EVERY_MS);
    }

    private void show() throws ReflectiveOperationException {
        Display d = EmuScreens.second(a);
        if (d == null) return;
        Pad p = new Pad(a, d, (SurfaceHolder.Callback) model.getClass().getMethod("getPadHolderCallback").invoke(model), touch());
        try {
            p.show();
            shown = p;
            refused = 0;
            Log.i(TAG, "the GamePad is on display " + d.getDisplayId());
            gamePadThere();
        } catch (WindowManager.InvalidDisplayException | WindowManager.BadTokenException e) {
            if (++refused == 1 || refused == TRIES) Log.w(TAG, "display " + d.getDisplayId() + " refused the GamePad's window: " + e);
        }
    }

    // ---- The touch ----

    private PadTouch finger;

    /** Cemu's touch calls for the GamePad's picture (their last argument: false), with PadTouch's rules between the screen and them */
    private View.OnTouchListener touch() throws ReflectiveOperationException {
        Class<?> c = Class.forName(INPUT);
        Method down = c.getMethod("onTouchDown", int.class, int.class, boolean.class), move = c.getMethod("onTouchMove", int.class, int.class, boolean.class),
                up = c.getMethod("onTouchUp", int.class, int.class, boolean.class);
        PadTouch t = finger = new PadTouch(new PadTouch.Out() {
            @Override public void down(int x, int y) { call(down, x, y, false); }
            @Override public void move(int x, int y) { call(move, x, y, false); }
            @Override public void up(int x, int y) { call(up, x, y, false); }
            @Override public void liftMain() { call(up, 0, 0, true); }
            @Override public void later(Runnable r, long ms) { ui.postDelayed(r, ms); }
        });
        return (v, e) -> {
            int i = e.getActionIndex(), id = e.getPointerId(i), x = Math.round(e.getX(i)), y = Math.round(e.getY(i));
            switch (e.getActionMasked()) {
                case MotionEvent.ACTION_DOWN: case MotionEvent.ACTION_POINTER_DOWN: t.down(id, x, y, e.getEventTime()); break;
                case MotionEvent.ACTION_UP: case MotionEvent.ACTION_POINTER_UP: t.up(id, x, y, e.getEventTime()); break;
                case MotionEvent.ACTION_MOVE: for (int n = 0; n < e.getPointerCount(); n++) t.move(e.getPointerId(n), Math.round(e.getX(n)), Math.round(e.getY(n))); break;
                case MotionEvent.ACTION_CANCEL: t.cancel(); break;
                default: break;
            }
            return true;
        };
    }

    private static void call(Method m, int x, int y, boolean main) {
        try { m.invoke(null, x, y, main); }
        catch (ReflectiveOperationException | RuntimeException e) { Log.w(TAG, m.getName() + ": " + e); }
    }

    /** Cemu gives a touch only to a controller set as the Wii U GamePad: with another type the picture is there and touching it does nothing, so the player is told */
    private void gamePadThere() {
        if (told) return;
        told = true;
        try {
            Object n = Class.forName(INPUT).getMethod("getControllersCount").invoke(null);
            int pads = (Integer) n.getClass().getMethod("getVpadCount").invoke(n);
            if (pads > 0) { Log.i(TAG, "touch: a controller is a GamePad"); return; }
            Log.w(TAG, "touch: no controller is a GamePad");
            dev.peanuts.ui.Toasts.makeText(a, dev.peanuts.ui.Lang.any(a, "To touch the second screen, choose Wii U GamePad as the type of controller 1 in the input settings."),
                    android.widget.Toast.LENGTH_LONG).show();
        } catch (ReflectiveOperationException | RuntimeException | LinkageError e) { Log.w(TAG, "the controllers' types: " + e); }   // the touch works or not as before
    }

    private boolean told;

    private void close() {
        if (finger != null) { finger.cancel(); finger = null; }   // a finger on a window that goes would stay down
        Pad p = shown;
        shown = null;
        if (p != null) try { p.dismiss(); } catch (RuntimeException e) { Log.w(TAG, "close: " + e); }
    }

    // ---- Cemu's view model, by name ----

    /** The game runs: its renderer is there and nothing failed; Cemu's own Show PAD is off */
    private boolean ready() throws ReflectiveOperationException {
        return Boolean.TRUE.equals(value("isEmulationInitialized")) && value("getEmulationError") == null && !padVisible();
    }

    private boolean padVisible() throws ReflectiveOperationException {
        Object menu = value("getSideMenuState");
        return Boolean.TRUE.equals(menu.getClass().getMethod("isPadVisible").invoke(menu));
    }

    private void padHidden() throws ReflectiveOperationException {
        Object m = value("getSideMenuState");
        Class<?> c = m.getClass();
        Object off = c.getConstructor(boolean.class, boolean.class, boolean.class, boolean.class).newInstance(c.getMethod("isMotionEnabled").invoke(m),
                c.getMethod("isTVReplacedWithPad").invoke(m), false, c.getMethod("isInputOverlayVisible").invoke(m));
        model.getClass().getMethod("updateSideMenuState", c).invoke(model, off);
    }

    /** The value of one of its state flows */
    private Object value(String flow) throws ReflectiveOperationException {
        Object f = model.getClass().getMethod(flow).invoke(model);
        Method m = f.getClass().getMethod("getValue");
        m.setAccessible(true);   // public, in a class that is not
        return m.invoke(f);
    }

    /** The activity's EmulationViewModel, null until its screen made it */
    private static Object model(Activity a) throws ReflectiveOperationException {
        Object store = a.getClass().getMethod("getViewModelStore").invoke(a);
        for (Field f : store.getClass().getDeclaredFields()) {
            if (!Map.class.isAssignableFrom(f.getType())) continue;
            f.setAccessible(true);
            for (Object v : ((Map<?, ?>) f.get(store)).values()) if (v != null && MODEL.equals(v.getClass().getName())) return v;
        }
        return null;
    }

    private static final class Pad extends Presentation {
        private final SurfaceHolder.Callback surface;
        private final View.OnTouchListener touch;

        Pad(Context c, Display d, SurfaceHolder.Callback surface, View.OnTouchListener touch) { super(c, d); this.surface = surface; this.touch = touch; }

        @Override protected void onCreate(Bundle saved) {
            super.onCreate(saved);
            EmuScreens.window(getWindow());
            SurfaceView v = new SurfaceView(getContext());
            v.setOnTouchListener(touch);
            v.getHolder().addCallback(surface);
            setContentView(v, new FrameLayout.LayoutParams(FrameLayout.LayoutParams.MATCH_PARENT, FrameLayout.LayoutParams.MATCH_PARENT));
        }
    }
}
