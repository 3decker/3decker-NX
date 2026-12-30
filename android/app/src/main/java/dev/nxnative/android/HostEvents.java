package dev.nxnative.android;

import java.lang.ref.WeakReference;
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
    /** The screen the running game belongs to now, and the window it draws in (weak: a screen that is gone is not kept) */
    private WeakReference<Object> screen = new WeakReference<>(null), window = new WeakReference<>(null);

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

    // ---- Two screens at once. A return in under a second or so (the app's icon) makes a new screen of the game while the old one is still going: Android gives the old one its
    // onStop, its surface's end and the loss of the audio focus after the new one started. Passed on, they stopped the game under the new screen with nothing left to
    // start it again, and took its picture and its sound: black and silent, and the tap on Paused did nothing. Only the newest screen speaks for the game ----

    /** This screen has the running game from now on */
    synchronized void own(Object s) { if (screen.get() != s) { screen = new WeakReference<>(s); passed = false; } }

    /** Whether s speaks for the game: no newer screen took it over */
    synchronized boolean owns(Object s) { Object o = screen.get(); return o == null || o == s; }

    private boolean passed;   // an older screen's onStop came while this one had the game: not told to the host

    /** A screen's onStop: whether it is for the host. One of an older screen is remembered: the newer one may go before it ever started (gone) */
    synchronized boolean stops(Object s) { boolean mine = owns(s); passed = !mine; return mine; }

    /**
     * A screen's onDestroy: it has the game no more, so what an older screen still sends counts again. True when an older screen's onStop was passed over and this one, made
     * and ended without an onStart (so with no onStop of its own), leaves nobody in front: the host has to be told, or the game ran on in the background
     */
    synchronized boolean gone(Object s) {
        if (screen.get() != s) return false;
        screen = new WeakReference<>(null);
        boolean p = passed; passed = false;
        return p;
    }

    /** Whether a screen's event is for the host: one that starts or resumes has the game; an onPause or onStop of a screen that another one replaced is over already */
    boolean takes(Object s, int event) {
        if (event == 2 || event == 3) own(s);
        return event > 1 || owns(s);
    }

    /** An event of this screen, when it is for the host */
    void lifecycle(Object s, int event) { if (takes(s, event)) lifecycle(event); }

    /** This window came: the game draws in it */
    synchronized void windowCame(Object w) { window = new WeakReference<>(w); }

    /** This window goes: the newer one the game keeps, null when there is none */
    synchronized Object windowWent(Object w) {
        Object o = window.get();
        if (o != null && o != w) return o;
        window = new WeakReference<>(null);
        return null;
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
