package dev.nxnative.android;

/**
 * 3DECKER-NX: how a handheld's second screen rests while nobody touches it, so a page that stays the same for hours does not mark an OLED panel. The idea is that of
 * Peanuts Native's open pull request #3339 by GeigeeTech (GPL-3.0-or-later), its rule made shorter and calmer: a page that has not changed goes black, a page that
 * moves with the game (a map, live numbers) is looked at without touching it, so it is only dimmed, and later.
 * <p>
 * Pure Java, times in milliseconds of one clock, so the rule is tested on the JVM (IdleGuardJvmTest). The app's Switch 1 side has the same file.
 */
final class IdleGuard {
    static final int LIT = 0, DIM = 1, BLACK = 2;
    /** Without a touch and without a change of the page: black. Without a touch: dimmed */
    static final long STILL_MS = 5 * 60_000L, LIVE_MS = 15 * 60_000L;

    private final long stillMs, liveMs;
    private long touchedAt, changedAt;

    IdleGuard(long now, long stillMs, long liveMs) {
        this.stillMs = stillMs;
        this.liveMs = liveMs;
        reset(now);
    }

    /** The page is shown (again): the waits start over */
    void reset(long now) { touchedAt = changedAt = now; }

    /** The page drew something new: one that was black shows it */
    void changed(long now) { changedAt = now; }

    /** A finger went down. True: it only lights the screen again, and nothing on the page is pressed */
    boolean touched(long now) {
        boolean wakes = stage(now) != LIT;
        touchedAt = now;
        return wakes;
    }

    int stage(long now) {
        if (now - Math.max(touchedAt, changedAt) >= stillMs) return BLACK;
        return now - touchedAt >= liveMs ? DIM : LIT;
    }
}
