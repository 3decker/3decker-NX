package dev.nxnative.android;

import java.io.File;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;

/** 3DECKER-NX: what the panels say about heat (HeatState) and the surface sensor (SurfaceTemp), with the numbers of one evening on a Galaxy Z Fold6 */
final class HeatStateJvmTest {
    private static final float NAN = Float.NaN;
    private static int checks;
    private static void is(boolean ok, String what) { checks++; if (!ok) throw new AssertionError(what); }

    /** The same reading every 2 s for a while: the state at the end */
    private static int hold(HeatState s, long[] t, int seconds, float h, int status, float gpu, boolean fell, float cpu) {
        for (int i = 0; i < seconds; i += 2) { s.tick(t[0], h, status, gpu, fell, cpu); t[0] += 2000; }
        return s.state();
    }
    private static int only(float h, int status, float gpu, boolean fell, float cpu) { return hold(new HeatState(), new long[1], 60, h, status, gpu, fell, cpu); }

    /** Headroom as Android has it: 1 at the skin sensor's SEVERE threshold (45 there), 0 thirty degrees under it */
    private static float headroom(float skin) { return Math.max(0f, (skin - (45f - 30f)) / 30f); }

    private static void tonight() {
        is(Math.abs(headroom(42.9f) - 0.93f) < 0.001f && Math.abs(headroom(40) - 0.8333f) < 0.001f && Math.abs(headroom(42) - 0.9f) < 0.001f, "the phone's own thresholds");
        // cool: battery 33.3, sensor 36.7, skin 37.6
        is(only(headroom(37.6f), 0, 1f, false, 1f) == HeatState.FINE, "cool at full clocks");
        // in the race: battery 36.7, skin 42.9, the GPU held at 366 of 1000 MHz
        is(only(headroom(42.9f), 2, 0.366f, true, 1f) == HeatState.SLOWED, "slowed in the race");
        is(only(headroom(42.9f), -1, 0.366f, true, 1f) == HeatState.SLOWED, "without a status too");
        is(only(headroom(42.9f), 2, NAN, false, NAN) == HeatState.SLOWED, "by Android's status alone");
        String[] d = HeatState.detail(HeatState.SLOWED, 0, Math.round(100f * 366 / 1000), 366);
        is(d[0].equals("graphics at {}%") && d[1].equals("37"), "37 %");
        d = HeatState.detail(HeatState.SLOWED, 0, 0, 366);
        is(d[0].equals("graphics up to {} MHz") && d[1].equals("366"), "MHz where the highest clock is not known");
        is(HeatState.detail(HeatState.SLOWED, 0, 0, 0) == null, "no limit read: no number");
        is(HeatState.detail(HeatState.SLOWED, 0, 100, 1000) == null, "full clocks: no number");
        is(HeatState.detail(HeatState.FINE, 5, 37, 366) == null && HeatState.detail(HeatState.NONE, 5, 37, 366) == null, "only what matters");
    }

    private static void left() {
        is(HeatState.left(headroom(40), 0.9f) == 2, "40 of 42");
        is(HeatState.left(headroom(36.3f), 0.9f) == 6, "36.3 of 42");
        is(HeatState.left(headroom(42.9f), 0.9f) == 0, "reached");
        is(HeatState.left(NAN, 0.9f) == 0 && HeatState.left(0.8f, NAN) == 0 && HeatState.left(0f, 0.9f) == 0, "unknown (0 is a clamped value)");
        String[] d = HeatState.detail(HeatState.NEAR, 2, 90, 900);
        is(d[0].startsWith("{}") && d[1].equals("2"), "the degrees when near");
        is(HeatState.detail(HeatState.NEAR, 0, 90, 900) == null, "never a guess");
    }

    /** {seconds, headroom x 100, GPU limit of 1000 MHz}: Mario Kart World at 1080p, as in HeatPlanJvmTest */
    private static final int[][] MKW = {{5, 52, 1000}, {20, 62, 1000}, {25, 62, 903}, {70, 76, 903}, {90, 78, 834}, {100, 80, 720}, {110, 81, 578}, {120, 82, 422}, {170, 84, 366}, {380, 93, 366}, {1160, 100, 231}};
    private static void curve() {
        HeatState s = new HeatState();
        int changes = 0, was = HeatState.NONE;
        for (int t = 6; t <= 1200; t += 2) {
            int[] v = MKW[0];
            for (int[] r : MKW) if (r[0] <= t) v = r;
            int n = s.tick(t * 1000L, v[1] / 100f, t >= 320 ? 2 : t >= 160 ? 1 : 0, v[2] / 1000f, v[2] < 1000, NAN);
            if (n != was) { changes++; was = n; }
            if (t < 20) is(n == HeatState.FINE, "fine at first");
            if (t > 40) is(n == HeatState.SLOWED, "slowed from the first cut: " + t);
        }
        is(changes == 2, "two changes in twenty minutes: " + changes);
    }

    private static void steady() {
        HeatState s = new HeatState(); long[] t = {0};
        is(hold(s, t, 20, 0.70f, 0, 1f, false, 1f) == HeatState.FINE, "fine");
        is(s.tick(t[0], 0.82f, 0, 1f, false, 1f) == HeatState.FINE, "one high reading is not enough"); t[0] += 2000;
        is(hold(s, t, 10, 0.82f, 0, 1f, false, 1f) == HeatState.NEAR, "near");
        for (int i = 0; i < 60; i++) { s.tick(t[0], i % 2 == 0 ? 0.79f : 0.81f, 0, 1f, false, 1f); t[0] += 2000; is(s.state() == HeatState.NEAR, "no flicker round the mark"); }
        is(hold(s, t, 8, 0.70f, 0, 1f, false, 1f) == HeatState.NEAR && hold(s, t, 6, 0.70f, 0, 1f, false, 1f) == HeatState.FINE, "fine again after ten seconds");
        is(s.tick(t[0], 0.70f, 2, 1f, false, 1f) == HeatState.SLOWED, "Android's own word counts at once"); t[0] += 2000;
        is(s.tick(t[0], NAN, -1, NAN, false, NAN) == HeatState.SLOWED, "one missing reading keeps the state");
        is(hold(s, t, 40, NAN, -1, NAN, false, NAN) == HeatState.NONE, "none for half a minute: no state");
    }

    private static void phones() {
        is(only(NAN, -1, NAN, false, NAN) == HeatState.NONE, "no data: no state");
        is(only(NAN, 0, NAN, false, NAN) == HeatState.NONE, "status 0 alone may be a phone that says nothing");
        is(only(NAN, 0, NAN, false, 0.64f) == HeatState.NONE, "nor does a CPU limit make a state");
        is(only(0.4f, 0, 1f, false, 0.64f) == HeatState.FINE, "a cool handheld whose performance mode holds the CPU at 64 %");
        is(only(0.4f, 0, 0.5f, false, 1f) == HeatState.FINE, "a low GPU limit from the start on a cool phone: a mode");
        is(only(0.4f, 0, 0.5f, true, 1f) == HeatState.FINE, "a limit lowered on a cool phone: a mode picked while playing");
        is(only(NAN, 0, 670f / 905, false, 1f) == HeatState.NONE, "670 of 905 MHz and nothing else");
        is(only(NAN, 0, 1100f / 1200, true, 1f) != HeatState.NEAR, "1100 of 1200 MHz");
        is(only(0.85f, 1, 0.5f, false, 1f) == HeatState.SLOWED, "a run started hot, already held");
        is(only(0.85f, 0, NAN, false, NAN) == HeatState.NEAR, "a forecast near the limit, no clocks");
        is(HeatState.phrase(HeatState.NONE) == null && HeatState.word(HeatState.NONE) == null, "no state: no words");
    }

    private static void zone(File root, int i, String type, String mode, String temp) throws Exception {
        File z = new File(root, "thermal_zone" + i);
        if (!z.mkdirs()) throw new IllegalStateException(z.getPath());
        Files.write(new File(z, "type").toPath(), type.getBytes(StandardCharsets.US_ASCII));
        if (mode != null) Files.write(new File(z, "mode").toPath(), mode.getBytes(StandardCharsets.US_ASCII));
        Files.write(new File(z, "temp").toPath(), temp.getBytes(StandardCharsets.US_ASCII));
    }

    private static void surface() throws Exception {
        is(SurfaceTemp.celsius("36700\n") == 37 && SurfaceTemp.celsius("42900") == 43 && SurfaceTemp.celsius("31") == 31, "rounded, thousandths or whole");
        is(SurfaceTemp.celsius("0") == SurfaceTemp.NONE && SurfaceTemp.celsius("-40000") == SurfaceTemp.NONE && SurfaceTemp.celsius("x") == SurfaceTemp.NONE && SurfaceTemp.celsius(null) == SurfaceTemp.NONE, "no reading");
        is(SurfaceTemp.rank("skin-therm\n") == 0 && SurfaceTemp.rank("skin-msm-therm") == 1 && SurfaceTemp.rank("skin-ap") == 2, "ranks");
        is(SurfaceTemp.rank("xo-therm") == -1 && SurfaceTemp.rank("quiet-therm") == -1 && SurfaceTemp.rank("sys-therm-0") == -1 && SurfaceTemp.rank("cpu-0-0-0") == -1 && SurfaceTemp.rank("battery") == -1 && SurfaceTemp.rank(null) == -1, "not the surface");
        is(SurfaceTemp.level(SurfaceTemp.NONE) == 0 && SurfaceTemp.level(36) == 0 && SurfaceTemp.level(43) == 1 && SurfaceTemp.level(45) == 2, "colour");
        File c = Files.createTempDirectory("surface").toFile();
        zone(c, 0, "cpu-1-0-0", null, "85000");
        zone(c, 1, "skin-therm", "disabled", "39000");
        zone(c, 2, "case-therm", null, "36700");
        zone(c, 3, "xo-therm", null, "36700");
        File best = SurfaceTemp.discover(c);
        is(best != null && best.getParentFile().getName().equals("thermal_zone2"), "the case, not the board nor a disabled one: " + best);
        is(SurfaceTemp.celsius(SurfaceTemp.read(best)) == 37, "36.7 reads 37");
        File none = Files.createTempDirectory("nosurface").toFile();
        zone(none, 0, "cpu-1-0-0", null, "85000");
        zone(none, 1, "xo-therm", null, "49700");
        is(SurfaceTemp.discover(none) == null, "no sensor: the battery then");
    }

    /** {SKIN, headroom now, xo-therm}, read together on a Galaxy Z Fold6: the first cool (the headroom from its thresholds), the rest in and just after a race (2026-12-30) */
    private static final float[][] FOLD = {{37.6f, 0.7533f, 36.7f}, {42f, 0.9f, 49.6f}, {42.8f, 0.9266666f, 49.1f}, {42.8f, 0.9266666f, 49.7f}, {42.8f, 0.9266666f, 47.2f}, {42.1f, 0.9033333f, 47.5f}};
    private static void skin() {
        float severe = SurfaceTemp.severe("SM-F956B", 0.9f);
        SurfaceTemp.Check board = new SurfaceTemp.Check(), real = new SurfaceTemp.Check(), quiet = new SurfaceTemp.Check();
        boolean shown = true;
        for (float[] r : FOLD) {
            is(SurfaceTemp.skin(r[1], severe) == Math.round(r[0]), "Android's own skin sensor: " + r[0]);
            shown = board.ok(Math.round(r[2]), r[1]);
            is(real.ok(Math.round(r[0]), r[1]), "a zone that is the skin stays");
            is(quiet.ok(Math.round(r[0]) - 2, r[1]), "a steady difference is not told apart: the zone's maker calls it the skin");
        }
        is(!shown && !board.ok(37, 0.7533f), "a zone that leaves the headroom behind goes, and does not come back when it cools");
        is(new SurfaceTemp.Check().ok(40, NAN), "no headroom: nothing to hold against it");
        is(Float.isNaN(SurfaceTemp.severe("SM-S928B", 0.9f)) && Float.isNaN(SurfaceTemp.severe(null, 0.9f)), "another model: not known");
        is(Float.isNaN(SurfaceTemp.severe("SM-F956B", 0.8667f)) && Float.isNaN(SurfaceTemp.severe("SM-F956B", NAN)), "other thresholds than those read, or none: not known");
        is(SurfaceTemp.skin(NAN, 45f) == SurfaceTemp.NONE && SurfaceTemp.skin(0f, 45f) == SurfaceTemp.NONE && SurfaceTemp.skin(0.9f, NAN) == SurfaceTemp.NONE, "never a guess");
    }

    public static void main(String[] a) throws Exception {
        tonight(); left(); curve(); steady(); phones(); surface(); skin();
        System.out.println("ok " + checks);
    }
}
