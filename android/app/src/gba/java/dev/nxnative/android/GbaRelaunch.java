package dev.nxnative.android;

import android.app.Activity;
import android.app.ActivityManager;
import android.content.Intent;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;

/**
 * 3DECKER-NX: another Game Boy game asked for while one was open (GbaActivity.onNewIntent): the open one saved, closed and is ending its process (:retro);
 * this, in the app's own process, waits until that process is gone (3 s at most) and starts the game screen again with the new game, in a fresh process.
 */
public final class GbaRelaunch extends Activity {
    @Override protected void onCreate(Bundle saved) {
        super.onCreate(saved);
        Intent next = new Intent(getIntent()).setClassName(this, Gba.SCREEN);
        Handler h = new Handler(Looper.getMainLooper());
        long until = System.currentTimeMillis() + 3000;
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
        for (ActivityManager.RunningAppProcessInfo p : am.getRunningAppProcesses()) if ((getPackageName() + Gba.PROCESS).equals(p.processName)) return true;
        return false;
    }
}
