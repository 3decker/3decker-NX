package dev.nxnative.android;

import android.app.Activity;
import android.app.ActivityManager;
import android.content.Intent;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;

/**
 * 3DECKER-NX: another Game Boy game asked for while one was open (GbaActivity.onNewIntent): the open one saved, closed and is ending its process (:retro);
 * this, in the app's own process, waits until that process is gone ({@link #WAIT_MS} at most) and starts the game screen again with the new game, in a fresh process.
 * Nintendo 64's screen (N64Activity, :n64) does the same, saying so with the extra SCREEN.
 */
public final class GbaRelaunch extends Activity {
    /** The extra that names the game screen to start: N64.SCREEN; none is the Game Boy's */
    static final String SCREEN = "tdx_relaunch";
    /** The open game's end: up to 3 s for the core's automatic state and 4 s to write it (RetroPlay), with some to spare. Started sooner, the new game's screen would be
     *  made in the process that is about to end, and would close with it */
    private static final long WAIT_MS = 10_000;
    private String process = Gba.PROCESS;

    @Override protected void onCreate(Bundle saved) {
        super.onCreate(saved);
        boolean n64 = N64.SCREEN.equals(getIntent().getStringExtra(SCREEN));
        if (n64) process = N64.PROCESS;
        Intent next = new Intent(getIntent()).setClassName(this, n64 ? N64.SCREEN : Gba.SCREEN);
        next.removeExtra(SCREEN);
        Handler h = new Handler(Looper.getMainLooper());
        long until = System.currentTimeMillis() + WAIT_MS;
        h.post(new Runnable() {
            @Override public void run() {
                if (running() && System.currentTimeMillis() < until) { h.postDelayed(this, 100); return; }
                startActivity(next);
                finish();
            }
        });
    }

    private boolean running() {
        ActivityManager am = getSystemService(ActivityManager.class);
        if (am == null || am.getRunningAppProcesses() == null) return false;
        for (ActivityManager.RunningAppProcessInfo p : am.getRunningAppProcesses()) if ((getPackageName() + process).equals(p.processName)) return true;
        return false;
    }
}
