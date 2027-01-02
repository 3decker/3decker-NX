package dev.nxnative.android;
// 3DECKER-NX: new file. The battery's draw and temperature while a game is played (BatteryPower), for a report's battery_power and battery_temp lines and the game page's last-session
// line. Android's own readings, no permission. Read every 10 s on a thread of its own in the background (some phones' gauges answer in milliseconds), never on the one that draws
// (every 5 s while Automatic tuning is on: ask, watts);
// with no game on the screen nothing is read.
//
// Switch 1 games: SessionStats asks for a reading and keeps the figures with the session's. Every other console's game (Switch 2 too) has no such session here: install()
// watches its screen from NxApp and writes files/perf/battery-*.tsv, one for the last session of each game and one for the last of each console, whose names are a hash, so
// neither has the game's path. Nothing leaves the phone but the two lines of a report the player sends.

import android.app.Activity;
import android.app.Application;
import android.content.Context;
import android.content.Intent;
import android.content.IntentFilter;
import android.os.BatteryManager;
import android.os.Bundle;
import android.os.Handler;
import android.os.HandlerThread;
import android.os.SystemClock;

import java.io.File;
import java.nio.charset.StandardCharsets;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.Map;

final class BatteryWatch {
    private BatteryWatch() {}

    static final long STEP_MS = 10_000;
    private static final long SAVE_MS = 30_000;
    private static Handler thread;

    private static synchronized Handler thread() {
        if (thread == null) {
            HandlerThread t = new HandlerThread("battery-read", android.os.Process.THREAD_PRIORITY_BACKGROUND);
            t.start();
            thread = new Handler(t.getLooper());
        }
        return thread;
    }

    /** One reading into s, soon, on the reading thread */
    static void read(Context c, BatteryPower.Sums s) { Context app = c.getApplicationContext(); long t = SystemClock.elapsedRealtime(); thread().post(() -> sample(app, s, t)); }

    private static final BatteryPower.Live live = new BatteryPower.Live();
    /** Automatic tuning wants the draw: a reading soon, on the reading thread, unless the last one is under 5 s old. Asked at its steps between two of the engine's windows, so the next window finds one about 2.5 s old */
    static void ask(Context c) { Context app = c.getApplicationContext(); long t = SystemClock.elapsedRealtime(); thread().post(() -> now(app, t)); }
    /** The last reading's draw in W, once; NaN with the charger in, when it is old or given already, or where the phone does not say (BatteryPower.Live). It reads nothing itself */
    static double watts() { return live.take(SystemClock.elapsedRealtime()); }

    private static final class Reading { long current, voltage; boolean charging; int tenths; }
    // the reading thread's only
    private static Reading last;
    private static long lastAt;

    /** What the phone says, asked about every 5 s at most whoever wants it; null when it says nothing. t: when it was asked for */
    private static Reading now(Context c, long t) {
        if (lastAt != 0 && t - lastAt < BatteryPower.READ_MS) return last;
        lastAt = t;
        last = null;
        try {
            Intent i = c.registerReceiver(null, new IntentFilter(Intent.ACTION_BATTERY_CHANGED));   // the sticky broadcast: no receiver is registered
            if (i != null && i.getBooleanExtra(BatteryManager.EXTRA_PRESENT, true)) {
                Reading r = new Reading();
                int status = i.getIntExtra(BatteryManager.EXTRA_STATUS, -1);
                r.charging = i.getIntExtra(BatteryManager.EXTRA_PLUGGED, 0) != 0 || status == BatteryManager.BATTERY_STATUS_CHARGING || status == BatteryManager.BATTERY_STATUS_FULL;
                BatteryManager bm = r.charging ? null : c.getSystemService(BatteryManager.class);
                r.current = bm == null ? Integer.MIN_VALUE : bm.getLongProperty(BatteryManager.BATTERY_PROPERTY_CURRENT_NOW);
                r.voltage = i.getIntExtra(BatteryManager.EXTRA_VOLTAGE, -1);
                r.tenths = i.getIntExtra(BatteryManager.EXTRA_TEMPERATURE, Integer.MIN_VALUE);
                last = r;
            }
        } catch (RuntimeException e) { /* no battery reading on this phone */ }
        if (last == null) live.none(); else live.add(last.current, last.voltage, last.charging, t);
        return last;
    }

    private static void sample(Context c, BatteryPower.Sums s, long t) {
        Reading r = now(c, t);
        if (r == null) s.none(); else s.add(r.current, r.voltage, r.charging, r.tenths);
    }

    /** One game on a screen of another console (or Switch 2). All of it runs on the reading thread */
    private static final class Play implements Runnable {
        final Context c; final String[] names;
        private final BatteryPower.Sums sums = new BatteryPower.Sums();
        private long ms, since, saved;

        Play(Context c, String[] names) { this.c = c; this.names = names; }

        void begin() { for (String n : names) file(c, n).delete(); }   // an earlier session's figures are not this one's, should it end before its first are written
        void resume() { since = SystemClock.elapsedRealtime(); run(); }
        void pause() { thread().removeCallbacks(this); count(); save(); since = 0; }

        private void count() { long now = SystemClock.elapsedRealtime(); if (since != 0) { ms += now - since; since = now; } }

        @Override public void run() {
            count();
            sample(c, sums, SystemClock.elapsedRealtime());
            if (ms - saved >= SAVE_MS) save();   // (a game that closes by itself: what it had 30 s before)
            thread().postDelayed(this, STEP_MS);
        }

        private void save() {
            saved = ms;
            Map<String, String> m = new LinkedHashMap<>();
            m.put("seconds", String.valueOf(ms / 1000));
            sums.put(m);
            new File(c.getFilesDir(), "perf").mkdirs();
            for (String n : names) SessionStats.put(file(c, n), SessionStats.text(m));
        }
    }

    private static File file(Context c, String name) { return new File(new File(c.getFilesDir(), "perf"), "battery-" + name + ".tsv"); }

    /** A file's name for a console and, when known, its game: a hash, so the folder never lists a path */
    static String name(String console, String game) {
        try {
            byte[] d = java.security.MessageDigest.getInstance("SHA-256").digest((console + "\n" + (game == null ? "" : game)).getBytes(StandardCharsets.UTF_8));
            StringBuilder s = new StringBuilder();
            for (int i = 0; i < 8; i++) s.append(String.format(java.util.Locale.ROOT, "%02x", d[i]));
            return s.toString();
        } catch (java.security.NoSuchAlgorithmException e) { return "0"; }   // every Android has it
    }

    /** The files of the game on this screen; null when it is no game's, or a Switch 1 game's */
    private static String[] names(Activity a) {
        String k = ShortcutKeys.consoleOfScreen(a.getClass().getName());
        Intent i = a.getIntent();
        if (k == null || i == null || k.equals(ShortcutKeys.SWITCH)) return null;
        if (k.equals(ShortcutKeys.SWITCH2)) return new String[] {name("Switch 2", String.valueOf(i.getStringExtra("title_id")))};
        String own = i.getStringExtra("console"), word = OtherGames.consoleWord(OtherGames.GBA.equals(k) && own != null ? own : k);
        String key = AllGamesPlay.keyOf(a);   // console:path, when the app started it (not from the emulator's own list)
        return key == null ? new String[] {name(word, null)} : new String[] {name(word, null), name(word, key.substring(key.indexOf(':') + 1))};
    }

    /** NxApp, in every process, after AllGamesPlay: only those that show other consoles' games and the Switch 2 side's do anything */
    static void install(Application app) {
        String p = Application.getProcessName(), pkg = app.getPackageName(), suffix = p != null && p.startsWith(pkg + ":") ? p.substring(pkg.length()) : null;
        if (!":game_s2".equals(suffix) && !OpenGameMark.byScreen(suffix)) return;
        app.registerActivityLifecycleCallbacks(new Application.ActivityLifecycleCallbacks() {
            private Play play;   // kept while its screen is made again (a fold, a rotation)
            private Activity on;
            @Override public void onActivityCreated(Activity a, Bundle saved) { if (saved == null) again(a); }
            @Override public void onActivityResumed(Activity a) {
                String[] n = names(a);
                if (n == null) return;
                if (play == null || !java.util.Arrays.equals(play.names, n)) again(a);   // another game on the same screen
                Play t = play;
                on = a;
                thread().post(t::resume);
            }
            @Override public void onActivityPaused(Activity a) { if (on != a) return; on = null; Play t = play; thread().post(t::pause); }
            @Override public void onActivityDestroyed(Activity a) { }
            @Override public void onActivityStarted(Activity a) { }
            @Override public void onActivityStopped(Activity a) { }
            @Override public void onActivitySaveInstanceState(Activity a, Bundle b) { }

            private void again(Activity a) {
                String[] n = names(a);
                if (n == null) return;
                Play t = new Play(app, n);
                play = t;
                thread().post(t::begin);
            }
        });
    }

    /** A report's battery lines for a Switch 2 game's last session; none when it was too short, or none was read */
    static Map<String, String> switch2(Context c, String titleId) { return facts(c, name("Switch 2", titleId)); }

    /** For another console's game: path, the game's file as the app started it; null, the one that is running (its pause menu); "", not known: none */
    static Map<String, String> other(Context c, String word, String path) { return "".equals(path) ? Collections.emptyMap() : facts(c, name(word, path)); }

    private static Map<String, String> facts(Context c, String name) {
        File f = file(c, name);
        try {
            Map<String, String> m = f.isFile() ? SessionStats.parse(new String(java.nio.file.Files.readAllBytes(f.toPath()), StandardCharsets.UTF_8)) : null;
            return m == null || SessionStats.num(m, "seconds") < BatteryPower.MIN_S ? Collections.emptyMap() : BatteryPower.facts(m);
        } catch (java.io.IOException e) { return Collections.emptyMap(); }
    }
}
