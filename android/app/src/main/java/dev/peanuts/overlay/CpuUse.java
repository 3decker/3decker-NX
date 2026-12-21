package dev.peanuts.overlay;

import android.os.SystemClock;

import java.io.File;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.HashMap;
import java.util.Map;

/**
 * 3DECKER-NX: how much CPU the game really uses, for the overlay's table: the whole process over every core (0..100 % of the phone's CPU) and its busiest thread
 * (0..100 % of one core: the one that holds the frame back when it reaches 100). Read from the game's own /proc/self/stat and /proc/self/task/N/stat (the overlay runs
 * in the game's process), at most once a second; the first read only sets the starting point. The limit row (Hud's "CPU limit") is the clock cap, not this.
 */
public final class CpuUse {
    private CpuUse() {}

    private static final long HZ = 100;   // USER_HZ: clock ticks a second in /proc (100 on every Android kernel)
    private static final int CORES = Math.max(1, Runtime.getRuntime().availableProcessors());
    private static long lastAt = -1, lastProc;
    private static Map<String, Long> lastTasks = new HashMap<>();
    private static int total = -1, top = -1;

    /** {whole process %, busiest thread %}; -1 each until two reads a second apart */
    public static synchronized int[] now() {
        long at = SystemClock.elapsedRealtime();
        if (lastAt >= 0 && at - lastAt < 900L) return new int[] {total, top};
        long proc = ticks(read(new File("/proc/self/stat")));
        Map<String, Long> tasks = new HashMap<>();
        String[] ids = new File("/proc/self/task").list();
        if (ids != null) for (String id : ids) { long t = ticks(read(new File("/proc/self/task/" + id + "/stat"))); if (t >= 0) tasks.put(id, t); }
        if (lastAt >= 0 && proc >= 0) {
            double secs = (at - lastAt) / 1000.0;
            total = percent(proc - lastProc, secs * CORES);
            long best = 0;
            for (Map.Entry<String, Long> e : tasks.entrySet()) {
                Long was = lastTasks.get(e.getKey());
                if (was != null) best = Math.max(best, e.getValue() - was);
            }
            top = percent(best, secs);
        }
        lastAt = at; lastProc = proc; lastTasks = tasks;
        return new int[] {total, top};
    }

    /** Ticks over a span of core-seconds as 0..100 */
    static int percent(long ticks, double coreSecs) {
        if (coreSecs <= 0 || ticks < 0) return -1;
        return (int) Math.max(0, Math.min(100, Math.round(ticks * 100.0 / HZ / coreSecs)));
    }

    /** utime + stime (fields 14 and 15) of a stat line, -1 when it does not parse; the name in parentheses may hold spaces, so fields count after its ')' */
    static long ticks(String stat) {
        if (stat == null) return -1;
        int close = stat.lastIndexOf(')');
        if (close < 0) return -1;
        String[] f = stat.substring(close + 1).trim().split("\\s+");
        if (f.length < 13) return -1;   // after the name: state is field 3, utime 14 and stime 15 are f[11] and f[12]
        try { return Long.parseLong(f[11]) + Long.parseLong(f[12]); } catch (NumberFormatException e) { return -1; }
    }

    private static String read(File f) {
        try { return new String(Files.readAllBytes(f.toPath()), StandardCharsets.US_ASCII); } catch (Exception e) { return null; }
    }
}
