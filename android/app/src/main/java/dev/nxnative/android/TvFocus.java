package dev.nxnative.android;

import android.app.ActivityManager;
import android.app.ActivityOptions;
import android.content.Intent;
import android.hardware.display.DisplayManager;
import android.os.Handler;
import android.os.Looper;
import android.view.Display;
import java.util.List;

/**
 * 3DECKER-NX: Home takes the controller back when a game that was shown on a TV or monitor ends (a player's Retroid Pocket on its dock, report 1151: after closing a game
 * the app answers nothing, "isn't responding", until the cable is pulled out). Android keeps the TV as the display that gets the keys although nothing is left there, and Home,
 * in plain sight on the device's own screen, has no focused window. Starting Home again on its own display puts that display on top. Seen on a Galaxy Z Fold 6 with a
 * simulated display. While Home shows and more than one display is there, this looks twice a second whether the game's process ended; once, at that moment, it acts. With one
 * screen it does nothing.
 */
final class TvFocus {
    private TvFocus() {}

    private static final long EVERY_MS = 500;
    private static final Handler UI = new Handler(Looper.getMainLooper());
    private static Runnable poll;
    private static boolean ran;   // a game's process was there at the last look

    static void resume(MainActivity a) {
        pause();
        if (!others(a)) { ran = false; return; }
        UI.post(poll = new Runnable() {
            @Override public void run() {
                if (poll != this || a.isFinishing() || a.isDestroyed()) return;
                Runnable me = this;
                ExitWatch.BG.execute(() -> {
                    boolean runs = game(a);
                    UI.post(() -> {
                        if (poll != me || a.isFinishing() || a.isDestroyed()) return;
                        if (ran && !runs && others(a) && !a.hasWindowFocus()) front(a);
                        ran = runs;
                        UI.postDelayed(me, EVERY_MS);
                    });
                });
            }
        });
    }

    static void pause() {
        if (poll != null) UI.removeCallbacks(poll);
        poll = null;
    }

    /** A game is being started from Home: its end counts even if no look came between */
    static void starting() { ran = true; }

    private static boolean others(MainActivity a) {
        DisplayManager dm = a.getSystemService(DisplayManager.class);
        return dm != null && dm.getDisplays().length > 1;
    }

    private static boolean game(MainActivity a) {
        ActivityManager am = a.getSystemService(ActivityManager.class);
        List<ActivityManager.RunningAppProcessInfo> l = am == null ? null : am.getRunningAppProcesses();
        if (l != null) for (ActivityManager.RunningAppProcessInfo p : l) if (p.processName != null && p.processName.endsWith(":game")) return true;
        return false;
    }

    private static void front(MainActivity a) {
        Display d = Compat.display(a);
        if (d == null) return;
        try {
            a.startActivity(new Intent(a, MainActivity.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_REORDER_TO_FRONT | Intent.FLAG_ACTIVITY_NO_ANIMATION),
                    ActivityOptions.makeBasic().setLaunchDisplayId(d.getDisplayId()).toBundle());
            android.util.Log.i("nxnative", "the game ended and another display had the controller: Home takes it back on display " + d.getDisplayId());
        } catch (RuntimeException e) { android.util.Log.w("nxnative", "Home did not take the controller back: " + e); }
    }
}
