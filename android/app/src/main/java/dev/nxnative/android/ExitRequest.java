package dev.nxnative.android;

import android.content.Context;
import android.os.Handler;
import android.os.Looper;
import android.widget.Toast;

/**
 * Horizon's exit request before the game's process ends (from upstream PR #3668 by marcojimenezu). A game inside its exit
 * request handling section (nn::oe::EnterExitRequestHandlingSection, Horizon's LockExit) is not ended at once on a console when the player closes it: it gets
 * AppletMessage 4 (Exit) and up to 15 s to leave the section. Kingdom Hearts II Final Mix keeps its save in memory between periodic writes and writes it then,
 * so ending the process at once lost every save made since the last periodic write.
 *
 * Every way the game's process ends on purpose (Stop in the in-game menu, the control door's stop, Back without a panel, a Mods restart, the game's task removed from
 * Recents: GameActivity.onDestroy) goes through {@link #then}: the host (input_android.c nxhost_request_exit) answers at once for a game outside the section, which is every game but the
 * few that use it, and otherwise waits on this class's own thread until the game has left it (or 15 s), with the game running again if it was suspended.
 * Then the shader cache's save is waited for ({@link Native#saved}, 3 s at most), and only then does the caller's end run, on the main thread. The program switch (oe::ExecuteProgram) is no stop: the host ends that process itself ({@link #skip}).
 */
public final class ExitRequest {
    /** Horizon's wait before it ends a game that does not leave the section */
    static final int TIMEOUT_MS = 15000;
    private static final Handler UI = new Handler(Looper.getMainLooper());
    private static final ExitSteps STEPS = new ExitSteps(UI::post, ExitRequest::ask, Native::saved, ExitRequest::kill, TIMEOUT_MS + HostEvents.SETTLE_MS + 2000, 3500, 5000, 1000);   // Native.saved: the shader cache's save, 3 s at most
    private static volatile Runnable notice;

    private ExitRequest() {}

    /** Whether a stop is waiting for the game: the game's foreground service (dev.peanuts.GameHold) stays up meanwhile, so Android keeps the process */
    public static boolean busy() { return STEPS.busy(); }

    /** Whether a stop already went through here (or was skipped): a screen destroyed afterwards starts no second one */
    static boolean asked() { return STEPS.asked(); }

    /** The process ends some other way (the program switch, where the host exits by itself): nothing to ask */
    static void skip() { STEPS.skip(); }

    /**
     * Asks the game to finish (message 4 when it holds the exit lock) and runs end once on the main thread when it has, at once when it holds no lock, or after 15 s;
     * after 20 s also when the host itself does not answer (a GPU that hangs as the game is resumed). A second stop a second or more after the first ends at once.
     * A host without the entry point (an older library) ends at once
     */
    public static void then(Context c, Runnable end) {
        if (STEPS.asked()) { STEPS.then(end); return; }
        Context app = c.getApplicationContext();
        notice = () -> dev.peanuts.ui.Toasts.makeText(app, dev.peanuts.ui.Lang.any(app, "Saving before the game stops… Stop again closes it now."), Toast.LENGTH_LONG).show();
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

    /** The usual end of a stop: the process goes */
    static void kill() { android.os.Process.killProcess(android.os.Process.myPid()); }
}
