package dev.nxnative.android;

import java.io.File;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;

/** ImportOverJob (Import pack… in place of a stopped Prepare) on the JVM, with PackZip's swap: run by dm/tools/tests/test_android_import_over_job.py. {@code <scratch folder>} */
public final class ImportOverJobJvmTest {
    private static int n;

    static void check(boolean ok, String what) {
        if (!ok) throw new AssertionError(what);
        n++;
    }

    static void write(File f, String s) throws IOException {
        f.getParentFile().mkdirs();
        Files.write(f.toPath(), s.getBytes(StandardCharsets.UTF_8));
    }

    static String read(File f) throws IOException { return f.isFile() ? new String(Files.readAllBytes(f.toPath()), StandardCharsets.UTF_8) : null; }

    interface Io { void run() throws IOException; }

    static String error(Io r) {
        try { r.run(); return null; } catch (IOException e) { return e.getMessage(); }
    }

    public static void main(String[] args) throws IOException {
        check(ImportOverJob.stopped("paused", "user", false, false, false), "paused by the player");
        check(ImportOverJob.stopped("paused", "timeout", false, false, false), "paused by Android's limit");
        check(ImportOverJob.stopped("failed", "", false, false, false), "failed");
        check(ImportOverJob.stopped("pending", "", false, false, false), "not started");
        check(!ImportOverJob.stopped("running", "", false, false, false), "running, or ended by Android while it ran");
        check(!ImportOverJob.stopped("paused", "heat", true, false, false), "waits out the heat");
        check(!ImportOverJob.stopped("paused", "play", false, false, false), "goes on after the game");
        check(!ImportOverJob.stopped("pending", "", false, true, false), "waits its turn");
        check(!ImportOverJob.stopped("paused", "user", false, false, true), "its pack is whole");
        check(!ImportOverJob.stopped("done", "", false, false, false), "done");

        File root = new File(args[0]), job = new File(root, "work/ondevice/job.json"), aside = new File(job.getPath() + ".import"), lib = new File(root, "work/ondevice/lib/part"),
                target = new File(root, "packs/id"), part = new File(root, "packs/id.partial"), code = new File(target, "main"), fresh = new File(part, "main");
        write(job, "job");
        write(lib, "progress");
        write(code, "begun");
        write(fresh, "imported");

        // started meanwhile: nothing is touched
        check("started".equals(error(() -> ImportOverJob.swap(job, () -> false, part, target, "started"))), "started meanwhile");
        check("job".equals(read(job)) && "begun".equals(read(code)) && "imported".equals(read(fresh)) && !aside.exists() && !ImportOverJob.working(), "as it was");

        // the job cannot be read any more
        check("gone".equals(error(() -> ImportOverJob.swap(job, () -> { throw new IOException("gone"); }, part, target, "started"))), "unreadable");
        check("job".equals(read(job)) && !ImportOverJob.working(), "as it was 2");

        // the swap fails: the job, its files and the pack it began are back
        File none = new File(root, "packs/none.partial");
        check(error(() -> ImportOverJob.swap(job, () -> true, none, target, "started")) != null, "no checked pack");
        check("job".equals(read(job)) && "progress".equals(read(lib)) && "begun".equals(read(code)) && !aside.exists() && !ImportOverJob.working(), "as it was 3");

        // the app ended while the file was aside
        check(job.renameTo(aside), "aside");
        ImportOverJob.recover(job);
        check("job".equals(read(job)) && !aside.exists(), "back");
        write(aside, "old");
        ImportOverJob.recover(job);
        check("job".equals(read(job)), "never over a job that is there");
        check(aside.delete(), "clean");

        // it goes in: the job is gone, so nothing writes over the pack
        boolean[] held = new boolean[1];
        ImportOverJob.swap(job, () -> held[0] = ImportOverJob.working(), part, target, "started");
        check(held[0], "the launcher waits meanwhile");
        check("imported".equals(read(code)) && !part.exists() && !job.exists() && !aside.exists() && !ImportOverJob.working(), "imported");
        ImportOverJob.recover(job);
        check(!job.exists(), "nothing comes back");
        System.out.println("ok " + n);
    }
}
