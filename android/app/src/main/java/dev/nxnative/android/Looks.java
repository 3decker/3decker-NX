package dev.nxnative.android;

import java.util.HashMap;
import java.util.Map;
import java.util.function.Supplier;

/**
 * 3DECKER-NX: what the other consoles' list read inside each file (a .zip's first name, a .pbp's title, the discs of an .m3u), kept while the app runs: Home and All
 * consoles look at the folders again at each return, and opened every such file again. A scan says each file's size and date as it finds it ({@link #seen}); what was
 * read of it is dropped when they change. The folders themselves are always listed, so a game added or removed shows at once (a card's folders do not always get a new
 * date). A file whose size or date is not known, and one that could not be read, is read again each time. Plain Java (LooksJvmTest); any thread.
 */
final class Looks {
    private Looks() {}

    private static final int MOST = 20_000;   // files: far more than any list; then all is read once more

    private static final class File { final String stamp; final Map<String, Object> read = new HashMap<>(); File(String stamp) { this.stamp = stamp; } }
    private static final Map<String, File> FILES = new HashMap<>();

    /** A scan found the file with this size and date (0 or less: not known) */
    static synchronized void seen(String path, long size, long date) {
        if (size <= 0 || date <= 0) { FILES.remove(path); return; }
        String stamp = size + ":" + date;
        File f = FILES.get(path);
        if (f != null && f.stamp.equals(stamp)) return;
        if (f == null && FILES.size() >= MOST) FILES.clear();
        FILES.put(path, new File(stamp));
    }

    /** What was read of the file under that name, else read now; null (it could not be read) is not kept */
    @SuppressWarnings("unchecked")
    static <T> T of(String path, String what, Supplier<T> read) {
        File f;
        synchronized (Looks.class) {
            f = FILES.get(path);
            Object v = f == null ? null : f.read.get(what);
            if (v != null) return (T) v;
        }
        T v = read.get();   // outside the lock: a slow card does not hold the other list
        if (f != null && v != null) synchronized (Looks.class) { f.read.put(what, v); }   // f: of the size and date before the read; a change since has its own
        return v;
    }
}
