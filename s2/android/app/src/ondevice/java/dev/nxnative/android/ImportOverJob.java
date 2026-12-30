package dev.nxnative.android;

import java.io.File;
import java.io.IOException;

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

    /** The checked pack (part, PackZip.stage) in target's place, and the job with this file ended. Throws with the job and target's pack as they were */
    static void swap(File job, Check check, File part, File target, String started) throws IOException {
        File aside = aside(job);
        working = true;
        try {
            if (!check.stillStopped()) throw new IOException(started);
            if (!job.renameTo(aside)) throw new IOException("cannot move " + job + " aside");
            try {
                if (job.exists()) throw new IOException(started);   // the service wrote it again: it had read the job just before
                PackZip.swapIn(part, target);
            } catch (IOException | RuntimeException e) {
                if (!job.exists()) aside.renameTo(job); else aside.delete();
                throw e;
            }
            aside.delete();
        } finally {
            working = false;
        }
    }

    /** An import that ended with the app before the new pack was in: the job comes back */
    static void recover(File job) {
        File aside = aside(job);
        if (!working && !job.exists() && aside.isFile()) aside.renameTo(job);
    }

    private static File aside(File job) { return new File(job.getPath() + ASIDE); }
}
