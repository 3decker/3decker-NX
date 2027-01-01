package dev.nxnative.android;

import android.content.SharedPreferences;

import java.io.File;
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;

/** PrefsLock with two processes' copies of one settings file, where a read in the middle of a write puts the old file back, as Android's does (PrefsLock's first lines) */
public final class PrefsLockJvmTest {
    private static int ok;
    private static void check(boolean b, String what) { if (!b) throw new AssertionError(what); ok++; }

    /** The file: what is on disk, and the old one while a write is under way */
    static final class Disk {
        Map<String, Object> now = new HashMap<>(), old;
        long stamp;
        int undone;
        synchronized Object[] read() { if (old != null) { now = old; old = null; stamp++; undone++; } return new Object[] {new HashMap<>(now), stamp}; }
        void write(Map<String, Object> m, long ms) {
            synchronized (this) { old = now; now = new HashMap<>(m); stamp++; }
            sleep(ms);
            synchronized (this) { old = null; }
        }
    }

    /** One process's copy; slow: how long its write is under way */
    static final class Copy implements SharedPreferences {
        final Disk disk; final long slow; Map<String, Object> mem = new HashMap<>(); long seen = -1; final List<String> did = Collections.synchronizedList(new ArrayList<>());
        boolean owed;
        Copy(Disk d, long slow) { disk = d; this.slow = slow; }
        synchronized Copy again() { if (owed) return this; if (disk.stamp != seen || disk.old != null) { Object[] r = disk.read(); @SuppressWarnings("unchecked") Map<String, Object> m = (Map<String, Object>) r[0]; mem = m; seen = (Long) r[1]; did.add("read"); } return this; }
        synchronized void flush() { owed = false; disk.write(mem, slow); seen = disk.stamp; did.add("write"); }
        @Override public Map<String, ?> getAll() { return mem; }
        @Override public String getString(String k, String d) { return (String) mem.getOrDefault(k, d); }
        @Override public Set<String> getStringSet(String k, Set<String> d) { return d; }
        @Override public int getInt(String k, int d) { return (Integer) mem.getOrDefault(k, d); }
        @Override public long getLong(String k, long d) { return d; }
        @Override public float getFloat(String k, float d) { return d; }
        @Override public boolean getBoolean(String k, boolean d) { return d; }
        @Override public boolean contains(String k) { return mem.containsKey(k); }
        @Override public void registerOnSharedPreferenceChangeListener(OnSharedPreferenceChangeListener l) { }
        @Override public void unregisterOnSharedPreferenceChangeListener(OnSharedPreferenceChangeListener l) { }
        @Override public Editor edit() {
            Map<String, Object> put = new HashMap<>();
            return new Editor() {
                @Override public Editor putString(String k, String v) { put.put(k, v); return this; }
                @Override public Editor putStringSet(String k, Set<String> v) { return this; }
                @Override public Editor putInt(String k, int v) { put.put(k, v); return this; }
                @Override public Editor putLong(String k, long v) { return this; }
                @Override public Editor putFloat(String k, float v) { return this; }
                @Override public Editor putBoolean(String k, boolean v) { return this; }
                @Override public Editor remove(String k) { put.put(k, null); return this; }
                @Override public Editor clear() { return this; }
                private void mem() { for (Map.Entry<String, Object> e : put.entrySet()) if (e.getValue() == null) mem.remove(e.getKey()); else mem.put(e.getKey(), e.getValue()); }
                @Override public boolean commit() { synchronized (Copy.this) { mem(); if (!put.isEmpty() || owed) flush(); } return true; }
                @Override public void apply() { synchronized (Copy.this) { mem(); owed = true; } }
            };
        }
    }

    private static void sleep(long ms) { try { Thread.sleep(ms); } catch (InterruptedException e) { throw new RuntimeException(e); } }
    private static long ms(Runnable r) { long t = System.nanoTime(); r.run(); return (System.nanoTime() - t) / 1_000_000; }

    public static void main(String[] args) throws Exception {
        File f = new File(args[0], "folder/prefs.lock");

        // the fault, without the lock: the other process reads while Off is being written, and the pick is back
        Disk d = new Disk();
        Copy game = new Copy(d, 60), home = new Copy(d, 0);
        game.again().edit().putString("pick", "fast").commit();
        Thread t = new Thread(() -> game.edit().putString("pick", "off").commit());
        t.start(); sleep(20); home.again(); t.join();
        check("fast".equals(new Copy(d, 0).again().getString("pick", null)) && "off".equals(game.getString("pick", null)), "the model has the fault");

        // with it: the read waits for the write
        Disk e = new Disk();
        Copy g = new Copy(e, 60), h = new Copy(e, 0);
        PrefsLock inGame = new PrefsLock(() -> f), atHome = new PrefsLock(() -> f);
        inGame.open(g::again).edit().putString("pick", "fast").commit();
        t = new Thread(() -> inGame.open(g::again).edit().putString("pick", "off").commit());
        t.start(); sleep(20);
        check("off".equals(atHome.open(h::again).getString("pick", null)), "the other process sees Off");
        t.join();
        check(e.undone == 0 && "off".equals(e.now.get("pick")), "Off is on disk");

        // an edit begun before the other's change keeps that change
        SharedPreferences.Editor begun = atHome.open(h::again).edit().putInt("home", 1);
        inGame.open(g::again).edit().putString("pick", "crisp").commit();
        begun.commit();
        check("crisp".equals(e.now.get("pick")) && Integer.valueOf(1).equals(e.now.get("home")), "only its own keys");

        // apply: seen at once here, and the other waits until it is on disk
        Copy slow = new Copy(e, 80);
        PrefsLock third = new PrefsLock(() -> f);
        long took = ms(() -> third.open(slow::again).edit().putInt("home", 2).apply());
        check(slow.getInt("home", 0) == 2 && took < 70, "apply does not wait for the disk: " + took);
        check(atHome.open(h::again).getInt("home", 0) == 2 && e.undone == 0, "the other sees it");

        // a process that never lets go (frozen): waited for once, then none waits again for a while
        PrefsLock frozen = new PrefsLock(() -> f);
        frozen.hold();
        long first = ms(() -> atHome.open(h::again)), second = ms(() -> atHome.open(h::again));
        check(first >= PrefsLock.WAIT_MS - 20 && first < PrefsLock.WAIT_MS * 4 && second < 100, "waits " + first + " then " + second);
        frozen.free();

        // no folder to put the lock in: as before
        PrefsLock none = new PrefsLock(() -> new File(f, "x/prefs.lock"));
        none.open(h::again).edit().putInt("home", 3).commit();
        check(Integer.valueOf(3).equals(e.now.get("home")), "without a lock");
        System.out.println("ok " + ok);
    }
}
