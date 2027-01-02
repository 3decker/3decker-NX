package dev.nxnative.android;

/**
 * 3DECKER-NX: the frame rate from a count of the pictures a game has finished (StatsOverlay.Source), over the last two seconds. Pure Java: GameRateJvmTest.
 */
final class GameRate {
    /** The times kept: two seconds at two a second */
    private static final int KEEP = 5;
    /** A longer time without a reading is a stop, not a slow game */
    private static final long GAP_MS = 1500;
    /** Less than this is too short to count in */
    private static final long LEAST_MS = 400;

    private final long[] at = new long[KEEP], count = new long[KEEP];
    private int have;

    /** The game stood still: the next rate starts from the next reading */
    void clear() { have = 0; }

    /**
     * total: the pictures finished since the game was opened, at nowMs (a clock that only goes forward). NaN when there is no true number (the console cannot tell, or
     * the game has not shown that it can: nothing counted yet), 0 when there is none now (just started, or no new picture in this time), else the pictures a second
     */
    float sample(long total, long nowMs) {
        if (total <= 0) { have = 0; return Float.NaN; }
        if (have > 0 && (total < count[have - 1] || nowMs <= at[have - 1] || nowMs - at[have - 1] > GAP_MS)) have = 0;
        if (have == KEEP) {
            System.arraycopy(at, 1, at, 0, KEEP - 1);
            System.arraycopy(count, 1, count, 0, KEEP - 1);
            have--;
        }
        at[have] = nowMs;
        count[have++] = total;
        long ms = nowMs - at[0];
        return ms < LEAST_MS ? 0f : (total - count[0]) * 1000f / ms;
    }
}
