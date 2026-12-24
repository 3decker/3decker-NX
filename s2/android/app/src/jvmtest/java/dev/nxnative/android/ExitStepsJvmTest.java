package dev.nxnative.android;

import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.function.BooleanSupplier;

/** ExitSteps (dm/tools/tests/test_android_exit_steps.py): the order, the limits, one end only, a second stop, a stuck main thread */
public final class ExitStepsJvmTest {
    private static final List<String> LOG = new CopyOnWriteArrayList<>();
    private static final CountDownLatch NEVER = new CountDownLatch(1);
    private static ExecutorService main;

    private static Runnable says(String s) { return () -> LOG.add(s); }
    private static void stuck() { try { NEVER.await(); } catch (InterruptedException e) { /* the test ends */ } }
    private static void check(boolean ok, String what) { if (!ok) throw new AssertionError(what + ": " + LOG); }
    private static void sleep(long ms) { try { Thread.sleep(ms); } catch (InterruptedException e) { throw new AssertionError(e); } }
    private static void until(BooleanSupplier b, String what) {
        for (int i = 0; i < 500 && !b.getAsBoolean(); i++) sleep(10);
        check(b.getAsBoolean(), what);
    }
    private static ExitSteps steps(Runnable ask, Runnable save, long askMs, long saveMs) {
        LOG.clear();
        main = Executors.newSingleThreadExecutor(r -> { Thread t = new Thread(r); t.setDaemon(true); return t; });
        return new ExitSteps(main::execute, ask, save, says("kill"), askMs, saveMs, 300, 200);
    }

    public static void main(String[] args) {
        // the game's save, the cache's save, the end, and the kill of a process the end left alive
        ExitSteps s = steps(() -> { sleep(100); LOG.add("ask"); }, says("save"), 5000, 5000);
        check(!s.asked() && !s.busy(), "idle");
        check(s.then(says("end")), "the first call starts");
        check(s.asked() && s.busy(), "waits");
        check(!s.then(says("end2")), "a double tap does not");
        check(!LOG.contains("end2"), "a double tap ends nothing");
        until(() -> LOG.contains("kill"), "ends");
        check(LOG.equals(List.of("ask", "save", "end2", "kill")), "the order, one end");
        check(!s.busy() && !s.then(says("late")), "over");
        sleep(100);
        check(!LOG.contains("late"), "no second end");

        // the host does not answer, nor does the cache's save: each costs its limit
        s = steps(ExitStepsJvmTest::stuck, ExitStepsJvmTest::stuck, 300, 200);
        s.then(says("end"));
        sleep(250);
        check(LOG.isEmpty(), "waits its limit");
        until(() -> LOG.contains("kill"), "ends without the host");
        check(LOG.equals(List.of("end", "kill")), "one end");

        // a second stop ends at once, and the steps that go on end nothing again
        CountDownLatch game = new CountDownLatch(1);
        s = steps(() -> { try { game.await(); } catch (InterruptedException e) { /* - */ } }, says("save"), 10000, 1000);
        s.then(says("restart"));
        sleep(300);
        s.then(says("stop"));
        until(() -> LOG.contains("stop"), "the second stop ends at once");
        game.countDown();
        until(() -> LOG.contains("kill"), "killed");
        sleep(100);
        check(!LOG.contains("restart") && !LOG.contains("save") && LOG.indexOf("stop") == LOG.lastIndexOf("stop"), "the newest end, once");

        // the main thread is stuck: the process still ends
        s = steps(says("ask"), says("save"), 1000, 1000);
        main.execute(ExitStepsJvmTest::stuck);
        s.then(says("end"));
        until(() -> LOG.contains("kill"), "killed with the main thread stuck");
        check(LOG.equals(List.of("ask", "save", "kill")), "no end ran");

        // the program switch: nothing is asked; a stop after it ends at once
        s = steps(says("ask"), says("save"), 1000, 1000);
        s.skip();
        check(s.asked() && !s.busy(), "skipped");
        s.then(says("end"));
        until(() -> LOG.contains("end"), "a stop after a switch");
        check(!LOG.contains("ask"), "nothing asked");
        System.out.println("ok");
    }
}
