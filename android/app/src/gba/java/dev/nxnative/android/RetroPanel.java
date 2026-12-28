package dev.nxnative.android;

import android.content.Context;
import android.content.SharedPreferences;
import android.view.SurfaceView;

import androidx.activity.ComponentActivity;
import androidx.lifecycle.DefaultLifecycleObserver;
import androidx.lifecycle.Lifecycle;
import androidx.lifecycle.LifecycleOwner;

import java.util.List;

import dev.peanuts.ui.Lang;

/**
 * 3DECKER-NX: big buttons on a handheld's second screen for the consoles with one screen (Game Boy to PSP, Nintendo 64), which left it empty: save a state, load one, fast
 * forward and the menu, with a guide and a magnifier behind them (SecondWindow). The idea of quick actions below the game is PPSSPP Duo's and retro-ds's (GPL), no code of them.
 * The player turns it on in the pause menu; off by default.
 */
final class RetroPanel {
    private final ComponentActivity a;
    private final RetroPlay play;
    private final RetroPlay.Host host;
    private final Runnable menu;
    private SecondWindow shown;
    private boolean on, loaded;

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
        if (shown == null) shown = SecondWindow.open(a, game, () -> shown = null);
    }

    private void close() {
        SecondWindow w = shown;
        shown = null;
        if (w != null) w.close();
    }

    private final SecondWindow.Game game = new SecondWindow.Game() {
        @Override boolean playing() { return host.playing(); }
        @Override SurfaceView picture() { return play.picture(); }
        @Override String key() { return play.key(); }
        @Override int buttons() { return 4; }

        @Override String words(int button) {
            return button == 0 ? Lang.any(a, "Save state") : button == 1 ? Lang.any(a, "Load state") : button == 2 ? play.fastWords() : Lang.any(a, "Menu");
        }

        @Override void press(int button) {
            if (button < 2) play.openSlots(button == 0);
            else if (button == 2) play.fastToggle();
            else menu.run();
        }
    };
}
