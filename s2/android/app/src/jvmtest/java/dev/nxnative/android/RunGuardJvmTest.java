package dev.nxnative.android;

/** RunGuard on the JVM, driven by dm/tools/tests/test_android_gametask.py: prints "ok &lt;n&gt;" when every check holds, else the first failure (exit 1) */
public final class RunGuardJvmTest {
    private static int n;

    private static void check(boolean ok, String what) {
        if (!ok) { System.out.println("FAIL " + what); System.exit(1); }
        n++;
    }

    public static void main(String[] a) {
        check(!RunGuard.otherRunning(false, null, "0100000000010000"), "no host: a start");
        check(!RunGuard.otherRunning(false, "0100000000010000", "0100000000020000"), "a host that is not running: a start");
        check(!RunGuard.otherRunning(true, "0100000000010000", "0100000000010000"), "the same game: attach");
        check(RunGuard.otherRunning(true, "0100000000010000", "0100000000020000"), "another game while one runs: stop it first");
        check(RunGuard.otherRunning(true, "0100000000010000", null), "an intent without a title while one runs: the running game");
        check(!RunGuard.otherRunning(true, null, "0100000000020000"), "running but no title known: as before");
        check(RunGuard.endsProcess(true, false), "finished: the process ends");
        check(!RunGuard.endsProcess(true, true), "finished for a configuration change: recreated");
        check(!RunGuard.endsProcess(false, false), "destroyed, not finished (Don't keep activities): recreated, the game runs on");
        // another program of the game (Programs.ask)
        check(RunGuard.nextProgram(2, 0, false) == 2, "a collection's menu starts game 2");
        check(RunGuard.nextProgram(RunGuard.RESTART, 1, false) == 1, "a restart: the same program");
        check(RunGuard.nextProgram(RunGuard.ENDED, 2, true) == 0, "a game the menu started ended: the menu again");
        check(RunGuard.nextProgram(RunGuard.ENDED, 2, false) == -1 && RunGuard.nextProgram(RunGuard.ENDED, 0, true) == -1, "the player's own start, and the menu itself, just end");
        check(!RunGuard.memoryBack(-1, 4L << 30, 0, 2000), "the first look says nothing");
        check(!RunGuard.memoryBack(4L << 30, 6L << 30, 200, 2000) && RunGuard.memoryBack(6L << 30, (6L << 30) + 1024, 400, 2000), "memory still coming back, then all of it");
        check(RunGuard.memoryBack(4L << 30, 6L << 30, 2000, 2000), "waited long enough");
        System.out.println("ok " + n);
    }
}
