package dev.nxnative.android;

import android.app.Activity;
import android.content.Context;
import android.os.PowerManager;
import android.os.SystemClock;

import java.io.File;
import java.io.FileOutputStream;
import java.nio.charset.StandardCharsets;
import java.util.LinkedHashMap;
import java.util.Map;

/**
 * 3DECKER-NX: how a game ran, per session, for the game page (its last-session line and tip: PerfCard), the player's report (ReportIssue) and Compare drivers.
 * {@link #tick} is a hook in GameActivity.fpsTick (every 500 ms while the game shows): while the game runs it reads the overlay's frame rate (Native.fps, the
 * game's own frames a second, out[0]) into a histogram of whole frames a second, and the phone's thermal status (PowerManager). Every 30 s and in onDestroy
 * ({@link #flush}) it writes files/perf/&lt;title ID&gt;.tsv (the last session) and, during Compare drivers, files/perf/&lt;title ID&gt;@&lt;driver&gt;.tsv; each write is
 * a temporary file renamed over the old one, since the game runs in the :game process and the page reads from the main one.
 * <p>
 * Kept: the seconds sampled, the average, the 1 % low (the frame rate the slowest 1 % of samples were at or under), the drops (samples under 60 % of the median,
 * after the first minute, so loading screens count less), the hottest thermal status, the driver's label and when it ended. Nothing leaves the phone.
 */
final class SessionStats {
    private SessionStats() {}

    static final int THERMAL_WARN = PowerManager.THERMAL_STATUS_MODERATE;
    private static final long FLUSH_MS = 30_000, WARMUP_MS = 60_000, THERMAL_HOLD_MS = 60_000;

    // the :game process: one game at a time (main thread only)
    private static String id, driver;
    private static int[] hist = new int[241];
    private static int samples, maxThermal;
    private static long runMs, lastTick, sinceFlush, hotSince, headroomAt;
    private static float headroom = Float.NaN;   // the last forecast read (PowerManager.getThermalHeadroom, at most once every 10 s: sooner gives NaN)
    private static double sum;
    private static boolean thermalSaid, driverChanged;

    /** 3DECKER-NX: this session's driver is not the one the last session of this game ran with (its shader caches are another driver's) */
    static boolean driverChanged() { return driverChanged; }
    private static final float[] RATE = new float[6];

    /** The listener GameActivity gives: the phone has been warm (THERMAL_WARN or more) for a minute of play, once a session */
    interface Hot { void hot(int status); }

    static void tick(Activity a, String titleId, boolean running, Hot hot) {
        long now = SystemClock.elapsedRealtime();
        if (titleId == null) return;
        if (!titleId.equals(id)) { id = titleId; reset(a); }
        if (!running) { lastTick = 0; hotSince = 0; return; }
        long d = lastTick == 0 ? 0 : Math.min(now - lastTick, 5_000);
        lastTick = now;
        runMs += d;
        sinceFlush += d;
        if (runMs > WARMUP_MS && Native.fps(RATE) && RATE[0] > 0) {
            int f = Math.min(240, Math.round(RATE[0]));
            hist[f]++;
            samples++;
            sum += RATE[0];
        }
        int t = thermal(a);
        if (t > maxThermal) maxThermal = t;
        int w = Math.max(t, forecast(a, now));   // 3DECKER-NX: the heat notice also from the forecast: some phones say NONE while they already slow down
        if (w >= THERMAL_WARN) {
            if (hotSince == 0) hotSince = now;
            if (!thermalSaid && now - hotSince >= THERMAL_HOLD_MS && hot != null) { thermalSaid = true; hot.hot(t); }
        } else hotSince = 0;
        if (sinceFlush >= FLUSH_MS) { sinceFlush = 0; write(a); }
    }

    /** The time this session ran so far (the :game process) */
    static long playedMs() { return runMs; }

    /** From GameActivity.onDestroy and a Stop that kills the process: the session so far, written before this returns */
    static void flush(Context c) { if (id != null) write(c); }

    private static void reset(Context c) {
        hist = new int[241];
        samples = 0; maxThermal = 0; runMs = 0; lastTick = 0; sinceFlush = 0; hotSince = 0; sum = 0; thermalSaid = false; headroom = Float.NaN; headroomAt = 0;
        GpuDriver.Info i = GpuDriver.selected(c, id);
        driver = i != null ? i.label() : "System";
        Map<String, String> last = read(c, id);   // 3DECKER-NX: the last session's driver: another one now builds its shaders again
        driverChanged = last != null && last.get("driver") != null && !last.get("driver").equals(driver);
    }

    /**
     * The thermal status the headroom forecast for the next 10 s means (Google's reading: 0.85 light, 0.95 moderate, 1.0 severe), 0 without one. Read at most
     * once every 10 s; the overlay reads it too, so a NaN (read too soon) keeps the last value
     */
    static int forecast(Context c, long now) {
        if (now - headroomAt >= 10_000) {
            headroomAt = now;
            try {
                float h = Compat.headroom((PowerManager) c.getSystemService(Context.POWER_SERVICE), 10);
                if (!Float.isNaN(h)) headroom = h;
            } catch (RuntimeException e) { /* no forecast on this phone */ }
        }
        return headroomStatus(headroom);
    }

    static int headroomStatus(float h) {
        if (Float.isNaN(h)) return 0;
        return h >= 1.0f ? PowerManager.THERMAL_STATUS_SEVERE : h >= 0.95f ? PowerManager.THERMAL_STATUS_MODERATE : h >= 0.85f ? PowerManager.THERMAL_STATUS_LIGHT : 0;
    }

    private static int thermal(Context c) {
        try {
            PowerManager pm = (PowerManager) c.getSystemService(Context.POWER_SERVICE);
            return pm == null ? 0 : pm.getCurrentThermalStatus();
        } catch (RuntimeException e) { return 0; }
    }

    private static void write(Context c) {
        if (samples < 20) return;   // 10 s of play past the first minute at least
        Map<String, String> m = new LinkedHashMap<>();
        m.put("ended", String.valueOf(System.currentTimeMillis()));
        m.put("seconds", String.valueOf(runMs / 1000));
        m.put("avg", String.format(java.util.Locale.ROOT, "%.1f", sum / samples));
        m.put("low1", String.valueOf(percentile(hist, samples, 0.01)));
        int median = percentile(hist, samples, 0.5);
        m.put("median", String.valueOf(median));
        int drops = 0;
        for (int f = 0; f < hist.length && f < median * 0.6; f++) drops += hist[f];
        m.put("drops", String.valueOf(drops));
        m.put("thermal", String.valueOf(maxThermal));
        m.put("driver", driver);
        String body = text(m);
        File dir = new File(c.getFilesDir(), "perf");
        dir.mkdirs();
        put(new File(dir, id + ".tsv"), body);
        String cmp = Compare.runningFor(c, id);
        if (cmp != null) put(new File(dir, id + "@" + cmp + ".tsv"), body);
    }

    /** The frame rate at or under which the given share of samples fall */
    static int percentile(int[] hist, int n, double share) {
        long want = Math.max(1, Math.round(n * share)), seen = 0;
        for (int f = 0; f < hist.length; f++) { seen += hist[f]; if (seen >= want) return f; }
        return 0;
    }

    static String text(Map<String, String> m) {
        StringBuilder s = new StringBuilder();
        for (Map.Entry<String, String> e : m.entrySet()) s.append(e.getKey()).append('\t').append(e.getValue().replace('\t', ' ').replace('\n', ' ')).append('\n');
        return s.toString();
    }

    static Map<String, String> parse(String s) {
        Map<String, String> m = new LinkedHashMap<>();
        if (s == null) return m;
        for (String l : s.split("\n")) { int t = l.indexOf('\t'); if (t > 0) m.put(l.substring(0, t), l.substring(t + 1)); }
        return m;
    }

    /** A session as written, null when there is none (or it is unreadable) */
    static Map<String, String> read(Context c, String name) {
        File f = new File(new File(c.getFilesDir(), "perf"), name + ".tsv");
        if (!f.isFile()) return null;
        try { Map<String, String> m = parse(new String(java.nio.file.Files.readAllBytes(f.toPath()), StandardCharsets.UTF_8)); return m.containsKey("avg") ? m : null; }
        catch (java.io.IOException e) { return null; }
    }

    static void delete(Context c, String name) { new File(new File(c.getFilesDir(), "perf"), name + ".tsv").delete(); }

    private static void put(File f, String body) {
        File tmp = new File(f.getPath() + ".tmp");
        try (FileOutputStream o = new FileOutputStream(tmp)) { o.write(body.getBytes(StandardCharsets.UTF_8)); o.getFD().sync(); }
        catch (java.io.IOException e) { return; }
        if (!tmp.renameTo(f)) tmp.delete();
    }

    static int num(Map<String, String> m, String k) {
        try { return (int) Math.round(Double.parseDouble(m.getOrDefault(k, "0"))); } catch (NumberFormatException e) { return 0; }
    }

    /**
     * Compare drivers (the game page): two runs of at least two minutes, one with each driver, then the page shows both and the player keeps one. State in the
     * launcher's preferences (MODE_MULTI_PROCESS through Prefs.of): compare@&lt;title ID&gt; = "&lt;first&gt;|&lt;second&gt;|&lt;step&gt;|&lt;the game's own choice before&gt;", each a
     * driver choice (Recommend.SYSTEM or a folder name), step 1 or 2 while running, 3 when both ran.
     */
    static final class Compare {
        private Compare() {}
        static final long RUN_MS = 120_000;

        static String[] state(Context c, String id) {
            String s = Prefs.of(c).getString(Prefs.gameKey("compare", id), null);
            if (s == null) return null;
            String[] p = s.split("\\|", -1);
            return p.length == 4 ? p : null;
        }
        static void state(Context c, String id, String a, String b, int step, String before) {
            Prefs.of(c).edit().putString(Prefs.gameKey("compare", id), a + "|" + b + "|" + step + "|" + (before == null ? "" : before)).commit();
        }
        static void clear(Context c, String id) { Prefs.of(c).edit().remove(Prefs.gameKey("compare", id)).commit(); }

        /** The driver choice whose run this is (the game starts with it), null when no compare runs */
        static String runningFor(Context c, String id) {
            String[] s = state(c, id);
            if (s == null) return null;
            return "1".equals(s[2]) ? s[0] : "2".equals(s[2]) ? s[1] : null;
        }
        static String file(String id, String choice) { return id + "@" + choice; }
    }
}
