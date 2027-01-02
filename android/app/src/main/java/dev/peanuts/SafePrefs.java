package dev.peanuts;

import android.content.Context;
import android.content.SharedPreferences;
import android.os.Handler;
import android.os.Looper;
import android.system.ErrnoException;
import android.system.Os;
import android.system.OsConstants;
import android.system.StructStat;
import android.util.Log;

import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.RandomAccessFile;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.channels.OverlappingFileLockException;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.WeakHashMap;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.locks.ReentrantLock;

/**
 * 3DECKER-NX: the app's settings files, safe when several of its processes (the launcher, :game, :pack, the emulators' ...) read and write the same one.
 *
 * Android's SharedPreferences is not: to write, it renames the file to .bak, writes a new one and deletes the .bak; a second process that loads in between deletes
 * the half-written file and puts the .bak back, and then reads a file cut short as an empty one. Its next write kept almost nothing (seen 2027-01-01: launcher.xml,
 * both processes started 0.4 s apart). And a process that writes its own older copy drops what the other one changed.
 *
 * The same files (shared_prefs/&lt;name&gt;.xml) in the same format, so an update or a step back to an older version keeps everything. Here:
 * - a write makes a new file and renames it over the old one: a reader finds the old one or the new one, always whole, and never waits;
 * - a write holds the file's lock between processes (the system releases it when a process ends), reads the file again and changes only its own keys;
 * - commit() returns with the file written. apply() is written at once by a thread of its own, the same way;
 * - a commit() waits LOCK_MS at most for another process. After that it returns false, the change counts in this process, and the thread writes it when the lock is free:
 *   written without the lock it could be lost or undo the other one's. Until one is written in time, the next ones do not wait;
 * - a good copy is kept after each write (no_backup/settings). A file that is missing or cannot be read is put back from it, never taken as empty and written over.
 *   With no copy, what can still be read of it is kept. Clear data removes the copy too, and a first start has none: both start empty.
 *
 * Every settings file of the app is opened here (dm/tools/tests/test_android_safe_prefs.py). Another app's own file in this one (Azahar's) is only looked at: look().
 */
public final class SafePrefs implements SharedPreferences {
    static final long LOCK_MS = 2000;
    private static final String TAG = LogTags.APP;
    private static final Map<String, SafePrefs> OPEN = new HashMap<>();
    private static final ExecutorService WRITER = Executors.newSingleThreadExecutor(r -> { Thread t = new Thread(r, "settings-write"); t.setDaemon(true); return t; });

    private final File file, bak, good, next, lockFile;   // next: the file being written
    private final boolean lookOnly;

    private final ReentrantLock io = new ReentrantLock();   // this process' turn at the file's lock; never taken while holding this object's monitor
    private FileChannel channel;                            // the lock's file, open once and for good: closing it anywhere in the process would release the lock

    // Under this object's monitor, never held during a read or a write:
    private Map<String, Object> disk = Collections.emptyMap(), mem = disk;   // what the file holds; the same with the changes not written yet. Both replaced, never changed
    private Stamp stamp;                                    // the file disk was read from; null: no file
    private boolean loaded;
    private long turn;                                      // grows with each new disk: a slower read of an older file is dropped
    private Edit writing, waiting;                          // changes being written, and the ones after them
    private final WeakHashMap<OnSharedPreferenceChangeListener, Boolean> listeners = new WeakHashMap<>();

    SafePrefs(File dir, File keep, String name, boolean lookOnly) {
        file = new File(dir, name + ".xml"); bak = new File(dir, name + ".xml.bak");
        good = new File(keep, name + ".good"); next = new File(keep, name + ".new"); lockFile = new File(keep, name + ".lock");
        this.lookOnly = lookOnly;
    }

    private static File dir(Context c) { return new File(c.getDataDir(), "shared_prefs"); }

    /** The settings file, as it is on the disk now: read again when another process changed it. One object a file and process */
    public static SharedPreferences open(Context c, String name) {
        SafePrefs p;
        synchronized (OPEN) {
            p = OPEN.get(name);
            if (p == null) OPEN.put(name, p = new SafePrefs(dir(c), new File(c.getNoBackupFilesDir(), "settings"), name, false));
        }
        boolean first = p.fresh();
        // How many settings each process starts with: a start that lost them is seen in its log. No names, no values
        if (first && name.equals(PrefsFiles.LAUNCHER)) Log.i(TAG, "settings: " + name + " has " + p.snapshot().size() + " keys at this process' start");
        return p;
    }

    /** A settings file that other code in the app writes its own way (an emulator's): read as it is, never repaired, locked or changed */
    public static SharedPreferences look(Context c, String name) {
        SafePrefs p = new SafePrefs(dir(c), dir(c), name, true);
        p.fresh();
        return p;
    }

    private static final java.util.concurrent.atomic.AtomicInteger QUEUED = new java.util.concurrent.atomic.AtomicInteger();
    private static void soon(Runnable r) {
        QUEUED.incrementAndGet();
        WRITER.execute(() -> { try { r.run(); } finally { QUEUED.decrementAndGet(); } });
    }
    /** What apply() queued is written, LOCK_MS at most. Android waits so when a screen stops, for a process that ends right after (GbaActivity ends its own): NxApp too */
    public static void settle() {
        if (QUEUED.get() == 0) return;
        try { WRITER.submit(() -> { }).get(LOCK_MS, TimeUnit.MILLISECONDS); }
        catch (InterruptedException e) { Thread.currentThread().interrupt(); }
        catch (java.util.concurrent.ExecutionException | java.util.concurrent.TimeoutException e) { Log.w(TAG, "settings: still being written: " + e); }
    }
    /** settle() each time a screen of this process stops */
    public static void install(android.app.Application app) {
        app.registerActivityLifecycleCallbacks(new android.app.Application.ActivityLifecycleCallbacks() {
            @Override public void onActivityStopped(android.app.Activity a) { settle(); }
            @Override public void onActivityCreated(android.app.Activity a, android.os.Bundle b) {}
            @Override public void onActivityStarted(android.app.Activity a) {}
            @Override public void onActivityResumed(android.app.Activity a) {}
            @Override public void onActivityPaused(android.app.Activity a) {}
            @Override public void onActivitySaveInstanceState(android.app.Activity a, android.os.Bundle b) {}
            @Override public void onActivityDestroyed(android.app.Activity a) {}
        });
    }

    // ---- Reading ----

    /** A file's identity: each write makes a new one (newer()) */
    private static final class Stamp {
        final long ino, size, sec, nsec;
        Stamp(StructStat s) { ino = s.st_ino; size = s.st_size; sec = s.st_mtim.tv_sec; nsec = s.st_mtim.tv_nsec; }
        @Override public boolean equals(Object o) { return o instanceof Stamp && ((Stamp) o).ino == ino && ((Stamp) o).size == size && ((Stamp) o).sec == sec && ((Stamp) o).nsec == nsec; }
        @Override public int hashCode() { return Long.hashCode(ino ^ nsec); }
    }
    private static Stamp stamp(File f) throws IOException {
        try { return new Stamp(Os.stat(f.getPath())); }
        catch (ErrnoException e) { if (e.errno == OsConstants.ENOENT) return null; throw new IOException(e); }
    }

    /** What a file holds. whole: to its last line; otherwise map is what could be read before the damage */
    private static final class Found {
        final Stamp stamp; final Map<String, Object> map; final boolean whole;
        Found(Stamp s, Map<String, Object> m, boolean w) { stamp = s; map = m; whole = w; }
        boolean good() { return stamp != null && whole; }
    }
    /** IOException: the file is there and cannot be read now, which says nothing about what it holds */
    private static Found read(File f) throws IOException {
        if (stamp(f) == null) return new Found(null, new HashMap<>(), true);
        byte[] b;
        Stamp s;
        try (FileInputStream in = new FileInputStream(f)) {
            s = new Stamp(Os.fstat(in.getFD()));   // of the file opened: a write replaces the name, never this content
            java.io.ByteArrayOutputStream out = new java.io.ByteArrayOutputStream((int) Math.min(1 << 20, s.size + 1));
            byte[] part = new byte[16384];
            for (int n; (n = in.read(part)) > 0; ) out.write(part, 0, n);
            b = out.toByteArray();
        } catch (ErrnoException e) { throw new IOException(e); }
        catch (java.io.FileNotFoundException e) { if (stamp(f) == null) return new Found(null, new HashMap<>(), true); throw e; }
        PrefsXml x = new PrefsXml(new String(b, StandardCharsets.UTF_8));
        return new Found(s, x.map, x.whole);
    }

    /** Reads the file again when it is not the one in memory; true the first time */
    private boolean fresh() {
        try {
            Stamp now = stamp(file);
            synchronized (this) { if (loaded && Objects.equals(now, stamp)) return false; }
        } catch (IOException e) {
            synchronized (this) { if (loaded) return false; }   // not readable now: what is known stays
        }
        for (;;) {
            long t;
            boolean known;
            synchronized (this) { t = turn; known = loaded; }
            Found f = null;
            try { f = read(file); } catch (IOException e) { Log.w(TAG, "settings: " + file.getName() + " cannot be read now: " + e); }
            if (lookOnly) {
                if (f == null || !f.good()) try { Found b = read(bak); if (b.good()) f = b; } catch (IOException e) { /* what was read stays */ }
                if (f == null) f = new Found(null, new HashMap<>(), true);
            } else if (f == null || !f.good() && (!f.whole || bak.exists() || good.exists()) || f.good() && bak.exists()) {
                Found r = null;
                if (f != null && lock(known ? 0 : LOCK_MS)) try { r = repaired(); } catch (IOException e) { Log.w(TAG, "settings: " + file.getName() + " not repaired: " + e); } finally { unlock(); }
                if (r != null) f = r;
                else {   // not now: this process reads the best there is, and nothing is written over the file (a write repairs it first)
                    synchronized (this) { if (loaded) return false; }
                    if (f == null || !f.good()) f = best(f);
                    f = new Found(null, f.map, true);
                }
            }
            synchronized (this) {
                if (t != turn) continue;   // written meanwhile by this process
                boolean first = !loaded;
                took(f.map, f.stamp);
                if (first && f.stamp != null && !lookOnly && !good.exists()) soon(this::firstCopy);
                return first;
            }
        }
    }
    /** Under the monitor */
    private void took(Map<String, Object> map, Stamp s) {
        disk = map; stamp = s; loaded = true; turn++;
        rebuild();
    }
    private void rebuild() {
        if (writing == null && waiting == null) { mem = disk; return; }
        Map<String, Object> m = new HashMap<>(disk);
        if (writing != null) writing.on(m);
        if (waiting != null) waiting.on(m);
        mem = m;
    }
    private synchronized Map<String, Object> snapshot() { return mem; }

    // ---- Repair ----

    /** The most that can be known of a damaged or missing file, without changing anything */
    private Found best(Found f) {
        Found part = f != null && !f.map.isEmpty() ? f : null;
        for (File o : new File[] {bak, good}) {
            try {
                Found b = read(o);
                if (b.good()) return b;
                if (!b.map.isEmpty() && (part == null || b.map.size() > part.map.size())) part = b;
            } catch (IOException e) { Log.w(TAG, "settings: " + o.getName() + ": " + e); }
        }
        return part != null ? part : new Found(null, new HashMap<>(), true);
    }

    /** With the lock: the file as it is, put right first when it is damaged, missing or an older version's write was cut (.bak) */
    private Found repaired() throws IOException {
        Found f = read(file);
        boolean old = bak.exists();
        if (f.good()) {   // whole to its last line: newer than the .bak an older version had no time to delete
            if (old && !bak.delete()) Log.w(TAG, "settings: " + bak.getName() + " stays");
            return f;
        }
        if (f.stamp == null && !old && !good.exists()) return f;   // a first start, or after Clear data
        Found b = best(f);
        String was = f.stamp == null ? "was missing" : "was damaged (" + f.stamp.size + " bytes)";
        // The damaged one stays in its place until the repaired one is whole and takes it: gone in between (a full disk, the process ended), it would pass for a first start
        if (f.stamp != null) {
            File kept = new File(good.getParentFile(), file.getName() + ".damaged");
            try { java.nio.file.Files.copy(file.toPath(), kept.toPath(), java.nio.file.StandardCopyOption.REPLACE_EXISTING); }
            catch (IOException e) { kept.delete(); Log.w(TAG, "settings: the damaged " + file.getName() + " is not kept: " + e); }
        }
        write(b.map, file);
        if (old) bak.delete();
        Log.w(TAG, "[RED] settings: " + file.getName() + " " + was + "; put back with " + b.map.size() + " keys" + (b.good() ? "" : ", the ones that could be read"));
        return new Found(stamp(file), b.map, true);
    }

    private void firstCopy() {
        if (!lock(-1)) return;
        try { Found f = read(file); if (f.good() && !good.exists()) write(f.map, good); }
        catch (IOException e) { Log.w(TAG, "settings: no copy of " + file.getName() + ": " + e); }
        finally { unlock(); }
    }

    // ---- The lock ----

    /** This process' threads first, then the other processes. ms < 0: waits until it is free */
    private boolean lock(long ms) {
        long end = System.nanoTime() + ms * 1000000L;
        try {
            if (ms < 0) io.lock(); else if (!io.tryLock(ms, TimeUnit.MILLISECONDS)) return false;
        } catch (InterruptedException e) { Thread.currentThread().interrupt(); return false; }
        if (io.getHoldCount() > 1) return true;
        try {
            if (channel == null || !channel.isOpen()) {   // closed: a thread interrupted in lock()
                File d = lockFile.getParentFile();
                if (!d.isDirectory() && !d.mkdirs() && !d.isDirectory()) throw new IOException("no folder " + d.getName());
                channel = new RandomAccessFile(lockFile, "rw").getChannel();
            }
            for (long nap = 1; ; nap = Math.min(4, nap * 2)) {
                try { held = ms < 0 ? channel.lock() : channel.tryLock(); } catch (OverlappingFileLockException e) { held = null; }
                if (held != null) return true;
                if (ms >= 0 && System.nanoTime() >= end) break;
                Thread.sleep(nap);
            }
        } catch (IOException e) { Log.w(TAG, "settings: no lock for " + file.getName() + ": " + e); }
        catch (InterruptedException e) { Thread.currentThread().interrupt(); }
        io.unlock();
        return false;
    }
    private FileLock held;
    private volatile boolean late;   // the last commit() gave up waiting
    private void unlock() {
        if (io.getHoldCount() == 1) try { held.release(); } catch (IOException e) { Log.w(TAG, "settings: " + e); }
        io.unlock();
    }

    // ---- Writing ----

    /** Changes as one: clear first, then each key's value (null: removed) */
    private static final class Edit {
        boolean clear;
        final Map<String, Object> keys = new HashMap<>();
        void on(Map<String, Object> m) {
            if (clear) m.clear();
            for (Map.Entry<String, Object> e : keys.entrySet()) if (e.getValue() == null) m.remove(e.getKey()); else m.put(e.getKey(), e.getValue());
        }
        void then(Edit e) { if (e.clear) { clear = true; keys.clear(); } keys.putAll(e.keys); }
    }

    private void write(Map<String, Object> map, File to) throws IOException {
        File d = to.getParentFile();
        if (!d.isDirectory() && !d.mkdirs() && !d.isDirectory()) throw new IOException("no folder " + d.getName());
        try (FileOutputStream out = new FileOutputStream(next)) {
            out.write(PrefsXml.text(map).getBytes(StandardCharsets.UTF_8));
            if (to == file) out.getFD().sync();   // the copy is only for when the file is damaged: not worth a second wait
        }
        if (to == file) newer(next, to);
        try { Os.rename(next.getPath(), to.getPath()); } catch (ErrnoException e) { throw new IOException(e); }
    }

    /**
     * With the lock: the new file's time is always after the old one's. The system gives the time of its last tick (up to 10 ms) and may give the number of a file just replaced
     * again, so two files written one after the other could have the same stamp, and a process that had read the first one would not see the second
     */
    private static void newer(File made, File old) {
        try {
            if (!old.exists()) return;
            long was = micros(old);   // from the old file, never from the clock: it can be wrong or go back
            for (long step : new long[] {1, 1000, 1000000, 2000000}) {   // microseconds: a file system may keep only milliseconds, seconds or every second one
                if (micros(made) > was) return;
                java.nio.file.Files.setLastModifiedTime(made.toPath(), java.nio.file.attribute.FileTime.from(was + step, TimeUnit.MICROSECONDS));
            }
        } catch (IOException | RuntimeException e) { /* the settings are written all the same; a write never trusts the time */ }
    }
    private static long micros(File f) throws IOException { return java.nio.file.Files.getLastModifiedTime(f.toPath()).to(TimeUnit.MICROSECONDS); }

    /** Writes the changes of this process over the file as it is now; false: not written, they stay waiting */
    private boolean flush(long ms) {
        synchronized (this) { if (writing == null && waiting == null) return true; }
        if (!lock(ms)) return false;
        try {
            synchronized (this) {
                if (waiting == null) return true;   // another thread wrote it
                writing = waiting; waiting = null;
            }
            boolean ok = false;
            try {
                Found f = repaired();   // always read again: what another process wrote is never taken from memory, whatever the stamp says
                Stamp now = f.stamp;
                Map<String, Object> m = new HashMap<>(f.map);
                writing.on(m);
                if (now == null || !m.equals(f.map)) { write(m, file); now = stamp(file); copy(m); }
                synchronized (this) { writing = null; took(m, now); }
                return ok = true;
            } catch (IOException e) { Log.e(TAG, "[RED] settings: " + file.getName() + " not written: " + e); return false; }
            finally {
                if (!ok) synchronized (this) { if (waiting != null) writing.then(waiting); waiting = writing; writing = null; }
            }
        } finally { unlock(); }
    }
    /** The writing thread: a few tries (the kernel can refuse a lock that only looks like a deadlock between two processes; a full disk). Then the changes wait for the next write */
    private void later() {
        for (long nap = 50; !flush(-1) && nap < 5000; nap *= 4) try { Thread.sleep(nap); } catch (InterruptedException e) { return; }
    }
    private void copy(Map<String, Object> m) {
        try { write(m, good); } catch (IOException e) { Log.w(TAG, "settings: no copy of " + file.getName() + ": " + e); }
    }

    private final class Changes implements Editor {
        private Edit e = new Edit();
        private synchronized Editor set(String k, Object v) { e.keys.put(k, v); return this; }
        @Override public Editor putString(String k, String v) { return set(k, v); }
        @Override public Editor putStringSet(String k, Set<String> v) { return set(k, v == null ? null : new HashSet<>(v)); }
        @Override public Editor putInt(String k, int v) { return set(k, v); }
        @Override public Editor putLong(String k, long v) { return set(k, v); }
        @Override public Editor putFloat(String k, float v) { return set(k, v); }
        @Override public Editor putBoolean(String k, boolean v) { return set(k, v); }
        @Override public Editor remove(String k) { return set(k, null); }
        @Override public synchronized Editor clear() { e.clear = true; return this; }

        /** In memory; the keys that changed, the last one first as Android tells them (null: cleared) */
        private synchronized List<String> take() {
            if (lookOnly) throw new UnsupportedOperationException(file.getName() + " is another program's");
            Edit mine = e; e = new Edit();
            List<String> out = new ArrayList<>();
            synchronized (SafePrefs.this) {
                Map<String, Object> was = mem;
                if (waiting == null) waiting = new Edit();
                // clear comes before this editor's own keys, whatever the order of the calls (as Android's)
                waiting.then(mine);
                rebuild();
                if (mine.clear && !was.isEmpty()) out.add(null);
                for (String k : mine.keys.keySet()) if (!Objects.equals(was.get(k), mem.get(k))) out.add(k);
            }
            return out;
        }
        @Override public boolean commit() {
            List<String> changed = take();
            boolean ok = flush(late ? 0 : LOCK_MS);   // waited once: the next ones on the same screen do not add their wait to it
            late = !ok;
            if (!ok) { Log.w(TAG, "[RED] settings: " + file.getName() + " waits to be written"); soon(SafePrefs.this::later); }
            tell(changed);
            return ok;
        }
        @Override public void apply() {
            List<String> changed = take();
            soon(SafePrefs.this::later);
            tell(changed);
        }
    }

    private void tell(List<String> keys) {
        List<OnSharedPreferenceChangeListener> to;
        synchronized (this) { to = new ArrayList<>(listeners.keySet()); }
        if (to.isEmpty() || keys.isEmpty()) return;
        Runnable r = () -> { for (String k : keys) for (OnSharedPreferenceChangeListener l : to) if (l != null) l.onSharedPreferenceChanged(this, k); };
        if (Looper.myLooper() == Looper.getMainLooper()) r.run(); else new Handler(Looper.getMainLooper()).post(r);
    }

    // ---- SharedPreferences ----

    @Override public Map<String, ?> getAll() { return new HashMap<>(snapshot()); }
    @Override public String getString(String k, String d) { Object v = snapshot().get(k); return v != null ? (String) v : d; }
    @SuppressWarnings("unchecked") @Override public Set<String> getStringSet(String k, Set<String> d) { Object v = snapshot().get(k); return v != null ? (Set<String>) v : d; }
    @Override public int getInt(String k, int d) { Object v = snapshot().get(k); return v != null ? (Integer) v : d; }
    @Override public long getLong(String k, long d) { Object v = snapshot().get(k); return v != null ? (Long) v : d; }
    @Override public float getFloat(String k, float d) { Object v = snapshot().get(k); return v != null ? (Float) v : d; }
    @Override public boolean getBoolean(String k, boolean d) { Object v = snapshot().get(k); return v != null ? (Boolean) v : d; }
    @Override public boolean contains(String k) { return snapshot().containsKey(k); }
    @Override public Editor edit() { return new Changes(); }
    @Override public synchronized void registerOnSharedPreferenceChangeListener(OnSharedPreferenceChangeListener l) { listeners.put(l, true); }
    @Override public synchronized void unregisterOnSharedPreferenceChangeListener(OnSharedPreferenceChangeListener l) { listeners.remove(l); }
}
