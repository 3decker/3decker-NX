package dev.peanuts.build;

import java.io.File;
import java.nio.file.Files;

/** 3DECKER-NX: BuildMemory's counts under Android 17's memory limit for each app (test_android_build_memory.py) */
public final class BuildMemoryJvmTest {
    private static int bad;
    private static void same(Object want, Object got, String what) { if (!want.equals(got)) { bad++; System.err.println(what + ": " + got + ", not " + want); } }
    private static String counts(BuildMemory.Plan p) { return p.workers + "/" + p.xlate; }
    private static void put(File dir, String name, String s) throws java.io.IOException {
        if (!dir.isDirectory() && !dir.mkdirs()) throw new java.io.IOException(dir.getPath());
        Files.writeString(new File(dir, name).toPath(), s + "\n");
    }

    public static void main(String[] a) throws Exception {
        final long[] rams = {0, 3700, 5600, 7400, 11300, 15300, 23000}, frees = {0, 1200, 2000, 9000};
        // no limit: the counts and the log line of before
        for (long ram : rams) for (long free : frees) for (int kills = 0; kills < 4; kills++) {
            BuildMemory.Plan p = BuildMemory.plan(ram, free, kills, 4), q = BuildMemory.plan(ram, free, kills, 4, 0);
            same(counts(p) + p.why, counts(q) + q.why, "no limit " + ram + " " + free + " " + kills);
            same(false, p.why.contains("limit"), "the line without a limit");
            for (long l : new long[] {1024, 3072, 4096, 5120, 20000}) {   // a limit only takes away
                BuildMemory.Plan r = BuildMemory.plan(ram, free, kills, 4, l);
                same(true, r.workers <= p.workers && r.xlate <= p.xlate && r.workers >= 1 && r.xlate >= 1, "limit " + l + " at " + ram);
            }
        }
        same("4/4", counts(BuildMemory.plan(15300, 9000, 0, 4)), "16 GB");
        same("4/3", counts(BuildMemory.plan(11300, 7000, 0, 4)), "12 GB");
        same("2/2", counts(BuildMemory.plan(7400, 4000, 0, 4)), "8 GB");
        same("3/3", counts(BuildMemory.plan(15300, 9000, 0, 4, 5120)), "16 GB, limited");
        same("3/2", counts(BuildMemory.plan(11300, 7000, 0, 4, 4096)), "12 GB, limited");
        same("2/1", counts(BuildMemory.plan(7400, 4000, 0, 4, 3072)), "8 GB, limited");
        same("1/1", counts(BuildMemory.plan(15300, 9000, 0, 4, 2048)), "a low limit");
        same("4/4", counts(BuildMemory.plan(15300, 9000, 0, 4, 10240)), "a wide limit");
        same("1/1", counts(BuildMemory.plan(15300, 9000, 1, 4, 5120)), "limited, one kill");
        same(true, BuildMemory.plan(15300, 9000, 0, 4, 5120).why.contains("5120 MB"), "the line says the limit");

        // which limit: none before Android 17 and where the phone sets none; the hidden app's figure when the file has the shown app's, or cannot be read
        same(0L, BuildMemory.limitMb(36, 15300, 4096), "Android 16");
        same(0L, BuildMemory.limitMb(37, 15300, 0), "none set");
        same(5120L, BuildMemory.limitMb(37, 15300, 10240), "read while shown");
        same(5120L, BuildMemory.limitMb(37, 15300, 5120), "read while hidden");
        same(3000L, BuildMemory.limitMb(37, 15300, 3000), "a lower one of the phone's maker");
        same(5120L, BuildMemory.limitMb(37, 15300, -1), "not readable");
        same(0L, BuildMemory.limitMb(37, 23000, -1), "not readable, no platform limit at 24 GB");
        same(6000L, BuildMemory.limitMb(37, 23000, 6000), "24 GB with one of the maker's");
        same(0L, BuildMemory.limitNow(36, 10123, 15300), "no file before Android 17");
        long[][] table = {{3199, 0}, {3200, 1024}, {4799, 1024}, {4800, 2048}, {6800, 3072}, {9216, 4096}, {14336, 5120}, {18431, 5120}, {18432, 0}};
        for (long[] t : table) same(t[1], BuildMemory.platformLimitMb(t[0]), "table " + t[0]);

        // the files
        File root = new File(a[0]), app = new File(root, "apps/uid_10123"), own = new File(app, "pid_77");
        String self = "1:cpu:/x\n0::/apps/uid_10123/pid_77\n";
        same(-1L, BuildMemory.readLimitMb(root, self, 10123), "no files");
        put(app, "memory.max", "max"); put(app, "memory.high", "max");
        same(0L, BuildMemory.readLimitMb(root, self, 10123), "max");
        same(0L, BuildMemory.readLimitMb(root, "", 10123), "max, found by the uid");
        put(app, "memory.max", "5368709120"); put(app, "memory.high", "4831838208");
        same(5120L, BuildMemory.readLimitMb(root, self, 10123), "max and its 90 %");
        put(app, "memory.max", "max");
        same(5120L, BuildMemory.readLimitMb(root, self, 10123), "high alone");
        put(own, "memory.max", "2147483648");
        same(2048L, BuildMemory.readLimitMb(root, self, 10123), "the process's own");
        put(own, "memory.max", "max"); put(app, "memory.high", "garbage"); put(app, "memory.max", "");
        same(-1L, BuildMemory.readLimitMb(root, self, 10123), "not a figure");
        same(-1L, BuildMemory.readLimitMb(root, "0::/apps/uid_10999/pid_1\n", 10124), "another app's folder is not read");
        if (bad > 0) System.exit(1);
        System.out.println("ok");
    }
}
