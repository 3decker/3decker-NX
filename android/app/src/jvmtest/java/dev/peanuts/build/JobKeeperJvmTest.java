// 3DECKER-NX: a build whose job.json cannot be read (JobKeeper, report 651) on the JVM; peanuts/tests/test_build_queue.py compiles and runs it
package dev.peanuts.build;

import java.io.File;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.ArrayList;
import java.util.List;

/**
 * The job's copy without a phone (prints "ok" or throws; args[0]: a folder to write in): a missed read, a lost file with a packer that runs and with one that
 * ended (written again, then the packer started once), a file that comes back by itself, a damaged one, a deleted folder, a storage that went, and Retry.
 */
public final class JobKeeperJvmTest {
    private static final String A = "{\"state\":\"running\",\"n\":1}", B = "{\"state\":\"running\",\"n\":2}", C = "{\"state\":\"running\",\"n\":3}";
    private static final long S = 1000;

    private static File root;
    private static int n;
    private static final List<String> said = new ArrayList<>();

    private static void check(boolean ok, String what) { if (!ok) throw new AssertionError(what + "; log: " + said); }

    private static void same(Object want, Object got, String what) { check(want.equals(got), what + ": want <" + want + ">, got <" + got + ">"); }

    private static File job(String text) throws IOException {
        File f = new File(root, "games" + n++ + "/0100-work/ondevice/job.json");
        check(f.getParentFile().mkdirs(), "folder");
        write(f, text);
        said.clear();
        return f;
    }

    private static void write(File f, String t) throws IOException { Files.write(f.toPath(), t.getBytes(StandardCharsets.UTF_8)); }

    private static String text(File f) throws IOException { return new String(Files.readAllBytes(f.toPath()), StandardCharsets.UTF_8); }

    private static File copies() { return new File(root, "app/build-jobs"); }

    private static JobKeeper keeper(File f) { return new JobKeeper(f, copies(), A, 0, said::add); }

    private static void drop(File f) {
        File[] in = f.listFiles();
        if (in != null) for (File x : in) drop(x);
        check(f.delete(), "delete " + f);
    }

    public static void main(String[] args) throws Exception {
        root = new File(args.length > 0 ? args[0] : System.getProperty("java.io.tmpdir"), "jobkeeper-test-" + System.nanoTime());
        reads();
        packerRuns();
        packerEnded();
        comesBack();
        damaged();
        folder();
        retry();
        System.out.println("ok");
    }

    /** The file, then a newer message, and one missed read that changes nothing */
    private static void reads() throws IOException {
        File f = job(A);
        JobKeeper k = keeper(f);
        same(A, k.poll(null, S, false), "the file");
        same(B, k.poll(B, 2 * S, true), "the packer's newer message");
        write(f, B);
        check(f.delete(), "delete");
        same(B, k.poll(null, 3 * S, false), "a missed read keeps the last text");
        write(f, C);
        same(C, k.poll(null, 4 * S, false), "read again");
        for (int t = 5; t < 60; t++) { k.poll(null, t * S, false); same(JobKeeper.NONE, k.next(t * S, false), "one missed read starts nothing, at " + t + " s"); }
        check(said.isEmpty(), "nothing to say");
    }

    /** The packer runs: its messages go on, nothing is written beside it however long the file is away */
    private static void packerRuns() throws IOException {
        File f = job(A);
        JobKeeper k = keeper(f);
        k.poll(null, S, true);
        check(f.delete(), "delete");
        for (int t = 2; t < 600; t++) {
            String m = t % 50 == 0 ? "{\"n\":" + t + "}" : null;
            String got = k.poll(m, t * S, true);
            if (m != null) same(m, got, "its message");
            check(got != null, "always a text");
            same(JobKeeper.NONE, k.next(t * S, true), "nothing to do, at " + t + " s");
        }
        check(!f.exists(), "the packer's next save writes it");
        same(1, said.size(), "said once");
        check(said.get(0).contains("it is not there, its folder is") && said.get(0).contains("the packer runs the job"), "with the cause");
    }

    /** The packer ended with the file: written again after half a minute from the newest text, then the packer started, once */
    private static void packerEnded() throws IOException {
        File f = job(A);
        JobKeeper k = keeper(f);
        k.poll(B, S, true);
        check(f.delete(), "delete");
        int restored = 0, resumed = 0;
        for (int t = 2; t < 300; t++) {
            same(B, k.poll(null, t * S, false), "the last text");
            int todo = k.next(t * S, false);
            if (todo == JobKeeper.RESTORE) { restored = t; check(k.restore(), "written"); same(B, text(f), "as the packer last said"); }
            else if (todo == JobKeeper.RESUME) { check(resumed == 0, "started twice"); resumed = t; }
            else same(JobKeeper.NONE, todo, "at " + t + " s");
        }
        same(32, restored, "half a minute after the file went");
        same(48, resumed, "15 s after it is back");
        check(said.get(0).contains("does not run the job"), "the packer that ended is named");
        // away a second time: written again, not started again
        check(f.delete(), "delete");
        for (int t = 300; t < 500; t++) {
            k.poll(null, t * S, false);
            int todo = k.next(t * S, false);
            check(todo != JobKeeper.RESUME, "started once in a build");
            if (todo == JobKeeper.RESTORE) k.restore();
        }
        same(B, text(f), "written again");
        check(!k.restore(), "a good file is left alone");
        k.done();
        check(!JobKeeper.copyOf(copies(), f).exists(), "a finished build leaves no copy");
    }

    /** The storage was away and is back: the packer is started, unless Android's own restart is running the job by then */
    private static void comesBack() throws IOException {
        for (boolean itself : new boolean[] {false, true}) {
            File f = job(A);
            JobKeeper k = keeper(f);
            check(f.delete(), "delete");
            for (int t = 1; t < 12; t++) { k.poll(null, t * S, false); same(JobKeeper.NONE, k.next(t * S, false), "waits"); }
            write(f, B);
            int resumed = 0;
            for (int t = 12; t < 100; t++) {
                same(B, k.poll(null, t * S, itself && t > 20), "the file again");
                if (k.next(t * S, itself && t > 20) == JobKeeper.RESUME) resumed++;
            }
            same(itself ? 0 : 1, resumed, itself ? "Android started it" : "started by the build");
        }
    }

    /** An empty or cut file is no job: the copy takes its place */
    private static void damaged() throws IOException {
        File f = job(A);
        JobKeeper k = keeper(f);
        write(f, "");
        int todo = JobKeeper.NONE;
        for (int t = 1; t < 40 && todo == JobKeeper.NONE; t++) { same(A, k.poll(null, t * S, false), "the last text"); todo = k.next(t * S, false); }
        same(JobKeeper.RESTORE, todo, "written again");
        check(k.restore(), "written");
        same(A, text(f), "whole again");
        check(said.get(0).contains("damaged (0 bytes)"), "with the cause");
    }

    /** A deleted folder is not made again, and a storage that went is waited for longer */
    private static void folder() throws IOException {
        for (boolean storage : new boolean[] {false, true}) {
            File f = job(A), work = f.getParentFile().getParentFile();
            JobKeeper k = keeper(f);
            drop(storage ? work.getParentFile() : work);
            int todo = JobKeeper.NONE, t = 1;
            for (; t < 300 && todo == JobKeeper.NONE; t++) { k.poll(null, t * S, false); todo = k.next(t * S, false); }
            same(storage ? JobKeeper.STORAGE_GONE : JobKeeper.FOLDER_GONE, todo, "what went");
            same(storage ? 122 : 32, t, "when");
            check(!k.restore() && !work.exists(), "nothing is made again");
            check(k.why().contains("not there"), k.why());
        }
    }

    /** Retry: the lost file comes back from the app's copy when the build's other files are there; a folder that was cleaned starts over */
    private static void retry() throws IOException {
        File f = job(A);
        keeper(f).poll(C, 20 * S, true);
        write(f, C);
        JobKeeper k = keeper(f);
        k.poll(null, 20 * S, false);   // later than COPY_MS: the copy has it
        check(!JobKeeper.bringBack(f, copies(), said::add), "a good file is left alone");
        check(f.delete(), "delete");
        check(!JobKeeper.bringBack(f, copies(), said::add) && !f.exists(), "an empty folder starts over");
        check(new File(f.getParentFile(), "logs").mkdir(), "the build's other files");
        check(JobKeeper.bringBack(f, copies(), said::add), "brought back");
        same(C, text(f), "the newest copy");
        drop(f.getParentFile());
        check(!JobKeeper.bringBack(f, copies(), said::add) && !f.getParentFile().exists(), "a deleted folder starts over");
        check(!JobKeeper.bringBack(new File(root, "other/x-work/ondevice/job.json"), copies(), said::add), "another job's copy is not used");
    }
}
