package dev.nxnative.android;

import android.content.Context;
import android.content.SharedPreferences;
import android.util.Log;

import java.io.File;
import java.io.IOException;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

/**
 * 3DECKER-NX: automatic save backups of Switch 2 games, by the rules of the app's own (its AutoBackup, Switch 1) and its one switch (S2Hooks.autoBackup: Settings ›
 * Saves). Back on Home, the save of each game played since is backed up as Back up saves does it (SaveStore.backup: verified, under the save's lock, so
 * never while the game runs), named "&lt;time&gt;-auto", when it changed since the last automatic backup. The newest KEEP automatic backups of each user's save stay;
 * the player's own and a restore's are never touched. They go where a restore's own backup goes (SaveUi.target: &lt;Switch2&gt;/save-backups/&lt;id&gt; with All files access,
 * else the app's own save-backups/&lt;id&gt;), and Restore saves lists them. A backup that fails is said once (say), and stays in the game's Saves tab and in the app's
 * Settings (TROUBLE) until one works. The texts are the app's own, in its tables (S2Hooks.t). Off in Asterwake's own build
 */
final class AutoBackup {
    private AutoBackup() {}

    static final int KEEP = 5;
    static final String SUFFIX = "-auto";
    /** failed's error for a save folder out of reach (SaveStore.unreachable): the session waits, and say has words of its own for it */
    static final String UNREACHABLE = "the save folder cannot be read";
    /** How long the backup waits for the game's process to let go of the save, seconds */
    static final int WAIT_S = 60;
    /** The names of the games whose last automatic backup failed, for the app's Settings (its AutoBackup.trouble reads it) */
    static final String TROUBLE = "auto_backup_trouble";
    private static final String TAG = "3decker-NX";
    private static volatile boolean running;

    static boolean on(Context c) {
        java.util.function.Predicate<Context> p = S2Hooks.autoBackup;
        return p != null && p.test(c);
    }

    /** When the game's last automatic backup was made (ms), 0 when none */
    static long last(Context c, String titleId) { return Prefs.of(c).getLong("auto_backup_at_" + titleId, 0); }

    /** Why the game's last automatic backup failed ("where it goes", a line break, the error), null when it did not */
    static String failed(Context c, String titleId) { return Prefs.of(c).getString("auto_backup_failed_" + titleId, null); }

    private static void failed(Context c, String titleId, String why) {
        SharedPreferences.Editor e = Prefs.of(c).edit();
        if (why != null) e.putString("auto_backup_failed_" + titleId, why);
        else e.remove("auto_backup_failed_" + titleId).remove("auto_backup_said_" + titleId);   // it works again: a later failure is said again
        e.apply();
    }

    /** The game's Saves tab, under Back up saves: when its last automatic copy was made, and where they are when that is not the folder above, or that the last one failed */
    static String lines(Context c, Game g) {
        long at = last(c, g.titleId);
        String s = at <= 0 ? "" : "\n" + fill(S2Hooks.t(c, "Last automatic backup: {}"),
                android.text.format.DateUtils.getRelativeTimeSpanString(at, System.currentTimeMillis(), android.text.format.DateUtils.MINUTE_IN_MILLIS));
        if (!on(c)) return s;
        if (failed(c, g.titleId) != null) return s + "\n" + S2Hooks.t(c, "The last automatic backup did not work");
        return SaveUi.exports(c, g) ? s + "\n" + S2Hooks.t(c, "Automatic copies stay inside the app; uninstalling it can delete them") : s;
    }

    /** The app's sentence with its {} filled; in Arabic a value of another script stands in an isolate, so the sentence keeps its order */
    static String fill(String s, Object v) {
        boolean arabic = s.chars().anyMatch(x -> x >= 0x600 && x < 0x700);
        return s.replace("{}", arabic ? "\u2068" + v + "\u2069" : String.valueOf(v));
    }

    /** From Home's resume: TROUBLE brought up to date, and a failed backup said, once until one works; whether it was. Only over Home itself: under another sheet it
     *  waits for the next resume */
    static boolean say(MainActivity a, List<Game> games) {
        StringBuilder names = new StringBuilder();
        Game first = null;
        SharedPreferences p = Prefs.of(a);
        for (Game g : games) {
            if (failed(a, g.titleId) == null) continue;
            names.append(names.length() > 0 ? ", " : "").append(g.name);
            if (first == null && !p.getBoolean("auto_backup_said_" + g.titleId, false)) first = g;
        }
        if (!names.toString().equals(p.getString(TROUBLE, ""))) p.edit().putString(TROUBLE, names.toString()).apply();
        if (first == null || !on(a) || a.isFinishing() || a.isDestroyed()) return false;
        p.edit().putBoolean("auto_backup_said_" + first.titleId, true).apply();
        String why = failed(a, first.titleId);
        if (why.endsWith("\n" + UNREACHABLE)) Ui.explain(a, S2Hooks.t(a, "No automatic backup made"), fill(S2Hooks.t(a, "The app cannot reach the folder with the save of {}, so there is no new copy. The save was not changed, and your earlier backups stay. Allow file access in Settings › Library, or put its SD card back: the copy is made the next time you open the app."),
                first.name), fill(S2Hooks.t(a, "The save is in: {}"), why.substring(0, why.indexOf('\n')))).setPositiveButton(android.R.string.ok, null).show().setCanceledOnTouchOutside(false);   // said once: a tap meant for Home as it opened does not close it unread
        else Ui.explain(a, S2Hooks.t(a, "No automatic backup made"), fill(S2Hooks.t(a, "The save of {} could not be copied. It was only read, never changed, and your earlier backups stay. The app tries again after the next session."),
                first.name), fill(S2Hooks.t(a, "Copies go to: {}"), why)).setPositiveButton(android.R.string.ok, null).show().setCanceledOnTouchOutside(false);
        return true;
    }

    /**
     * The games whose last start (Game.used) was not looked at yet, the newest first: games played one after another from All consoles, a shortcut or a frontend,
     * with no Home between them, are all here. Not the ones from before the first time this ran (auto_backup_since): a phone's whole library is never copied at once
     */
    private static List<Game> due(Context c, List<Game> games) {
        List<Game> out = new java.util.ArrayList<>();
        SharedPreferences p = Prefs.of(c);
        long since = p.getLong("auto_backup_since", -1);
        if (since < 0) {
            long newest = 0;
            for (Game g : games) newest = Math.max(newest, g.used);
            if (newest == 0) return out;   // none played yet
            p.edit().putLong("auto_backup_since", since = newest - 1).apply();
        }
        for (Game g : games) if (g.used > Math.max(since, p.getLong("auto_backup_session_" + g.titleId, 0))) out.add(g);
        out.sort((x, y) -> Long.compare(y.used, x.used));
        return out;
    }

    /** From Home's resume: the games played since the last time, backed up off the main thread, the newest once its process let go of the save */
    static void afterSession(MainActivity a, List<Game> games) {
        if (!on(a) || running) return;
        final List<Game> todo = due(a, games);
        if (todo.isEmpty()) return;
        final Context app = a.getApplicationContext();
        running = true;
        new Thread(() -> {
            try {
                for (int i = 0; i < WAIT_S && SaveStore.inUse(Folders.save(app, todo.get(0))); i++) Thread.sleep(1000);   // Home resumes before the game's process ends, and its lock with it
                for (Game g : todo) {
                    String key = "auto_backup_session_" + g.titleId;
                    if (backup(app, g)) Prefs.of(app).edit().putLong(key, Math.max(g.used, Prefs.of(app).getLong(key, 0))).apply();   // (a title may have two cards)
                }
                a.runOnUiThread(() -> { if (a.hasWindowFocus()) say(a, games); });
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            } finally { running = false; }
        }, "auto-backup").start();
    }

    /**
     * False when the save folder is out of reach (said once, and kept to try again), when the save is in use, or when a game that starts wanted it while it was copied (SaveStore.Stop: the start never waits for a copy): the session is looked at
     * again next time Home shows. True when this session is done with
     */
    static boolean backup(Context c, Game g) {
        File own = Folders.save(c, g), save = Folders.userSave(c, g);
        if (save != null && SaveStore.unreachable(save, AppStorage.root(c), android.os.Environment.isExternalStorageManager())) {
            Log.w(TAG, "automatic save backup of " + g.titleId + " waits: " + UNREACHABLE + ": " + save);
            failed(c, g.titleId, save + "\n" + UNREACHABLE);
            return false;
        }
        if (save == null || !save.isDirectory()) return true;   // nothing saved yet
        SaveStore.Lock game = null;   // a game holds the lock of its own save folder, whichever user plays (GameActivity.holdLock): kept too, so none starts on a save being copied
        String key = "auto_backup_state_" + g.titleId;
        try {
            if (SaveStore.same(own, save) ? SaveStore.inUse(save) : (game = SaveStore.tryLock(own)) == null || SaveStore.inUse(save)) {   // the game runs again, or has not let go yet
                Log.i(TAG, "automatic save backup of " + g.titleId + " waits: the save is in use");
                return false;
            }
            File to = SaveUi.target(c, g);   // the shared folder, or the app's own when it may not write there
            try {
                long t0 = System.nanoTime();
                SaveStore.Auto r = SaveStore.autoBackup(save, to, SaveUi.stamp(), SUFFIX, Prefs.of(c).getString(key, null), new SaveStore.Stop(c.getNoBackupFilesDir(), own), game);
                Prefs.of(c).edit().putString(key, r.state).apply();
                failed(c, g.titleId, null);
                if (r.backup == null) return true;   // the save is as it was at the last automatic backup
                Prefs.of(c).edit().putLong("auto_backup_at_" + g.titleId, System.currentTimeMillis()).apply();
                prune(to);
                Log.i(TAG, "automatic save backup of " + g.titleId + " in " + to + ": " + r.backup.files + " files, " + SaveStore.size(r.backup.bytes) + ", " + (System.nanoTime() - t0) / 1_000_000 + " ms");
            } catch (SaveStore.Stopped e) {
                Log.i(TAG, "automatic save backup of " + g.titleId + " given up: " + e.getMessage());
                return false;
            } catch (IOException | RuntimeException e) {
                Log.w(TAG, "automatic save backup of " + g.titleId + " failed: " + e);
                failed(c, g.titleId, to + "\n" + (e.getMessage() != null ? e.getMessage() : e.toString()));
            }
            return true;
        } catch (IOException e) {   // the lock's own file
            Log.w(TAG, "automatic save backup of " + g.titleId + ": " + e);
            failed(c, g.titleId, own + "\n" + e.getMessage());
            return true;
        } finally { if (game != null) game.close(); }
    }

    /** The newest KEEP automatic backups of each save stay (a game's users share the folder, each with a save folder of their own: one who plays a lot does not push out another's) */
    static void prune(File dir) {
        Map<String, Integer> kept = new HashMap<>();
        for (SaveStore.Backup b : SaveStore.list(dir)) {   // newest first
            if (!b.name.matches(".*" + SUFFIX + "(-\\d+)?") || kept.merge(b.source, 1, Integer::sum) <= KEEP) continue;
            SaveStore.deleteTree(b.dir);
            new File(dir, b.name + SaveStore.MANIFEST).delete();
        }
    }
}
