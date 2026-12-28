package dev.nxnative.android;

import android.app.Activity;
import android.app.Presentation;
import android.content.Context;
import android.graphics.drawable.ColorDrawable;
import android.os.BatteryManager;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.util.Log;
import android.view.Display;
import android.view.Gravity;
import android.view.SurfaceView;
import android.view.View;
import android.view.ViewGroup;
import android.view.WindowManager;
import android.widget.Button;
import android.widget.FrameLayout;
import android.widget.LinearLayout;
import android.widget.TextView;


import dev.peanuts.GuardCover;
import dev.peanuts.ui.Lang;
import dev.peanuts.ui.PUi;

/**
 * 3DECKER-NX: the window on a handheld's second screen for the emulators whose games have one picture (RetroPanel, GcPanel): big buttons with the time and the battery, and two pages
 * behind them, a guide (SecondGuide) and a magnifier of the game's picture (SecondZoom). It never takes the focus (the controller stays with the game) and rests like the other
 * pages (GuardCover); the magnifier does not, it moves with the game. The buttons draw nothing by themselves but the clock.
 */
final class SecondWindow extends Presentation {
    private static final String TAG = "SecondWindow";
    private static final int BUTTONS = 0, GUIDE = 1, ZOOM = 2;
    private static final long TICK_MS = 1000;

    /** The game behind it. The page outlives a window: the picker's screen closes it, and it comes back where it was */
    abstract static class Game {
        private int page = BUTTONS;

        /** The game runs now, no menu over it: only then do the buttons work */
        abstract boolean playing();
        /** The view the game draws to, null while there is none */
        abstract SurfaceView picture();
        /** This game's name in the settings: its guide, its part of the picture */
        abstract String key();
        /** The emulator's own buttons */
        abstract int buttons();
        abstract String words(int button);
        abstract void press(int button);
    }

    private final Activity a;
    private final Game game;
    private final Handler ui = new Handler(Looper.getMainLooper());
    private final Runnable tick = this::tick;
    private FrameLayout stage;
    private GuardCover rest;
    private TextView status;
    private Button[] own = {};
    private volatile SurfaceView picture;   // asked for on the main thread, read on the magnifier's
    private volatile boolean playing;

    /** The window on the device's second screen; null when there is none or Android refuses it. gone: its display went away, or it was closed */
    static SecondWindow open(Activity a, Game game, Runnable gone) {
        Display d = EmuScreens.second(a);
        if (d == null) return null;
        SecondWindow w = new SecondWindow(a, d, game);
        try { w.show(); }
        catch (WindowManager.InvalidDisplayException | WindowManager.BadTokenException e) { Log.w(TAG, "display " + d.getDisplayId() + " refused the buttons: " + e); return null; }
        w.setOnDismissListener(x -> { w.ui.removeCallbacks(w.tick); gone.run(); });
        Log.i(TAG, "the buttons are on display " + d.getDisplayId());
        w.tick();
        return w;
    }

    private SecondWindow(Activity a, Display d, Game game) {
        super(a, d, R.style.Theme_Banana);
        this.a = a;
        this.game = game;
    }

    void close() { try { dismiss(); } catch (RuntimeException e) { Log.w(TAG, "close: " + e); } }

    @Override protected void onCreate(Bundle saved) {
        super.onCreate(saved);
        Context c = getContext();
        dev.peanuts.ui.Themes.apply(c);   // a presentation's context starts from the display's, not the game's
        EmuScreens.window(getWindow());
        int back = PUi.col(c, R.color.bn_bg);
        getWindow().setBackgroundDrawable(new ColorDrawable(back));
        FrameLayout root = new FrameLayout(c);
        root.setBackgroundColor(back);
        stage = new FrameLayout(c);
        root.addView(stage, new FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
        rest = GuardCover.of(c, getDisplay());   // the page never changes but for the clock: black after a while, a tap brings it back
        if (rest != null) root.addView(rest, new FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
        setContentView(root);
        dev.peanuts.ui.Rtl.window(getWindow(), false);
        page(game.page);
    }

    private void page(int p) {
        game.page = p;
        own = new Button[0];
        status = null;
        stage.removeAllViews();
        if (rest != null) rest.on(p != ZOOM);
        stage.addView(p == GUIDE ? guide() : p == ZOOM ? zoom() : buttons(), new FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
        words();
    }

    private void tick() {
        words();
        ui.removeCallbacks(tick);
        ui.postDelayed(tick, TICK_MS);
    }

    // ---- The buttons

    private View buttons() {
        Context c = getContext();
        int gap = PUi.dp(c, 12);
        LinearLayout page = new LinearLayout(c);
        page.setOrientation(LinearLayout.VERTICAL);
        page.setPadding(gap, gap, gap, gap);
        status = PUi.text(c, "", 16, R.color.bn_text_2, 600);
        status.setGravity(Gravity.CENTER);
        page.addView(status, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, PUi.dp(c, 40)));
        int n = game.buttons();
        own = new Button[n];
        View[] all = new View[n + 2];
        for (int i = 0; i < n; i++) {
            int button = i;
            all[i] = own[i] = big(c, "", v -> { if (game.playing()) { game.press(button); words(); } });   // with a menu open the buttons wait
        }
        all[n] = big(c, Lang.any(c, "Guide"), v -> page(GUIDE));
        all[n + 1] = big(c, Lang.any(c, "Magnifier"), v -> page(ZOOM));
        for (int i = 0; i < all.length; i += 2) {
            LinearLayout r = PUi.row(c);
            for (int j = i; j < Math.min(all.length, i + 2); j++) {
                LinearLayout.LayoutParams p = new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.MATCH_PARENT, 1);
                int m = PUi.dp(c, 6);
                p.setMargins(m, m, m, m);
                r.addView(all[j], p);
            }
            page.addView(r, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, 0, 1));
        }
        return page;
    }

    private static Button big(Context c, String words, View.OnClickListener l) {
        Button b = PUi.button(c, words, PUi.Kind.TONAL, l);
        b.setTextSize(20);
        b.setSingleLine(false);
        return b;
    }

    /** What the buttons and the clock say now */
    private void words() {
        picture = game.picture();
        playing = game.playing();
        for (int i = 0; i < own.length; i++) {
            String w = game.words(i);
            if (!w.contentEquals(own[i].getText())) own[i].setText(w);
        }
        if (status == null) return;
        BatteryManager m = a.getSystemService(BatteryManager.class);
        int left = m == null ? -1 : m.getIntProperty(BatteryManager.BATTERY_PROPERTY_CAPACITY);
        String s = dev.peanuts.ui.Lang.time(a, System.currentTimeMillis()) + (left > 0 && left <= 100 ? "   ·   " + left + " %" : "");
        if (!s.contentEquals(status.getText())) status.setText(s);
    }

    // ---- The pages behind them

    private View guide() { return new SecondGuide(getContext(), a, game.key(), () -> page(BUTTONS)); }

    private View zoom() {
        Context c = getContext();
        String key = game.key() + "/zoom";
        ZoomArea was = ZoomArea.parse(SecondGuide.prefs(a).getString(key, null));
        LinearLayout page = new LinearLayout(c);
        page.setOrientation(LinearLayout.VERTICAL);
        TextView hint = PUi.text(c, Lang.any(c, "Draw a box with your finger over the part you want larger."), 15, R.color.bn_text, 400);
        hint.setGravity(Gravity.CENTER);
        hint.setVisibility(was == null ? View.VISIBLE : View.GONE);
        SecondZoom[] z = {null};
        z[0] = new SecondZoom(c, was, new SecondZoom.Host() {
            @Override public SurfaceView picture() { return picture; }
            @Override public boolean playing() { return playing; }
            @Override public void chosen(ZoomArea area) {
                SecondGuide.prefs(a).edit().putString(key, area.text()).apply();
                hint.setVisibility(View.GONE);
                z[0].area(area);
            }
        });
        LinearLayout bar = PUi.row(c);
        Button[] keys = {PUi.button(c, Lang.any(c, "Back"), PUi.Kind.TONAL, v -> page(BUTTONS)),
                PUi.button(c, Lang.any(c, "Choose another part"), PUi.Kind.TONAL, v -> { hint.setVisibility(View.VISIBLE); z[0].area(null); })};
        for (Button b : keys) {
            LinearLayout.LayoutParams p = new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1);
            int m = PUi.dp(c, 3);
            p.setMargins(m, m, m, m);
            bar.addView(b, p);
        }
        page.addView(bar, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));
        page.addView(hint, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));
        page.addView(z[0], new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, 0, 1));
        return page;
    }
}
