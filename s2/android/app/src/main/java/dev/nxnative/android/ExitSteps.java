package dev.nxnative.android;

import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.function.Consumer;

/**
 * The order in which a game's process ends, each step with a limit (ExitRequest gives the real steps; no Android classes: ExitStepsJvmTest runs it on the JVM):
 * the game is asked and writes its save, the shader cache's save is waited for, then the caller's end runs once on the main thread. The steps before the end run on
 * threads of their own, so one that never returns (a GPU that hangs while the game is resumed for its save) costs its limit and no more. When the main thread is stuck
 * too, so the end does not run or does not end the process, the last step ends it from here.
 */
final class ExitSteps {
    private final Consumer<Runnable> main;
    private final Runnable ask, save, kill;
    private final long askMs, saveMs, endMs, againMs;
    private Runnable end;      // the caller's end: the newest call's (Stop after a restart that waits: Stop)
    private boolean asked, skipped, ended;
    private long at;           // System.nanoTime() of the first call

    /** main runs a runnable on the main thread; ask and save block; kill ends the process when end did not within endMs; a second stop counts from againMs on */
    ExitSteps(Consumer<Runnable> main, Runnable ask, Runnable save, Runnable kill, long askMs, long saveMs, long endMs, long againMs) {
        this.main = main; this.ask = ask; this.save = save; this.kill = kill;
        this.askMs = askMs; this.saveMs = saveMs; this.endMs = endMs; this.againMs = againMs;
    }

    synchronized boolean asked() { return asked; }
    synchronized boolean busy() { return asked && !skipped && !ended; }
    /** The process ends some other way: nothing to ask. A stop after it ends at once */
    synchronized void skip() { asked = skipped = true; }

    /**
     * Runs the steps, then e. While they run, another call puts its own end in the place of the first one's, and from againMs after the first call on (not a double
     * tap) it ends at once. After the end ran, nothing. True when this call started the steps
     */
    boolean then(Runnable e) {
        synchronized (this) {
            if (ended) return false;
            end = e;
            if (asked) {
                if (!skipped && System.nanoTime() - at < againMs * 1000000L) return false;
            } else {
                asked = true;
                at = System.nanoTime();
                daemon(this::run, "exit-steps");
                return true;
            }
        }
        daemon(this::finish, "exit-now");
        return false;
    }

    private void run() {
        step(ask, askMs, "exit-request");
        if (busy()) step(save, saveMs, "exit-save");
        finish();
    }

    private void finish() {
        main.accept(this::end);
        try { Thread.sleep(endMs); } catch (InterruptedException e) { return; }
        kill.run();
    }

    private void end() {
        Runnable e;
        synchronized (this) {
            if (ended) return;
            ended = true;
            e = end;
        }
        e.run();
    }

    private static void step(Runnable r, long ms, String name) {
        CountDownLatch done = new CountDownLatch(1);
        daemon(() -> { try { r.run(); } finally { done.countDown(); } }, name);
        try { done.await(ms, TimeUnit.MILLISECONDS); } catch (InterruptedException ignored) { Thread.currentThread().interrupt(); }
    }

    private static void daemon(Runnable r, String name) {
        Thread t = new Thread(r, name);
        t.setDaemon(true);
        t.start();
    }
}
