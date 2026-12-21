package dev.peanuts.overlay;

import android.os.SystemClock;

import java.io.File;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/**
 * 3DECKER-NX: the overlay's temperature ("soc" in Overlay.ITEMS): the phone's case, from its case thermal zone (SocZones.discoverCase), else the battery's own
 * temperature (the caller's). The hottest CPU / GPU core (SocTemp) jumps to 80-85 °C for a few seconds when a game loads while the phone stays cool in the hand:
 * players read that as a hot phone (2026-12-21). Read every 2 s on a thread of its own; the stats page and the session keep SocTemp, labelled SoC.
 */
public final class CaseTemp {
    private CaseTemp() {}

    public static final int NONE = SocZones.NONE;
    /** °C on the case: orange from WARM, red from HOT (a phone case near 45 °C is uncomfortable and the system starts to slow it) */
    static final int WARM = 40, HOT = 45;
    private static ExecutorService thread;
    private static volatile boolean looked;       // the zones were searched (zone may still be null: none)
    private static volatile File zone;
    private static volatile int last = NONE;
    private static volatile long askedAt;
    private static volatile boolean busy;

    /** The case temperature in °C, else the battery's (batTemp, NaN for none), else NONE; asks for the next reading */
    public static int celsius(float batTemp) {
        ask();
        int c = looked && zone != null ? last : NONE;
        if (c == NONE && !Float.isNaN(batTemp)) c = Math.round(batTemp);
        return c;
    }

    /** 0 normal, 1 warm, 2 hot */
    public static int level(int c) { return c == NONE ? 0 : c >= HOT ? 2 : c >= WARM ? 1 : 0; }

    private static void ask() {
        long now = SystemClock.elapsedRealtime();
        if (busy || (looked && now - askedAt < 2000)) return;
        askedAt = now;
        busy = true;
        synchronized (CaseTemp.class) {
            if (thread == null) thread = Executors.newSingleThreadExecutor(r -> { Thread t = new Thread(r, "overlay-case"); t.setDaemon(true); return t; });
        }
        thread.execute(() -> {
            try {
                File z = zone;
                if (!looked) { z = SocZones.discoverCase(new File("/sys/class/thermal")); zone = z; }
                last = z == null ? NONE : SocZones.celsius(SocZones.read(z));
                looked = true;
            } finally { busy = false; }
        });
    }
}
