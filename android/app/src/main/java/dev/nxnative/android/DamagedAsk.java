package dev.nxnative.android;

import android.content.SharedPreferences;
import java.io.File;
import java.io.IOException;
import java.util.concurrent.atomic.AtomicBoolean;

/**
 * 3DECKER-NX: Play on a .nup whose copy was cut (Nup.blank: it keeps its size, and the files it did not get are zeros) says so before the game starts, not after it
 * closed. Each file is looked at once: its path, size and date are kept when it is whole. A slow card does not hold the start: after LIMIT_MS the game starts and the
 * next Play looks again.
 */
final class DamagedAsk {
    private DamagedAsk() {}

    private static final long LIMIT_MS = 5000, SHOW_MS = 400;
    private static final java.util.Set<String> anyway = new java.util.HashSet<>();   // Play anyway, until the app closes
    private static boolean looking;

    /** What names one copy of a file: another copy in its place is looked at again */
    static String mark(String path, long size, long modified) { return Integer.toHexString(path.hashCode()) + "-" + Long.toHexString(size) + "-" + Long.toHexString(modified); }

    /** True when the start waits: for the look (go runs after it) or for the player's answer */
    static boolean ask(MainActivity a, Game g, Runnable go) {
        if (g == null || g.gameDir == null || !g.gameDir.toLowerCase(java.util.Locale.ROOT).endsWith(".nup")) return false;
        File f = new File(g.gameDir);
        if (!f.isFile()) return false;
        String mark = mark(f.getPath(), f.length(), f.lastModified()), key = "whole_" + g.titleId;
        SharedPreferences p = Prefs.of(a);
        boolean test = BuildConfig.NX_TEST && new File(a.getExternalFilesDir(null), "damaged-again").delete();   // the test app only: as if the next file were cut
        if (test) { p.edit().remove(key).commit(); anyway.remove(mark); }
        if (anyway.contains(mark) || mark.equals(p.getString(key, null))) return false;
        if (looking) return true;   // a second tap on Play
        looking = true;
        android.os.Handler ui = new android.os.Handler(android.os.Looper.getMainLooper());
        android.app.Dialog[] wait = {null};
        Runnable show = () -> {
            if (!a.isFinishing() && !a.isDestroyed()) wait[0] = new dev.peanuts.ui.Sheet(a).setMessage(dev.peanuts.ui.Lang.any(a, "Checking the game file…")).setCancelable(false).show();
        };
        ui.postDelayed(show, SHOW_MS);
        long end = android.os.SystemClock.elapsedRealtime() + LIMIT_MS;
        new Thread(() -> {
            boolean bad = false;
            AtomicBoolean late = new AtomicBoolean();
            try {
                bad = Nup.open(f).blank(() -> { if (android.os.SystemClock.elapsedRealtime() > end) late.set(true); return late.get(); }) != null || test;
                android.util.Log.i("nxnative", "game file looked at in " + (android.os.SystemClock.elapsedRealtime() - end + LIMIT_MS) + " ms: " + (bad ? "cut" : "whole"));
                if (!bad) p.edit().putString(key, mark).apply();
            } catch (IOException | RuntimeException e) {
                android.util.Log.i("nxnative", "game file not looked at: " + (late.get() ? "too slow" : e.getClass().getSimpleName()));   // the start says what is wrong with one that does not open
            }
            boolean damaged = bad;
            ui.post(() -> {
                looking = false;
                ui.removeCallbacks(show);
                if (a.isFinishing() || a.isDestroyed()) return;
                if (wait[0] != null) wait[0].dismiss();
                if (!damaged) { anyway.add(mark); go.run(); return; }
                new dev.peanuts.ui.Sheet(a).setTitle("This game's file is damaged")
                        .setMessage(dev.peanuts.ui.Lang.any(a, "Several of the game's files are only zeros, because the copy was cut. The game may open and close later. Copy it again from the original."))
                        .setPositiveButton("Play anyway", (d, w) -> { anyway.add(mark); go.run(); })
                        .setNegativeButton("Cancel", null).show();
            });
        }, "nx-file-look").start();
        return true;
    }
}
