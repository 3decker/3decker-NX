package dev.nxnative.android;

import android.os.SystemClock;

import java.io.File;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.Locale;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/**
 * 3DECKER-NX: the phone's surface temperature for the stats panels (HeatRead.surface); NONE where it cannot be known: the panels then show the battery's own, named so. Two sources:
 * <ul>
 * <li>Android's own skin sensor, on a phone whose SEVERE threshold is known (KNOWN): the headroom is that sensor's distance to it, so the degrees follow exactly;</li>
 * <li>else a thermal zone its maker names as the skin or the case, for as long as it moves with that headroom (Check).</li>
 * </ul>
 * Board sensors (xo-therm, quiet-therm, sys-therm) are not the surface: a Fold6's xo-therm read as its skin when cool, and 5 to 8 °C over it in a race (2026-12-30).
 * The zone is read every 2 s on a thread of its own. The same file in both launchers (Switch 1 and Switch 2): change one, change the other.
 */
public final class SurfaceTemp {
    private SurfaceTemp() {}

    public static final int NONE = Integer.MIN_VALUE;
    /** °C: orange from WARM, red from HOT, where no heat state is known (a case near 45 °C is uncomfortable and the system starts to slow it) */
    static final int WARM = 40, HOT = 45;
    /** The zone types whose maker says they read the surface, best first */
    static final String[] TYPES = {"skin-therm", "skin-msm-therm", "skin", "case-therm", "back-therm"};

    /**
     * {model, the skin sensor's SEVERE threshold in °C, the headroom of its MODERATE one}, each read on that model with `dumpsys thermalservice`. No app may read the threshold
     * itself, and another model's can differ: only what was read goes here. The third value is checked on the phone, so an update that moves the thresholds turns the row off
     */
    private static final Object[][] KNOWN = {{"SM-F956", 45f, 0.9f}};   // Galaxy Z Fold6: SKIN 38 / 40 / 42 / 45 / 47 (none, light, moderate, severe, critical)

    /** The model's SEVERE threshold in °C, NaN when it is not known. moderate: the headroom this phone gives for MODERATE (NaN: none) */
    static float severe(String model, float moderate) {
        if (model != null) for (Object[] k : KNOWN) if (model.startsWith((String) k[0]) && Math.abs(moderate - (Float) k[2]) < 0.005f) return (Float) k[1];
        return Float.NaN;
    }
    /** The skin sensor in °C from the headroom now (0: Android cut it there, so not known) and the SEVERE threshold; NONE when either is missing */
    static int skin(float now, float severe) { return now > 0 && !Float.isNaN(severe) ? Math.round(severe + (now - 1f) * HeatState.DEGREES) : NONE; }

    /**
     * Whether a zone moves as the skin sensor does. Zone and headroom together give the SEVERE threshold; that is one number, so when it wanders by more than LIMIT the zone reads
     * something else (a board that heats faster), and it is not shown again in this run
     */
    static final class Check {
        private static final float LIMIT = 4f;
        private float low = Float.NaN, high = Float.NaN;
        private boolean bad;
        boolean ok(int zone, float now) {
            if (zone != NONE && now > 0) {
                float s = zone + (1f - now) * HeatState.DEGREES;
                low = Float.isNaN(low) ? s : Math.min(low, s); high = Float.isNaN(high) ? s : Math.max(high, s);
                bad |= high - low > LIMIT;
            }
            return !bad;
        }
    }

    private static ExecutorService thread;
    private static volatile boolean looked, busy;   // looked: the zones were searched (zone may still be null: none)
    private static volatile File zone;
    private static volatile int last = NONE;
    private static volatile long askedAt;

    /** That zone in °C, NONE for no sensor or before the first reading; asks for the next one */
    public static int celsius() {
        long now = SystemClock.elapsedRealtime();
        if (!busy && !(looked && now - askedAt < 2000)) {
            askedAt = now;
            busy = true;
            synchronized (SurfaceTemp.class) {
                if (thread == null) thread = Executors.newSingleThreadExecutor(r -> { Thread t = new Thread(r, "overlay-case"); t.setDaemon(true); return t; });
            }
            thread.execute(() -> {
                try {
                    if (!looked) zone = discover(new File("/sys/class/thermal"));
                    last = zone == null ? NONE : celsius(read(zone));
                    looked = true;
                } finally { busy = false; }
            });
        }
        return last;
    }

    /** 0 normal, 1 warm, 2 hot */
    public static int level(int c) { return c == NONE ? 0 : c >= HOT ? 2 : c >= WARM ? 1 : 0; }

    /** A zone's temp in °C, rounded; NONE when it does not parse or cannot be. Above 1000: millidegrees. Below 1: the zone has no sensor behind it */
    static int celsius(String raw) {
        if (raw == null) return NONE;
        double v;
        try { v = Long.parseLong(raw.trim()); } catch (RuntimeException e) { return NONE; }
        if (v > 1000) v /= 1000;
        return v >= 1 && v < 100 ? (int) Math.round(v) : NONE;
    }

    /** How well a zone type reads the surface: an index into TYPES (lower is better), -1 when it does not */
    static int rank(String type) {
        if (type == null) return -1;
        String t = type.trim().toLowerCase(Locale.ROOT);
        for (int i = 0; i < TYPES.length; i++) if (t.equals(TYPES[i]) || (i == 2 && t.startsWith("skin"))) return i;
        return -1;
    }

    /** The temp file of the best zone under root that reads (TYPES order), null when none */
    static File discover(File root) {
        File best = null; int rank = Integer.MAX_VALUE;
        for (int i = 0; i < 200; i++) {
            File z = new File(root, "thermal_zone" + i), type = new File(z, "type");
            if (!type.exists()) break;
            String m = read(new File(z, "mode"));
            if (m != null && m.trim().startsWith("disabled")) continue;
            int r = rank(read(type));
            if (r < 0 || r >= rank) continue;
            File temp = new File(z, "temp");
            if (celsius(read(temp)) == NONE) continue;
            best = temp; rank = r;
        }
        return best;
    }

    static String read(File f) {
        try { return new String(Files.readAllBytes(f.toPath()), StandardCharsets.US_ASCII); }
        catch (IOException | RuntimeException e) { return null; }
    }
}
