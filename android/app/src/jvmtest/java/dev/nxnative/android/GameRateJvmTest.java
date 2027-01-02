package dev.nxnative.android;

/** GameRate (the frame rate of another console's game from its count of pictures); prints "ok" */
public final class GameRateJvmTest {
    static void check(boolean c, String what) { if (!c) { System.err.println("FAIL: " + what); System.exit(1); } }

    /** The rate after secs of a game at fps, read twice a second, from count 1000 */
    static float run(GameRate r, double fps, double secs, long from, long base) {
        float f = 0;
        for (int i = 0; i * 0.5 <= secs; i++) f = r.sample(base + (long) Math.floor(fps * i * 0.5), from + i * 500L);
        return f;
    }

    public static void main(String[] a) {
        for (double fps : new double[] {60, 59.94, 50, 30, 25, 20, 12.5}) {
            float f = run(new GameRate(), fps, 10, 5000, 1000);
            check(Math.abs(f - fps) <= 0.51, fps + " read as " + f);
        }
        GameRate r = new GameRate();
        check(Float.isNaN(r.sample(-1, 0)) && Float.isNaN(r.sample(-1, 500)), "a core that cannot tell: no number");
        check(Float.isNaN(r.sample(0, 1000)), "nothing counted yet: no number, not a 0");
        check(r.sample(5, 1500) == 0f, "the first count: not yet");
        check(r.sample(35, 2000) == 60f, "the second");
        for (int i = 1; i <= 6; i++) r.sample(35, 2000 + i * 500L);
        check(r.sample(35, 5500) == 0f, "no new picture: none now");
        // a menu of three seconds does not make the game slow, told or not
        r = new GameRate();
        run(r, 30, 4, 0, 1000);
        check(r.sample(1120, 7000) == 0f, "after a gap it starts again");
        check(r.sample(1135, 7500) == 30f, "and the stop is not counted");
        r.clear();
        check(r.sample(1150, 8000) == 0f && r.sample(1165, 8500) == 30f, "clear");
        check(r.sample(3, 9000) == 0f, "a count that went back (another game's) starts again");
        check(r.sample(3, 9000) == 0f, "the same time twice");
        // fast forward is what the game really finished
        check(Math.abs(run(new GameRate(), 240, 5, 0, 1) - 240) < 0.6, "fast forward");
        System.out.println("ok");
    }
}
