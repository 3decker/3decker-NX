package dev.peanuts;

/** PagePace on the JVM (peanuts/tests/test_companion_screen.py). Prints "ok" or throws */
public final class PagePaceJvmTest {
    private static void check(boolean ok, String what) { if (!ok) throw new AssertionError(what); }

    /** How many looks fit in ten seconds when each takes workMs */
    private static int looks(boolean smooth, int workMs) {
        PagePace p = new PagePace(smooth);
        int n = 0;
        for (long now = 1000; now < 11_000; n++) {
            long next = p.next(now + workMs);
            check(next > now + workMs - 1, "in the future");
            now = Math.max(next, now + workMs);
        }
        return n;
    }

    public static void main(String[] args) {
        for (int work = 0; work <= 12; work += 3) {
            int a = looks(false, work), b = looks(true, work);
            check(a >= 298 && a <= 301, "30 a second with " + work + " ms of work: " + a);
            check(b >= 595 && b <= 602, "60 a second with " + work + " ms of work: " + b);
        }
        check(looks(false, 50) <= 200, "one that takes longer than its beat is not asked twice at once");
        PagePace p = new PagePace(false);
        p.next(1000);
        check(p.next(9000) >= 9033, "after a stop nothing is made up for");
        System.out.println("ok");
    }
}
