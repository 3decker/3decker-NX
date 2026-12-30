package dev.nxnative.android;

import android.content.Context;
import android.os.Build;
import android.os.PowerManager;
import android.os.SystemClock;

import java.io.File;
import java.util.Map;

/**
 * 3DECKER-NX: the one reading of the phone's heat that "When the phone gets hot" (HeatMode) and the stats panels share: Android's thermal status, its headroom (ten seconds ahead,
 * and for the panels also now), and the GPU's clock limit. Android answers NaN to a headroom asked within half a second of the last, and its value moves over seconds: each of the
 * two is asked every 9 s at most and never both at once. Every value a reading gives stays for 30 s. The same file in both launchers (Switch 1 and Switch 2): change one, change the other.
 */
public final class HeatRead {
    private HeatRead() {}

    private static final long HEADROOM_MS = 9_000, APART_MS = 1_000, REST_MS = 2_000, THRESHOLD_MS = 60_000;
    private static final String KGSL = "/sys/class/kgsl/kgsl-3d0/";
    /** The limit, lowered by the phone when it is hot; an app may read it on some Adreno phones (players' logs), not on Mali */
    private static final String[] LIMITS = {KGSL + "max_gpuclk", KGSL + "devfreq/max_freq"};
    /** The clocks the GPU can have, in Hz or (the last) MHz */
    private static final String[] TABLES = {KGSL + "gpu_available_frequencies", KGSL + "devfreq/available_frequencies", KGSL + "freq_table_mhz"};

    private static final HeatState heat = new HeatState();
    private static long aheadAt = Long.MIN_VALUE / 2, nowAt = aheadAt, restAt = aheadAt, moderateAt = aheadAt, aheadGood = aheadAt, nowGood = aheadAt, cpuAt = aheadAt;
    private static float ahead = Float.NaN, now = Float.NaN, moderate = Float.NaN, cpu = Float.NaN;
    private static int status = -1, state = HeatState.NONE;
    private static String limitFile;
    private static boolean limitGone;
    private static long limit, seen, table = -1;   // Hz; seen: the highest limit of this run, table: the GPU's highest clock (0: not readable)

    /** Reads what is due. panel: the caller shows it, so the headroom now and Android's threshold are read too */
    public static synchronized void read(Context c, boolean panel) {
        long t = SystemClock.elapsedRealtime();
        PowerManager pm = c.getApplicationContext().getSystemService(PowerManager.class);
        long asked = Math.max(aheadAt, nowAt);
        if (t - asked >= APART_MS) {
            if (t - aheadAt >= HEADROOM_MS && !(panel && nowAt < 0)) {   // (a panel's first one is the headroom now: its surface)
                aheadAt = t;
                float h = headroom(pm, 10);
                if (!Float.isNaN(h)) { ahead = h; aheadGood = t; }
            } else if (panel && t - nowAt >= HEADROOM_MS) {
                nowAt = t;
                float h = headroom(pm, 0);
                if (!Float.isNaN(h)) { now = h; nowGood = t; }
            }
        }
        if (t - aheadGood > HeatState.KEEP_MS) ahead = Float.NaN;
        if (t - nowGood > HeatState.KEEP_MS) now = Float.NaN;
        if (panel && t - moderateAt >= THRESHOLD_MS) { moderateAt = t; moderate = moderate(pm); }
        if (t - restAt < REST_MS) return;
        restAt = t;
        try { status = pm == null ? -1 : pm.getCurrentThermalStatus(); } catch (RuntimeException e) { status = -1; }
        if (t - cpuAt > HeatState.KEEP_MS) cpu = Float.NaN;   // the panel that read it is gone
        readLimit();
        long top = Math.max(table, seen);
        state = heat.tick(t, ahead, status, limit > 0 ? (float) limit / top : Float.NaN, limit > 0 && limit < seen, cpu);
    }

    /** The main cores' clock limit over their highest, from a panel that reads it (NaN: not read) */
    public static synchronized void cpu(float cap) { cpu = cap; cpuAt = SystemClock.elapsedRealtime(); }

    /** HeatState's: NONE, FINE, NEAR or SLOWED */
    public static synchronized int state() { return state; }
    /** The phone's surface in °C (SurfaceTemp), SurfaceTemp.NONE where it cannot be known. For the panels only: the state and "When the phone gets hot" never use it */
    public static synchronized int surface() {
        int s = SurfaceTemp.skin(now, SurfaceTemp.severe(Build.MODEL, moderate));
        if (s != SurfaceTemp.NONE) return s;
        int zone = SurfaceTemp.celsius();
        return check.ok(zone, now) ? zone : SurfaceTemp.NONE;
    }
    private static final SurfaceTemp.Check check = new SurfaceTemp.Check();

    /** HeatState.detail for the state now: {template, value}, or null */
    public static synchronized String[] detail() {
        return HeatState.detail(state, HeatState.left(now, moderate), limit > 0 && table > 0 ? Math.round(100f * limit / table) : 0, (int) (limit / 1_000_000));
    }
    /** What the state comes from, for the log */
    static synchronized String line() {
        String[] n = {"unknown", "fine", "near", "slowed"};
        return String.format(java.util.Locale.ROOT, "%s: surface %s, thermal status %d, headroom %.2f in 10 s, %.2f now, moderate at %.2f, GPU limit %d MHz of %d (highest seen %d)", n[state + 1],
                surface() == SurfaceTemp.NONE ? "not known" : surface() + " °C", status, ahead, now, moderate, limit / 1_000_000, Math.max(0, table) / 1_000_000, seen / 1_000_000);
    }
    /** The headroom ten seconds ahead, NaN for none */
    static synchronized float headroom() { return ahead; }
    /** Android's thermal status, -1 for none */
    static synchronized int status() { return status; }
    /** The GPU's clock limit over the highest seen in this run, NaN where it cannot be read. A run started hot sees a low one first: the headroom alone counts then */
    static synchronized float gpuOfSeen() { return limit > 0 ? (float) limit / seen : Float.NaN; }

    private static float headroom(PowerManager pm, int seconds) {
        try { return Build.VERSION.SDK_INT >= 30 && pm != null ? pm.getThermalHeadroom(seconds) : Float.NaN; } catch (RuntimeException e) { return Float.NaN; }
    }

    /** The headroom at which Android's status becomes MODERATE (Android 15+); NaN when the phone does not say */
    private static float moderate(PowerManager pm) {
        if (Build.VERSION.SDK_INT < 35 || pm == null) return Float.NaN;
        try {
            Map<Integer, Float> m = pm.getThermalHeadroomThresholds();
            Float v = m.get(PowerManager.THERMAL_STATUS_MODERATE);
            return v == null ? Float.NaN : v;
        } catch (RuntimeException | LinkageError e) { return Float.NaN; }
    }

    private static void readLimit() {
        if (limitGone) return;
        if (limitFile == null) {
            for (String f : LIMITS) if (number(f) > 0) { limitFile = f; break; }
            if (limitFile == null) { limitGone = true; return; }
            table = 0;
            for (String f : TABLES) if ((table = highest(SurfaceTemp.read(new File(f)))) > 0) break;
        }
        limit = Math.max(0, number(limitFile));
        seen = Math.max(seen, limit);
        if (table > 0 && table < seen) table = 0;   // (not this GPU's whole list)
    }

    private static long number(String file) {
        try { return Long.parseLong(SurfaceTemp.read(new File(file)).trim()); } catch (RuntimeException e) { return -1; }
    }

    /** The highest clock of a list, in Hz (a list in MHz too); 0 for none */
    static long highest(String list) {
        long top = 0;
        if (list != null) for (String w : list.trim().split("\\s+")) try { top = Math.max(top, Long.parseLong(w)); } catch (NumberFormatException e) { /* not a clock */ }
        return top < 100_000 ? top * 1_000_000 : top;
    }
}
