package dev.nxnative.android;

import android.app.Application;
import android.content.Context;

import java.io.File;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.ArrayList;
import java.util.List;

/**
 * A finished preparation's game goes into the list without a screen (FinishedJobs), run on the JVM by dm/tools/tests/test_android_finished_jobs.py for both sides with
 * small stand-ins for the job, its pack and the list. Arguments: a folder, the side (s1, s2), and for the packer's process of the two-process check "packer" and a count.
 */
public final class FinishedJobsJvmTest {
    private static int checks;
    private static Context c;
    private static File root;
    private static boolean s2;

    private static void eq(Object want, Object got, String what) {
        checks++;
        if (!String.valueOf(want).equals(String.valueOf(got))) throw new AssertionError(what + ": wanted " + want + ", got " + got);
    }

    private static String names() {
        List<String> n = new ArrayList<>();
        for (Game g : Game.load(c)) n.add(g.name);
        return n.toString();
    }

    /** A job of this game as the packer leaves it: its state, when it was made, its program */
    private static Job job(String name, String state, long created, int program) throws Exception {
        File f = new File(root, "work/" + name + (program > 0 ? "-p" + program : "") + "/ondevice/job.json");
        Files.createDirectories(f.getParentFile().toPath());
        Files.write(f.toPath(), (name + "\n" + state + "\n" + created + "\n" + program).getBytes(StandardCharsets.UTF_8));
        return Job.read(f);
    }

    private static Job ends(String name, String state, long created, int program) throws Exception {
        Job j = job(name, state, created, program);
        Job.last = j.file;
        as(":pack");
        FinishedJobs.record(c, j);
        as("");
        return j;
    }

    private static void as(String process) { Application.process = c.getPackageName() + process; }
    private static void removed(String name) { List<Game> l = Game.load(c); l.removeIf(g -> g.name.equals(name)); Game.save(c, l); }
    private static String papers(String kind) { String[] l = FinishedJobs.dir(c).list((d, n) -> n.endsWith(kind)); return String.valueOf(l == null ? 0 : l.length); }

    public static void main(String[] args) throws Exception {
        root = new File(args[0]);
        s2 = args[1].equals("s2");
        c = new Context(root);
        if (args.length > 2) {   // the packer's process, writing receipts while the launcher's writes the list
            as(":pack");
            for (int i = 0; i < Integer.parseInt(args[3]); i++) FinishedJobs.record(c, job("P" + i, "done", i + 1, 0));
            return;
        }
        as("");

        // the app is closed when the job ends: the packer's process leaves the list alone and wakes the launcher's
        Job.last = null;
        int told = Context.sent;
        Job a = ends("A", "done", 1, 0);
        eq("[]", names(), "the packer's process does not write the list");
        eq(told + 1, Context.sent, "the launcher's process is told");
        as(":pack"); eq(0, FinishedJobs.collect(c), "only the launcher's process lists"); as("");
        Job.last = null;
        eq(1, FinishedJobs.collect(c), "the receipt alone is enough");
        eq("[A]", names(), "listed with no screen");
        eq("0", papers(".job"), "its receipt is done with");

        // once per job: another end of the same job, a second look, and after the player removed it
        FinishedJobs.record(c, a);
        eq("0", papers(".job"), "no second receipt");
        removed("A");
        Job.last = a.file;
        eq(0, FinishedJobs.collect(c), "removed afterwards");
        eq("[]", names(), "a removed game stays removed");

        // closed before it ends: nothing while it runs, then as above
        Job b = job("B", "running", 2, 0);
        Job.last = b.file;
        FinishedJobs.record(c, b);
        eq(0, FinishedJobs.collect(c), "still running");
        eq("[]", names(), "nothing while it runs");
        ends("B", "done", 2, 0);
        eq(1, FinishedJobs.collect(c), "ended after the app closed");
        eq("[B]", names(), "listed when it ended");

        // two in a row, the first never seen by a screen; the first one removed does not come back though the last job is another
        ends("C", "done", 3, 0);
        ends("D", "done", 4, 0);
        eq(2, FinishedJobs.collect(c), "two in a row");
        eq(true, names().contains("C") && names().contains("D"), "both listed: " + names());
        removed("C");
        FinishedJobs.record(c, job("C", "done", 3, 0));
        eq(0, FinishedJobs.collect(c), "C's job again");
        eq("[B, D]", names(), "C stays removed after D");

        // prepared again: a new job lists it again; the same job too when the player starts it again
        ends("C", "done", 5, 0);
        eq(1, FinishedJobs.collect(c), "prepared again");
        removed("C");
        Job again = job("C", "done", 5, 0);
        FinishedJobs.again(c, again.file, again.created());
        FinishedJobs.record(c, again);
        eq(1, FinishedJobs.collect(c), "its job started again by the player");
        eq("[B, D, C]", names(), "once in the list");
        ends("C", "done", 6, 0);
        FinishedJobs.collect(c);
        eq("[B, D, C]", names(), "prepared again while listed: one card");

        // a failed or paused job, and a receipt whose job began anew
        ends("E", "failed", 7, 0);
        ends("E", "paused", 7, 0);
        eq(0, FinishedJobs.collect(c), "a failed job");
        ends("E", "done", 7, 0);
        job("E", "failed", 8, 0);
        eq(0, FinishedJobs.collect(c), "another job took its place and failed");
        eq("0", papers(".job"), "its receipt goes");
        eq("[B, D, C]", names(), "a failed job lists nothing");

        // the pack or the job cannot be read now (a card taken out): the receipt waits
        ends("F", "done", 9, 0);
        Job.last = null;
        Pack.missing = true;
        eq(0, FinishedJobs.collect(c), "no pack to read");
        eq("1", papers(".job"), "the receipt waits");
        Pack.missing = false;
        eq(1, FinishedJobs.collect(c), "and is taken later");

        // an older version left no receipt for the last job, and noted the last one added
        Job g = job("G", "done", 10, 0);
        Job.last = g.file;
        eq(1, FinishedJobs.collect(c), "the last job without a receipt");
        Job h = job("H", "done", 11, 0);
        Job.last = h.file;
        Prefs.open(c, "ondevice").edit().putString("added", h.file.getPath() + "@11").apply();
        eq(0, FinishedJobs.collect(c), "added and removed before the update");
        ends("I", "done", 12, 0);
        FinishedJobs.collect(c);
        FinishedJobs.record(c, h);
        eq(0, FinishedJobs.collect(c), "and it stays so after another job");

        // program n's pack never gets a card of its own
        String before = names();
        ends("I", "done", 13, 1);
        FinishedJobs.collect(c);
        eq(before, names(), "program 1: no card of its own");
        if (!s2) {
            removed("I");
            ends("I", "done", 14, 1);
            eq(1, FinishedJobs.collect(c), "program 1 with the application's card missing");
            Game app = Game.load(c).get(Game.load(c).size() - 1);
            eq("00", app.titleId.substring(14), "the application's card: " + app.titleId);
            ends("mod", "done", 15, 0);
            eq(0, FinishedJobs.collect(c), "a build with code mods");
        } else {
            ends("gpu", "gpu", 15, 0);
            eq(1, FinishedJobs.collect(c), "the pack is published, the GPU pass still waits");
        }

        // removed from the list: its finished job has no card any more and is forgotten, its files stay; a job not finished keeps its card
        Job r = ends("R", "done", 20, 0);
        eq(false, FinishedJobs.over(c, r), "not in the list yet: it still waits for its turn");
        FinishedJobs.collect(c);
        eq(false, FinishedJobs.over(c, r), "listed");
        removed("R");
        eq(true, FinishedJobs.over(c, r), "removed by an older version, its job still remembered: no card");
        for (String state : new String[] {"running", "paused", "failed", "pending"}) eq(false, FinishedJobs.over(c, job("R", state, 20, 0)), state + " keeps its card");
        for (String state : new String[] {"running", "paused", "failed"}) {
            Job.last = job("R", state, 20, 0).file;
            FinishedJobs.removed(c, "/dump/R".replace('/', File.separatorChar));
            eq(r.file, Job.last, state + " is not forgotten");
        }
        r = job("R", "done", 20, 0);
        FinishedJobs.removed(c, new File("/dump/other").getPath());
        eq(r.file, Job.last, "another game's removal");
        FinishedJobs.removed(c, r.dump().getPath());
        eq(null, Job.last, "forgotten");
        eq(true, r.file.isFile(), "nothing deleted");
        eq(0, FinishedJobs.collect(c), "and it does not come back");

        // the same game added again, prepared again in part: its job has its card, and its end lists it
        FinishedJobs.again(c, r.file, r.created());
        eq(false, FinishedJobs.over(c, job("R", "running", 20, 0)), "added again: its card");
        r = ends("R", "done", 20, 0);
        eq(1, FinishedJobs.collect(c), "listed again");
        eq(false, FinishedJobs.over(c, r), "listed again: over no more");

        // removed before its new end was taken: the receipt does not bring it back
        r = ends("R", "done", 21, 0);
        removed("R");
        FinishedJobs.removed(c, r.dump().getPath());
        eq(0, FinishedJobs.collect(c), "a receipt not taken yet");

        // both processes at once: the packer's leaves receipts while the launcher's writes the list
        Job.last = null;
        int had = Game.load(c).size(), many = 150;
        Process p = new ProcessBuilder(System.getProperty("java.home") + "/bin/java", "-cp", System.getProperty("java.class.path"), FinishedJobsJvmTest.class.getName(), args[0], args[1], "packer", "" + many).inheritIO().start();
        int mine = 0, got = 0;
        while (p.isAlive()) { List<Game> l = Game.load(c); l.add(new Game("0100000000000000", "M" + mine++, "/m/" + mine, "/m")); Game.save(c, l); got += FinishedJobs.collect(c); }
        eq(0, p.exitValue(), "the packer's process");
        got += FinishedJobs.collect(c);
        eq(many, got, "every receipt once");
        eq(had + mine + many, Game.load(c).size(), "no game lost by either");
        eq("0", papers(".part"), "nothing half written");
        System.out.println("ok " + checks);
    }
}
