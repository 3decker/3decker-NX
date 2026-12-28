package dev.peanuts.ui;

import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.os.Handler;
import android.os.Looper;
import android.util.LruCache;

import java.io.File;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.function.BiConsumer;
import java.util.function.Consumer;

/**
 * 3DECKER-NX: the games' covers in memory (files/icons/&lt;title ID&gt;.png), for Home, the bottom screen, All consoles, Users. Was a map that kept every
 * cover for the life of the process (about 75 MB with 300 games); now a cache of at most an eighth of the heap (IconSize.budgetKb) that lets go of the covers
 * used least. A cover it let go of is decoded again from its file on a thread of its own when it is asked for, and lands on its tile as a cover does after
 * a scan ({@link #landed}). A picture larger than any place shows it is decoded scaled down (IconSize.sample, {@link #MAX_PX}). Any thread.
 */
public final class IconCache {
    /** The largest a cover shows (Game options › Pictures makes 512 px covers): a picture larger than twice this is decoded at half or less */
    public static final int MAX_PX = 512;

    private static final LruCache<String, Bitmap> MAP = new LruCache<String, Bitmap>(IconSize.budgetKb(Runtime.getRuntime().maxMemory())) {
        @Override protected int sizeOf(String k, Bitmap b) { return Math.max(1, b.getAllocationByteCount() / 1024); }
    };
    /**
     * Titles known to have no cover (removed, or a file that does not decode), each with the time of its file then (0: no file): not looked for again until one
     * is put or its file is another. It was for good: a cover asked for before its file was written kept the letter, though the file came a moment later
     */
    private static final Map<String, Long> NONE = new ConcurrentHashMap<>();
    private static final Set<String> LOADING = ConcurrentHashMap.newKeySet();
    private static final ExecutorService IO = Executors.newSingleThreadExecutor(r -> { Thread t = new Thread(r, "peanuts-icon-load"); t.setDaemon(true); return t; });
    private static final Handler UI = new Handler(Looper.getMainLooper());
    private static volatile File dir;
    private static volatile BiConsumer<String, Bitmap> landed;

    private IconCache() { }

    /** Where the covers' files are (files/icons) and who puts a cover decoded again on its tile (Library, on the main thread) */
    static void setUp(File iconsDir, BiConsumer<String, Bitmap> onLanded) { dir = iconsDir; landed = onLanded; }

    private static long stamp(String id) { File d = dir; return d == null ? 0 : new File(d, id + ".png").lastModified(); }

    private static void miss(String id) { NONE.put(id, stamp(id)); }

    private static boolean none(String id) {
        Long was = NONE.get(id);
        if (was == null) return false;
        if (was == stamp(id)) return true;
        NONE.remove(id, was);
        return false;
    }

    /** The cover kept, else null; on a miss the cover's file is decoded on a thread and handed to {@link #landed} (a tile built now gets it a moment later) */
    static Bitmap get(String id) {
        if (id == null) return null;
        Bitmap b = MAP.get(id);
        if (b == null) reload(id);
        return b;
    }

    /** As get, but off the main thread a miss is decoded here and now (All consoles' picture thread, a page's loader): the caller gets the cover */
    public static Bitmap now(String id) {
        if (id == null) return null;
        Bitmap b = MAP.get(id);
        if (b != null || Looper.myLooper() == Looper.getMainLooper()) return b == null ? get(id) : b;
        File d = dir;
        if (d == null || none(id)) return null;
        b = decode(new File(d, id + ".png"));
        if (b == null) miss(id);
        else if (!none(id)) MAP.put(id, b);
        return b;
    }

    /** The cover kept, without looking for its file */
    static boolean has(String id) { return id != null && MAP.get(id) != null; }

    static void put(String id, Bitmap b) {
        if (id == null) return;
        if (b == null) { remove(id); return; }
        NONE.remove(id);
        MAP.put(id, b);
    }

    static void remove(String id) {
        if (id == null) return;
        miss(id);
        MAP.remove(id);
    }

    /** Whether one more cover would push another out: the start's preload stops there, the rest come when they are asked for */
    static boolean full() { return MAP.size() >= MAP.maxSize() * 9L / 10; }

    /**
     * A page's cover off the main thread (Users, Who plays): the cover kept, else its file decoded on the cache's thread; then on the main thread. A cover
     * kept is handed over at once, on the caller's thread
     */
    public static void load(File iconsDir, String id, Consumer<Bitmap> then) {
        Bitmap b = id == null ? null : MAP.get(id);
        if (b != null || id == null) { then.accept(b); return; }
        IO.execute(() -> {
            Bitmap got = MAP.get(id);
            if (got == null) {
                got = decode(new File(iconsDir, id + ".png"));
                if (got != null && !none(id)) MAP.put(id, got);
            }
            Bitmap out = got;
            UI.post(() -> then.accept(out));
        });
    }

    /** A picture file decoded no larger than it shows (MAX_PX on its short side at the least); null when it is missing or does not decode */
    public static Bitmap decode(File f) {
        if (f == null || !f.isFile() || f.length() == 0) return null;
        BitmapFactory.Options o = new BitmapFactory.Options();
        o.inJustDecodeBounds = true;
        BitmapFactory.decodeFile(f.getPath(), o);
        BitmapFactory.Options d = new BitmapFactory.Options();
        d.inSampleSize = IconSize.sample(o.outWidth, o.outHeight, MAX_PX);
        return BitmapFactory.decodeFile(f.getPath(), d);
    }

    /** A file that is there and is no picture at all (cut off while it was written, a damaged copy): not one the memory was short for */
    static boolean damaged(File f) {
        if (f == null || !f.isFile()) return false;
        BitmapFactory.Options o = new BitmapFactory.Options();
        o.inJustDecodeBounds = true;
        BitmapFactory.decodeFile(f.getPath(), o);
        return o.outWidth <= 0 || o.outHeight <= 0;
    }

    private static void reload(String id) {
        File d = dir;
        if (d == null || none(id) || !LOADING.add(id)) return;
        IO.execute(() -> {
            try {
                Bitmap b = decode(new File(d, id + ".png"));
                UI.post(() -> {
                    LOADING.remove(id);
                    if (MAP.get(id) != null || none(id)) return;   // put or removed meanwhile: that one stands
                    if (b == null) { miss(id); return; }   // no file (yet): the scan puts the cover it extracts
                    MAP.put(id, b);
                    BiConsumer<String, Bitmap> l = landed;
                    if (l != null) l.accept(id, b);
                });
            } catch (RuntimeException e) {
                LOADING.remove(id);
            }
        });
    }
}
