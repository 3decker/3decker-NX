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
 * after the first minute, so loading screens count less), the hottest thermal status, the driver's label and when it ended; 3DECKER-NX: the battery's mean draw while
 * discharging (watts), that as Wh every 10 minutes (wh10) and the hottest battery temperature (batt_c). Nothing leaves the phone.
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
    private static long batteryAt;
    private static BatteryPower.Sums power = new BatteryPower.Sums();   // 3DECKER-NX: the session's draw (discharging samples only) and its hottest battery

    /**
     * 3DECKER-NX: one battery sample: BatteryManager's current (uA as documented, mA on Samsung: BatteryPower) and ACTION_BATTERY_CHANGED's voltage (mV), status and
     * temperature (tenths of a degree). The draw counts only while the phone says it discharges (on a charger the current is the charger's balance); the temperature always
     */
    private static void battery(Context c) { double[] b = reading(c); power.add(b[0], b[1]); }
    /** The battery's draw now in watts; NaN while it charges or where the phone does not say */
    static double watts(Context c) { return reading(c)[0]; }
    private static double[] reading(Context c) {
        double[] none = {Double.NaN, Double.NaN};
        try {
            android.content.Intent i = c.registerReceiver(null, new android.content.IntentFilter(android.content.Intent.ACTION_BATTERY_CHANGED));
            if (i == null) return none;
            int status = i.getIntExtra(android.os.BatteryManager.EXTRA_STATUS, -1), mv = i.getIntExtra(android.os.BatteryManager.EXTRA_VOLTAGE, -1);
            int t10 = i.getIntExtra(android.os.BatteryManager.EXTRA_TEMPERATURE, Integer.MIN_VALUE);
            android.os.BatteryManager bm = c.getSystemService(android.os.BatteryManager.class);
            long cur = bm == null ? Integer.MIN_VALUE : bm.getIntProperty(android.os.BatteryManager.BATTERY_PROPERTY_CURRENT_NOW);
            double w = status == android.os.BatteryManager.BATTERY_STATUS_DISCHARGING ? BatteryPower.watts(cur, mv) : Double.NaN;
            return new double[] {w, t10 == Integer.MIN_VALUE ? Double.NaN : t10 / 10.0};
        } catch (RuntimeException e) { return none; /* no battery reading on this phone */ }
    }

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
        if (now - batteryAt >= 10_000) { batteryAt = now; battery(a); }   // 3DECKER-NX: the battery's draw and temperature, every 10 s (a call to the battery service each)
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
        samples = 0; maxThermal = 0; runMs = 0; lastTick = 0; batteryAt = 0; power = new BatteryPower.Sums(); sinceFlush = 0; hotSince = 0; sum = 0; thermalSaid = false; headroom = Float.NaN; headroomAt = 0;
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
        String log = ExitWatch.logName();   // 3DECKER-NX: the run these figures are of (Feedback.ofRun)
        if (log != null) m.put("log", log);
        double mw = power.meanW();   // 3DECKER-NX: the battery (no keys without a discharging sample)
        if (!Double.isNaN(mw)) { m.put("watts", String.format(java.util.Locale.ROOT, "%.2f", mw)); m.put("wh10", String.format(java.util.Locale.ROOT, "%.2f", power.whPer10Min())); }
        if (!Double.isNaN(power.maxC)) m.put("batt_c", String.format(java.util.Locale.ROOT, "%.1f", power.maxC));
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

    /**
     * 3DECKER-NX (report #518): the last session for a report, null when it is an earlier run's. A run writes its figures only after about 70 s of play, so one that ended
     * before (the phone restarted after 40 s) left the earlier session's 20 minutes in the file, and the report gave them beside the new run's log
     */
    static Map<String, String> readNewest(Context c, String id) {
        Map<String, String> m = read(c, id);
        File log = m == null ? null : FeedbackFlow.lastLog(c, id);
        return m != null && Feedback.ofRun(m, log == null ? null : log.getName()) ? m : null;
    }

    /** 3DECKER-NX: the log of the run these figures are of (its name is in them from 1.7.1), null without one or once it was cleaned up */
    static File logOf(Context c, Map<String, String> m) {
        String n = m == null ? null : m.get("log");
        File ext = n == null || n.contains("/") || n.contains("..") ? null : c.getExternalFilesDir(null);
        File f = ext == null ? null : new File(new File(ext, "logs"), n);
        return f != null && f.isFile() ? f : null;
    }

    /** 3DECKER-NX: a play session starts with this game's driver (the :game process): its name joins the game's list (DriversTried), kept on the phone: a report says only how many */
    static void started(Context c, String id) {
        if (id == null) return;
        GpuDriver.Info i = GpuDriver.selected(c, id);
        started(c, id, i == null ? null : i.label());
    }

    /** The same with the driver's label, null for the phone's own (a Switch 2 game: S2Hooks.played, in :game_s2) */
    static void started(Context c, String id, String driver) {
        if (id == null) return;
        File dir = new File(c.getFilesDir(), "perf");
        dir.mkdirs();
        String had = tried(c, id), now = DriversTried.add(had, driver != null ? driver : "System");
        if (!now.equals(had)) put(new File(dir, id + ".drivers"), now);
    }

    private static String tried(Context c, String id) {
        File f = new File(new File(c.getFilesDir(), "perf"), id + ".drivers");
        try { return f.isFile() ? new String(java.nio.file.Files.readAllBytes(f.toPath()), StandardCharsets.UTF_8) : ""; }
        catch (java.io.IOException e) { return ""; }
    }

    /** How many different drivers this game was played with here, the last session's too (a version before the list may have written it) */
    static int driversTried(Context c, String id) { return triedNames(c, id).size(); }

    /** Whether the driver advised for this phone is among them */
    static boolean triedAdvised(Context c, String id, dev.peanuts.ui.DriverAdvice.Advice a) { return dev.peanuts.ui.DriverAdvice.tried(a, triedNames(c, id)); }

    private static java.util.List<String> triedNames(Context c, String id) {
        Map<String, String> last = read(c, id);
        return DriversTried.names(DriversTried.add(tried(c, id), last == null ? null : last.get("driver")));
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
