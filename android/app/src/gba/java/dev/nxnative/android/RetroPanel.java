package dev.nxnative.android;

import android.app.Presentation;
import android.content.Context;
import android.content.SharedPreferences;
import android.graphics.drawable.ColorDrawable;
import android.os.BatteryManager;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.util.Log;
import android.view.Display;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.view.WindowManager;
import android.widget.Button;
import android.widget.FrameLayout;
import android.widget.LinearLayout;
import android.widget.TextView;

import androidx.activity.ComponentActivity;
import androidx.lifecycle.DefaultLifecycleObserver;
import androidx.lifecycle.Lifecycle;
import androidx.lifecycle.LifecycleOwner;

import java.util.Date;
import java.util.List;

import dev.peanuts.GuardCover;
import dev.peanuts.ui.Lang;
import dev.peanuts.ui.PUi;

/**
 * 3DECKER-NX: big buttons on a handheld's second screen for the consoles with one screen (Game Boy to PSP, Nintendo 64), which left it empty: save a state, load one, fast
 * forward and the menu, with the time and the battery. The idea of quick actions below the game is PPSSPP Duo's and retro-ds's (GPL), no code of them. The player turns it on in the
 * pause menu; off by default. The window never takes the focus (the controller stays with the game), rests like the other pages (GuardCover) and draws nothing by itself but
 * the clock, so the game keeps its speed.
 */
final class RetroPanel {
    private static final String TAG = "RetroPanel";
    private static final long TICK_MS = 1000;

    private final ComponentActivity a;
    private final RetroPlay play;
    private final RetroPlay.Host host;
    private final Runnable menu;
    private final Handler ui = new Handler(Looper.getMainLooper());
    private Window shown;
    private boolean on, loaded;
    private final Runnable tick = this::tick;

    RetroPanel(ComponentActivity a, RetroPlay play, RetroPlay.Host host, Runnable menu) {
        this.a = a;
        this.play = play;
        this.host = host;
        this.menu = menu;
        on = prefs().getBoolean("panel", false);
        a.getLifecycle().addObserver(new DefaultLifecycleObserver() {
            @Override public void onStart(LifecycleOwner o) { look(); }
            @Override public void onStop(LifecycleOwner o) { close(); }   // not over what the player opens there
        });
    }

    /** One choice for every console */
    private SharedPreferences prefs() { return a.getSharedPreferences("tdx_retro_second", Context.MODE_PRIVATE); }

    /** The game's first picture is there */
    void started() { loaded = true; look(); }

    /** The pause menu's line, on a device with a second screen */
    void menu(List<String> items, List<Runnable> acts) {
        if (shown == null && EmuScreens.second(a) == null) return;
        items.add(Lang.any(a, on ? "Hide the buttons on the second screen" : "Buttons on the second screen"));
        acts.add(() -> {
            on = !on;
            prefs().edit().putBoolean("panel", on).apply();
            look();
            if (on && shown == null) dev.peanuts.ui.Toasts.makeText(a, Lang.any(a, "The second screen could not be used."), android.widget.Toast.LENGTH_SHORT).show();
        });
    }

    private void look() {
        boolean want = on && loaded && !a.isFinishing() && a.getLifecycle().getCurrentState().isAtLeast(Lifecycle.State.STARTED);
        if (!want) { close(); return; }
        if (shown != null) return;
        Display d = EmuScreens.second(a);
        if (d == null) return;
        Window w = new Window(a, d);
        try { w.show(); }
        catch (WindowManager.InvalidDisplayException | WindowManager.BadTokenException e) { Log.w(TAG, "display " + d.getDisplayId() + " refused the buttons: " + e); return; }
        w.setOnDismissListener(x -> { if (shown == w) { shown = null; ui.removeCallbacks(tick); } });   // its display went away
        shown = w;
        Log.i(TAG, "the buttons are on display " + d.getDisplayId());
        ui.removeCallbacks(tick);
        tick();
    }

    private void close() {
        ui.removeCallbacks(tick);
        Window w = shown;
        shown = null;
        if (w != null) try { w.dismiss(); } catch (RuntimeException e) { Log.w(TAG, "close: " + e); }
    }

    private void tick() {
        if (shown == null) return;
        shown.words();
        ui.postDelayed(tick, TICK_MS);
    }

    /** A button's work, only while the game runs: with a menu open the buttons wait */
    private View.OnClickListener act(Runnable r) { return v -> { if (host.playing()) { r.run(); if (shown != null) shown.words(); } }; }

    private final class Window extends Presentation {
        private TextView status;
        private Button fast;

        Window(Context c, Display d) { super(c, d, R.style.Theme_Banana); }

        @Override protected void onCreate(Bundle saved) {
            super.onCreate(saved);
            Context c = getContext();
            dev.peanuts.ui.Themes.apply(c);   // a presentation's context starts from the display's, not the game's
            EmuScreens.window(getWindow());
            int back = PUi.col(c, R.color.bn_bg), gap = PUi.dp(c, 12);
            getWindow().setBackgroundDrawable(new ColorDrawable(back));
            LinearLayout page = new LinearLayout(c);
            page.setOrientation(LinearLayout.VERTICAL);
            page.setPadding(gap, gap, gap, gap);
            page.setBackgroundColor(back);
            status = PUi.text(c, "", 16, R.color.bn_text_2, 600);
            status.setGravity(Gravity.CENTER);
            page.addView(status, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, PUi.dp(c, 40)));
            fast = big(c, "", PUi.Kind.TONAL, act(play::fastToggle));
            page.addView(two(c, big(c, Lang.any(a, "Save state"), PUi.Kind.TONAL, act(() -> play.openSlots(true))), big(c, Lang.any(a, "Load state"), PUi.Kind.TONAL, act(() -> play.openSlots(false)))), row());
            page.addView(two(c, fast, big(c, Lang.any(a, "Menu"), PUi.Kind.TONAL, act(menu))), row());
            FrameLayout root = new FrameLayout(c);
            root.addView(page);
            GuardCover rest = GuardCover.of(c, getDisplay());   // the page never changes but for the clock: black after a while, a tap brings it back
            if (rest != null) root.addView(rest, new FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
            setContentView(root);
        }

        private LinearLayout.LayoutParams row() { return new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, 0, 1); }

        private Button big(Context c, String words, PUi.Kind k, View.OnClickListener l) {
            Button b = PUi.button(c, words, k, l);
            b.setTextSize(20);
            b.setSingleLine(false);
            return b;
        }

        private LinearLayout two(Context c, View x, View y) {
            LinearLayout r = PUi.row(c);
            for (View v : new View[] {x, y}) {
                LinearLayout.LayoutParams p = new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.MATCH_PARENT, 1);
                int m = PUi.dp(c, 6);
                p.setMargins(m, m, m, m);
                r.addView(v, p);
            }
            return r;
        }

        void words() {
            String f = play.fastWords();
            if (!f.contentEquals(fast.getText())) fast.setText(f);
            BatteryManager m = a.getSystemService(BatteryManager.class);
            int left = m == null ? -1 : m.getIntProperty(BatteryManager.BATTERY_PROPERTY_CAPACITY);
            String s = android.text.format.DateFormat.getTimeFormat(a).format(new Date()) + (left > 0 && left <= 100 ? "   ·   " + left + " %" : "");
            if (!s.contentEquals(status.getText())) status.setText(s);
        }
    }
}
