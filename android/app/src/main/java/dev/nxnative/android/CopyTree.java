package dev.nxnative.android;

import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.FileAlreadyExistsException;
import java.nio.file.Files;

/** The app's one recursive copy of a folder on disk (a picked SAF tree has its own: SaveUi, ModImportUi). Each caller says what it needs:
 *  <ul><li>a file already in the target: replaced (the default), {@link #keepExisting kept}, or {@link #failExisting refused};</li>
 *  <li>a symbolic link: followed (the default), {@link #skipLinks skipped}, or {@link #refuseLinks refused};</li>
 *  <li>{@link #sync} each file to disk, {@link #keepTime keep each file's time}, {@link #strictList fail on a folder that cannot be listed},
 *  and {@link #each} for counting or progress.</li></ul>
 *  No other attributes are copied: FUSE /sdcard keeps no xattrs or owners, and a copy that asks for them can fail there. Plain Java, so
 *  CopyTreeJvmTest runs it without a phone */
public final class CopyTree {
    /** Called after each file is copied, with its size in bytes */
    public interface Each { void copied(File from, File to, long bytes) throws IOException; }

    private boolean keepExisting, failExisting, skipLinks, refuseLinks, sync, keepTime, strictList;
    private Each each;

    public CopyTree keepExisting() { keepExisting = true; failExisting = false; return this; }
    public CopyTree failExisting() { failExisting = true; keepExisting = false; return this; }
    public CopyTree skipLinks() { skipLinks = true; refuseLinks = false; return this; }
    public CopyTree refuseLinks() { refuseLinks = true; skipLinks = false; return this; }
    public CopyTree sync() { sync = true; return this; }
    public CopyTree keepTime() { keepTime = true; return this; }
    public CopyTree strictList() { strictList = true; return this; }
    public CopyTree each(Each e) { each = e; return this; }

    /** Copies from (a folder or a file) to to; folders are made as needed */
    public void copy(File from, File to) throws IOException {
        if (Files.isSymbolicLink(from.toPath())) {
            if (refuseLinks) throw new IOException(from + " is a link");
            if (skipLinks) return;
        }
        if (from.isDirectory()) {
            if (!to.isDirectory() && !to.mkdirs()) throw new IOException("cannot create " + to);
            String[] l = from.list();
            if (l == null) {
                if (strictList) throw new IOException("cannot list " + from);
                return;
            }
            for (String n : l) copy(new File(from, n), new File(to, n));
            return;
        }
        if (to.exists()) {
            if (keepExisting) return;
            if (failExisting) throw new FileAlreadyExistsException(to.getPath());
        }
        long bytes = 0;
        try (InputStream in = new FileInputStream(from); FileOutputStream out = new FileOutputStream(to)) {
            byte[] b = new byte[1 << 16];
            for (int n; (n = in.read(b)) > 0; ) { out.write(b, 0, n); bytes += n; }
            if (sync) out.getFD().sync();
        }
        if (keepTime) to.setLastModified(from.lastModified());   // a filesystem that refuses keeps the copy's time
        if (each != null) each.copied(from, to, bytes);
    }
}
