package dev.peanuts;

/** IdleGuard on the JVM (no argument; prints "ok" or throws) */
public final class IdleGuardJvmTest {
    private static void check(boolean ok, String what) { if (!ok) throw new AssertionError(what); }

    public static void main(String[] args) {
        final long t = 1_000_000, still = IdleGuard.STILL_MS, live = IdleGuard.LIVE_MS;
        check(still == 300_000 && live == 900_000, "the times Settings name: 5 and 15 minutes");
        // a page that stays the same
        IdleGuard g = new IdleGuard(t, still, live);
        check(g.stage(t + still - 1) == IdleGuard.LIT, "not a moment before");
        check(g.stage(t + still) == IdleGuard.BLACK, "black after the wait");
        check(g.touched(t + still + 10), "the first tap only wakes it");
        check(g.stage(t + still + 10) == IdleGuard.LIT, "and the page is back");
        check(!g.touched(t + still + 20), "the next tap is the page's");
        check(g.stage(t + 2 * still + 19) == IdleGuard.LIT && g.stage(t + 2 * still + 20) == IdleGuard.BLACK, "each tap starts the wait over");
        // something new on it brings it back without a tap
        g.changed(t + 2 * still + 100);
        check(g.stage(t + 2 * still + 100) == IdleGuard.LIT, "a page that changed is shown");
        // a page that moves with the game
        g = new IdleGuard(t, still, live);
        for (long s = 0; s < live; s += 1000) { g.changed(t + s); check(g.stage(t + s) == IdleGuard.LIT, "a map in use stays lit"); }
        g.changed(t + live);
        check(g.stage(t + live) == IdleGuard.DIM, "dimmed, never black, while it moves");
        check(g.stage(t + live + still) == IdleGuard.BLACK, "black once it stops too");
        check(g.touched(t + live + 1) && g.stage(t + live + 1) == IdleGuard.LIT, "a tap lights it");
        // shown again
        g = new IdleGuard(t, still, live);
        g.reset(t + 10 * live);
        check(g.stage(t + 10 * live) == IdleGuard.LIT, "back from the background: lit");
        System.out.println("ok");
    }
}
