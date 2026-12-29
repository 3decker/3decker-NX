package dev.nxnative.android;

import java.util.concurrent.CountDownLatch;
import java.util.concurrent.LinkedBlockingQueue;
import java.util.concurrent.TimeUnit;
import java.util.function.IntConsumer;

/**
 * The game screen's events to the host (Native.lifecycle 0 to 5, 7 and the audio focus), one after another on a thread of their own, in the order the screen had them.
 * The host's pause waits for the GPU with no limit (dm_gfx_suspend): on the main thread, a frame that took long or a GPU that hung froze the app as the player closed it
 * from the recent apps (after Alpine 2.0.901, GPL-3.0). Unlike there, onStop still waits, STOP_MS at most: Android may freeze or end the process once onStop is
 * over, and the pause, with what it saves, comes first. The game's own save does not depend on it: a commit runs to its end in the pause too, and one cut off by the
 * process's end is finished or left as the last whole one at the next start (plat_swap_recover, SaveStore.recover). No Android classes: HostEventsJvmTest runs it on the JVM.
 */
final class HostEvents {
    /** onStop's wait for the pause: under Android's limit for a screen that does not answer, with the window's end (nxhost_set_window, 2 s) after it */
    static final long STOP_MS = 2000;
    /** A step that needs the host where the screen left it (a stop, a save state, a screen created again) */
    static final long SETTLE_MS = 3000;

    private final IntConsumer host;
    private final LinkedBlockingQueue<Runnable> queue = new LinkedBlockingQueue<>();
    private final Thread thread;
    private volatile boolean paused;

    HostEvents(IntConsumer host) {
        this.host = host;
        thread = new Thread(this::run, "host-events");
        thread.setDaemon(true);
        thread.start();
    }

    private void run() {
        for (;;) {
            try { queue.take().run(); }
            catch (InterruptedException e) { return; }
            catch (LinkageError e) { /* a host without this entry point: nothing to tell it */ }
        }
    }

    /** An event of the screen: 0 onPause, 1 onStop, 2 onStart, 3 onResume, 4 pause, 5 continue, 7 the end's wait for the shader cache */
    void lifecycle(int event) {
        if (event == 4 || event == 5) paused = event == 4;
        post(() -> host.accept(event));
    }

    /** Another call to the host whose place among the events matters */
    void post(Runnable r) { queue.add(r); }

    /** Waits until the host has had every event so far, ms at most; false when it has not */
    boolean settle(long ms) {
        if (Thread.currentThread() == thread) return true;
        CountDownLatch done = new CountDownLatch(1);
        post(done::countDown);
        try { return done.await(ms, TimeUnit.MILLISECONDS); }
        catch (InterruptedException e) { Thread.currentThread().interrupt(); return false; }
    }

    /** What the screen asked for last: paused by the player or by the return, or not */
    boolean pauseAsked() { return paused; }
}
