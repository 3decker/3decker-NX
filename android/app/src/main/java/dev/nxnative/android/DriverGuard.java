package dev.nxnative.android;

import android.app.Activity;
import android.app.ActivityManager;
import android.content.Context;

import java.io.File;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.Map;

/**
 * A custom GPU driver that takes its process down while it loads (GitHub #1: Turnip on an Adreno 620 with Android 11 crashed every start, the readiness check and the
 * self-test too, and the player never learned the driver was the cause). Each place that loads a picked driver writes &lt;app files&gt;/driver-guard.txt first (begin) and
 * removes it once the driver has worked (end: the check answered, the game's first frame). When the launcher comes to the front and finds the file with its process gone
 * (check), it asks whether to use the phone's own driver instead: for that game, or as the default when the readiness check or the self-test crashed.
 */
final class DriverGuard {
    private DriverGuard() {}

    static final String GAME = "game", CHECK = "check", SELFTEST = "selftest";

    static File file(Context c) { return new File(c.getFilesDir(), "driver-guard.txt"); }

    /** Before a picked driver is loaded: where (GAME / CHECK / SELFTEST), the game's title ID (null: the default pick), the driver's folder name and label */
    static void begin(Context c, String where, String titleId, GpuDriver.Info d) {
        if (d == null) return;
        String t = "where=" + where + "\ntitle=" + (titleId == null ? "" : titleId) + "\ndriver=" + d.dir.getName() + "\nlabel=" + d.label().replace('\n', ' ')
                + "\npid=" + android.os.Process.myPid() + "\nstart=" + System.currentTimeMillis() + "\n";
        try { Files.write(file(c).toPath(), t.getBytes(StandardCharsets.UTF_8)); } catch (IOException ignored) { /* no guard: no offer */ }
    }

    /** The driver worked (or the run ended on its own): nothing to offer */
    static void end(Context c) {
        File f = file(c);
        if (f.isFile() && pidOf(c) == android.os.Process.myPid()) f.delete();
    }

    private static int pidOf(Context c) {
        Map<String, String> m = read(c);
        try { return Integer.parseInt(m.getOrDefault("pid", "0")); } catch (NumberFormatException e) { return 0; }
    }

    static Map<String, String> read(Context c) {
        File f = file(c);
        try { return ExitNotice.parse(f.isFile() ? new String(Files.readAllBytes(f.toPath()), StandardCharsets.UTF_8) : null); }
        catch (IOException e) { return ExitNotice.parse(null); }
    }

    /** A guard whose process still runs */
    static boolean pending(Context c) { return file(c).isFile(); }

    /** The words of the offer (pure, for the JVM test) */
    static String message(String where, String label, String gameName) {
        String what = GAME.equals(where) ? (gameName != null && !gameName.isEmpty() ? gameName : "The game") + " closed"
                : CHECK.equals(where) ? "The readiness check closed" : "The graphics self-test closed";
        return what + " while the " + label + " GPU driver was loading. Some drivers do not work on every phone or Android version.\n\n"
                + "Use the phone's own driver (System) instead? You can pick another one any time in "
                + (GAME.equals(where) ? "the game's settings › GPU driver." : "Settings › GPU driver.");
    }

    static String messageEs(String where, String label, String gameName) {
        String what = GAME.equals(where) ? (gameName != null && !gameName.isEmpty() ? gameName : "El juego") + " se cerró"
                : CHECK.equals(where) ? "La prueba de preparación se cerró" : "La autoprueba gráfica se cerró";
        return what + " mientras cargaba el driver de GPU " + label + ". Algunos drivers no funcionan en todos los teléfonos o versiones de Android.\n\n"
                + "¿Usar el driver del propio teléfono (System)? Puedes elegir otro cuando quieras en "
                + (GAME.equals(where) ? "los ajustes del juego › Driver de GPU." : "Ajustes › Driver de GPU.");
    }

    /** MainActivity.onResume, before the exit notice: true when the offer shows (the game's exit notice is then marked shown, it says the same) */
    static boolean check(MainActivity a) {
        File f = file(a);
        if (!f.isFile()) return false;
        Map<String, String> m = read(a);
        int pid = pidOf(a);
        if (pid == android.os.Process.myPid()) { f.delete(); return false; }   // written by this process (never by design): stale
        if (pid > 0 && alive(a, pid)) return false;   // still loading, or still running before its first frame
        f.delete();
        if (!crashed(a, pid, m)) return false;   // stopped by the player, swiped away, or ended for memory: not the driver's doing
        String where = m.getOrDefault("where", GAME), title = m.getOrDefault("title", ""), label = m.getOrDefault("label", "custom");
        boolean forGame = GAME.equals(where) && !title.isEmpty();
        String name = null;
        if (forGame) {
            Map<String, String> rec = ExitWatch.read(a);
            if (title.equals(rec.get("title"))) { name = rec.get("name"); if (ExitNotice.pending(rec)) ExitWatch.shown(a); }
        }
        new dev.peanuts.ui.Sheet(a).setTitle("The GPU driver may not work here")
                .setMessage(dev.peanuts.ui.Lang.pick(a, message(where, label, name), messageEs(where, label, name)))
                .setPositiveButton("Use System", (d, w) -> {
                    if (forGame) GpuDriver.choice(a, title, GpuDriver.SYSTEM);
                    else GpuDriver.select(a, null);
                    android.widget.Toast.makeText(a, forGame ? dev.peanuts.ui.Lang.pick(a, "This game now starts with the System driver", "Este juego ahora inicia con el driver System")
                            : dev.peanuts.ui.Lang.pick(a, "The System driver is now the default", "El driver System es ahora el predeterminado"), android.widget.Toast.LENGTH_LONG).show();
                })
                .setNegativeButton(dev.peanuts.ui.Lang.pick(a, "Keep this driver", "Conservar este driver"), null)
                .show();
        return true;
    }

    /** Android's word on how the guarded process ended (Android 11 and later): a crash, or a hang; true also when Android keeps no word (Android 10) */
    static boolean crashed(Context c, int pid, Map<String, String> m) {
        if (android.os.Build.VERSION.SDK_INT < 30 || pid <= 0) return true;
        long start;
        try { start = Long.parseLong(m.getOrDefault("start", "0")); } catch (NumberFormatException e) { start = 0; }
        ActivityManager am = c.getSystemService(ActivityManager.class);
        try {
            for (android.app.ApplicationExitInfo e : am.getHistoricalProcessExitReasons(c.getPackageName(), pid, 0)) {
                if (e.getTimestamp() < start) break;   // newest first
                return crashReason(e.getReason());
            }
        } catch (RuntimeException ignored) { /* no word: as a crash */ }
        return true;
    }

    /** ApplicationExitInfo reasons that a driver can cause (pure) */
    static boolean crashReason(int reason) {
        return reason == ExitNotice.CRASH || reason == ExitNotice.CRASH_NATIVE || reason == ExitNotice.ANR || reason == ExitNotice.INITIALIZATION_FAILURE
                || reason == ExitNotice.SIGNALED || reason == ExitNotice.UNKNOWN;
    }

    private static boolean alive(Activity a, int pid) {
        ActivityManager am = (ActivityManager) a.getSystemService(Context.ACTIVITY_SERVICE);
        java.util.List<ActivityManager.RunningAppProcessInfo> ps = am == null ? null : am.getRunningAppProcesses();
        if (ps != null) for (ActivityManager.RunningAppProcessInfo p : ps) if (p.pid == pid) return true;
        return false;
    }
}
