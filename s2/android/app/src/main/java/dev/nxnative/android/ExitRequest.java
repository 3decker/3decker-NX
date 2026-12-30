package dev.nxnative.android;

import android.content.Context;
import android.os.Handler;
import android.os.Looper;
import android.widget.Toast;

/**
 * 3DECKER-NX: Horizon's exit request before the game's process ends, as the Switch 1 side does it (its ExitRequest; from upstream PR #3668 by marcojimenezu). A game inside
 * its exit request handling section (nn::oe::EnterExitRequestHandlingSection, Horizon's LockExit) is not ended at once on a console when the player closes it: it gets
 * AppletMessage 4 (Exit) and up to 15 s to leave the section, and may write its save then.
 *
 * Every way the player ends the game (Stop, Back at a start that cannot go on, the game's task removed from Recents) goes through {@link #then}: the host
 * (input_android.c nxhost_request_exit) answers at once for a game outside the section, and otherwise waits on this class's own thread until the game has left it, with the
 * game running again if it was suspended. Only then does the caller's end run, on the main thread; it saves the shader cache itself (GameActivity.saveBeforeEnd).
 * Android may still close the process sooner once its task is gone from Recents: this module has no foreground service.
 */
final class ExitRequest {
    /** Horizon's wait before it ends a game that does not leave the section */
    static final int TIMEOUT_MS = 15000;
    /** GameActivity.endProcess: 0.3 s, the lower screen's cover (2 s at most), the background step (3 s at most); past it the process is ended from ExitSteps */
    private static final int END_MS = 8000;
    private static final Handler UI = new Handler(Looper.getMainLooper());
    private static final ExitSteps STEPS = new ExitSteps(UI::post, ExitRequest::ask, () -> { }, ExitRequest::kill, TIMEOUT_MS + HostEvents.SETTLE_MS + 2000, 1000, END_MS, 1000);
    private static volatile Runnable notice;

    private ExitRequest() {}

    /** Whether a stop is waiting for the game */
    static boolean busy() { return STEPS.busy(); }

    /**
     * Asks the game to finish (message 4 when it holds the exit lock) and runs end once on the main thread when it has, at once when it holds no lock, or after 15 s;
     * after 20 s also when the host itself does not answer (a GPU that hangs as the game is resumed). A second stop a second or more after the first ends at once.
     * A host without the entry point ends at once
     */
    static void then(Context c, Runnable end) {
        if (STEPS.asked()) { STEPS.then(end); return; }
        Context app = c.getApplicationContext();
        String text = Tx.s(R.string.game_saving_before_the_game_stops);
        notice = () -> Toast.makeText(app, text, Toast.LENGTH_LONG).show();
        UI.postDelayed(notice, 400);   // only a game that takes a while shows it
        STEPS.then(end);
    }

    private static void ask() {
        UsbPad.letGo();   // 3DECKER-NX: a controller read over USB goes back to Android before the process ends
        try {
            Native.EVENTS.settle(HostEvents.SETTLE_MS);   // the screen's own events first: what the background step saves is saved before the end
            int r = Native.requestExit(TIMEOUT_MS);
            if (r > 0) Native.note(r == 1 ? "stop: the game wrote what it holds (exit request handling section left)" : "stop: the game did not leave the exit request handling section within 15 s");
        } catch (Throwable e) { /* UnsatisfiedLinkError: a launcher library without requestExit: it ends at once */ }
        UI.removeCallbacks(notice);
    }

    /** The end did not end the process in time */
    private static void kill() { android.os.Process.killProcess(android.os.Process.myPid()); }
}
