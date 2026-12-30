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
        check("started".equals(error(() -> ImportOverJob.swap(job, () -> false, part, target, "started", () -> {}))), "started meanwhile");
        check("job".equals(read(job)) && "begun".equals(read(code)) && "imported".equals(read(fresh)) && !aside.exists() && !ImportOverJob.working(), "as it was");

        // the job cannot be read any more
        check("gone".equals(error(() -> ImportOverJob.swap(job, () -> { throw new IOException("gone"); }, part, target, "started", () -> {}))), "unreadable");
        check("job".equals(read(job)) && !ImportOverJob.working(), "as it was 2");

        // the swap fails: the job, its files and the pack it began are back
        File none = new File(root, "packs/none.partial");
        check(error(() -> ImportOverJob.swap(job, () -> true, none, target, "started", () -> {})) != null, "no checked pack");
        check("job".equals(read(job)) && "progress".equals(read(lib)) && "begun".equals(read(code)) && !aside.exists() && !ImportOverJob.working(), "as it was 3");

        // the app ended while the file was aside
        check(job.renameTo(aside), "aside");
        check(!ImportOverJob.recover(job, x -> false), "the pack was not in");
        check("job".equals(read(job)) && !aside.exists(), "back");
        check(job.renameTo(aside), "aside 2");
        check(!ImportOverJob.recover(job, x -> { throw new IOException("unreadable"); }) && "job".equals(read(job)), "cannot tell: the job comes back");
        write(aside, "old");
        check(!ImportOverJob.recover(job, x -> true), "a job that is there");
        check("job".equals(read(job)), "never over a job that is there");
        check(aside.delete(), "clean");

        // it goes in: the job is gone, so nothing writes over the pack
        boolean[] held = new boolean[1];
        ImportOverJob.swap(job, () -> held[0] = ImportOverJob.working(), part, target, "started", () -> {});
        check(held[0], "the launcher waits meanwhile");
        check("imported".equals(read(code)) && !part.exists() && !job.exists() && !aside.exists() && !ImportOverJob.working(), "imported");
        check(!ImportOverJob.recover(job, x -> true) && !job.exists(), "nothing comes back");
        ended(new File(root, "ended"));
        System.out.println("ok " + n);
    }

    static void pack(File dir, String tag) throws IOException {
        write(new File(dir, "pack.tsv"), "format\t1\ntarget\tandroid\ntitle_id\t010015100B514000\nname\tA game\nversion\t0\nromfs\tbase/romfs\nmodules\tmain\nshaders\tshaders\n");
        write(new File(dir, "main.patched.bin"), "code " + tag);
        write(new File(dir, "main.android.key"), "key");
    }

    /**
     * The app ended at each point of the swap: before it (0: the mark written, 1: the job aside), between PackZip.swapIn's two renames (2), before (3), while (4) and after (5) the old
     * pack is removed; and once more in the recovery (again: before it finished, or with the job's file gone and the mark left). No good pack is lost, no job comes back over an imported one
     */
    static void ended(File t) throws IOException {
        for (int at = 0; at < 6; at++) for (boolean whole : new boolean[] {false, true}) for (int again = 0; again < 3; again++) {   // whole: the pack that was there plays too
            String what = " after an end at " + at + (whole ? ", a whole pack before" : "") + ", again " + again;
            File d = new File(t, at + "" + whole + again), job = new File(d, "job.json"), target = new File(d, "packs/id"), part = new File(d, "packs/id.partial"), mark = new File(target, PackZip.IMPORTED);
            begin(d, whole, at);
            boolean in = recover(job, part, target);
            check(in == at > 2, "imported" + what);
            if (in && again == 1) check(recover(job, part, target) && !job.exists(), "the recovery again" + what);   // ended before finish
            if (in && again == 2) check(ImportOverJob.aside(job).delete() && !recover(job, part, target) && !job.exists(), "ended inside finish" + what);
            if (in) ImportOverJob.finish(job, target);
            if (again == 1 && !in) check(!recover(job, part, target), "the recovery again" + what);
            check(job.exists() == at < 3 && !ImportOverJob.aside(job).exists(), "the job" + what);
            check(("code " + (at > 2 ? "imported" : "before")).equals(read(new File(target, "main.patched.bin"))), "the pack" + what);
            if (again != 2) check(!mark.exists(), "no mark stays" + what);
            // an import later on, ended before its swap: an old mark says nothing
            if (again == 2 && in) {
                pack(part, "later");
                write(ImportOverJob.aside(job), "later job");
                check(!recover(job, part, target) && "later job".equals(read(job)) && "code imported".equals(read(new File(target, "main.patched.bin"))), "an old mark" + what);
            }
        }
        // in doubt the job comes back and both packs stay
        for (int doubt = 0; doubt < 4; doubt++) {
            File d = new File(t, "doubt" + doubt), job = new File(d, "job.json"), target = new File(d, "packs/id"), part = new File(d, "packs/id.partial"), old = new File(d, "packs/id" + PackZip.REPLACED);
            begin(d, true, 3);
            if (doubt == 0) check(new File(target, PackZip.IMPORTED).delete(), "no mark");
            if (doubt == 1) check(new File(target, "main.android.key").delete(), "code cut short");
            if (doubt == 2) check(new File(target, "pack.tsv").delete(), "no list");
            if (doubt == 3) write(new File(target, "pack.tsv"), read(new File(target, "pack.tsv")).replace("010015100B514000", "0100000000010000"));
            check(!recover(job, part, target) && "job".equals(read(job)), "in doubt the job comes back: " + doubt);
            check("code before".equals(read(new File(old, "main.patched.bin"))) && "code imported".equals(read(new File(target, "main.patched.bin"))), "and both packs stay: " + doubt);
        }
        // the whole swap: listed before the job's file goes, and no mark stays
        File d = new File(t, "all"), job = new File(d, "job.json"), target = new File(d, "packs/id"), part = new File(d, "packs/id.partial");
        write(job, "job"); pack(target, "before"); pack(part, "imported");
        boolean[] listed = new boolean[1];
        ImportOverJob.swap(job, () -> true, part, target, "started", () -> listed[0] = ImportOverJob.aside(job).isFile() && new File(target, PackZip.IMPORTED).isFile());
        check(listed[0] && !ImportOverJob.aside(job).exists() && !new File(target, PackZip.IMPORTED).exists(), "listed first, nothing left");
        check(!PackZip.exported(PackZip.IMPORTED), "a mark is never exported");
    }

    static boolean recover(File job, File part, File target) {
        PackZip.recover(target);   // AppStorage.pack does it on any use of the pack
        return ImportOverJob.recover(job, x -> ImportOverJob.in(part, target, "010015100B514000"));
    }

    static void begin(File d, boolean whole, int at) throws IOException {
        File job = new File(d, "job.json"), target = new File(d, "packs/id"), part = new File(d, "packs/id.partial"), old = new File(d, "packs/id" + PackZip.REPLACED);
        write(job, "job");
        if (whole) pack(target, "before"); else write(new File(target, "main.patched.bin"), "code before");
        pack(part, "imported");
        write(new File(part, PackZip.IMPORTED), "");
        if (at > 0) check(job.renameTo(ImportOverJob.aside(job)), "aside");
        if (at > 1) check(target.renameTo(old), "1st rename");
        if (at > 2) check(part.renameTo(target), "2nd rename");
        if (at == 4) check(new File(old, "main.patched.bin").delete(), "half removed");
        if (at > 4) SaveStore.deleteTree(old);
    }
}
