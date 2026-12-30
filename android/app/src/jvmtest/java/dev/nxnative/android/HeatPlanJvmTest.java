package dev.nxnative.android;

/** 3DECKER-NX: HeatPlan's rule: a real curve (Mario Kart World on a Z Fold6), a simulated phone that heats and cools, and the edges */
final class HeatPlanJvmTest {
    private static final float NAN = Float.NaN;
    private static int checks;
    private static void is(boolean ok, String what) { checks++; if (!ok) throw new AssertionError(what); }

    /** {seconds, headroom x 100, GPU limit in MHz of 1000}: Mario Kart World at 1080p, 2026-12-29 */
    private static final int[][] MKW = {{5, 52, 1000}, {10, 55, 1000}, {20, 62, 1000}, {25, 62, 903}, {30, 68, 903}, {40, 72, 903}, {50, 74, 903}, {60, 75, 903}, {70, 76, 903}, {80, 77, 903},
            {90, 78, 834}, {100, 80, 720}, {110, 81, 578}, {120, 82, 422}, {170, 84, 366}, {240, 87, 366}, {300, 89, 366}, {380, 93, 366}, {500, 96, 366}, {1160, 100, 231}};

    private static int[] at(int[][] c, int s) { int[] v = c[0]; for (int[] r : c) if (r[0] <= s) v = r; return v; }

    private static void curve() {
        for (int mode = 1; mode <= 2; mode++) for (int off = 0; off < 10; off++) {
            HeatPlan p = new HeatPlan();
            int when = -1, changes = 0;
            for (int s = off; s <= 1200; s += 10) {
                int[] v = at(MKW, s);
                int r = p.tick(s * 1000L, mode, true, v[1] / 100f, s >= 320 ? 2 : s >= 160 ? 1 : 0, v[2] / 1000f);
                if (r != 0) { changes++; if (when < 0) { when = s; is(r == mode, "the mode chosen"); } }
            }
            is(changes == 1, "one change on a curve that never cools: " + changes);
            is(when >= 60 && when <= 100, "before the strong drop (578 MHz at 110 s): " + when);
        }
        HeatPlan none = new HeatPlan();
        for (int s = 0; s <= 1200; s += 10) { int[] v = at(MKW, s); is(none.tick(s * 1000L, HeatPlan.NONE, true, v[1] / 100f, 2, v[2] / 1000f) == 0, "change nothing"); }
    }

    /** Another phone that sits at 0.69 to 0.75 with its full clocks: nothing to do */
    private static void warmButFast() {
        HeatPlan p = new HeatPlan();
        for (int s = 0; s < 7200; s += 10) is(p.tick(s * 1000L, 1, true, 0.69f + (s / 10 % 7) / 100f, 0, 1f) == 0, "full clocks");
    }

    /** A phone as one body that warms towards what the load gives: changes in two hours of play, never two close together */
    private static int body(float fullLoad, float lowered, int hours) {
        HeatPlan p = new HeatPlan();
        double h = 0.5; long last = Long.MIN_VALUE / 2; int changes = 0; java.util.Random rnd = new java.util.Random(7);
        for (int s = 0; s < hours * 3600; s += 10) {
            double to = p.held() == 0 ? fullLoad : lowered;
            h += (to - h) * 10 / 240;
            float read = (float) (h + (rnd.nextDouble() - 0.5) * 0.02), gpu = read >= 0.8f ? 0.4f : read >= 0.62f ? 0.903f : 1f;
            int was = p.held(), r = p.tick(s * 1000L, 1, true, read, 0, gpu);
            if (r == 0) continue;
            is(r > 0 ? was == 0 : was == -r, "lower, then back");
            if (r < 0) is(s * 1000L - last >= HeatPlan.HELD_MS, "held a while");
            last = s * 1000L; changes++;
        }
        return changes;
    }
    private static void simulated() {
        is(body(0.95f, 0.72f, 2) == 1, "stays lowered where the lowered load keeps it warm");
        is(body(0.70f, 0.55f, 2) == 0, "never hot, never changed");
        int n = body(0.95f, 0.50f, 2);
        is(n >= 3 && n <= 24, "comes back, and less and less often: " + n);
        is(body(0.95f, 0.50f, 4) - n <= 16, "at most one round each quarter of an hour in the end");
    }

    private static HeatPlan hot(int mode) {
        HeatPlan p = new HeatPlan();
        is(p.tick(0, mode, true, 0.9f, 0, 1f) == 0, "one reading is not enough");
        is(p.tick(10_000, mode, true, 0.9f, 0, 1f) == mode, "hot for 10 s");
        return p;
    }
    private static void edges() {
        HeatPlan p = hot(1);
        long t = 20_000;
        for (; t < 180_000; t += 10_000) is(p.tick(t, 1, true, 0.5f, 0, 1f) == 0, "not back before it was held 3 minutes");
        for (; p.held() != 0; t += 10_000) { p.tick(t, 1, true, 0.5f, 0, 1f); is(t < 200_000, "back at 190 s"); }
        is(p.tick(t, 1, true, 0.9f, 0, 1f) == 0 && p.tick(t + 10_000, 1, true, 0.9f, 0, 1f) == 1 && p.coolNeed() == 240_000, "hot again soon: the next cooling counts double");

        p = hot(1);   // the clocks still held down, or the status still moderate: not cool
        for (t = 20_000; t < 900_000; t += 10_000) is(p.tick(t, 1, true, 0.5f, 0, 0.6f) == 0 && p.tick(t + 1, 1, true, 0.5f, 2, 1f) == 0, "not cool yet");

        p = hot(1);   // another mode picked while lowered: back, and the new one at once; none: back only
        is(p.tick(20_000, 2, true, 0.7f, 0, 1f) == -1 && p.tick(20_000, 2, true, 0.7f, 0, 1f) == 2, "one for the other");
        is(p.tick(30_000, 0, true, 0.9f, 0, 1f) == -2 && p.tick(30_000, 0, true, 0.9f, 0, 1f) == 0, "change nothing gives it back at once");

        p = hot(1);   // the player's own pick stays until the phone cooled, or a mode is picked
        p.userSet(2); is(p.held() == 1, "a cap picked under Smooth changes nothing");
        p.userSet(1); is(p.held() == 0, "the player's resolution");
        for (t = 20_000; t < 300_000; t += 10_000) is(p.tick(t, 1, true, 0.9f, 0, 1f) == 0, "the player's pick stays");
        p.picked(); is(p.tick(t, 1, true, 0.9f, 0, 1f) == 1, "a mode picked again counts");

        p = hot(1);   // could not be done: a minute later
        p.failed(10_000, 1);
        for (t = 20_000; t < 70_000; t += 10_000) is(p.tick(t, 1, true, 0.9f, 0, 1f) == 0, "not at once");
        is(p.tick(70_000, 1, true, 0.9f, 0, 1f) == 1, "again after a minute");
        is(p.tick(80_000, 0, true, 0.9f, 0, 1f) == -1, "back"); p.failed(80_000, -1);
        is(p.held() == 1 && p.tick(90_000, 0, true, 0.9f, 0, 1f) == 0 && p.tick(140_000, 0, true, 0.9f, 0, 1f) == -1, "giving back is tried again too");

        p = new HeatPlan();   // the game cannot do it
        for (t = 0; t < 100_000; t += 10_000) is(p.tick(t, 2, false, 0.95f, 3, 0.3f) == 0, "not in this game");

        p = new HeatPlan();   // a pause starts the count again
        p.tick(0, 1, true, 0.9f, 0, 1f); p.pause();
        is(p.tick(600_000, 1, true, 0.9f, 0, 1f) == 0, "the count starts again");

        p = new HeatPlan();   // no headroom at all: Android's status
        is(p.tick(0, 1, true, NAN, 2, NAN) == 0 && p.tick(10_000, 1, true, NAN, 2, NAN) == 1, "moderate status");
        for (t = 20_000; t < 600_000; t += 10_000) is(p.tick(t, 1, true, NAN, 1, NAN) == 0, "light is not cool there");
        int back = 0;
        for (; t < 800_000 && back == 0; t += 10_000) back = p.tick(t, 1, true, NAN, 0, NAN);
        is(back == -1, "back at no status");
        p = new HeatPlan();   // a number missed now and then
        p.tick(0, 1, true, 0.9f, 0, 1f); is(p.tick(5_000, 1, true, NAN, 0, 1f) == 0 && p.tick(10_000, 1, true, 0.9f, 0, 1f) == 1, "one missing reading");
    }

    private static void helpers() {
        long mb = 1L << 20;
        is(HeatPlan.room(2000 * mb, 500 * mb, false, 1280 * mb) && !HeatPlan.room(1700 * mb, 500 * mb, false, 1280 * mb) && !HeatPlan.room(9000 * mb, 500 * mb, true, 1280 * mb), "memory");
        is(HeatPlan.scale(4, false) == 3 && HeatPlan.scale(8, false) == 3 && HeatPlan.scale(3, false) == 0 && HeatPlan.scale(2, false) == 0, "docked");
        is(HeatPlan.scale(6, true) == 4 && HeatPlan.scale(4, true) == 0, "handheld");
        is(HeatPlan.above30(0) && HeatPlan.above30(60) && HeatPlan.above30(40) && !HeatPlan.above30(30) && !HeatPlan.above30(20) && !HeatPlan.above30(-2), "caps");
        is(HeatPlan.mode(7) == 0 && HeatPlan.mode(-1) == 0 && HeatPlan.mode(2) == 2, "an unknown stored number changes nothing");
    }

    public static void main(String[] a) { curve(); warmButFast(); simulated(); edges(); helpers(); System.out.println("ok " + checks); }
}
