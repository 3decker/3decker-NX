package dev.nxnative.android;

import java.util.ArrayList;
import java.util.List;
import java.util.Random;
import java.util.concurrent.CopyOnWriteArrayList;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.atomic.AtomicInteger;

/** HostEvents (dm/tools/tests/test_android_host_events.py): the events reach the host in the screen's order whatever that order is, the screen never waits past its limit, and what waits for them sees them done */
public final class HostEventsJvmTest {
    private static void check(boolean ok, String what) { if (!ok) throw new AssertionError(what); }
    private static void sleep(long ms) { try { Thread.sleep(ms); } catch (InterruptedException e) { throw new AssertionError(e); } }
    private static long ms(long since) { return (System.nanoTime() - since) / 1000000; }

    /** The orders Android and the player make: each screen goes on, is paused, stopped, started again, created again; Pause and the tap; a stop follows at any point */
    private static List<Integer> screen(Random r) {
        List<Integer> l = new ArrayList<>(List.of(2, 3));
        boolean paused = false;
        for (int i = r.nextInt(12); i > 0; i--) switch (r.nextInt(4)) {
            case 0: l.add(0); l.add(3); break;                                     // another window over it for a moment
            case 1: l.add(0); l.add(1); if (!paused && r.nextBoolean()) { l.add(4); paused = true; } l.add(2); l.add(3); break;   // away and back, with or without pause on return
            case 2: l.add(paused ? 5 : 4); paused = !paused; break;
            default: l.add(0); l.add(1); break;                                     // away; Android makes the next start of a new screen
        }
        l.add(0); l.add(1);
        return l;
    }

    // ---- Leaving and coming back faster than Android ends the screen that went: a new screen each time (the app's icon), the old one's end after the new one's start ----

    /** The host's own state, as nxhost_lifecycle, nxhost_audio_interrupt and nxhost_set_window keep it */
    private static final class Host {
        volatile boolean away, paused, resumed, silent; Object window;
        void event(int e) { switch (e) { case 0: resumed = false; break; case 1: away = true; break; case 2: away = false; break; case 3: resumed = true; break; case 4: paused = true; break; case 5: paused = false; break; default: } }
        boolean plays() { return !away && !paused; }
        @Override public String toString() { return (away ? "away " : "") + (paused ? "paused " : "") + (silent ? "silent " : "") + (window == null ? "no window" : "window"); }
    }

    /** GameActivity's calls (test_android_host_events.py holds the source to them); all: every screen's events reach the host, as before HostEvents knew the screens */
    private static final class Screen {
        final Host h; final HostEvents ev; final boolean all; final Object holder = new Object();
        boolean paused, stopped;
        static boolean inBackground;
        Screen(Host h, HostEvents ev, boolean all) {   // attach, onStart, onResume, surfaceCreated
            this.h = h; this.ev = ev; this.all = all;
            if (!all) ev.own(this);
            focus(false);
            check(ev.settle(5000), "settled");
            if (h.paused || inBackground) { paused = true; send(4); }
            inBackground = false;
            send(2); send(3);
            if (!all) ev.windowCame(holder);
            h.window = holder;
        }
        void send(int e) { if (all) ev.lifecycle(e); else ev.lifecycle(this, e); }
        void focus(boolean lost) { if (all || ev.owns(this)) ev.post(() -> h.silent = lost); }
        void pause() { send(0); }
        void tap() { if (paused) { paused = false; send(5); } }
        void windowGoes() { Object other = all ? null : ev.windowWent(holder); h.window = other; }
        void stop() { stopped = true; if (all || ev.stops(this)) { inBackground = true; send(1); check(ev.settle(5000), "onStop"); } }
    }

    /** A screen made over a running game and ended before its onStart (cleared by the next tap on the icon): no onStop of its own. late: the older screen's onStop comes after its end */
    private static void neverShown() {
        for (int c = 0; c < 3; c++) {
            Host h = new Host(); HostEvents ev = new HostEvents(h::event);
            Screen.inBackground = false;
            Screen now = new Screen(h, ev, false);
            Object made = new Object();
            now.pause(); ev.own(made);
            if (c == 0) now.stop();                                                  // the old screen's end first, passed over
            if (ev.gone(made)) ev.lifecycle(made, 1);
            if (c == 1) now.stop();                                                  // or after: it has the game again
            if (c == 2) ev.lifecycle(now, 3);                                        // or it never left: the game goes on
            check(ev.settle(5000), "settled");
            check(c == 2 ? h.plays() && h.resumed : h.away && !h.plays(), "case " + c + ": " + h);
        }
        // the newer screen's own onStop after the older one's: nothing is owed
        Host h = new Host(); HostEvents ev = new HostEvents(h::event);
        Screen a = new Screen(h, ev, false); a.pause(); Screen b = new Screen(h, ev, false); a.stop(); b.pause(); b.stop();
        check(!ev.gone(b) && ev.settle(5000) && h.away, "stopped once");
        check(!ev.gone(a), "an older screen's end");
    }

    private static void quickReturns() {
        // The phone's own order (5 returns about 0.3 s apart): the new screen starts, the old one loses the focus and its window, and its onStop comes last of all
        for (boolean all : new boolean[] {true, false}) {
            Host h = new Host(); HostEvents ev = new HostEvents(h::event);
            Screen.inBackground = false;
            Screen now = new Screen(h, ev, all), old = null;
            for (int i = 0; i < 5; i++) {
                now.pause();
                Screen went = old; old = now;
                now = new Screen(h, ev, all);
                old.focus(true); old.windowGoes();
                if (went != null) went.stop();
            }
            old.stop();
            now.tap();
            check(ev.settle(5000), "settled");
            if (all) check(!h.plays() && h.window == null && h.silent, "without the screens the game is black and silent, as seen: " + h);
            else check(h.plays() && h.resumed && h.window == now.holder && !h.silent, "the game goes on: " + h);
        }
        // Any pace and any lateness: what the player did last is what the host has
        Random r = new Random(33);
        for (int round = 0; round < 1000; round++) {
            Host h = new Host(); HostEvents ev = new HostEvents(h::event);
            Screen.inBackground = false;
            Screen now = new Screen(h, ev, false);
            List<Runnable> late = new ArrayList<>();   // what Android still owes the screens that went, each screen's in its order
            for (int i = r.nextInt(8); i > 0; i--) {
                Screen old = now;
                if (r.nextInt(4) == 0) { now.tap(); }
                if (r.nextInt(5) == 0 && !now.paused) { now.paused = true; now.send(4); }
                now.pause();
                late.add(() -> old.windowGoes()); late.add(old::stop);
                for (int k = r.nextInt(late.size() + 1); k > 0; k--) late.remove(0).run();
                now = new Screen(h, ev, false);
                old.focus(true);
                for (int k = r.nextInt(late.size() + 1); k > 0; k--) late.remove(0).run();
            }
            boolean leaves = r.nextBoolean(), taps = r.nextBoolean();
            if (taps) now.tap();
            boolean paused = now.paused;
            if (leaves) { now.pause(); late.add(now::windowGoes); late.add(now::stop); }
            for (Runnable x : late) x.run();
            check(ev.settle(5000), "settled");
            if (leaves) check(h.away && !h.resumed && h.window == null, "round " + round + ": left, so stopped: " + h);
            else check(h.paused == paused && h.plays() == !paused && h.resumed && h.window == now.holder && !h.silent, "round " + round + ": in front, paused as its screen says (" + paused + "): " + h);
        }
    }

    public static void main(String[] args) throws Exception {
        // every order arrives as it was sent, one at a time, with a host that takes its time; what follows a settle finds them all done
        Random r = new Random(207);
        for (int round = 0; round < 200; round++) {
            List<Integer> got = new CopyOnWriteArrayList<>();
            AtomicInteger in = new AtomicInteger(), most = new AtomicInteger();
            Random slow = new Random(round);
            HostEvents e = new HostEvents(ev -> {
                most.accumulateAndGet(in.incrementAndGet(), Math::max);
                if (slow.nextInt(8) == 0) sleep(2);
                got.add(ev);
                in.decrementAndGet();
            });
            List<Integer> sent = screen(r);
            boolean pause = false;
            for (int ev : sent) { e.lifecycle(ev); if (ev == 4 || ev == 5) pause = ev == 4; if (ev == 1) { check(e.settle(5000), "onStop"); check(got.get(got.size() - 1) == 1, "onStop comes back after the pause: " + got); } }
            check(e.settle(5000), "settled");
            check(got.equals(sent), sent + " arrived as " + got);
            check(most.get() == 1, "one at a time");
            check(e.pauseAsked() == pause, "the pause asked last");
        }
        // a host that hangs in the pause: the screen goes on at its limit, the later events wait their turn, and all of them come when it answers
        CountDownLatch gpu = new CountDownLatch(1);
        List<Integer> got = new CopyOnWriteArrayList<>();
        HostEvents e = new HostEvents(ev -> { if (ev == 1) try { gpu.await(); } catch (InterruptedException x) { return; } got.add(ev); });
        e.lifecycle(0); e.lifecycle(1);
        long t = System.nanoTime();
        check(!e.settle(200), "not done"); check(ms(t) >= 190 && ms(t) < 3000, "the limit");
        t = System.nanoTime(); e.lifecycle(2); e.lifecycle(3); e.lifecycle(4); check(ms(t) < 1000, "asking never waits");
        check(e.pauseAsked(), "known without the host"); check(got.equals(List.of(0)), "nothing goes past the pause: " + got);
        gpu.countDown();
        check(e.settle(5000) && got.equals(List.of(0, 1, 2, 3, 4)), "all of them, in order: " + got);
        // the audio focus keeps its place, a host without an entry point ends nothing, and a wait on the events' own thread does not lock it
        List<String> all = new CopyOnWriteArrayList<>();
        HostEvents h = new HostEvents(ev -> { if (ev == 0) throw new UnsatisfiedLinkError("old host"); all.add("" + ev); });
        h.lifecycle(0); h.post(() -> { all.add("audio"); check(h.settle(1), "own thread"); }); h.lifecycle(2);
        check(h.settle(5000) && all.equals(List.of("audio", "2")), "the focus in its place: " + all);
        check(HostEvents.STOP_MS + 2000 < 5000, "onStop and the window's end stay under Android's 5 s");
        quickReturns();
        neverShown();
        System.out.println("ok");
    }
}
