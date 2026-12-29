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
        System.out.println("ok");
    }
}
