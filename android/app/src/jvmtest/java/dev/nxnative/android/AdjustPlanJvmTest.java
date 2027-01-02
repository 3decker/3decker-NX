package dev.nxnative.android;

import java.util.Random;

/**
 * 3DECKER-NX: AdjustPlan (Automatic tuning's rule) against simulated games, driven by dm/tools/tests/test_android_autoadjust.py. The simulated phone has a GPU whose time falls with
 * the resolution, a processor whose time does not, clocks that heat lowers, and readings with noise. What must hold in every one: it settles, it does not go back and forth, and
 * the game never ends slower than without it
 */
public final class AdjustPlanJvmTest {
    private static int checks;
    private static void check(boolean ok, String what) { checks++; if (!ok) throw new AssertionError(what); }

    /** A phone and a game */
    static final class Sim {
        double gpuMs = 10, cpuMs = 8, goal = 60, noise = 0.01, draws = 1000;   // the GPU's time at 1x and full clock
        int res; boolean floorOff, cap30;   // what the plan changed
        boolean resWorks = true, floorHurts, capSlows, watts = true, mhz = true, silent, heats, lows = true;
        double heat;                        // 0 cold .. 1
        final Random r; Sim(long seed) { r = new Random(seed); }
        static final double[] SCALE = {1, 0.75, 0.5};
        double n(double v) { return v * (1 + noise * r.nextGaussian()); }
        double clock() { double c = heats ? 1 - 0.6 * Math.max(0, heat - 0.5) / 0.5 : 1; return c; }
        double gpu() { double s = resWorks ? SCALE[res] : 1; return gpuMs * (0.3 + 0.7 * s * s) / clock(); }
        double cpu() { return cpuMs / (0.5 + 0.5 * clock()) * (capSlows && cap30 ? 1.8 : 1); }
        double fps() { double g = cap30 ? Math.min(30, goal) : goal; return Math.min(g, 1000 / Math.max(gpu(), cpu())); }
        double power() { return 2.5 + 2.5 * gpu() * clock() * fps() / 1000 + 2 * cpu() * fps() / 1000 + (floorOff ? 0 : 0.7); }
        /** dt ms of play */
        void live(double dt) { if (heats) heat += dt / 1000 * ((power() - 5.2) * 0.004 - (heat - 0.4) * 0.01); heat = Math.max(0, Math.min(1, heat)); }
        void read(AdjustPlan.In in) {
            in.playing = in.still = in.fresh = true;
            if (silent) { in.fps = n(50); in.low = Double.NaN; in.period = in.gpu50 = in.gpu90 = in.draws = 0; in.mhz = in.watts = Double.NaN; }
            else {
                double f = fps(); in.fps = Math.min(n(f), goal); in.low = !lows ? Double.NaN : n(f * 0.85 * (floorHurts && floorOff ? 0.6 : 1)); in.period = 1000 / goal;
                in.gpu50 = n(gpu()); in.gpu90 = in.gpu50 * 1.1; in.draws = n(draws);
                in.mhz = mhz ? n(floorOff && gpu() < 10 ? 350 : 1000 * clock()) : Double.NaN; in.watts = watts ? power() * (1 + 3 * noise * r.nextGaussian()) : Double.NaN;
            }
            in.hot = heats && heat >= 0.8; in.cool = heats && heat < 0.65;
            in.can[0] = res < 2; in.can[1] = !floorOff; in.can[2] = goal > 30 && !cap30;
            in.resUp = res == 0 ? 1 : Math.pow(SCALE[res - 1] / SCALE[res], 2);
        }
        void apply(int a) { int k = Math.abs(a) - 1; boolean on = a > 0; if (k == 0) res += on ? 1 : -1; else if (k == 1) { check(floorOff != on, "floor twice"); floorOff = on; } else { check(cap30 != on, "cap twice"); cap30 = on; } check(res >= 0 && res <= 2, "resolution " + res); }
    }
    interface Scene { void at(Sim s, long t); }

    static int changes; static long lastChange;
    static void run(AdjustPlan p, Sim s, double minutes, Scene sc) {
        AdjustPlan.In in = new AdjustPlan.In(); changes = 0; lastChange = 0; int tests = 0; long testAt = -1_000_000;
        for (long t = 0; t < minutes * 60_000; t += 5_000) {
            if (sc != null) sc.at(s, t);
            s.live(5_000); s.read(in);
            int a = p.tick(t, in);
            if (a != 0) { check(t >= 90_000, "nothing in the first 90 s"); s.apply(a); changes++; lastChange = t; }
            if (p.trials() > tests) { check(t - testAt >= 165_000, "two tests " + (t - testAt) + " ms apart"); tests = p.trials(); testAt = t; }
        }
        check(p.held(0) == s.res && p.held(1) > 0 == s.floorOff && p.held(2) > 0 == s.cap30, "the plan knows what is on");
        check(p.trials() <= AdjustPlan.MAX_TRIALS, "at most three tests a run");
    }

    public static void main(String[] a) {
        for (long seed = 1; seed <= 300; seed++) {
            // the GPU is the limit: lower resolution, kept, faster; nothing more afterwards
            Sim s = new Sim(seed); s.gpuMs = 24; double before = s.fps();
            AdjustPlan p = new AdjustPlan(AdjustPlan.BALANCED); run(p, s, 20, null);
            check(s.res == 1 && !s.cap30 && s.fps() > before * 1.05 && p.say() == AdjustPlan.RES_GPU, "GPU-bound, seed " + seed + ": " + s.res + " say " + p.say());
            check(lastChange < 300_000, "GPU-bound settles: " + lastChange);
            // ... and the next start begins there, with no test; another driver or app begins again
            String line = p.save("k1"); AdjustPlan q = new AdjustPlan(AdjustPlan.BALANCED);
            check(q.load(line, "k1") && q.startWith(0) == 1, "remembered: " + line);
            Sim s2 = new Sim(seed + 9000); s2.gpuMs = 24; s2.res = 1; run(q, s2, 15, null);
            check(s2.res == 1 && q.trials() == 0 && changes == 0, "no second test");
            check(!new AdjustPlan(AdjustPlan.BALANCED).load(line, "k2") && !new AdjustPlan(1).load("1|k1|x", "k1") && !new AdjustPlan(1).load(null, "k1"), "forgotten");

            // ... smoother takes a second step
            s = new Sim(seed); s.gpuMs = 34; p = new AdjustPlan(AdjustPlan.SMOOTH); run(p, s, 25, null);
            check(s.res == 2, "smoother, two steps, seed " + seed + ": " + s.res);

            // a game whose resolution does not change anything: tried once, back, never again
            s = new Sim(seed); s.gpuMs = 24; s.resWorks = false; p = new AdjustPlan(AdjustPlan.SMOOTH); run(p, s, 30, null);
            check(s.res == 0 && p.trials() == 1 && changes == 2 && p.say() == AdjustPlan.RES_NO, "no gain: back, seed " + seed);

            // the processor is the limit: the resolution is left alone
            s = new Sim(seed); s.cpuMs = 25; s.gpuMs = 7; p = new AdjustPlan(AdjustPlan.BALANCED); run(p, s, 20, null);
            check(s.res == 0 && changes == 0 && p.say() == AdjustPlan.CPU_LIMIT, "CPU-bound, seed " + seed);
            p = new AdjustPlan(AdjustPlan.COOL); run(p, s, 20, null);
            check(s.res == 0 && (s.cap30 ? s.fps() == 30 : changes == 2), "CPU-bound, cooler: a steady 30, or as it was");
            if (!s.cap30) missed++;

            // room: the GPU clock floor off, the same frame rate, less power
            s = new Sim(seed); s.gpuMs = 6; double w = s.power(); p = new AdjustPlan(AdjustPlan.BALANCED); run(p, s, 20, null);
            check(s.floorOff && s.res == 0 && !s.cap30 && s.fps() == 60 && s.power() < w, "room, seed " + seed);
            // ... with slower moments: back. No watts and no clock: not proven, back
            s = new Sim(seed); s.gpuMs = 6; s.floorHurts = true; p = new AdjustPlan(AdjustPlan.BALANCED); run(p, s, 20, null);
            check(!s.floorOff && p.blocked(1), "worse slow moments: back");
            s = new Sim(seed); s.gpuMs = 6; s.watts = s.mhz = false; p = new AdjustPlan(AdjustPlan.BALANCED); run(p, s, 20, null);
            check(!s.floorOff && changes == 2, "no proof: back");
            // ... good in its test, slower moments later: back at the first such window
            s = new Sim(seed); s.gpuMs = 6; p = new AdjustPlan(AdjustPlan.SMOOTH); run(p, s, 20, (x, t) -> x.floorHurts = t >= 900_000);
            check(!s.floorOff && lastChange == 900_000 && p.say() == AdjustPlan.SLOWER, "the first worse window takes it back: " + lastChange);

            // ... and a game that becomes heavy gets the clock back before anything else, also where the slow moments are not known
            s = new Sim(seed); s.gpuMs = 6; s.lows = false; p = new AdjustPlan(AdjustPlan.BALANCED); run(p, s, 15.2, (x, t) -> { if (t >= 900_000) x.gpuMs = 24; });
            check(!s.floorOff && s.res == 0 && lastChange == 900_000, "heavy: the clock first: " + lastChange);
            // 30 fps held in its test and not later: back
            s = new Sim(seed); s.cpuMs = 25; s.gpuMs = 7; s.watts = false; p = new AdjustPlan(AdjustPlan.COOL); run(p, s, 20, (x, t) -> { if (t >= 900_000) x.cpuMs = 38; });
            check(!s.cap30 && p.blocked(2) && lastChange >= 900_000 && lastChange <= 930_000, "30 no longer held: back: " + lastChange);
            // loading screens, and scenes never twice alike, are not measured
            s = new Sim(seed); s.gpuMs = 12; p = new AdjustPlan(AdjustPlan.BALANCED); run(p, s, 30, (x, t) -> { boolean load = t % 180_000 >= 140_000; x.gpuMs = load ? 1 : 12; x.draws = load ? 40 : 1000; });
            check(changes == 0, "a loading screen is not room");
            s = new Sim(seed); s.gpuMs = 24; p = new AdjustPlan(AdjustPlan.BALANCED); run(p, s, 30, (x, t) -> x.draws = t / 5_000 % 2 == 0 ? 1000 : 1700);
            check(changes == 0, "no two scenes alike");

            // 30 fps that the phone cannot hold once it is asked for (Mario Kart World on the Fold 6): back
            s = new Sim(seed); s.cpuMs = 20; s.gpuMs = 7; s.capSlows = true; p = new AdjustPlan(AdjustPlan.COOL); run(p, s, 25, null);
            check(!s.cap30 && p.blocked(2) && changes == 2, "30 not held: back, seed " + seed);

            // heating: not slower in the end than the same phone without it, and few changes
            for (int goal = 0; goal < 3; goal++) {
                s = new Sim(seed); s.heats = true; s.gpuMs = 15; s.cpuMs = 11; s.heat = 0.4; Sim free = new Sim(seed); free.heats = true; free.gpuMs = 15; free.cpuMs = 11; free.heat = 0.4;
                for (long t = 0; t < 60 * 60_000; t += 5_000) free.live(5_000);
                p = new AdjustPlan(goal); run(p, s, 60, null);
                if (goal == AdjustPlan.COOL) {   // with the charger in there are no watts: the heat and the GPU's work decide, and it still cools
                    Sim c = new Sim(seed); c.heats = true; c.gpuMs = 15; c.cpuMs = 11; c.heat = 0.4; c.watts = false;
                    AdjustPlan cool = new AdjustPlan(goal); run(cool, c, 60, null);
                    if (c.cap30 || c.floorOff || c.res > 0) plugged++;
                    check(c.heat <= free.heat + 0.02 && changes <= 12, "charging, cooler: " + changes + " changes, heat " + c.heat + " / " + free.heat);
                    c = new Sim(seed); c.heats = true; c.gpuMs = 15; c.cpuMs = 11; c.heat = 0.4; cool = new AdjustPlan(goal);
                    run(cool, c, 60, (x, t) -> x.watts = t / 7_000 % 9 != 0);   // the charger in and out, also in the middle of a test
                    check(c.heat <= free.heat + 0.02 && changes <= 12, "the charger in and out: " + changes + " changes, heat " + c.heat);
                }
                check(s.cap30 || s.fps() >= free.fps() * 0.97, "heating, goal " + goal + ": " + s.fps() + " against " + free.fps());
                if (s.cap30 || s.floorOff || s.res > 0) { helped[goal]++; }
                check((s.heat <= free.heat + 0.02 || goal != AdjustPlan.COOL && s.fps() > 1.1 * free.fps()) && changes <= 12, "heating, goal " + goal + ": " + changes + " changes, heat " + s.heat + " / " + free.heat);
            }

            // light and heavy scenes in turns of 20 s to 90 s, with noisy readings: no back and forth, and no worse than the start in either scene
            for (int goal = 0; goal < 3; goal++) {
                s = new Sim(seed); s.noise = 0.03; long turn = 20_000 + (seed % 8) * 10_000;
                Scene two = (x, t) -> { boolean heavy = t / turn % 2 == 1; x.gpuMs = heavy ? 23 : 8; x.draws = heavy ? 2200 : 1000; };
                p = new AdjustPlan(goal); run(p, s, 60, two);
                check(changes <= 11, "in turns, goal " + goal + ", seed " + seed + ": " + changes + " changes");
                s.gpuMs = 23; double on = s.fps(); boolean c = s.cap30; s.res = 0; s.floorOff = s.cap30 = false; check(c || on >= s.fps() * 0.99, "in turns: not slower");
            }

            // ... and where the resolution does nothing, a light scene during B is not taken for a gain
            s = new Sim(seed); s.resWorks = false; long turn = 20_000 + (seed % 8) * 10_000;
            p = new AdjustPlan(AdjustPlan.SMOOTH); run(p, s, 60, (x, t) -> { boolean heavy = t / turn % 2 == 1; x.gpuMs = heavy ? 23 : 18; x.draws = heavy ? 2200 : 1500; });
            check(s.res == 0, "a scene change taken for a gain, seed " + seed);
            // ... and a test that never sees the same scene again is given up, twice at most
            s = new Sim(seed); s.gpuMs = 24; p = new AdjustPlan(AdjustPlan.BALANCED); run(p, s, 40, (x, t) -> x.draws = x.res > 0 ? 3000 : 1000);
            check(s.res == 0 && p.trials() == 2 && changes == 4 && p.say() == AdjustPlan.UNSURE, "given up: " + p.trials());

            // very noisy readings (8 %): a resolution that does nothing is almost never kept
            s = new Sim(seed); s.noise = 0.08; s.gpuMs = 24; s.resWorks = false; p = new AdjustPlan(AdjustPlan.SMOOTH); run(p, s, 40, null);
            if (s.res != 0) falseKeeps++;
            check(changes <= 9, "noisy: " + changes + " changes");

            // a phone that reports nothing
            s = new Sim(seed); s.silent = true; for (int goal = 0; goal < 3; goal++) { p = new AdjustPlan(goal); run(p, s, 30, null); check(changes == 0 && p.say() == 0, "nothing read, nothing done"); }
        }
        for (int g = 0; g < 3; g++) check(helped[g] >= 285, "heating, goal " + g + ": something good was found in " + helped[g] + " of 300");
        check(plugged >= 285, "charging, cooler: something good was found in " + plugged + " of 300");
        check(missed <= 9, "a real saving not seen in " + missed + " of 300");   // (the watts' noise, 3 %, against a saving of 12 %)
        check(falseKeeps <= 6, "kept without a gain in " + falseKeeps + " of 300 noisy runs");

        // a pause or a movie in the middle of a test: back at once on return, nothing kept; the player's own pick ends it
        Sim s = new Sim(7); s.gpuMs = 24; AdjustPlan p = new AdjustPlan(1); AdjustPlan.In in = new AdjustPlan.In(); long t = 0; int r = 0;
        while (r == 0 && t < 600_000) { s.read(in); r = p.tick(t += 5_000, in); }
        check(r == 1 && p.trying(), "a test began"); s.apply(r);
        in.playing = false; check(p.tick(t += 60_000, in) == 0, "paused"); s.read(in);
        check(p.tick(t += 5_000, in) == -1 && !p.trying() && p.held(0) == 0, "back after the pause"); s.apply(-1);
        for (int i = 0; i < 5; i++) { s.read(in); check(p.tick(t += 5_000, in) == 0, "rest after a pause"); }
        for (r = 0; r == 0 && t < 2_000_000; ) { s.read(in); r = p.tick(t += 5_000, in); }
        check(r == 1, "tried again"); p.userTook(0);
        for (int i = 0; i < 200; i++) { s.read(in); check(p.tick(t += 5_000, in) == 0 && p.held(0) == 0, "the player's pick stays"); }
        // a change that could not be made; one that could not be taken back is asked again
        p = new AdjustPlan(1); t = 0; for (r = 0; r == 0; ) { s.read(in); r = p.tick(t += 5_000, in); }
        p.failed(t, r); check(p.held(0) == 0 && !p.trying(), "not made");
        p = new AdjustPlan(1); t = 0; for (r = 0; r == 0; ) { s.read(in); r = p.tick(t += 5_000, in); }
        for (r = 0; r == 0; ) { s.read(in); r = p.tick(t += 5_000, in); } check(r == -1, "the second A");
        p.failed(t, r); check(p.held(0) == 1, "still lowered");
        for (int i = 0; i < 5; i++) check(p.tick(t += 5_000, in) == 0, "not asked at every reading");
        check(p.tick(t += 5_000, in) == -1 && p.held(0) == 0, "asked again after 30 s");
        // closed by itself soon after a change: not in this run, twice: not again
        p = new AdjustPlan(1); p.closedAfter(0); check(!p.blocked(0) && p.say() == AdjustPlan.CLOSED, "once");
        for (t = 0; t < 900_000; t += 5_000) { s.read(in); check(p.tick(t, in) == 0, "not in this run"); }
        AdjustPlan q = new AdjustPlan(1); q.load(p.save("k"), "k"); check(!q.blocked(0), "the next run may"); q.closedAfter(0); check(q.blocked(0), "twice");
        // which ends speak against the change: crash, native crash, hang, failed start, an exit with an error, another signal, not known
        for (int[] e : new int[][] {{4, 0}, {5, 11}, {6, 0}, {7, 0}, {1, 1}, {2, 11}, {0, 0}}) check(AdjustPlan.blames(e[0], e[1]), "blamed " + e[0]);
        // and not: a normal exit, SIGKILL, little memory, permissions, too much use, the player's own (10, 11), the system's others
        for (int[] e : new int[][] {{1, 0}, {2, 9}, {3, 0}, {8, 0}, {9, 0}, {10, 0}, {11, 0}, {12, 0}, {13, 0}, {14, 0}, {15, 0}, {16, 0}}) check(!AdjustPlan.blames(e[0], e[1]), "not blamed " + e[0]);
        // the GPU clock floor off: back at the first window whose slow moments are worse, though the average is the same
        for (int goal = 0; goal < 3; goal++) {
            s = new Sim(5); s.gpuMs = 6; in = new AdjustPlan.In(); p = new AdjustPlan(goal); t = 0;
            for (r = 0; r == 0 && t < 900_000; ) { s.read(in); r = p.tick(t += 5_000, in); }
            check(r == 2 && p.trying(), "the floor's test began"); s.apply(r);
            long began = t;
            for (r = 0; r == 0 && t < began + 60_000; ) { s.read(in); in.low = 0.5 * in.fps; r = p.tick(t += 5_000, in); }
            check(r == -2 && t - began <= 15_000 && !p.trying() && p.held(1) == 0 && p.blocked(1), "the floor is back after one worse window, goal " + goal);
        }
        // off: everything back
        s = new Sim(3); s.gpuMs = 34; p = new AdjustPlan(0); run(p, s, 25, null); int[] out = new int[3];
        check(p.holdsAny() && p.undoAll(out) == 1 && out[0] == 0 && !p.holdsAny(), "all back");
        System.out.println("ok " + checks + " checks, " + falseKeeps + " of 300 very noisy runs kept a change that did nothing, " + missed + " of 300 missed a real saving");
    }
    private static int falseKeeps, missed, plugged; private static final int[] helped = new int[3];
}
