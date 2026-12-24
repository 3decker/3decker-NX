package dev.peanuts.ui;
// 3DECKER-NX: new file. How long "Preparing shaders" still takes, for PrepareCover; free of Android so the JVM test (PrepEtaJvmTest) checks it. A game with a long list
// needs hours (97480 programs at about 25 a second in a player's log) and the screen said only a percentage, so the player waited or left.

final class PrepEta {
    static final long WARM_MS = 30_000, GAP_MS = 2_000, STALL_MS = 60_000;   // measured this long before it says anything; a gap between two readings (the game paused) and a count that stands still do not count
    private long lastMs = -1, movedMs, activeMs;
    private int firstDone, lastDone;

    /** One reading of the count at time t (ms). Whole minutes left, rounded up; -1 while not known. The total may move while the count goes on (a list that ends at the
     *  shader cache's budget: its end is measured as it goes); a count that falls is another list */
    int minutes(long t, int done, int of) {
        if (lastMs < 0 || done < lastDone) { firstDone = lastDone = done; activeMs = 0; lastMs = movedMs = t; return -1; }   // the first reading, or another list
        long dt = t - lastMs;
        lastMs = t;
        if (done > lastDone) { lastDone = done; movedMs = t; }
        if (dt <= GAP_MS && t - movedMs < STALL_MS) activeMs += dt;
        int made = done - firstDone;
        if (activeMs < WARM_MS || made <= 0) return -1;
        double ms = (double) activeMs / made * Math.max(0, of - done);
        return (int) Math.min(100_000, Math.ceil(ms / 60_000));
    }
}
