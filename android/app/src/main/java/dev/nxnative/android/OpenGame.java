package dev.nxnative.android;
// 3DECKER-NX: new file. Whether a game of any console is open, also left in the background: an update of the app, or a change of its consoles, ends every process of the
// app and with it what the player had not saved. Only the Switch 1 game's process was asked about. One check for all of them (dev.peanuts.update.Install.free); nothing here closes a game.
//
// The two Switch sides' game processes (:game, :game_s2) live only for a game, also with its screen gone: the process there is the game open. The other consoles'
// processes may stay after the game, or show the emulator's own list and settings, so there it is the game's screen that counts: from its creation to its end it holds
// a file's lock (install, in that process), kept until what the game was still writing is written, which Android lets go if the process ends any other way; and the app's tasks say it too, should the file not be writable.

import android.app.Activity;
import android.app.ActivityManager;
import android.app.Application;
import android.content.ComponentName;
import android.content.Context;
import android.os.Bundle;
import android.util.Log;

import java.io.File;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

public final class OpenGame {
    private OpenGame() {}

    private static final String TAG = dev.peanuts.LogTags.APP;

    /** The console whose game is open (ShortcutKeys' name; the Game Boy's for every console on its screen), null when none is */
    public static String console(Context c) {
        Set<String> alive = new HashSet<>(), screens = new HashSet<>();
        try {
            ActivityManager am = c.getSystemService(ActivityManager.class);
            List<ActivityManager.RunningAppProcessInfo> ps = am == null ? null : am.getRunningAppProcesses();   // this app's own
            if (ps != null) for (ActivityManager.RunningAppProcessInfo p : ps) if (p.processName != null) alive.add(p.processName);
            if (am != null) for (ActivityManager.AppTask t : am.getAppTasks()) {
                ActivityManager.RecentTaskInfo i;
                try { i = t.getTaskInfo(); } catch (RuntimeException e) { continue; }   // a task that ended meanwhile
                if (i == null || !i.isRunning) continue;
                for (ComponentName cn : new ComponentName[] {i.topActivity, i.baseActivity}) if (cn != null) screens.add(cn.getClassName());
            }
        } catch (RuntimeException e) { Log.w(TAG, "open game: " + e); }
        return OpenGameMark.open(c.getPackageName(), alive, screens, folder(c));
    }

    private static File folder(Context c) { return new File(c.getFilesDir(), "open-game"); }

    /** NxApp, in every process: in one that shows other consoles' games, each game's screen holds its mark */
    static void install(Application app) {
        String p = Application.getProcessName(), pkg = app.getPackageName();
        String suffix = p != null && p.startsWith(pkg + ":") ? p.substring(pkg.length()) : null;
        if (!OpenGameMark.byScreen(suffix)) return;
        OpenGameMark mark = new OpenGameMark(folder(app), suffix);
        app.registerActivityLifecycleCallbacks(new Application.ActivityLifecycleCallbacks() {
            @Override public void onActivityCreated(Activity a, Bundle b) {
                if (ShortcutKeys.consoleOfScreen(a.getClass().getName()) == null) return;
                String bad = mark.created();
                if (bad != null) Log.w(TAG, "open game: no mark: " + bad);
            }
            @Override public void onActivityDestroyed(Activity a) {
                if (ShortcutKeys.consoleOfScreen(a.getClass().getName()) != null) mark.destroyed(a.isFinishing());
            }
            @Override public void onActivityStarted(Activity a) {}
            @Override public void onActivityResumed(Activity a) {}
            @Override public void onActivityPaused(Activity a) {}
            @Override public void onActivityStopped(Activity a) {}
            @Override public void onActivitySaveInstanceState(Activity a, Bundle b) {}
        });
    }
}
