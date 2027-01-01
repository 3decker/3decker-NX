package dev.nxnative.android;

import android.content.Context;

import dev.peanuts.LogTags;

import java.io.File;
import java.util.List;

/**
 * 3DECKER-NX: automatic save backups. Back on Home, the save of each game played since is backed up as Back up saves does it (SaveStore.backup: verified,
 * under the save's lock, so never while the game runs), named "&lt;time&gt;-auto", when it changed since the last automatic backup. The newest KEEP automatic
 * backups stay; the player's own and the save guard's are never touched. They go where Back up saves puts them (SaveUi.target: &lt;Switch2&gt;/save-backups/&lt;id&gt;,
 * which a sync app such as Syncthing or a cloud folder app can copy off the phone), and Restore saves lists them. Where the app may not write that folder (no
 * All files access, or the game is in app storage) they go to the app's own save-backups/&lt;id&gt; (SaveUi.appBackups), which it can always write and which
 * goes with the app: Settings and the game's Saves tab say so (issue #1497: such a game had no automatic backup, and nothing said it). A backup that fails is
 * said once (say), and stays in Settings and in the Saves tab until one works. On by default (Settings › Saves). Switch 2 games: the module's own class of this name
 * (s2 AutoBackup.java, S2Hooks.autoBackup), by the same rules, places and texts
 */
final class AutoBackup {
    private AutoBackup() {}

    static final int KEEP = 5;
    static final String SUFFIX = "-auto";
    /** failed's error for a save folder out of reach (SaveStore.unreachable): the session waits, and say has words of its own for it */
    static final String UNREACHABLE = "the save folder cannot be read";
    /** How long the backup waits for the game's process to let go of the save, seconds */
    static final int WAIT_S = 60;
    private static volatile boolean running;

    static boolean on(Context c) { return Prefs.of(c).getBoolean("auto_backup", true); }
    static void on(Context c, boolean on) { Prefs.of(c).edit().putBoolean("auto_backup", on).apply(); }

    /** When the game's last automatic backup was made (ms), 0 when none */
    static long last(Context c, String titleId) { return Prefs.of(c).getLong("auto_backup_at_" + titleId, 0); }

    /** Why the game's last automatic backup failed ("where it goes", a line break, the error), null when it did not */
    static String failed(Context c, String titleId) { return Prefs.of(c).getString("auto_backup_failed_" + titleId, null); }

    private static void failed(Context c, String titleId, String why) {
        android.content.SharedPreferences.Editor e = Prefs.of(c).edit();
        if (why != null) e.putString("auto_backup_failed_" + titleId, why);
        else e.remove("auto_backup_failed_" + titleId).remove("auto_backup_said_" + titleId);   // it works again: a later failure is said again
        e.apply();
    }

    /** Settings: what the switch does while it is on, by where the copies can go now */
    static String where(boolean shared) {
        return shared ? "After each session the game's save is copied to save-backups, if it changed. The last 5 stay; a sync app can copy that folder off the phone"
                : "After each session the game's save is copied inside the app, if it changed. The last 5 stay, but uninstalling the app can delete them. With file access allowed they go to save-backups";
    }

    /** Settings: the games whose last automatic backup failed, null when none */
    static String trouble(Context c, List<Game> games) {
        StringBuilder b = new StringBuilder();
        if (on(c)) for (Game g : games) if (failed(c, g.titleId) != null) b.append(b.length() > 0 ? ", " : "").append(g.name);
        String s2 = on(c) ? S2.backupTrouble(c) : "";   // the Switch 2 games' (the module's own AutoBackup)
        if (!s2.isEmpty()) b.append(b.length() > 0 ? ", " : "").append(s2);
        return b.length() == 0 ? null : dev.peanuts.ui.Lang.format(c, "The last automatic backup did not work: {}", b);
    }

    /** The game's Saves tab, under Back up saves: where its automatic copies are when that is not the folder above, or that the last one failed; "" for neither */
    static String line(Context c, Game g) {
        if (!on(c)) return "";
        if (failed(c, g.titleId) != null) return "\n" + dev.peanuts.ui.Lang.any(c, "The last automatic backup did not work");
        return SaveUi.exports(c, g) ? "\n" + dev.peanuts.ui.Lang.any(c, "Automatic copies stay inside the app; uninstalling it can delete them") : "";
    }

    /** Says a failed backup, once until one works; whether it did. Only over Home itself: under another sheet it waits for Home's next resume */
    static boolean say(MainActivity a, List<Game> games) {
        if (!on(a) || a.isFinishing() || a.isDestroyed()) return false;
        for (Game g : games) {
            String why = failed(a, g.titleId);
            if (why == null || Prefs.of(a).getBoolean("auto_backup_said_" + g.titleId, false)) continue;
            Prefs.of(a).edit().putBoolean("auto_backup_said_" + g.titleId, true).apply();
            if (why.endsWith("\n" + UNREACHABLE)) Ui.explain(a, "No automatic backup made", dev.peanuts.ui.Lang.format(a, "The app cannot reach the folder with the save of {}, so there is no new copy. The save was not changed, and your earlier backups stay. Allow file access in Settings › Library, or put its SD card back: the copy is made the next time you open the app.", g.name),
                    dev.peanuts.ui.Lang.format(a, "The save is in: {}", why.substring(0, why.indexOf('\n')))).setPositiveButton("OK", null).show().setCanceledOnTouchOutside(false);   // said once: a tap meant for Home as it opened does not close it unread
            else Ui.explain(a, "No automatic backup made", dev.peanuts.ui.Lang.format(a, "The save of {} could not be copied. It was only read, never changed, and your earlier backups stay. "
                    + "The app tries again after the next session.", g.name), dev.peanuts.ui.Lang.format(a, "Copies go to: {}", why)).setPositiveButton("OK", null).show().setCanceledOnTouchOutside(false);
            return true;
        }
        return false;
    }

    /** A session whose save is to be looked at: its record's name (the title it ran), when it ended, and the card whose save it played */
    private static final class Session {
        final String id; final long ended; final Game game;
        Session(String id, long ended, Game game) { this.id = id; this.ended = ended; this.game = game; }
    }

    private static final String STARTED = ".run";

    /** In the game's process, as it starts: that it ran, for the copy on Home, however short the session is (SessionStats keeps figures only after about 70 s of play) */
    static void started(Context c, String id) {
        if (id == null) return;
        File dir = new File(c.getFilesDir(), "perf");
        dir.mkdirs();
        try { java.nio.file.Files.write(new File(dir, id + STARTED).toPath(), String.valueOf(System.currentTimeMillis()).getBytes(java.nio.charset.StandardCharsets.US_ASCII)); }
        catch (java.io.IOException e) { android.util.Log.w(LogTags.APP, "automatic save backup: the start of " + id + " is not written: " + e); }   // its figures still tell, after a longer session
    }

    /**
     * The sessions not looked at yet, the newest first. Each title's records (started, and SessionStats' figures) keep its last one, so games played one after another from All consoles,
     * a shortcut or a frontend, with no Home between them, are all here. Not the ones from before the first time this ran (auto_backup_since): a phone's whole
     * library is never copied at once
     */
    private static List<Session> due(Context c, List<Game> games) {
        List<Session> out = new java.util.ArrayList<>();
        File[] fs = new File(c.getFilesDir(), "perf").listFiles((d, n) -> (n.endsWith(".tsv") || n.endsWith(STARTED)) && !n.contains("@"));
        if (fs == null || fs.length == 0) return out;
        java.util.Arrays.sort(fs, (x, y) -> Long.compare(y.lastModified(), x.lastModified()));
        android.content.SharedPreferences p = Prefs.of(c);
        long since = p.getLong("auto_backup_since", -1);
        if (since < 0) {
            since = 0;
            for (File f : fs) since = Math.max(since, p.getLong("auto_backup_session_" + idOf(f), 0));   // the last one an earlier version looked at
            if (since == 0) since = ended(c, idOf(fs[0])) - 1;   // none: the session that just ended is the first
            if (since < 0) return out;
            p.edit().putLong("auto_backup_since", since).apply();
        }
        java.util.Set<String> ids = new java.util.HashSet<>();
        for (File f : fs) {
            String id = idOf(f);
            long seen = Math.max(since, p.getLong("auto_backup_session_" + id, 0));
            if (f.lastModified() + 2000 <= seen) continue;   // written when the session ended (a file system may keep even seconds only): not read again
            long ended = ended(c, id);
            Game g = ended <= seen || !ids.add(id) ? null : card(games, id);   // (a title has two records)
            if (g != null) out.add(new Session(id, ended, g));
        }
        return out;
    }

    private static String idOf(File f) { return f.getName().substring(0, f.getName().length() - 4); }   // .tsv and .run

    private static long ended(Context c, String id) {
        java.util.Map<String, String> m = SessionStats.read(c, id);
        long started = 0, ended = 0;
        try { started = Long.parseLong(new String(java.nio.file.Files.readAllBytes(new File(new File(c.getFilesDir(), "perf"), id + STARTED).toPath()), java.nio.charset.StandardCharsets.US_ASCII).trim()); }
        catch (java.io.IOException | NumberFormatException e) { /* none, or cut */ }
        try { ended = m == null ? 0 : Long.parseLong(m.getOrDefault("ended", "0")); } catch (NumberFormatException e) { /* cut */ }
        return Math.max(started, ended);
    }

    private static Game card(List<Game> games, String id) {
        for (Game x : games) if (id.equalsIgnoreCase(x.titleId)) return x;
        if (id.length() == 16) {   // a program of a title (oe::ExecuteProgram: All-Stars' Sunshine, …0002) plays its application's save: that card's
            String app = id.substring(0, 15) + "0";
            for (Game x : games) if (app.equalsIgnoreCase(x.titleId)) return x;
        }
        return null;
    }

    /** From Home's resume: the sessions since the last time, backed up off the main thread */
    static void afterSession(MainActivity a, List<Game> games) {
        if (!on(a) || running) return;
        final List<Session> todo = due(a, games);
        if (todo.isEmpty()) return;
        final Context app = a.getApplicationContext();
        running = true;
        new Thread(() -> {
            try {
                // Home resumes before the game's process lets go of the save (its lock goes in the game's exit, a moment later): wait for it, so the
                // session is not given up as "the game still runs" and then never looked at again. Only the newest can be ending now
                File save = UserSaves.save(app, todo.get(0).game);
                for (int i = 0; i < WAIT_S && save != null && save.isDirectory() && SaveStore.inUse(save); i++) Thread.sleep(1000);
                boolean bad = false;
                for (Session s : todo) {
                    if (backup(app, s.game)) Prefs.of(app).edit().putLong("auto_backup_session_" + s.id, s.ended).apply();
                    bad |= failed(app, s.game.titleId) != null;
                }
                if (bad) a.runOnUiThread(() -> { if (a.hasWindowFocus()) say(a, games); });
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
        File own = Folders.save(c, g), save = UserSaves.save(c, g);
        if (save != null && SaveStore.unreachable(save, AppStorage.root(c), Compat.allFiles())) {
            android.util.Log.w(LogTags.APP, "automatic save backup of " + g.titleId + " waits: " + UNREACHABLE + ": " + save);
            failed(c, g.titleId, save + "\n" + UNREACHABLE);
            return false;
        }
        if (save == null || !save.isDirectory()) return true;   // nothing saved yet
        SaveStore.Lock game = null;   // a game holds the lock of its own save folder, whichever user plays (GameActivity.holdLock): kept too, so none starts on a save being copied
        String key = "auto_backup_state_" + g.titleId;
        try {
            if (SaveStore.same(own, save) ? SaveStore.inUse(save) : (game = SaveStore.tryLock(own)) == null || SaveStore.inUse(save)) {   // the game runs again, or has not let go yet
                android.util.Log.i(LogTags.APP, "automatic save backup of " + g.titleId + " waits: the save is in use");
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
                android.util.Log.i(LogTags.APP, "automatic save backup of " + g.titleId + " in " + to + ": " + r.backup.files + " files, " + SaveStore.size(r.backup.bytes) + ", " + (System.nanoTime() - t0) / 1_000_000 + " ms");
            } catch (SaveStore.Stopped e) {
                android.util.Log.i(LogTags.APP, "automatic save backup of " + g.titleId + " given up: " + e.getMessage());
                return false;
            } catch (java.io.IOException | RuntimeException e) {
                android.util.Log.w(LogTags.APP, "automatic save backup of " + g.titleId + " failed: " + e);
                failed(c, g.titleId, to + "\n" + (e.getMessage() != null ? e.getMessage() : e.toString()));
            }
            return true;
        } catch (java.io.IOException e) {   // the lock's own file
            android.util.Log.w(LogTags.APP, "automatic save backup of " + g.titleId + ": " + e);
            failed(c, g.titleId, own + "\n" + e.getMessage());
            return true;
        } finally { if (game != null) game.close(); }
    }

    /** The newest KEEP automatic backups of each user's save stay (a game's users share the folder: one who plays a lot does not push out another's) */
    static void prune(File dir) {
        for (SaveStore.Backup b : SaveStore.beyond(dir, SUFFIX, KEEP)) {
            SaveStore.deleteTree(b.dir);
            new File(b.dir.getParentFile(), b.dir.getName() + SaveStore.MANIFEST).delete();
        }
    }
}
