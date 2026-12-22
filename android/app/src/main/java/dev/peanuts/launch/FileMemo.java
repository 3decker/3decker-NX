package dev.peanuts.launch;

import java.io.File;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.NoSuchFileException;
import java.nio.file.attribute.BasicFileAttributes;
import java.util.Arrays;
import java.util.concurrent.TimeUnit;
import java.util.function.Function;

/**
 * A small file read once and kept parsed while it stays the same: Home's grid asks for every game's play time at each render (PlayTime.all), and the file
 * changes only when a game saves its time (every 15 s while it runs, in the :game process). The file is read again when its stamp changes: its identity
 * (the inode on Android: each save renames a new file over it), its modification time in nanoseconds and its size; one stat per ask instead of a read and a
 * parse. {@link #invalidate} drops the copy at once (a save from this process). Plain Java (FileMemoJvmTest); any thread.
 */
public final class FileMemo<T> {
    private final Function<String, T> parse;
    private final long maxBytes;
    private Object stamp;
    private T value;

    /** parse gets the file's text, or null when it is missing, unreadable or maxBytes or larger */
    public FileMemo(Function<String, T> parse, long maxBytes) { this.parse = parse; this.maxBytes = maxBytes; }

    /** The parsed file, read again only when it changed since the last ask */
    public synchronized T get(File f) {
        Object s = stamp(f);
        if (s != null && s.equals(stamp)) return value;
        String text = null;
        try { if (f.isFile() && f.length() < maxBytes) text = new String(Files.readAllBytes(f.toPath()), StandardCharsets.UTF_8); }
        catch (IOException | RuntimeException e) { s = null; }   // not kept: read again at the next ask
        // a save that lands between the stamp and the read leaves the newer text under the older stamp: read again at the next ask, never kept stale
        Object after = s == null ? null : stamp(f);
        value = parse.apply(text);
        stamp = s != null && s.equals(after) ? s : null;
        return value;
    }

    /** The next ask reads the file again */
    public synchronized void invalidate() { stamp = null; value = null; }

    /** What says the file changed; "absent" when there is none; null when it cannot be told (then nothing is kept) */
    static Object stamp(File f) {
        try {
            BasicFileAttributes a = Files.readAttributes(f.toPath(), BasicFileAttributes.class);
            return Arrays.asList(a.fileKey(), a.lastModifiedTime().to(TimeUnit.NANOSECONDS), a.size(), a.isRegularFile());
        } catch (NoSuchFileException e) {
            return "absent";
        } catch (IOException | RuntimeException e) {
            return null;
        }
    }
}
