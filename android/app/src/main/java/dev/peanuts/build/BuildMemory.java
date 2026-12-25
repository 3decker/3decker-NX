package dev.peanuts.build;

import java.io.File;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;

/**
 * How many workers an on-device build may run for the phone's memory. The packer's workers are sized by cores (CpuCores: up to 4 split / translation workers,
 * 4 translator calls at once), and every worker holds its own copy of the profile's tables (about 100-250 MB, peanuts-docs/development/android/SHADERS.md) beside the parent's
 * scan and the translator's own memory; the rewrite alone peaks at about 2.7 GB. On a 16 GB phone that is nothing; on an 8 GB one (the Thor Base,
 * MemTotal about 7.4 GB) Android's low-memory killer ends the build's process at a random point. So the counts follow the phone's total memory, then
 * what is free now, then how many times Android already ended this job's process (Job mem_level: each time halves them).
 *
 * <pre>
 *   total memory (MemTotal)   split / shader workers   translator calls at once
 *   14 GB and more (16 GB)    CpuCores (4)             4         (unchanged)
 *   10-14 GB (12 GB)          CpuCores (4)             3
 *   6.5-10 GB (8 GB)          2                        2
 *   under 6.5 GB              1                        1
 *   MemAvailable under 2.5 GB: at most 2 and 2; under 1.5 GB: 1 and 1;   each earlier kill: halved (never under 1)
 * </pre>
 *
 * <p>3DECKER-NX: Android 17 (API 37) can also limit each app, all its processes together, whatever is free on the phone, and lower while no screen of it shows: a
 * foreground service, as the packer is, counts as not shown (source.android.com/docs/core/perf/memory-limiter). The plan is made for that lower limit even with the
 * app on the screen, as the screen may go off during a step. Only the counts change, never what is prepared.
 *
 * <pre>
 *   limit while not shown    (phone)   split / shader workers   translator calls at once, at most
 *   5120 MB                  16 GB     3                        3    (and no rewrite beside: RewriteBesidePlan asks for 4 workers)
 *   4096 MB                  12 GB     3                        2
 *   3072 MB                  8 GB      2                        1
 *   less                               1                        1
 * </pre>
 * The steps between are estimates from the figures above (100-250 MB a worker, the app and the parent beside them), not measured on a phone with the limit.
 */
public final class BuildMemory {
    public static final class Plan {
        public final int workers, xlate;
        public final String why;
        Plan(int workers, int xlate, String why) { this.workers = workers; this.xlate = xlate; this.why = why; }
    }

    private BuildMemory() {}

    /** The counts for a phone with totalMb / availMb (0 or less: not known: the CPU's counts stay) and kills earlier kills of the job's process; cpuWorkers is CpuCores' count */
    public static Plan plan(long totalMb, long availMb, int kills, int cpuWorkers) { return plan(totalMb, availMb, kills, cpuWorkers, 0); }

    /** The same under Android's limit for each app while it is not shown (limitNow, MB; 0: none) */
    public static Plan plan(long totalMb, long availMb, int kills, int cpuWorkers, long limitMb) {
        int w = Math.max(1, cpuWorkers), x = 4;
        if (totalMb > 0) {
            if (totalMb >= 14000) { }
            else if (totalMb >= 10000) x = 3;
            else if (totalMb >= 6500) { w = Math.min(w, 2); x = 2; }
            else { w = 1; x = 1; }
        }
        if (availMb > 0) {
            if (availMb < 1500) { w = 1; x = 1; }
            else if (availMb < 2500) { w = Math.min(w, 2); x = Math.min(x, 2); }
        }
        if (limitMb > 0 && limitMb < 8192) {   // 3DECKER-NX
            w = Math.min(w, limitMb >= 4096 ? 3 : limitMb >= 3072 ? 2 : 1);
            x = Math.min(x, limitMb >= 5120 ? 3 : limitMb >= 4096 ? 2 : 1);
        }
        int k = Math.min(Math.max(kills, 0), 3);
        for (int i = 0; i < k; i++) { w = Math.max(1, w / 2); x = Math.max(1, x / 2); }
        return new Plan(w, x, "memory " + totalMb + " MB, free " + availMb + " MB, " + (limitMb > 0 ? "Android's limit for the app " + limitMb + " MB, " : "") + k + " earlier kills: " + w + " workers, " + x + " translator calls");
    }

    // ---- 3DECKER-NX: Android 17's memory limit for each app ----
    static final int LIMIT_SDK = 37;

    /** The platform's limit in MB for an app that is not shown, by the phone's MemTotal; 0 where it sets none (AOSP memory-limiter-config.xml, memNotVisible) */
    static long platformLimitMb(long totalMb) {
        return totalMb < 3200 || totalMb >= 18432 ? 0 : totalMb >= 14336 ? 5120 : totalMb >= 9216 ? 4096 : totalMb >= 6800 ? 3072 : totalMb >= 4800 ? 2048 : 1024;
    }

    /**
     * The limit to plan for. readMb: what the app's own cgroup says now (readLimitMb), which is the larger one while the app shows, so the platform's figure for a
     * hidden app caps it; 0: the phone sets none; negative: it cannot be read, so the platform's figure stands. Before Android 17: none
     */
    static long limitMb(int sdk, long totalMb, long readMb) {
        if (sdk < LIMIT_SDK || readMb == 0) return 0;
        long hidden = platformLimitMb(totalMb);
        return readMb < 0 ? hidden : hidden > 0 ? Math.min(hidden, readMb) : readMb;
    }

    /**
     * The limit in the app's own cgroup v2 folders, in MB: the smallest of memory.max and memory.high (90 % of the limit by default) in the process's folder and its
     * app's (uid_N, above it). 0: they were read and say "max", no limit; -1: the app's could not be read. root: /sys/fs/cgroup; self: /proc/self/cgroup's text
     */
    static long readLimitMb(File root, String self, int uid) {
        File own = null;
        for (String l : self.split("\n")) if (l.startsWith("0::/") && l.contains("/uid_" + uid + "/")) own = new File(root, l.substring(4).trim());
        File app = own != null ? own.getParentFile() : new File(root, "apps/uid_" + uid);
        long max = figure(new File(app, "memory.max")), least = Long.MAX_VALUE;
        long[] all = {max, soft(app), own == null ? -1 : figure(new File(own, "memory.max")), own == null ? -1 : soft(own)};
        for (long v : all) if (v > 0) least = Math.min(least, v);
        return least != Long.MAX_VALUE ? Math.max(1, least >> 20) : max == 0 ? 0 : -1;
    }

    /** memory.high as the limit it stands for */
    private static long soft(File dir) { long v = figure(new File(dir, "memory.high")); return v <= 0 ? v : (long) Math.ceil(v / 0.9); }

    /** A cgroup file's bytes; 0 for "max", -1 when it cannot be read */
    private static long figure(File f) {
        String s = text(f).trim();
        if (s.equals("max")) return 0;
        try { long v = Long.parseLong(s); return v > 0 ? v : -1; } catch (NumberFormatException e) { return -1; }
    }

    private static String text(File f) {
        try { return new String(Files.readAllBytes(f.toPath()), StandardCharsets.US_ASCII); } catch (java.io.IOException | RuntimeException e) { return ""; }
    }

    /** The limit to plan for on this phone now, in MB, 0 for none (sdk: Build.VERSION.SDK_INT, uid: Process.myUid()); before Android 17 no file is opened */
    public static long limitNow(int sdk, int uid, long totalMb) {
        return sdk < LIMIT_SDK ? 0 : limitMb(sdk, totalMb, readLimitMb(new File("/sys/fs/cgroup"), text(new File("/proc/self/cgroup")), uid));
    }

    /** A kB figure of a /proc/meminfo line ("MemTotal:  7654321 kB") in MB, 0 when it is not there */
    public static long meminfoMb(String meminfo, String key) {
        for (String l : meminfo.split("\n")) {
            if (!l.startsWith(key + ":")) continue;
            String[] p = l.substring(key.length() + 1).trim().split("\\s+");
            try { return Long.parseLong(p[0]) / 1024; } catch (NumberFormatException e) { return 0; }
        }
        return 0;
    }

    public static String readMeminfo() {
        try { return new String(Files.readAllBytes(new File("/proc/meminfo").toPath()), StandardCharsets.US_ASCII); }
        catch (Exception e) { return ""; }
    }

    /** Caps a count taken from env.txt (a test's own, or an older Prepare's fixed line) at the plan's: a non-number stays as it is */
    public static String cap(String value, int max) {
        try { return String.valueOf(Math.min(Integer.parseInt(value.trim()), max)); } catch (NumberFormatException e) { return value; }
    }
}
