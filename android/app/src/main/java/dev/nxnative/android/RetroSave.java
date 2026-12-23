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
    private byte[] onDisk;       // what the file holds now, null when there is none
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
    byte[] bytes() { return onDisk == null ? null : onDisk.clone(); }

    /** The core's save to disk: false when it could not be written (the file then holds what it held). An empty one is not a save and is never written */
    synchronized boolean write(byte[] now) {
        if (now == null || now.length == 0) return false;
        if (onDisk != null && Arrays.equals(onDisk, now)) return true;
        if (!kept) kept = backUp();
        if (!writeAtomic(file, now)) return false;
        onDisk = now.clone();
        return true;
    }

    private String stem() {
        String n = file.getName();
        return n.endsWith(".srm") ? n.substring(0, n.length() - 4) : n;
    }

    private boolean backUp() {
        File dir = new File(file.getParentFile(), BACKUP);
        if (!dir.isDirectory() && !dir.mkdirs()) return false;
        String stamp = new SimpleDateFormat("yyyyMMdd-HHmmss", Locale.ROOT).format(new Date());
        if (!writeAtomic(new File(dir, stem() + "-" + stamp + ".srm"), onDisk)) return false;
        File[] l = backups(file);
        for (int i = KEEP; i < l.length; i++) //noinspection ResultOfMethodCallIgnored
            l[i].delete();
        return true;
    }

    /** A save's backups, newest first (only this game's: "Name" does not take "Name 2"'s) */
    static File[] backups(File save) {
        String n = save.getName(), stem = (n.endsWith(".srm") ? n.substring(0, n.length() - 4) : n) + "-";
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
