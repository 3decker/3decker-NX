package dev.nxnative.android;

import android.app.Activity;
import android.app.Presentation;
import android.content.Context;
import android.hardware.display.DisplayManager;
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

import dev.peanuts.Screens;

/**
 * 3DECKER-NX: the Wii U GamePad's picture and touch on the device's second screen (Settings › Screens › Wii U GamePad on the second screen; off by default). The idea is
 * WatermelonU's PadPresentation (SapphireRhodonite, MPL-2.0), no code of it. Cemu for Android already draws the GamePad to a surface of its own, for its Show PAD, which splits
 * the one screen; its view model hands out the callback that surface needs (padHolderCallback) and keeps the order with the main one, so a window on the other display is
 * enough and the engine stays as it is.
 * <p>
 * The window never takes the focus: the controller stays with the game. It comes once the game runs (before that there is no renderer to give a surface to), goes while
 * the game is in the background, and is tried again a few times where Android refuses it (Android 17: one window a display). A screen that is connected or taken away
 * while the game runs is followed.
 * <p>
 * Cemu's Replace TV with PAD changes the two pictures' places while the window is there (our patch, NativeEmulation.setPadOnOwnScreen; an engine without it shows the GamePad on
 * both). With a TV and Settings › TV and monitors › Play on the TV, the window goes to the TV and starts that way: the game on the TV, the GamePad under the player's finger.
 */
final class WiiUPad {
    private static final String TAG = "WiiUPad", MODEL = "info.cemu.cemu.emulation.EmulationViewModel", INPUT = "info.cemu.cemu.nativeinterface.NativeInput",
            ENGINE = "info.cemu.cemu.nativeinterface.NativeEmulation", SETTINGS = "info.cemu.cemu.nativeinterface.NativeSettings";
    private static final long EVERY_MS = 500;
    private static final int TRIES = 20, STRETCH = 1;   // NativeSettings.FullscreenScaling

    private final Activity a;
    private final Handler ui = new Handler(Looper.getMainLooper());
    private Object model;
    private Pad shown;
    private int refused;
    private boolean started;
    private final Runnable look = this::look;

    private final DisplayManager.DisplayListener displays = new DisplayManager.DisplayListener() {
        @Override public void onDisplayAdded(int id) { refused = 0; again(); }
        @Override public void onDisplayRemoved(int id) { refused = 0; again(); }
        @Override public void onDisplayChanged(int id) { again(); }
    };

    WiiUPad(Activity a) { this.a = a; }

    void start() {
        if (!started) a.getSystemService(DisplayManager.class).registerDisplayListener(displays, ui);
        started = true;
        refused = 0;
        again();
    }

    void stop() {
        if (started) a.getSystemService(DisplayManager.class).unregisterDisplayListener(displays);
        started = false;
        ui.removeCallbacks(look);
        close();
    }

    private void again() { if (started) { ui.removeCallbacks(look); ui.post(look); } }

    /** Where the window goes now: the TV a game may play on, else the device's second screen; null: nowhere */
    private Display where() {
        Display own = Compat.display(a);
        Display tv = own != null && own.getDisplayId() == Display.DEFAULT_DISPLAY && engine("setPadOnOwnScreen", boolean.class) != null ? Screens.playTv(a) : null;
        return tv != null ? tv : EmuScreens.second(a);
    }

    private void look() {
        if (!started || a.isFinishing() || a.isDestroyed()) return;
        try {
            Display to = where();
            if (shown != null) {
                Display on = shown.getDisplay(), own = Compat.display(a);
                // Gone, now the game's own, or another one is wanted. With no wish (a TV the system fills was connected) it stays
                if (!shown.isShowing() || !on.isValid() || own != null && own.getDisplayId() == on.getDisplayId() || to != null && to.getDisplayId() != on.getDisplayId()) close();
            }
            if (shown == null && to == null) return;   // one screen: nothing to do until another is connected (displays)
            if (model == null) model = model(a);
            if (model != null && shown == null && ready()) show(to);
            else if (shown != null && padVisible()) {
                // Show PAD in Cemu's menu: its split view and this window would share one surface. The GamePad stays here, and its surface is given anew
                padHidden();
                close();
                toast("The GamePad is on the second screen.", android.widget.Toast.LENGTH_SHORT);
            }
        } catch (ReflectiveOperationException | RuntimeException | LinkageError e) {
            Log.w(TAG, "the GamePad's window: " + e + (e.getCause() == null ? "" : ", " + e.getCause()));
            close();
            return;   // this Cemu is not the one this was written for: it does as it did
        }
        ui.removeCallbacks(look);
        if (refused < TRIES) ui.postDelayed(look, EVERY_MS);
    }

    private void show(Display d) throws ReflectiveOperationException {
        boolean tv = !Screens.ownScreen(a, d);
        Pad p = new Pad(a, d, (SurfaceHolder.Callback) model.getClass().getMethod("getPadHolderCallback").invoke(model), touch());
        p.setOnDismissListener(x -> { if (shown == p) { close(); again(); } });   // its display went away: Android closed it, and the finger on it never lifts
        ownScreen(true);
        try {
            p.show();
            shown = p;
            refused = 0;
            Log.i(TAG, (tv ? "the TV's picture is on display " : "the GamePad is on display ") + d.getDisplayId());
            if (tv) {
                onTv = true;
                before = replaced();
                replace(tvSwap);
                if (!told) toast("The TV shows the game and this screen the GamePad.", android.widget.Toast.LENGTH_LONG);
                told = true;
            } else gamePadThere();
        } catch (WindowManager.InvalidDisplayException | WindowManager.BadTokenException e) {
            if (++refused == 1 || refused == TRIES) Log.w(TAG, "display " + d.getDisplayId() + " refused the GamePad's window: " + e);
        }
        if (shown == null) ownScreen(false);   // Cemu's own Show PAD, in one screen, stays as it is
    }

    // ---- Which screen shows which picture ----

    private boolean onTv, before, tvSwap = true;   // tvSwap: what the player last had on the TV

    private static Method engine(String name, Class<?>... with) {
        try { return Class.forName(ENGINE).getMethod(name, with); } catch (ReflectiveOperationException | LinkageError e) { return null; }   // an engine without our patch
    }

    private static void ownScreen(boolean on) {
        Method m = engine("setPadOnOwnScreen", boolean.class);
        if (m != null) try { m.invoke(null, on); } catch (ReflectiveOperationException | RuntimeException e) { Log.w(TAG, "own screen: " + e); }
    }

    private boolean replaced() throws ReflectiveOperationException {
        Object m = value("getSideMenuState");
        return (Boolean) m.getClass().getMethod("isTVReplacedWithPad").invoke(m);
    }

    /** This window shows the TV's picture, which is no touch screen: a finger on it must not lift the one on the GamePad, on the main screen */
    private boolean swapped() {
        try { return engine("setPadOnOwnScreen", boolean.class) != null && replaced(); }
        catch (ReflectiveOperationException | RuntimeException e) { return false; }
    }

    /** Replace TV with PAD, as Cemu's menu does it: its check mark and the engine */
    private void replace(boolean on) throws ReflectiveOperationException {
        menu(on, padVisible());
        Method m = engine("setReplaceTVWithPadView", boolean.class);
        if (m != null) m.invoke(null, on);
    }

    private void toast(String words, int length) { dev.peanuts.ui.Toasts.makeText(a, dev.peanuts.ui.Lang.any(a, words), length).show(); }

    /** The GamePad's picture in a window of w x h: Cemu's word, else its rule */
    private static PadArea area(int w, int h) {
        int[] said = null;
        boolean stretched = false;
        try {
            Method m = engine("getPadImageArea");
            if (m != null) said = (int[]) m.invoke(null);
            Class<?> s = Class.forName(SETTINGS);
            stretched = (Integer) s.getMethod("getFullscreenScaling").invoke(null) == STRETCH;
        } catch (ReflectiveOperationException | RuntimeException | LinkageError e) { Log.w(TAG, "the picture's area: " + e); }
        return PadArea.in(w, h, said, stretched);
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
        PadArea[] at = {null};
        return (v, e) -> {
            int act = e.getActionMasked(), i = e.getActionIndex(), id = e.getPointerId(i);
            if (act == MotionEvent.ACTION_DOWN) t.fresh();
            if (at[0] == null || act == MotionEvent.ACTION_DOWN || act == MotionEvent.ACTION_POINTER_DOWN) at[0] = area(v.getWidth(), v.getHeight());
            PadArea p = at[0];
            int x = p.x(e.getX(i)), y = p.y(e.getY(i));
            switch (act) {
                case MotionEvent.ACTION_DOWN: case MotionEvent.ACTION_POINTER_DOWN: if (p.on(e.getX(i), e.getY(i)) && !swapped()) t.down(id, x, y, e.getEventTime()); break;
                case MotionEvent.ACTION_UP: case MotionEvent.ACTION_POINTER_UP: t.up(id, x, y, e.getEventTime()); break;
                case MotionEvent.ACTION_MOVE: for (int n = 0; n < e.getPointerCount(); n++) t.move(e.getPointerId(n), p.x(e.getX(n)), p.y(e.getY(n))); break;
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
            toast("To touch the second screen, choose Wii U GamePad as the type of controller 1 in the input settings.", android.widget.Toast.LENGTH_LONG);
        } catch (ReflectiveOperationException | RuntimeException | LinkageError e) { Log.w(TAG, "the controllers' types: " + e); }   // the touch works or not as before
    }

    private boolean told;

    private void close() {
        if (finger != null) { finger.cancel(); finger = null; }   // a finger on a window that goes would stay down
        Pad p = shown;
        shown = null;
        if (p == null) return;
        try { p.dismiss(); } catch (RuntimeException e) { Log.w(TAG, "close: " + e); }
        ownScreen(false);
        if (!onTv) return;
        onTv = false;
        try {
            tvSwap = replaced();
            replace(before);   // the game's picture is on the device again
        } catch (ReflectiveOperationException | RuntimeException | LinkageError e) { Log.w(TAG, "the screens' places: " + e); }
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

    private void padHidden() throws ReflectiveOperationException { menu(replaced(), false); }

    private void menu(boolean replaced, boolean pad) throws ReflectiveOperationException {
        Object m = value("getSideMenuState");
        Class<?> c = m.getClass();
        Object off = c.getConstructor(boolean.class, boolean.class, boolean.class, boolean.class).newInstance(c.getMethod("isMotionEnabled").invoke(m),
                replaced, pad, c.getMethod("isInputOverlayVisible").invoke(m));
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
            dev.peanuts.ui.Rtl.window(getWindow(), false);
        }
    }
}
