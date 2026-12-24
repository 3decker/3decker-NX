package dev.peanuts.build;

import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.NoSuchFileException;
import java.nio.file.StandardCopyOption;
import java.util.UUID;
import java.util.function.Consumer;

/**
 * 3DECKER-NX: the job of a running build when its job.json cannot be read (report 651). job.json lives beside the game files, in the phone's shared storage: Android can
 * take that away for a while (its storage service ended for memory, a card or drive that came loose), and it ends the packer with it. The build then waited
 * 30 s without looking at the packer and stopped with "lost track of its progress". No Android class here: JobKeeperJvmTest drives it. It
 * <ul>
 * <li>keeps the last good text of the job, in memory and, every {@link #COPY_MS} and when the file goes, in the app's own storage, so the build goes on with
 *     it (its watchdog too, which finds a packer that ended) and a later Retry resumes ({@link #bringBack});</li>
 * <li>says in the build log what is wrong: the file is not there, its folder is not, it cannot be read (and why) or it is damaged; and whether the packer
 *     runs;</li>
 * <li>says what to do ({@link #next}): with a packer that runs, nothing (its next save writes the file again); with none, the file is written again from
 *     the copy once it has been gone for {@link #GONE_MS} and its folder is there, and the packer is started again, once in a build, since a packer Android
 *     started while the file could not be read found no job and ended.</li>
 * </ul>
 */
final class JobKeeper {
    /** Out of reach this long, with no packer running: the file is written again, or its deleted folder ends the build */
    static final long GONE_MS = 30_000;
    /** The storage out of reach this long, with no packer running, ends the build */
    static final long STORAGE_MS = 120_000;
    /** A readable file again: this long for the packer Android may start again itself, before the build starts it */
    static final long BACK_MS = 15_000;
    /** An outage shorter than this is one missed read: the packer is not started again for it */
    static final long BLINK_MS = 3_000;
    static final long COPY_MS = 15_000;
    /** The copies of builds that were never finished go after this long */
    static final long OLD_MS = 60L * 24 * 3600_000;

    /** What to do ({@link #next}) */
    static final int NONE = 0, RESTORE = 1, RESUME = 2, FOLDER_GONE = 3, STORAGE_GONE = 4;
    /** Why the file cannot be read */
    static final int OK = 0, MISSING = 1, NO_FOLDER = 2, NO_STORAGE = 3, UNREADABLE = 4, DAMAGED = 5;

    final File file;
    private final File copy;
    private final Consumer<String> log;
    private String text;   // the newest good text, never null
    private String copied;
    private long copiedAt;
    private long since = -1, backAt = -1, triedAt = -1;   // the outage's start; the file readable again after one, with the packer still to look at
    private int cause = OK;
    private String why = "";
    private boolean said, resumed;

    /** first: the job as this build saved or read it, before it starts the packer; now: the clock of every other call, in ms */
    JobKeeper(File file, File copies, String first, long now, Consumer<String> log) {
        this.file = file;
        this.copy = copyOf(copies, file);
        this.text = first;
        this.log = log;
        prune(copies, copy);
        keep(now, true);
    }

    /** The job's copy in the app's storage: a file of its own for each job.json's path */
    static File copyOf(File copies, File job) {
        return new File(copies, UUID.nameUUIDFromBytes(job.getAbsolutePath().getBytes(StandardCharsets.UTF_8)) + ".json");
    }

    /**
     * The job's text for this look (once a second): message, the packer's, when it is newer than what this build has seen (else null); else the file; else the
     * last good text. alive: the packer says it runs the job
     */
    String poll(String message, long now, boolean alive) {
        String read = null;
        try {
            read = new String(Files.readAllBytes(file.toPath()), StandardCharsets.UTF_8);
            if (!whole(read)) { read = null; cause = DAMAGED; why = "it is damaged (" + file.length() + " bytes)"; }
        } catch (IOException | RuntimeException e) {
            cause = look(file, e);
            why = cause == MISSING ? "it is not there, its folder is" : cause == NO_FOLDER ? "its folder is not there" : cause == NO_STORAGE ? "the folder of the game files is not there"
                    : e.getClass().getSimpleName() + ": " + e.getMessage();
        }
        if (read != null) {
            if (since >= 0) {
                if (said) log.accept("prepare: the job file can be read again after " + (now - since) / 1000 + " s");
                if (now - since >= BLINK_MS) backAt = now;
            }
            since = -1;
            cause = OK;
            said = false;
        } else if (since < 0) {
            since = now;
        } else if (!said && now - since >= BLINK_MS) {
            said = true;
            log.accept("prepare: the job file cannot be read: " + why + "; the packer " + (alive ? "runs the job" : "does not run the job") + ", going on with the copy of it (" + file + ")");
            keep(now, true);
        }
        if (message != null && whole(message)) text = message;
        else if (read != null) text = read;
        if (read != null) keep(now, false);
        return text;
    }

    /** What the build does now about a file that is, or was, out of reach. alive as in {@link #poll}; not asked for a job that ended */
    int next(long now, boolean alive) {
        if (alive) { backAt = -1; return NONE; }
        if (since >= 0) {
            long out = now - since;
            if (out < GONE_MS) return NONE;
            if (cause == MISSING || cause == DAMAGED) {   // again only after a while when it could not be written
                if (triedAt >= since && now - triedAt < GONE_MS) return NONE;
                triedAt = now;
                return RESTORE;
            }
            if (cause == NO_FOLDER) return FOLDER_GONE;
            return out < STORAGE_MS ? NONE : STORAGE_GONE;
        }
        if (backAt < 0 || resumed || now - backAt < BACK_MS) return NONE;
        backAt = -1;
        resumed = true;
        return RESUME;
    }

    /** What is wrong with the file, for the build log ("" when nothing is) */
    String why() { return since < 0 ? "" : why; }

    /** job.json from the last good text when it is not there or is damaged and its folder is there: whether it was written. A file that reads well is left */
    boolean restore() { return write(file, text, log); }

    /** The job ended well: its copy goes */
    void done() { copy.delete(); }

    /**
     * Before a build looks for its job: job.json from the app's copy, when only the file was lost (its folder is there with the build's other files), so the
     * build resumes. A folder that was deleted, or is empty, starts over
     */
    static boolean bringBack(File job, File copies, Consumer<String> log) {
        File c = copyOf(copies, job);
        if (!c.isFile()) return false;
        String[] rest = job.getParentFile().list();
        if (rest == null) return false;
        boolean any = false;
        for (String n : rest) any |= !n.startsWith(job.getName());
        if (!any) return false;
        try {
            String t = new String(Files.readAllBytes(c.toPath()), StandardCharsets.UTF_8);
            return whole(t) && write(job, t, log);
        } catch (IOException | RuntimeException e) {
            log.accept("prepare: the app's copy of the job cannot be read: " + e);
            return false;
        }
    }

    private static boolean write(File job, String text, Consumer<String> log) {
        try {
            if (whole(new String(Files.readAllBytes(job.toPath()), StandardCharsets.UTF_8))) return false;
        } catch (NoSuchFileException e) {
            if (!job.getParentFile().isDirectory()) return false;
        } catch (IOException | RuntimeException e) {
            return false;   // there, perhaps, and not readable now: nothing is written over it
        }
        try {
            put(job, ".kept", text);
            log.accept("prepare: the job file was written again from the app's copy (" + job + ")");
            return true;
        } catch (IOException | RuntimeException e) {
            log.accept("prepare: the job file could not be written again: " + e);
            return false;
        }
    }

    private static int look(File f, Exception e) {
        if (!(e instanceof NoSuchFileException)) return UNREADABLE;
        File dir = f.getParentFile(), work = dir.getParentFile(), beside = work == null ? null : work.getParentFile();   // <the game files' folder>/<ID>-work/ondevice/job.json
        if (dir.isDirectory()) return MISSING;
        return beside == null || beside.isDirectory() ? NO_FOLDER : NO_STORAGE;
    }

    /** Whether a text can be a whole job (JSON's own check comes with its use) */
    private static boolean whole(String t) {
        String s = t.trim();
        return s.length() > 2 && s.charAt(0) == '{' && s.charAt(s.length() - 1) == '}';
    }

    private void keep(long now, boolean force) {
        if (text.equals(copied) || !force && now - copiedAt < COPY_MS) return;
        copiedAt = now;
        try {
            File dir = copy.getParentFile();
            if (!dir.isDirectory() && !dir.mkdirs()) throw new IOException("cannot make " + dir);
            put(copy, ".tmp", text);
            copied = text;
        } catch (IOException | RuntimeException e) {
            if (force) log.accept("prepare: the app's copy of the job could not be written: " + e);
        }
    }

    private static void put(File f, String ext, String text) throws IOException {
        File tmp = new File(f.getParentFile(), f.getName() + ext);
        try (FileOutputStream out = new FileOutputStream(tmp)) {
            out.write(text.getBytes(StandardCharsets.UTF_8));
            out.getFD().sync();
        }
        Files.move(tmp.toPath(), f.toPath(), StandardCopyOption.ATOMIC_MOVE, StandardCopyOption.REPLACE_EXISTING);
    }

    private static void prune(File copies, File mine) {
        File[] all = copies.listFiles();
        long now = System.currentTimeMillis();
        if (all != null) for (File f : all) if (!f.equals(mine) && now - f.lastModified() > OLD_MS) f.delete();
    }
}
