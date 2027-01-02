package dev.nxnative.android;

/**
 * 3DECKER-NX: AutoTunePolicy (AutoTune's ladder and timing) and BatteryPower (SessionStats' battery draw) on the JVM, driven by dm/tools/tests/test_android_autotune.py.
 * Prints "ok &lt;checks&gt;" and exits 0, or names the first failed check and exits 1.
 */
public final class AutoTuneJvmTest {
    private static int n;
    private static void check(boolean ok, String what) { n++; if (!ok) { System.out.println("FAIL " + what); System.exit(1); } }

    private static AutoTunePolicy.In in(float h, boolean fg, boolean floor, boolean resLower, boolean gpu, boolean heat, boolean cap40) {
        AutoTunePolicy.In i = new AutoTunePolicy.In();
        i.headroom30 = h; i.fgOn = fg; i.floorOn = floor; i.resCanLower = resLower; i.gpuBound = gpu; i.resAllowed = heat; i.cap40Can = cap40;
        return i;
    }

    public static void main(String[] a) {
        AutoTunePolicy p = new AutoTunePolicy();
        AutoTunePolicy.In hot = in(0.9f, true, true, true, true, false, true), cool = in(0.6f, true, true, true, true, false, true), mid = in(0.78f, true, true, true, true, false, true);
        // a step down needs 20 s hot (the readings every 10 s): 0, 10 nothing, 20 the first knob (frame generation)
        check(p.tick(0, hot) == 0 && p.tick(10_000, hot) == 0, "not before 20 s hot");
        check(p.tick(20_000, hot) == AutoTunePolicy.FG + 1 && p.depth() == 1, "20 s hot: frame generation off");
        // at most one change a minute: still hot at 40 s and 60 s, the next step only at 80 s
        check(p.tick(30_000, hot) == 0 && p.tick(40_000, hot) == 0 && p.tick(70_000, hot) == 0, "one change a minute");
        check(p.tick(80_000, hot) == AutoTunePolicy.FLOOR + 1, "then the GPU clock floor");
        // between the marks nothing moves, and the cool count starts again
        check(p.tick(90_000, mid) == 0 && p.tick(100_000, cool) == 0, "0.78: nothing");
        check(p.tick(150_000, cool) == 0, "cool 50 s: not yet");
        check(p.tick(160_000, cool) == -(AutoTunePolicy.FLOOR + 1) && p.depth() == 1, "cool 60 s: the last step back first (the floor)");
        check(p.tick(200_000, cool) == 0 && p.tick(220_000, cool) == -(AutoTunePolicy.FG + 1) && p.depth() == 0, "a minute later frame generation");
        check(p.tick(400_000, cool) == 0, "nothing held: nothing to give back");
        // a NaN reading stops the count
        p.reset();
        check(p.tick(0, hot) == 0 && p.tick(10_000, in(Float.NaN, true, true, true, true, false, true)) == 0 && p.tick(20_000, hot) == 0 && p.tick(30_000, hot) == 0, "NaN starts the count again");
        check(p.tick(40_000, hot) == AutoTunePolicy.FG + 1, "then 20 s hot again");
        // the ladder skips what does not apply: no frame generation, floor off already, the GPU not the limit and no Heat guard: the 40 fps cap
        AutoTunePolicy q = new AutoTunePolicy();
        check(q.nextDown(in(0.9f, false, false, true, false, false, true)) == AutoTunePolicy.CAP40, "skips to the cap");
        check(q.nextDown(in(0.9f, false, false, true, false, true, true)) == AutoTunePolicy.RES, "the Heat guard allows the resolution without the GPU reading");
        check(q.nextDown(in(0.9f, false, false, false, true, true, false)) == -1, "at 0.5x with no cap: nothing");
        AutoTunePolicy.In gpu = in(0.9f, false, false, true, true, false, false);
        long t = 0; int steps = 0;
        for (int i = 0; i < 40; i++, t += 10_000) { int r = q.tick(t, gpu); if (r == AutoTunePolicy.RES + 1) steps++; else check(r == 0, "only resolution steps"); }
        check(steps == AutoTunePolicy.RES_STEPS, "at most " + AutoTunePolicy.RES_STEPS + " resolution steps, got " + steps);
        int[] out = new int[8];
        check(q.popAll(out) == 2 && out[0] == AutoTunePolicy.RES && q.depth() == 0, "everything back when AutoTune is turned off");

        // a pause starts the counts again: one hot reading after it is not 20 s hot
        AutoTunePolicy u = new AutoTunePolicy();
        check(u.tick(0, hot) == 0, "hot once"); u.pause();
        check(u.tick(300_000, hot) == 0 && u.tick(310_000, hot) == 0 && u.tick(320_000, hot) == AutoTunePolicy.FG + 1, "20 s hot after the pause");
        // a step that could not be done is not held, one that could not be given back still is; both wait the minute
        u.failed(AutoTunePolicy.FG + 1);
        check(u.depth() == 0 && u.tick(340_000, hot) == 0 && u.tick(380_000, hot) == AutoTunePolicy.FG + 1 && u.holds(AutoTunePolicy.FG), "tried again a minute later");
        check(u.tick(390_000, cool) == 0 && u.tick(450_000, cool) == -(AutoTunePolicy.FG + 1), "given back");
        u.failed(-(AutoTunePolicy.FG + 1));
        check(u.depth() == 1 && u.holds(AutoTunePolicy.FG) && !u.holds(AutoTunePolicy.RES), "still held");

        // BatteryPower: Samsung's mA and the documented uA, voltage in mV (or uV)
        check(Math.abs(BatteryPower.watts(-1085, 3860) - 4.188) < 0.01, "Samsung mA: " + BatteryPower.watts(-1085, 3860));
        check(Math.abs(BatteryPower.watts(-1085000, 3860) - 4.188) < 0.01, "uA: " + BatteryPower.watts(-1085000, 3860));
        check(Math.abs(BatteryPower.watts(1085000, 3860000) - 4.188) < 0.01, "uV");
        check(Double.isNaN(BatteryPower.watts(Integer.MIN_VALUE, 3860)) && Double.isNaN(BatteryPower.watts(-1085, -1)) && Double.isNaN(BatteryPower.watts(-1085, 50)) && Double.isNaN(BatteryPower.watts(0, 3860)), "missing readings: NaN");
        check(Double.isNaN(BatteryPower.watts(-15000, 3860)), "15000 read as mA is 58 W: not plausible, NaN");
        BatteryPower.Sums s = new BatteryPower.Sums();
        check(Double.isNaN(s.meanW()) && Double.isNaN(s.maxW()) && Double.isNaN(s.maxC()), "no samples");
        s.add(-1_000_000, 4000, false, 350); s.add(-1_250_000, 4000, false, 360); s.add(-1_125_000, 4000, false, 340); s.add(2_000_000, 4000, true, 375);
        java.util.Map<String, String> m = new java.util.LinkedHashMap<>();
        s.put(m);
        check("4.50".equals(m.get("watts")) && "0.75".equals(m.get("wh10")) && "37.5".equals(m.get("batt_c")), "the game page's figures: mean without the charger, Wh per 10 min, hottest: " + m);
        System.out.println("ok " + n);
    }
}
