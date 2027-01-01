package dev.nxnative.android;

import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;

import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.Arrays;
import java.util.Comparator;
import java.util.UUID;

/**
 * 3DECKER-NX: a finished preparation puts its game into the list without a screen. The list is one preferences file that is written whole, so two processes writing it
 * would lose each other's games: only the launcher's process writes it. The packer's process (PackService) leaves a receipt when a job ends well ({@link #record}: one
 * small file per job, files/prepare-completed/&lt;job&gt;.job) and wakes the launcher's process ({@link Ended}), which puts the game into the list and turns the receipt into
 * the mark that it was added (&lt;job&gt;.added). Where that message does not arrive, the receipt stays and the next start of the app, All consoles or Home takes it ({@link #collect}).
 * A job is its file and its creation time (addedKey): it is added once, so a game the player removes stays removed until it is prepared again.
 */
public final class FinishedJobs {
    private static final int MARKS = 200;   // the newest kept; each is the job's path
    private static final long OLD = 30L * 24 * 3600 * 1000;   // a receipt whose job or pack cannot be read (a card taken out) waits this long

    private FinishedJobs() {}

    static File dir(Context c) { return new File(c.getFilesDir(), "prepare-completed"); }

    /** The job (file and creation time) whose game went into the list */
    static String addedKey(Job j) { return addedKey(j.file, j.created()); }
    private static String addedKey(File job, long created) { return job.getPath() + "@" + created; }

    private static File paper(Context c, File job, long created, String kind) {
        return new File(dir(c), UUID.nameUUIDFromBytes((created + "\n" + job.getPath()).getBytes(StandardCharsets.UTF_8)) + kind);
    }

    /** Written beside and renamed over: another process reads all of it or none */
    private static boolean write(File to, String text) {
        File part = new File(to.getPath() + "." + android.os.Process.myPid() + ".part");
        try {
            Files.createDirectories(to.getParentFile().toPath());
            try (FileOutputStream out = new FileOutputStream(part)) { out.write(text.getBytes(StandardCharsets.UTF_8)); out.getFD().sync(); }
            Files.move(part.toPath(), to.toPath(), java.nio.file.StandardCopyOption.REPLACE_EXISTING, java.nio.file.StandardCopyOption.ATOMIC_MOVE);
            return true;
        } catch (IOException e) {
            android.util.Log.e("nxpack", "finished Prepare: " + to.getName() + ": " + e);
            part.delete();
            return false;
        }
    }

    // ---- The packer's process ----

    /** A job ended well (or its pack can be played already): its receipt, and the launcher's process told. Nothing for a job whose game was added */
    static void record(Context c, Job j) {
        if (j == null || !ready(j) || paper(c, j.file, j.created(), ".added").isFile()) return;
        if (!write(paper(c, j.file, j.created(), ".job"), j.created() + "\n" + j.file.getPath())) return;
        try { c.sendBroadcast(new Intent(c, Ended.class)); }
        catch (RuntimeException e) { android.util.Log.w("nxpack", "finished Prepare: the launcher was not told: " + e); }   // the receipt stays for its next start
    }

    /** The launcher's process, started for it when the app is closed */
    public static final class Ended extends BroadcastReceiver {
        @Override public void onReceive(Context c, Intent i) {
            if (Ondevice.watching()) return;   // Home shows the job: its panel adds the game and says that it is ready
            PendingResult done = goAsync();
            Context app = c.getApplicationContext();
            new Thread(() -> { try { collect(app); } finally { done.finish(); } }, "nxpack-finished").start();
        }
    }

    // ---- The launcher's process ----

    /** Whether this job's game was put into the list already */
    static synchronized boolean added(Context c, Job j) {
        if (paper(c, j.file, j.created(), ".added").isFile()) return true;
        if (!addedKey(j).equals(Prefs.open(c, "ondevice").getString("added", ""))) return false;
        mark(c, j.file, j.created());   // noted by an older version, which keeps the last job only
        return true;
    }

    /** This job's game went into the list: never again for this job */
    public static synchronized void mark(Context c, File job, long created) {
        Prefs.open(c, "ondevice").edit().putString("added", addedKey(job, created)).apply();   // as older versions note it
        File mark = paper(c, job, created, ".added");
        if (!mark.isFile()) { write(mark, created + "\n" + job.getPath()); prune(c); }
        paper(c, job, created, ".job").delete();
    }

    private static void prune(Context c) {
        File[] marks = dir(c).listFiles((d, n) -> n.endsWith(".added"));
        if (marks == null || marks.length <= MARKS) return;
        java.util.Map<File, Long> at = new java.util.HashMap<>();
        for (File f : marks) at.put(f, f.lastModified());
        Arrays.sort(marks, Comparator.comparing(at::get));
        for (int i = 0; i < marks.length - MARKS; i++) marks[i].delete();
    }

    /** The player starts this job again and its game is not in the list (removed since): its next end adds it */
    public static synchronized void again(Context c, File job, long created) {
        paper(c, job, created, ".added").delete();
        if (addedKey(job, created).equals(Prefs.open(c, "ondevice").getString("added", ""))) Prefs.open(c, "ondevice").edit().remove("added").apply();
    }

    /**
     * A finished job with nothing left to show: its game went into the list and is not there now, so the player removed it. No card then. Never a job that runs, is paused or
     * failed, nor one whose game could not be added yet; nor the simulated engine's, whose game is never listed
     */
    static boolean over(Context c, Job j) {
        return "done".equals(j.state()) && !"fake".equals(BuildConfig.NX_PACK_ENGINE) && added(c, j) && listedGame(c, j) == null;
    }

    /**
     * The player removed this game file from the list (after the list changed): its finished jobs are forgotten, as Manage's Forget this job does. Nothing is deleted: the
     * job's files, the prepared game, the game's file and the saves stay, so adding the game again takes what was prepared. A job not finished stays as it is
     */
    public static synchronized void removed(Context c, String gameDir) {
        java.util.Set<File> jobs = new java.util.LinkedHashSet<>();
        File last = Job.remembered(c);
        if (last != null) jobs.add(last);
        File[] l = dir(c).listFiles((d, n) -> n.endsWith(".job"));
        if (l != null) for (File f : l) try { jobs.add(new File(entry(f)[1])); } catch (IOException e) { android.util.Log.w("nxpack", "receipt: " + e); }
        for (File f : jobs) try {
            if (!f.isFile()) continue;
            Job j = Job.read(f);
            if (!"done".equals(j.state()) || !GameList.samePath(j.dump().getPath(), gameDir) || listedGame(c, j) != null) continue;
            mark(c, j.file, j.created());   // a receipt not taken yet would bring the game back
            if (f.equals(last)) Job.remember(c, null);
        } catch (IOException | RuntimeException e) { android.util.Log.w("nxpack", "removed: " + e); }
    }

    /** The receipts of a job whose files were cleared */
    static synchronized void drop(Context c, File job) {
        File[] l = dir(c).listFiles((d, n) -> n.endsWith(".job"));
        if (l != null) for (File f : l) try { if (job.getPath().equals(entry(f)[1])) f.delete(); } catch (IOException e) { android.util.Log.w("nxpack", "receipt: " + e); }
    }

    /** {creation time, job file} */
    private static String[] entry(File receipt) throws IOException {
        String[] e = new String(Files.readAllBytes(receipt.toPath()), StandardCharsets.UTF_8).split("\n", 2);
        return e.length == 2 ? e : new String[] {"", ""};
    }

    /**
     * Every finished job's game into the list: those with a receipt, and the last job shown (an earlier version left no receipt when nothing waited behind it). Only in the
     * launcher's process. Reads the jobs and their packs: off the main thread where it can be. → how many games were added
     */
    public static int collect(Context c) { return collect(c, (j, g) -> {}); }

    /** said: each job whose game went in, and its game */
    static synchronized int collect(Context c, java.util.function.BiConsumer<Job, Game> said) {
        if (!c.getPackageName().equals(android.app.Application.getProcessName())) return 0;
        int n = 0;
        File[] receipts = dir(c).listFiles((d, name) -> name.endsWith(".job"));
        if (receipts != null) {
            Arrays.sort(receipts);
            for (File f : receipts) try {
                String[] e = entry(f);
                File file = new File(e[1]);
                Job j = file.isFile() ? Job.read(file) : null;
                if (e[1].isEmpty() || j != null && (!String.valueOf(j.created()).equals(e[0]) || added(c, j))) { f.delete(); continue; }   // another job took its place, or its game was added
                if (j != null && ready(j)) { Game g = add(c, j); if (g != null) { n++; said.accept(j, g); } }
                else if (System.currentTimeMillis() - f.lastModified() > OLD) f.delete();
            } catch (IOException | RuntimeException e) { android.util.Log.w("nxpack", "Could not read finished Prepare", e); }
        }
        try {
            File last = Job.remembered(c);
            Job j = last != null && last.isFile() ? Job.read(last) : null;
            Game g = j != null && !added(c, j) && ready(j) ? add(c, j) : null;
            if (g != null) { n++; said.accept(j, g); }
        } catch (IOException | RuntimeException e) { android.util.Log.w("nxpack", "the last Prepare: " + e); }
        return n;
    }

    /** Play needs the pack (Pack.read: pack.tsv and its modules) and its shader library of this APK's version. Never a build with code mods: its pack is the Mods section's, not the game's */
    static boolean ready(Job j) {
        if (!"done".equals(j.state()) || !j.modArgs().isEmpty() || j.apkChanged()) return false;
        try {
            Pack p = Pack.read(j.pack());
            return Pack.libraryProblem(j.pack(), j.titleId()) == null && p.unfinishedModule() == null && p.titleId.equals(j.titleId());
        } catch (IOException e) {
            return false;
        }
    }

    static Game listedGame(Context c, Job j) {
        for (Game g : Game.load(c)) if (GameList.samePath(g.gameDir, j.dump().getPath()) && GameList.samePath(g.packDir, j.pack().getPath())) return g;
        return null;
    }

    /**
     * The finished job's game into the list (its dump and pack), once; a picked pack folder (Folders) follows to the new pack. → the game, null when nothing was added.
     * A program n of a game (PackService.nextProgram, built after the game's own) is started from the application's card (Edition.program): that card, with program 0's
     * pack, when the list does not have it, never one of its own. A collection's game has its own
     */
    static synchronized Game add(Context c, Job j) {
        Game g = null;
        boolean program = j.program() > 0 && Pack.nupMembers(j.dump()).isEmpty();
        String id = program ? j.titleId().substring(0, 14) + "00" : j.titleId();
        File pack = program ? AppStorage.pack(c, id) : j.pack();
        boolean there = !program && listedGame(c, j) != null;
        if (program) for (Game x : Game.load(c)) there |= GameList.samePath(x.gameDir, j.dump().getPath());
        if (!there) {
            Pack p = null;
            try { p = Pack.read(pack); } catch (IOException e) { if (!program) return null; }
            if (p != null && !p.simulated) {
                g = Game.put(c, new Game(id, p.name.isEmpty() ? program ? id : j.name() : p.name, j.dump().getPath(), pack.getPath()));   // one card per game: replaces the entries of the same file or the same title and build (GameList)
                String picked = program ? null : Folders.pickedPack(c, id);
                if (picked != null && !picked.equals(g.packDir)) Folders.pickedPack(c, id, g.packDir);
            }
        }
        mark(c, j.file, j.created());   // after the list: an end in between adds nothing twice (the game is listed then)
        return g;
    }
}
