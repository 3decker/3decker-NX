package dev.nxnative.android;

import android.app.Activity;
import android.app.ActivityManager;
import android.content.ComponentName;
import android.content.Intent;

/**
 * 3DECKER-NX: a game started while the last one's process (:retro, :n64) is still ending. A closed game's screen is gone at once, but its process writes the automatic state
 * first (RetroPlay, up to some seconds) and then ends itself: a screen started in that time is made in that process and closes with it. So the start then goes through
 * GbaRelaunch, which waits for the process to be gone. With the game's screen still open the screen itself does this (onNewIntent).
 */
final class RetroEnding {
    private RetroEnding() {}

    /** The intent to start a game's screen with: i itself, or GbaRelaunch with what i says */
    static Intent through(Activity a, Intent i) {
        String screen = i.getComponent() == null ? null : i.getComponent().getClassName();
        boolean n64 = N64.SCREEN.equals(screen);
        if (!n64 && !Gba.SCREEN.equals(screen) || !Gba.present() || !ending(a, screen, n64 ? N64.PROCESS : Gba.PROCESS)) return i;
        android.util.Log.i("nxnative", "the last game's process is still ending: the next game waits for it");
        Intent wait = new Intent(i).setClassName(a, "dev.nxnative.android.GbaRelaunch");
        return n64 ? wait.putExtra("tdx_relaunch", N64.SCREEN) : wait;   // GbaRelaunch.SCREEN
    }

    /** The process lives and no task of the app has that screen (one that is finishing does not count: TaskInfo.isRunning, topActivity) */
    private static boolean ending(Activity a, String screen, String process) {
        try {
            ActivityManager am = a.getSystemService(ActivityManager.class);
            java.util.List<ActivityManager.RunningAppProcessInfo> ps = am == null ? null : am.getRunningAppProcesses();
            boolean alive = false;
            if (ps != null) for (ActivityManager.RunningAppProcessInfo p : ps) alive |= (a.getPackageName() + process).equals(p.processName);
            if (!alive) return false;
            for (ActivityManager.AppTask t : am.getAppTasks()) {
                ActivityManager.RecentTaskInfo i;
                try { i = t.getTaskInfo(); } catch (RuntimeException e) { continue; }   // a task that ended meanwhile
                if (i == null || !i.isRunning) continue;
                for (ComponentName cn : new ComponentName[] {i.topActivity, i.baseActivity}) if (cn != null && screen.equals(cn.getClassName())) return false;
            }
            return true;
        } catch (RuntimeException e) {
            android.util.Log.w("nxnative", "the last game's process: " + e);
            return false;   // as before
        }
    }
}
