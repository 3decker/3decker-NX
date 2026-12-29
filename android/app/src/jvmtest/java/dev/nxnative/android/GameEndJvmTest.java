package dev.nxnative.android;

/**
 * GameEnd (dm/tools/tests/test_android_game_end.py). A game started from the library stays in front (an AYN Thor's log: Home put itself over Xenoblade Chronicles 3 9 ms after its
 * start, and no picture came), and Home still learns that a game on a TV ended (report 1151)
 */
public final class GameEndJvmTest {
    private static final long PRESSED = 1798485928313L;         // the start in that log
    private static final long RUN_BEFORE = PRESSED - 95_000;    // the record the run before it left
    private static final long BEGAN = PRESSED + 412;            // the started game's own record

    private static void check(boolean ok, String what) { if (!ok) throw new AssertionError(what); }

    private static GameEnd started() {
        GameEnd g = new GameEnd();
        g.starting(PRESSED);
        return g;
    }

    public static void main(String[] args) {
        GameEnd g = started();
        check(!g.look(false, RUN_BEFORE, "stopped"), "no process yet, and the record is the run before's: the game is on its way");
        check(!g.look(false, RUN_BEFORE, "running"), "the same after a run that Android ended, whose record still says running");
        check(!g.look(false, -1, null), "no process yet and no record");
        check(!g.look(true, BEGAN, "running"), "it runs");
        check(g.look(false, -1, null), "it ran and its process is gone: it ended");
        check(!g.look(false, -1, null), "told once");

        g = started();
        check(g.waiting(), "its run is not on record yet");
        check(g.look(false, BEGAN, "stopped"), "it began and ended while the game covered Home, with no look in between");
        check(!g.look(false, BEGAN, "stopped") && !g.waiting(), "told once");

        g = started();
        g.look(true, BEGAN, "running");
        g.starting(PRESSED + 60_000);
        check(!g.look(false, BEGAN, "stopped"), "the game started next (Restart, a collection's next program) is not the one that ended");

        g = started();
        check(!g.look(true, RUN_BEFORE, "stopped"), "the process of the run before is on its way out");
        check(!g.look(false, RUN_BEFORE, "stopped"), "that process is gone, and the started game's is not there yet");
        check(!g.look(true, BEGAN, "running") && g.look(false, -1, null), "then the started game runs and ends");

        g = started();
        check(!g.look(true, RUN_BEFORE, "running"), "a game runs on the TV and keeps running: it took this start (singleTask)");
        check(g.look(false, -1, null), "that game ended");

        g = started();
        for (int i = 1; i < GameEnd.NONE; i++) check(!g.look(false, RUN_BEFORE, "stopped"), "still on its way at look " + i);
        check(g.look(false, RUN_BEFORE, "stopped"), "no process for that long: the start came to nothing, and Home takes the controller back");
        check(!g.look(false, RUN_BEFORE, "stopped") && !g.waiting(), "told once");

        g = started();
        for (int i = 1; i < GameEnd.NONE; i++) g.look(false, RUN_BEFORE, "stopped");
        g.look(true, RUN_BEFORE, "stopped");
        check(!g.look(false, RUN_BEFORE, "stopped"), "a process seen in between starts the count again");
        g.starting(PRESSED + 1);
        for (int i = 1; i < GameEnd.NONE; i++) check(!g.look(false, RUN_BEFORE, "stopped"), "and so does another start");

        g = started();
        check(!g.look(true, PRESSED - 3_600_000, "running") && g.look(false, -1, null), "the clock went back an hour during the start: the game counts all the same");

        g = new GameEnd();
        check(!g.look(false, RUN_BEFORE, "stopped"), "nothing was started: an old record ends nothing");
        g.look(true, -1, null);
        check(g.look(false, -1, null), "a game started elsewhere (a shortcut) that a look found ended");

        System.out.println("ok");
    }
}
