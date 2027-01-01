package dev.nxnative.android;

import android.content.SharedPreferences;

import java.io.File;
import java.io.IOException;
import java.io.RandomAccessFile;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.channels.OverlappingFileLockException;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.LinkedBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.function.Supplier;

/**
 * 3DECKER-NX: one process of the app at a time reads or writes a settings file (Prefs.open). Android writes one by moving the old file aside (.bak), writing the new one and
 * deleting the old; a process that reads in the middle of that takes the old file for what a crash left, deletes the new one and puts the old back. So a setting changed in
 * the game's panel came back as it was at the next start, while the game went on showing the new one (Improve graphics on Fast after Off). And a process that wrote
 * from a copy read a moment too early put the other's change back. Here both wait for each other: each read of a changed file, and each write with the file read again first.
 * A process that holds the lock too long (Android can freeze one in the background) is waited for a moment only, then it goes on as it did before.
 * The lock file is never closed: closing any handle of it in a process drops the lock that process holds, whichever object took it (both engines can be in one process; there
 * the second waits by OverlappingFileLockException, as another process does).
 * One file in both engines (dm/tools/tests/test_android_prefs_lock.py).
 */
final class PrefsLock {
    static final long WAIT_MS = 400;
    private final Supplier<File> where;
    private RandomAccessFile file;
    private FileLock lock;
    private int holders;        // reads and writes of this process under way: while one holds the lock the others need none, Android orders them within a process
    private long skipUntil;     // after a wait in vain: no second one at once
    private final ExecutorService later;

    PrefsLock(Supplier<File> where) {
        this.where = where;
        ThreadPoolExecutor e = new ThreadPoolExecutor(1, 1, 5, TimeUnit.SECONDS, new LinkedBlockingQueue<>(), r -> new Thread(r, "3decker-prefs"));
        e.allowCoreThreadTimeOut(true);
        later = e;
    }

    synchronized void hold() {
        if (holders++ > 0 && lock != null) return;
        long now = System.nanoTime() / 1_000_000, end = now + WAIT_MS;
        if (now < skipUntil) return;
        try {
            if (file == null) { File f = where.get(); f.getParentFile().mkdirs(); file = new RandomAccessFile(f, "rw"); }
            FileChannel c = file.getChannel();
            while (true) {
                try { lock = c.tryLock(); } catch (OverlappingFileLockException e) { lock = null; }
                if (lock != null) return;
                if (System.nanoTime() / 1_000_000 >= end) { skipUntil = end + 2000; return; }
                Thread.sleep(1);
            }
        } catch (IOException | RuntimeException e) { /* no lock: as before */ }
        catch (InterruptedException e) { Thread.currentThread().interrupt(); }
    }

    synchronized void free() {
        if (--holders > 0 || lock == null) return;
        try { lock.release(); } catch (IOException e) { /* gone with its file */ }
        lock = null;
    }

    /** open: Android's own (MODE_MULTI_PROCESS: it reads the file again when it changed) */
    SharedPreferences open(Supplier<SharedPreferences> open) { return new Guarded(read(open), open); }

    private SharedPreferences read(Supplier<SharedPreferences> open) {
        hold();
        try { SharedPreferences p = open.get(); p.contains(""); return p; }   // contains: waits until the file is read
        finally { free(); }
    }

    private final class Guarded implements SharedPreferences {
        private final SharedPreferences p;
        private final Supplier<SharedPreferences> open;
        Guarded(SharedPreferences p, Supplier<SharedPreferences> open) { this.p = p; this.open = open; }
        @Override public Map<String, ?> getAll() { return p.getAll(); }
        @Override public String getString(String k, String d) { return p.getString(k, d); }
        @Override public Set<String> getStringSet(String k, Set<String> d) { return p.getStringSet(k, d); }
        @Override public int getInt(String k, int d) { return p.getInt(k, d); }
        @Override public long getLong(String k, long d) { return p.getLong(k, d); }
        @Override public float getFloat(String k, float d) { return p.getFloat(k, d); }
        @Override public boolean getBoolean(String k, boolean d) { return p.getBoolean(k, d); }
        @Override public boolean contains(String k) { return p.contains(k); }
        @Override public Editor edit() { return new Edit(p, p.edit(), open); }
        @Override public void registerOnSharedPreferenceChangeListener(OnSharedPreferenceChangeListener l) { p.registerOnSharedPreferenceChangeListener(l); }
        @Override public void unregisterOnSharedPreferenceChangeListener(OnSharedPreferenceChangeListener l) { p.unregisterOnSharedPreferenceChangeListener(l); }
    }

    private final class Edit implements SharedPreferences.Editor {
        private final SharedPreferences p;
        private final SharedPreferences.Editor e;
        private final Supplier<SharedPreferences> open;
        Edit(SharedPreferences p, SharedPreferences.Editor e, Supplier<SharedPreferences> open) { this.p = p; this.e = e; this.open = open; }
        @Override public Edit putString(String k, String v) { e.putString(k, v); return this; }
        @Override public Edit putStringSet(String k, Set<String> v) { e.putStringSet(k, v); return this; }
        @Override public Edit putInt(String k, int v) { e.putInt(k, v); return this; }
        @Override public Edit putLong(String k, long v) { e.putLong(k, v); return this; }
        @Override public Edit putFloat(String k, float v) { e.putFloat(k, v); return this; }
        @Override public Edit putBoolean(String k, boolean v) { e.putBoolean(k, v); return this; }
        @Override public Edit remove(String k) { e.remove(k); return this; }
        @Override public Edit clear() { e.clear(); return this; }
        /** The file read again first when another process wrote it, so only this edit's keys change */
        @Override public boolean commit() {
            hold();
            try { read(open); return e.commit(); } finally { free(); }
        }
        /** Seen at once in this process, as Android's; the lock stays until it is on disk, which an empty commit waits for, on a thread of its own */
        @Override public void apply() {
            hold();
            boolean queued = false;
            try {
                read(open);
                e.apply();
                later.execute(() -> { try { p.edit().commit(); } finally { free(); } });
                queued = true;
            } finally { if (!queued) free(); }
        }
    }
}
