package dev.nxnative.android;
// 3DECKER-NX: what the stats panels say about heat: fine, near the limit, or slowed down for heat. Free of Android so HeatStateJvmTest checks it; HeatRead gives it the readings.
// The same file in both launchers (Switch 1 and Switch 2): change one, change the other.
//
// "Slowed down" needs evidence: Android's thermal status MODERATE or worse, or a clock limit lowered while the phone is warm. A low limit alone is as often a performance mode
// or a power saving one (an AYN Thor's CPU sits at 64 % of its top clock when cool), so it counts only with a warm headroom, or when it fell while the game ran.
// "Near" comes from the headroom ten seconds ahead, at HeatPlan's own mark, or status LIGHT. With no reading there is no state.

public final class HeatState {
    public static final int NONE = -1, FINE = 0, NEAR = 1, SLOWED = 2;
    static final long UP_MS = 4_000, DOWN_MS = 10_000, KEEP_MS = 30_000;
    /** Headroom from which a limit that fell while playing is heat: the Fold6's first cut came at 0.62 */
    private static final float WARM = 0.55f, WARM_STAY = 0.50f, LOW = 0.85f, LOW_STAY = 0.95f, CPU_LOW = 0.65f;
    /** Android's normalised headroom spans 30 degrees (ThermalManagerService: 1.0 at the skin sensor's SEVERE threshold, 0 thirty degrees under it) */
    private static final float DEGREES = 30f;

    private int state = NONE;
    private long since = -1, readAt;
    private boolean up;

    int state() { return state; }

    /**
     * One reading at time t (ms). h: the headroom ten seconds ahead (NaN: none), status: Android's thermal status (-1: none), gpu: the GPU's clock limit over the highest it can
     * have (NaN: not readable), fell: that limit was higher earlier in this run, cpu: the main cores' limit over their highest (NaN: not read)
     */
    int tick(long t, float h, int status, float gpu, boolean fell, float cpu) {
        int now = raw(h, status, gpu, fell, cpu);
        if (now == NONE) {   // one missing reading changes nothing; none for a while: no state
            if (state != NONE && t - readAt <= KEEP_MS) return state;
            since = -1;
            return state = NONE;
        }
        readAt = t;
        if (state == NONE || now == state) { since = -1; return state = now; }
        boolean higher = now > state;
        if (since < 0 || higher != up) { since = t; up = higher; }
        if (t - since >= (!higher ? DOWN_MS : status >= 2 ? 0 : UP_MS)) { state = now; since = -1; }
        return state;
    }

    private int raw(float h, int status, float gpu, boolean fell, float cpu) {
        boolean none = Float.isNaN(h), slow = state == SLOWED;
        if (status >= 2) return SLOWED;
        boolean hot = status >= 1 || h >= (state >= NEAR ? HeatPlan.EARLY : HeatPlan.HOT);
        if (fell && gpu <= (slow ? LOW_STAY : HeatPlan.CAPPED) && (none || h >= (slow ? WARM_STAY : WARM))) return SLOWED;
        if (hot && (gpu <= (slow ? LOW_STAY : LOW) || cpu < CPU_LOW)) return SLOWED;
        if (hot) return NEAR;
        // status 0 alone is what a phone that reports nothing says too: fine needs a headroom, or a GPU seen at its full clocks
        return !none || status == 0 && gpu > HeatPlan.CAPPED ? FINE : NONE;
    }

    /** Whole degrees on the skin sensor until Android's own MODERATE status, from the headroom now and that status's (NaN: unknown); 0 when unknown, reached or under half a degree */
    static int left(float now, float moderate) { return now > 0 && moderate > now ? Math.round((moderate - now) * DEGREES) : 0; }

    // ---- The words (English, as the app's tables have them) ----
    /** The whole phrase, for a line of its own; null for NONE */
    public static String phrase(int s) { return s == FINE ? "Heat: fine" : s == NEAR ? "Heat: near the limit" : s == SLOWED ? "Slowed down by heat" : null; }
    /** Beside the word Heat or a temperature; null for NONE */
    public static String word(int s) { return s == FINE ? "Fine" : s == NEAR ? "Near the limit" : s == SLOWED ? "Slowed down" : null; }
    /** What the phrase leaves out: {template, value}, null for nothing. left: degrees (0: unknown), percent of the GPU's highest clock and its limit in MHz (0 and below: not read) */
    public static String[] detail(int s, int left, int percent, int mhz) {
        if (s == NEAR && left > 0) return new String[] {"{}°C left before it slows down", "" + left};
        if (s != SLOWED || percent > 95) return null;
        return percent > 0 ? new String[] {"graphics at {}%", "" + percent} : mhz > 0 ? new String[] {"graphics up to {} MHz", "" + mhz} : null;
    }
}
