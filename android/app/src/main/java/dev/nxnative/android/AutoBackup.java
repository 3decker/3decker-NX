package dev.nxnative.android;

import android.content.Context;

import java.io.File;
import java.util.ArrayList;
import java.util.List;

/**
 * 3DECKER-NX: automatic save backups. Back on Home after a game session, the game's save is backed up as Back up saves does it (SaveStore.backup: verified,
 * under the save's lock, so never while the game runs), named "&lt;time&gt;-auto", when it changed since the last automatic backup. The newest KEEP automatic
 * backups stay; the player's own and the save guard's are never touched. They go where Back up saves puts them (SaveUi.target: &lt;Switch2&gt;/save-backups/&lt;id&gt;,
 * which a sync app such as Syncthing or a cloud folder app can copy off the phone), and Restore saves lists them. On by default (Settings › Saves)
 */
final class AutoBackup {
    private AutoBackup() {}

    static final int KEEP = 5;
    static final String SUFFIX = "-auto";
    private static volatile boolean running;

    static boolean on(Context c) { return Prefs.of(c).getBoolean("auto_backup", true); }
    static void on(Context c, boolean on) { Prefs.of(c).edit().putBoolean("auto_backup", on).apply(); }

    /** When the game's last automatic backup was made (ms), 0 when none */
    static long last(Context c, String titleId) { return Prefs.of(c).getLong("auto_backup_at_" + titleId, 0); }

    /** From Home's resume: the session that just ended, backed up off the main thread */
    static void afterSession(MainActivity a, List<Game> games) {
        if (!on(a) || running) return;
        File[] fs = new File(a.getFilesDir(), "perf").listFiles((d, n) -> n.endsWith(".tsv") && !n.contains("@"));
        if (fs == null) return;
        File newest = null;
        for (File f : fs) if (newest == null || f.lastModified() > newest.lastModified()) newest = f;
        if (newest == null) return;
        String id = newest.getName().substring(0, newest.getName().length() - 4);
        java.util.Map<String, String> m = SessionStats.read(a, id);
        long ended;
        try { ended = m == null ? 0 : Long.parseLong(m.getOrDefault("ended", "0")); } catch (NumberFormatException e) { return; }
        if (ended <= Prefs.of(a).getLong("auto_backup_session_" + id, 0)) return;   // this session was looked at already
        Game g = null;
        for (Game x : games) if (id.equalsIgnoreCase(x.titleId)) { g = x; break; }
        if (g == null) return;
        Prefs.of(a).edit().putLong("auto_backup_session_" + id, ended).apply();
        final Game game = g;
        final Context app = a.getApplicationContext();
        running = true;
        new Thread(() -> {
            try { backup(app, game); } finally { running = false; }
        }, "auto-backup").start();
    }

    private static void backup(Context c, Game g) {
        File save = UserSaves.save(c, g);
        if (save == null || !save.isDirectory() || SaveStore.inUse(save)) return;   // nothing saved yet, or the game still runs
        if (SaveUi.exports(c, g)) return;   // no shared folder the app may write: a zip needs the player to pick where
        File to = SaveUi.target(c, g);
        long changed = newest(save);
        File dev = SaveStore.device(save);
        if (dev.isDirectory()) changed = Math.max(changed, newest(dev));
        if (changed <= 0 || changed <= last(c, g.titleId)) return;   // the save is as it was at the last automatic backup
        try {
            SaveStore.backup(save, to, SaveUi.stamp() + SUFFIX);
            Prefs.of(c).edit().putLong("auto_backup_at_" + g.titleId, System.currentTimeMillis()).apply();
            prune(to);
            android.util.Log.i("3decker-NX", "automatic save backup of " + g.titleId + " in " + to);
        } catch (java.io.IOException | RuntimeException e) {
            android.util.Log.w("3decker-NX", "automatic save backup of " + g.titleId + " failed: " + e);
        }
    }

    /** The newest file time in a folder tree, 0 when it has no file */
    static long newest(File dir) {
        long t = 0;
        File[] l = dir.listFiles();
        if (l == null) return 0;
        for (File f : l) t = Math.max(t, f.isDirectory() ? newest(f) : f.lastModified());
        return t;
    }

    /** The newest KEEP automatic backups stay */
    static void prune(File dir) {
        List<SaveStore.Backup> auto = new ArrayList<>();
        for (SaveStore.Backup b : SaveStore.list(dir)) if (b.name.endsWith(SUFFIX)) auto.add(b);   // newest first
        for (int i = KEEP; i < auto.size(); i++) {
            File d = auto.get(i).dir;
            SaveStore.deleteTree(d);
            new File(d.getParentFile(), d.getName() + SaveStore.MANIFEST).delete();
        }
    }
}
