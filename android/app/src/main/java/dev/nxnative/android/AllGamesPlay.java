package dev.nxnative.android;

import android.app.Activity;
import android.app.Application;
import android.content.Context;
import android.os.Bundle;
import android.os.SystemClock;

import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.RandomAccessFile;
import java.nio.channels.FileLock;
import java.nio.charset.StandardCharsets;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.WeakHashMap;

/**
 * 3DECKER-NX: when a GameCube, Wii, Wii U or 3DS game started from the app (OtherGames.start) was last played, and for how long, for the All consoles page.
 * The start writes the game's key (AllGamesActivity's: console:path) to a pending file; the emulator's screen, made within a minute after in its own process
 * (:gc, :wiiu_emu, :n3ds, :retro, :n64), takes it, and the time it is on screen (resumed) is added to files/all-games-play.tsv (key, ms, last start), under a file lock as
 * several processes write it. A game started from an emulator's own list is not counted.
 */
final class AllGamesPlay {
    private AllGamesPlay() {}

    static final class Entry {
        final long ms, last;
        Entry(long ms, long last) { this.ms = ms; this.last = last; }
    }

    private static final String[] SCREENS = {"org.dolphinemu.dolphinemu.activities.EmulationActivity", "info.cemu.cemu.emulation.EmulationActivity",
            "org.citra.citra_emu.activities.EmulationActivity", Gba.SCREEN, N64.SCREEN};
    private static final long PENDING_MS = 60_000, MAX_STEP_MS = 12 * 3600_000L;

    private static File file(Context c) { return new File(c.getFilesDir(), "all-games-play.tsv"); }
    private static File pending(Context c) { return new File(c.getFilesDir(), "all-games-pending.txt"); }

    /** The game is being started: its last-played time now, and its key for the emulator's screen to take */
    static void starting(Context c, String key) {
        long now = System.currentTimeMillis();
        update(c, key, 0, now);
        try (FileOutputStream o = new FileOutputStream(pending(c))) { o.write((now + "\n" + key).getBytes(StandardCharsets.UTF_8)); } catch (IOException ignored) { }
    }

    /** Every game's entry by key; empty when none was played */
    static Map<String, Entry> all(Context c) {
        synchronized (AllGamesPlay.class) {
            try (RandomAccessFile f = new RandomAccessFile(file(c), "rw"); FileLock l = f.getChannel().lock()) { return parse(read(f)); }
            catch (IOException | RuntimeException e) { return new HashMap<>(); }
        }
    }

    static Map<String, Entry> parse(String text) {
        Map<String, Entry> m = new LinkedHashMap<>();
        for (String line : text.split("\n")) {
            String[] p = line.split("\t");
            if (p.length < 3) continue;
            try { m.put(p[0], new Entry(Long.parseLong(p[1]), Long.parseLong(p[2]))); } catch (NumberFormatException ignored) { }
        }
        return m;
    }

    static String format(Map<String, Entry> m) {
        StringBuilder b = new StringBuilder();
        for (Map.Entry<String, Entry> e : m.entrySet()) b.append(e.getKey()).append('\t').append(e.getValue().ms).append('\t').append(e.getValue().last).append('\n');
        return b.toString();
    }

    /** Adds ms to the key's time; last, when not 0, is its new last-played time */
    private static void update(Context c, String key, long ms, long last) {
        if (key == null || key.indexOf('\t') >= 0 || key.indexOf('\n') >= 0) return;
        synchronized (AllGamesPlay.class) {
            try (RandomAccessFile f = new RandomAccessFile(file(c), "rw"); FileLock l = f.getChannel().lock()) {
                Map<String, Entry> m = parse(read(f));
                Entry old = m.get(key);
                m.put(key, new Entry((old == null ? 0 : old.ms) + Math.max(0, ms), last != 0 ? last : old == null ? 0 : old.last));
                byte[] out = format(m).getBytes(StandardCharsets.UTF_8);
                f.setLength(0);
                f.write(out);
            } catch (IOException | RuntimeException ignored) { }
        }
    }

    private static String read(RandomAccessFile f) throws IOException {
        byte[] b = new byte[(int) Math.min(f.length(), 4 << 20)];
        f.seek(0);
        f.readFully(b);
        f.seek(0);
        return new String(b, StandardCharsets.UTF_8);
    }

    /** The pending key when it was written less than a minute ago, taken (the file is removed); else null */
    private static String take(Context c) {
        File p = pending(c);
        if (!p.isFile()) return null;
        try (RandomAccessFile f = new RandomAccessFile(p, "r")) {
            String[] s = read(f).split("\n", 2);
            long at = Long.parseLong(s[0].trim());
            long age = System.currentTimeMillis() - at;
            return s.length == 2 && age >= 0 && age < PENDING_MS ? s[1] : null;
        } catch (IOException | RuntimeException e) {
            return null;
        } finally {
            //noinspection ResultOfMethodCallIgnored
            p.delete();
        }
    }

    private static boolean screen(Activity a) {
        String n = a.getClass().getName();
        for (String s : SCREENS) if (s.equals(n)) return true;
        return false;
    }

    private static String procKey;   // this process's game, kept while its screen is made again (a fold, a rotation)
    private static final Map<Activity, String> keys = new WeakHashMap<>();
    private static final Map<Activity, Long> since = new WeakHashMap<>();

    /** The key (console:path) of the game on this screen, null when it was started from the emulator's own list */
    static String keyOf(Activity a) { return keys.get(a); }

    /** Every process: the emulators' screens count their time (NxApp) */
    static void install(Application app) {
        app.registerActivityLifecycleCallbacks(new Application.ActivityLifecycleCallbacks() {
            @Override public void onActivityCreated(Activity a, Bundle saved) {
                if (!screen(a)) return;
                String k = take(a);
                if (k != null) procKey = k;
                else if (saved == null) procKey = null;   // started from the emulator's own list: not counted
                if (procKey != null) keys.put(a, procKey);
            }
            @Override public void onActivityResumed(Activity a) { if (keys.containsKey(a)) since.put(a, SystemClock.elapsedRealtime()); }
            @Override public void onActivityPaused(Activity a) {
                Long s = since.remove(a);
                String k = keys.get(a);
                if (s == null || k == null) return;
                long ms = Math.min(MAX_STEP_MS, SystemClock.elapsedRealtime() - s);
                Context c = a.getApplicationContext();
                new Thread(() -> update(c, k, ms, 0), "all-games-play").start();
            }
            @Override public void onActivityDestroyed(Activity a) {
                if (keys.remove(a) != null && a.isFinishing() && !a.isChangingConfigurations()) procKey = null;
            }
            @Override public void onActivityStarted(Activity a) { }
            @Override public void onActivityStopped(Activity a) { }
            @Override public void onActivitySaveInstanceState(Activity a, Bundle b) { }
        });
    }
}
