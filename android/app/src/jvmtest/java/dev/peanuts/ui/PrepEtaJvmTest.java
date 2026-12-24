package dev.peanuts.ui;

/** 3DECKER-NX: PrepEta (the time left on Preparing shaders) on the JVM, driven by dm/tools/tests/test_android_prep_eta.py. Prints "ok &lt;checks&gt;" or the first failed check */
public final class PrepEtaJvmTest {
    private static int n;
    private static void check(boolean ok, String what) { n++; if (!ok) { System.out.println("FAIL " + what); System.exit(1); } }

    public static void main(String[] a) {
        PrepEta e = new PrepEta();
        int m = 0; long t = 0;
        for (int i = 0; i < 190; i++, t += 150) check(e.minutes(t, i * 4, 97480) == -1, "nothing in the first 30 s");   // 4 programs every 150 ms: 26.7 a second
        for (int i = 190; i < 400; i++, t += 150) m = e.minutes(t, i * 4, 97480);
        check(m >= 59 && m <= 61, "97480 programs at 26.7 a second: about 60 minutes, got " + m);
        // the game paused for ten minutes with no readings: the gap does not count
        t += 600_000; int after = e.minutes(t, 400 * 4, 97480);
        check(Math.abs(after - m) <= 1, "a gap does not count: " + after);
        // the count stands still while the readings go on (preparing held in the background): at most a minute of it counts
        for (int i = 0; i < 4000; i++, t += 150) m = e.minutes(t, 1600, 97480);
        check(m < 130, "a standstill of ten minutes counts as one at most: " + m);
        check(e.minutes(t, 0, 500) == -1, "another list starts again");
        // the list's end moves while the count goes on (it ends at the shader cache's budget): the time left is still said
        PrepEta g = new PrepEta(); t = 0;
        for (int i = 0; i < 400; i++, t += 150) m = g.minutes(t, i * 6, i < 200 ? 129972 : 13600 + i);   // 40 a second
        check(m >= 4 && m <= 6, "about 5 minutes to the new end, got " + m);
        PrepEta f = new PrepEta(); t = 0;
        for (int i = 0; i < 400; i++, t += 150) m = f.minutes(t, 7, 100);
        check(m == -1, "nothing made: not known");
        System.out.println("ok " + n);
    }
}
