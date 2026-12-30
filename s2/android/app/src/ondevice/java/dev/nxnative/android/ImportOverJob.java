package dev.nxnative.android;

import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.nio.file.Files;

/**
 * 3DECKER-NX: Import pack… for a game whose first Prepare stopped (paused, failed or not started). Add game starts Prepare at once, and until it ends the game has no
 * page of its own, so a pack exported on another phone had nowhere to go. The job's file goes aside in the moment the checked pack takes its place: from then on nothing
 * can start that job over the imported pack. It comes back as it was when the swap fails, and also when the app ended in between ({@link #recover}).
 * No Android classes: ImportOverJobJvmTest runs it.
 */
final class ImportOverJob {
    private static final String ASIDE = ".import";
    private static volatile boolean working;

    private ImportOverJob() {}

    /** Whether the job's file is aside right now: the launcher keeps showing what it had */
    static boolean working() { return working; }

    /**
     * Whether a job stopped and nothing of it runs or goes on by itself: failed, not started, or paused by anything but a game being played. active: the packer's service
     * holds it (also while it waits out heat or battery); queued: it waits its turn; published: its pack is whole already, only the graphics check is left
     */
    static boolean stopped(String state, String reason, boolean active, boolean queued, boolean published) {
        return !active && !queued && !published && ("failed".equals(state) || "pending".equals(state) || "paused".equals(state) && !"play".equals(reason));
    }

    interface Check { boolean stillStopped() throws IOException; }

    /**
     * The checked pack (part, PackZip.stage) in target's place, and the job with this file ended; list: the game goes into the list. Throws with the job and target's pack as
     * they were. A mark written into the checked pack moves with it in one rename, so after any end of the app target tells by itself whether the imported pack is in ({@link #in})
     */
    static void swap(File job, Check check, File part, File target, String started, Runnable list) throws IOException {
        File aside = aside(job);
        working = true;
        try {
            if (!check.stillStopped()) throw new IOException(started);
            Files.deleteIfExists(mark(target).toPath());
            try (FileOutputStream out = new FileOutputStream(mark(part))) { out.getFD().sync(); }
            if (!job.renameTo(aside)) throw new IOException("cannot move " + job + " aside");
            try {
                if (job.exists()) throw new IOException(started);   // the service wrote it again: it had read the job just before
                PackZip.swapIn(part, target);
            } catch (IOException | RuntimeException e) {
                if (!job.exists()) aside.renameTo(job); else aside.delete();
                throw e;
            }
            list.run();
            finish(job, target);
        } finally {
            working = false;
        }
    }

    /** The import is over: the job's file first, the mark after it. Ended in between, only a mark is left, which says nothing without the file */
    static void finish(File job, File target) {
        aside(job).delete();
        if (!aside(job).exists()) mark(target).delete();
    }

    interface Imported { boolean in(File aside) throws IOException; }

    /**
     * An import that ended with the app while the job's file was aside. The new pack is not in, or it cannot be told: the job comes back, and no pack is removed. It is in
     * (PackZip.swapIn was still removing the old one): the job must not come back, since going on would write over the imported pack; true, and the caller lists the
     * game and ends the import (finish). Ended before that, the next start does it again
     */
    static boolean recover(File job, Imported imported) {
        File aside = aside(job);
        if (working || job.exists() || !aside.isFile()) return false;
        boolean in;
        try { in = imported.in(aside); } catch (IOException | RuntimeException e) { in = false; }
        if (!in) aside.renameTo(job);
        return in;
    }

    /** Whether the imported pack took its place: its mark is there, its first folder is not, and it passes the checks of an import again (PackZip.checked) */
    static boolean in(File part, File target, String id) throws IOException {
        if (part.exists() || !mark(target).isFile()) return false;
        PackZip.checked(target, id);
        return true;
    }

    static File aside(File job) { return new File(job.getPath() + ASIDE); }

    private static File mark(File pack) { return new File(pack, PackZip.IMPORTED); }
}
