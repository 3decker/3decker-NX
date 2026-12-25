package dev.nxnative.android;

import android.app.Activity;
import android.content.res.Configuration;
import android.opengl.GLSurfaceView;
import android.view.Gravity;
import android.view.WindowInsets;
import android.view.WindowInsetsController;
import android.widget.TextView;

import com.swordfish.libretrodroid.GLRetroView;

import dev.peanuts.ui.Lang;

/** 3DECKER-NX: what the two game screens on LibretroDroid (GbaActivity, N64Activity) do alike */
final class RetroScreen {
    private RetroScreen() {}

    /** The page before the game starts: black, with a word on what takes so long after a moment */
    static TextView waiting(Activity a) {
        TextView wait = new TextView(a);
        wait.setTextColor(0xFFFFFFFF);
        wait.setTextSize(18);
        wait.setGravity(Gravity.CENTER);
        wait.setBackgroundColor(0xFF000000);
        wait.postDelayed(() -> wait.setText(Lang.any(a, "Reading the game files…")), 400);
        return wait;
    }

    /** No system bars; a swipe shows them for a moment */
    static void immersive(Activity a) {
        WindowInsetsController w = a.getWindow().getInsetsController();
        if (w == null) return;
        w.hide(WindowInsets.Type.systemBars());
        w.setSystemBarsBehavior(WindowInsetsController.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE);
    }

    static boolean portrait(Activity a) {
        Configuration c = a.getResources().getConfiguration();
        return c.screenHeightDp > c.screenWidthDp;
    }

    /** The game stands still and silent under a sheet, or goes on */
    static void pause(GLRetroView view, boolean on) {
        if (view == null) return;
        view.setRenderMode(on ? GLSurfaceView.RENDERMODE_WHEN_DIRTY : GLSurfaceView.RENDERMODE_CONTINUOUSLY);
        view.setAudioEnabled(!on);
    }

    /** Why the game cannot go on; the screen closes with it */
    static void fail(Activity a, String name, String why) {
        if (a.isFinishing()) return;
        new dev.peanuts.ui.Sheet(a).setTitle(name).setMessage(why).setPositiveButton(Lang.any(a, "OK"), (d, w) -> a.finish())
                .setOnDismissListener(d -> a.finish()).show();
    }
}
