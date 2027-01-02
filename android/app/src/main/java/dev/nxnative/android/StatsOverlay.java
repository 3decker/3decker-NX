package dev.nxnative.android;

import android.app.Activity;
import android.os.Build;
import android.os.Handler;
import android.os.Looper;
import android.view.Gravity;
import android.view.View;
import android.view.WindowInsets;
import android.widget.FrameLayout;
import android.widget.TextView;

import java.util.List;
import java.util.Locale;

import dev.peanuts.overlay.Hud;
import dev.peanuts.ui.Lang;

/**
 * 3DECKER-NX: the Switch games' overlay (Overlay, Hud) over another console's game, with the player's own settings for it: the same switch, place, style, size and items
 * (Prefs, the Overlay settings). For any screen that has a FrameLayout over its game:
 *
 * <pre>
 *   stats = new StatsOverlay(this, root, source);   // once the game's view is in root
 *   stats.resume();                                 // in onResume, and here when the screen is already in front
 *   stats.pause();                                  // in onPause
 *   stats.menu(items, acts);                        // the pause menu's line, Show or Hide
 * </pre>
 *
 * Off, this object and its source are all there is: no view, no clock, nothing read. Everything is called on the main thread. Only what is known is shown: the frame
 * rate is the source's count, and a console without a true one shows no rate; the rest is the phone's and this process's own.
 */
public final class StatsOverlay {
    /** What the screen knows of its game. Asked twice a second, only while the overlay is on and the screen in front */
    public interface Source {
        /**
         * The pictures the game itself has finished since it was opened: not the screen's refreshes, and not a picture shown again. Less than 1: not known, and then no rate
         * is shown. Cheap, and safe while the game's thread runs
         */
        long frames();

        /** False while a menu is open or the game is not there yet: nothing is read, and what is shown stays */
        default boolean playing() { return true; }

        /** The GPU driver the game runs on, for the driver's line: "" the phone's own, null: nothing to say */
        default String driver() { return null; }
    }

    private static final long EVERY_MS = 500;

    private final Activity a;
    private final FrameLayout root;
    private final Source source;
    private boolean front;
    private Shown shown;   // null: off

    public StatsOverlay(Activity a, FrameLayout root, Source source) {
        this.a = a;
        this.root = root;
        this.source = source;
    }

    public void resume() { front = true; look(); }

    public void pause() { front = false; look(); }

    /** The pause menu's line: the same switch as the Overlay settings' first one */
    public void menu(List<String> items, List<Runnable> acts) {
        boolean on = Prefs.overlay(a);
        items.add(Lang.any(a, on ? "Hide the overlay over the game" : "Show the overlay over the game"));
        acts.add(() -> { Prefs.overlay(a, !on); look(); });
    }

    private void look() {
        boolean want = front && Prefs.overlay(a);
        if (want == (shown != null)) return;
        if (want) shown = new Shown();
        else { shown.close(); shown = null; }
    }

    /** The overlay while it is on */
    private final class Shown implements Runnable {
        private final Handler clock = new Handler(Looper.getMainLooper());
        private final Overlay stats = new Overlay(a, source);
        private final TextView view = Overlay.text(a, Gravity.TOP | Gravity.END, 0.85f);
        private String key;
        private int ticks;

        Shown() {
            view.setVisibility(View.GONE);
            view.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);   // numbers that change twice a second
            root.addView(view, new FrameLayout.LayoutParams(FrameLayout.LayoutParams.WRAP_CONTENT, FrameLayout.LayoutParams.WRAP_CONTENT));
            String driver = source.driver();
            if (driver != null) Hud.driver(driver);
            clock.post(this);
        }

        void close() {
            clock.removeCallbacks(this);
            root.removeView(view);
        }

        @Override public void run() {
            clock.postDelayed(this, EVERY_MS);
            if (!source.playing()) { stats.still(); return; }
            CharSequence t = stats.tick();
            view.setVisibility(t != null ? View.VISIBLE : View.GONE);
            if (t != null) {
                String k = Overlay.key(t);
                if (!k.equals(key)) { view.setText(t); key = k; }   // the same text again would lay the window out again for nothing
                place();
            }
            if (ticks++ % 10 == 9) android.util.Log.i("nxoverlay", String.format(Locale.ROOT, "[overlay] game pictures %.1f a second, %d since it was opened", stats.lastRate(), source.frames()));
        }

        /** The player's place and style (Hud.margins), clear of the window's round corners and the camera (OverlayInset), as over a Switch game */
        private void place() {
            int left = 0, right = 0, top = 0;
            WindowInsets in = root.getRootWindowInsets();
            if (in != null) {
                int tl = 0, tr = 0;
                if (Build.VERSION.SDK_INT >= 31) {
                    android.view.RoundedCorner l = in.getRoundedCorner(android.view.RoundedCorner.POSITION_TOP_LEFT), r = in.getRoundedCorner(android.view.RoundedCorner.POSITION_TOP_RIGHT);
                    tl = l == null ? 0 : l.getRadius(); tr = r == null ? 0 : r.getRadius();
                }
                android.view.DisplayCutout cut = in.getDisplayCutout();
                int cl = cut == null ? 0 : cut.getSafeInsetLeft(), ct = cut == null ? 0 : cut.getSafeInsetTop(), cr = cut == null ? 0 : cut.getSafeInsetRight();
                int[] l = OverlayInset.topLeft(tl, cl, ct), r = OverlayInset.topRight(tr, cr, ct);
                left = l[0]; right = r[0]; top = Math.max(l[1], r[1]);
            }
            int[] m = Hud.margins(view, view.getMeasuredHeight(), left, top, right);
            int gravity = Hud.gravity(a);
            boolean bottom = (gravity & Gravity.VERTICAL_GRAVITY_MASK) == Gravity.BOTTOM;
            FrameLayout.LayoutParams lp = (FrameLayout.LayoutParams) view.getLayoutParams();
            int t = bottom ? 0 : m[1], b = bottom ? m[1] : 0;
            if (lp.gravity == gravity && lp.leftMargin == m[0] && lp.rightMargin == m[2] && lp.topMargin == t && lp.bottomMargin == b) return;
            lp.gravity = gravity;
            lp.leftMargin = m[0]; lp.rightMargin = m[2]; lp.topMargin = t; lp.bottomMargin = b;
            view.setLayoutParams(lp);
        }
    }
}
