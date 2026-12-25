package dev.nxnative.android;

import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.StandardCopyOption;
import java.text.SimpleDateFormat;
import java.util.Arrays;
import java.util.Date;
import java.util.Locale;

/**
 * 3DECKER-NX: a Game Boy, Nintendo DS or Nintendo 64 game's battery save on disk (GbaActivity, N64Activity), safe to write over:
 * <ul>
 * <li>A save that is there but cannot be read is an error (open throws), never an empty save: the core would start a new game and the next pause would
 *     write it over the player's.</li>
 * <li>The first time a session writes something else, the save as the session found it is copied to saves/backup/&lt;name&gt;-&lt;time&gt;.srm; the newest KEEP
 *     of each game stay.</li>
 * <li>A write goes to a file beside it, is flushed, and is renamed over the save; the same bytes again are not written.</li>
 * </ul>
 * No Android classes: RetroSaveJvmTest runs it.
 */
final class RetroSave {
    static final int KEEP = 5;
    static final String BACKUP = "backup";

    final File file;
    private volatile byte[] onDisk;   // what the file holds now, null when there is none (never changed in place; read without the lock, so the screen waits for no write)
    private boolean kept;        // this session's backup is made (or there was nothing to back up)

    private RetroSave(File file, byte[] onDisk) {
        this.file = file;
        this.onDisk = onDisk;
        kept = onDisk == null || onDisk.length == 0;
    }

    /** The save as it is on disk; an IOException when it is there and cannot be read */
    static RetroSave open(File file) throws IOException {
        if (!file.exists()) return new RetroSave(file, null);
        return new RetroSave(file, Files.readAllBytes(file.toPath()));
    }

    /** The save the core starts with, null when there is none */
    byte[] bytes() { byte[] d = onDisk; return d == null ? null : d.clone(); }

    /** The core's save to disk: false when it could not be written (the file then holds what it held). An empty one is not a save and is never written */
    boolean write(byte[] now) { return write(now, () -> true); }

    /** As write, for one made off the screen's thread (RetroPlay.autosave): not made, which is no failure, once another write of later bytes took its place (wanted, asked under the lock) */
    synchronized boolean write(byte[] now, java.util.function.BooleanSupplier wanted) {
        if (!wanted.getAsBoolean()) return true;
        if (now == null || now.length == 0) return false;
        if (onDisk != null && Arrays.equals(onDisk, now)) return true;
        if (!kept) kept = backUp(file, onDisk);
        if (!writeAtomic(file, now)) return false;
        onDisk = now.clone();
        return true;
    }

    /**
     * The save as one of its backups holds it (RetroRestore), with no game screen open on it. The save there is now is backed up first, and when that or
     * anything else fails it stays as it is: false
     */
    static boolean restore(File file, File backup) {
        try {
            byte[] old = Files.readAllBytes(backup.toPath());   // first: the backup made below may take this one's place among the newest KEEP
            if (old.length == 0) return false;
            byte[] now = file.exists() ? Files.readAllBytes(file.toPath()) : null;
            if (now != null && Arrays.equals(now, old)) return true;
            if (now != null && now.length > 0 && !backUp(file, now)) return false;
            return writeAtomic(file, old);
        } catch (IOException | RuntimeException e) {
            return false;
        }
    }

    /** When a backup was made, from its name; 0 when it says none */
    static long time(File backup) {
        String n = backup.getName();
        try { return new SimpleDateFormat(STAMP, Locale.ROOT).parse(n.substring(n.length() - 4 - STAMP.length(), n.length() - 4)).getTime(); }
        catch (java.text.ParseException | RuntimeException e) { return 0; }
    }

    private static final String STAMP = "yyyyMMdd-HHmmss";

    private static String stem(File file) {
        String n = file.getName();
        return n.endsWith(".srm") ? n.substring(0, n.length() - 4) : n;
    }

    /** These bytes of a save as its newest backup; the oldest past KEEP go */
    private static boolean backUp(File file, byte[] bytes) {
        File dir = new File(file.getParentFile(), BACKUP);
        if (!dir.isDirectory() && !dir.mkdirs()) return false;
        File to;
        long at = System.currentTimeMillis();
        do {   // never over another backup made in the same second
            to = new File(dir, stem(file) + "-" + new SimpleDateFormat(STAMP, Locale.ROOT).format(new Date(at)) + ".srm");
            at += 1000;
        } while (to.exists());
        if (!writeAtomic(to, bytes)) return false;
        File[] l = backups(file);
        for (int i = KEEP; i < l.length; i++) //noinspection ResultOfMethodCallIgnored
            l[i].delete();
        return true;
    }

    /** A save's backups, newest first (only this game's: "Name" does not take "Name 2"'s) */
    static File[] backups(File save) {
        String stem = stem(save) + "-";
        File[] l = new File(save.getParentFile(), BACKUP).listFiles((d, f) -> f.startsWith(stem) && f.substring(stem.length()).matches("\\d{8}-\\d{6}\\.srm"));
        if (l == null) return new File[0];
        Arrays.sort(l, (a, b) -> b.getName().compareTo(a.getName()));
        return l;
    }

    /** b in f, whole or not at all */
    static boolean writeAtomic(File f, byte[] b) {
        if (b == null || b.length == 0) return false;
        File tmp = new File(f.getPath() + ".tmp");
        try {
            try (FileOutputStream o = new FileOutputStream(tmp)) { o.write(b); o.getFD().sync(); }
            Files.move(tmp.toPath(), f.toPath(), StandardCopyOption.REPLACE_EXISTING, StandardCopyOption.ATOMIC_MOVE);
            return true;
        } catch (IOException e) {
            //noinspection ResultOfMethodCallIgnored
            tmp.delete();
            return false;
        }
    }
}
