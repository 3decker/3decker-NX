package dev.nxnative.android;
// 3DECKER-NX: AdjustRun against a phone whose other helpers (Heat guard, "When the phone gets hot", Smart performance) hold the scale down, a goal changed while the game runs, changes that
// cannot be sent, and the mark. Run by dm/tools/tests/test_android_autoadjust.py

import java.util.ArrayList;
import java.util.List;

public final class AdjustRunJvmTest {
    private static int checks;
    private static void check(boolean ok, String what) { checks++; if (!ok) throw new AssertionError(what); }

    /** A game limited by the GPU at 1x: 30 ms at 4 quarters, as many as the pixels */
    private static final class Phone implements AdjustRun.Side {
        static final int[] Q = {2, 3, 4, 5, 6, 8};
        int live, guardFrom, sentWhileHeld, marks, closed = -1; boolean other, marked, resWorks = true, floorWorks = true, floorOff, capOn, room, slow, capWorks = true;
        String stored; final List<String> log = new ArrayList<>(); final List<Integer> sizes = new ArrayList<>();
        Phone(int q) { live = q; }
        static int at(int q) { for (int i = 0; i < Q.length; i++) if (Q[i] == q) return i; throw new AssertionError("a scale of no kind: " + q); }
        /** A helper takes n steps / gives all back to where it began */
        void guard(int n) { guardFrom = live; live = Q[Math.max(0, at(live) - n)]; }
        void guardBack() { live = guardFrom; guardFrom = 0; }
        @Override public boolean holds() { return guardFrom != 0 || other; }
        @Override public String[] found(int goal) { return new String[] {stored, "k" + goal}; }
        @Override public void keep(String line) { stored = line; }
        @Override public int closedBy() { int k = closed; closed = -1; return k; }
        @Override public boolean mark(int k) { marks++; marked = true; return true; }
        @Override public void unmark() { marked = false; }
        @Override public void read(AdjustPlan.In in, long t) {
            double ms = room ? 6 : 30.0 * live * live / 16, f = Math.min(capOn ? 30 : 60, 1000 / ms);
            in.fresh = t % 5_000 == 0; in.still = true; in.fps = f; in.low = 0.85 * f; in.period = 1000 / 60.0; in.gpu50 = ms; in.gpu90 = 1.05 * ms; in.draws = 1000; in.mhz = floorOff ? 300 : 900;
            in.can[0] = live > 2; in.can[1] = !floorOff; in.can[2] = !capOn && !slow;
        }
        @Override public int below(int q) { int i = at(q); return i > 0 ? Q[i - 1] : 0; }
        @Override public boolean res(int q) { at(q); if (!resWorks) return false; if (holds()) sentWhileHeld++; live = q; sizes.add(q); return true; }
        @Override public boolean floor(boolean off) { if (!floorWorks) return false; floorOff = off; return true; }
        @Override public boolean cap(boolean on) { if (!capWorks) return false; capOn = on; return true; }
        @Override public boolean speedKept() { return !slow; }
        @Override public void made(AdjustPlan p, int k, boolean down, boolean test) { log.add((down ? "down " : "up ") + k); }
        @Override public void back(int k) { log.add("back " + k); }
        @Override public void failed(int k, boolean down) { log.add("failed " + k); }
        @Override public void closedBefore(AdjustPlan p, int k) { log.add("closed " + k); }
        int count(String s) { int n = 0; for (String l : log) if (l.equals(s)) n++; return n; }
    }
    private static long t;
    private static void play(AdjustRun r, int goal, long ms) { for (long end = t + ms; t < end; ) r.step(t += 2_500, goal, true); }
    private static void until(AdjustRun r, int goal, Phone p, String what) { long end = t + 900_000; while (!p.log.contains(what)) { check(t < end, "no \"" + what + "\" in " + p.log); r.step(t += 2_500, goal, true); } }

    public static void main(String[] a) {
        // turned on while the game runs and a helper holds the scale: nothing begins, and after it the player's 1x is what counts (each of the three is holds() here)
        for (int steps = 1; steps <= 2; steps++) {
            t = 1_000_000; Phone p = new Phone(4); AdjustRun r = new AdjustRun(p); r.start(t, -1, 4, true);
            play(r, -1, 60_000); p.guard(steps); int low = p.live;
            play(r, 1, 300_000);
            check(r.plan() == null && p.live == low && p.marks == 0, "nothing begins while a helper holds");
            p.guardBack(); until(r, 1, p, "down 0");
            check(p.live == 3, "the first test is one step from the player's scale, not " + p.live);
            r.step(t += 2_500, -1, true);
            check(p.live == 4 && p.count("back 0") == 1, "off: the player's scale");
        }
        // Smart performance gives back late (10 s): this one is turned on at once after it lowered
        { t = 1_000_000; Phone p = new Phone(5); AdjustRun r = new AdjustRun(p); r.start(t, -1, 5, true); p.guard(1);
          play(r, 0, 10_000); check(r.plan() == null, "waits for it"); p.guardBack(); until(r, 0, p, "down 0"); check(p.live == 4, "one step under 1.25x"); play(r, -1, 2_500); check(p.live == 5, "1.25x again"); }
        // a helper that holds no scale (40 fps) counts too
        { t = 1_000_000; Phone p = new Phone(4); AdjustRun r = new AdjustRun(p); r.start(t, 1, 4, true); p.other = true; play(r, 1, 400_000); check(p.log.isEmpty(), "nothing is tested meanwhile"); }
        // the goal changed while a helper holds and a step of ours is kept: nothing is sent over the helper's scale, then the player's, then a new plan from there
        { t = 1_000_000; Phone p = new Phone(4); AdjustRun r = new AdjustRun(p); r.start(t, 1, 4, true); until(r, 1, p, "down 0"); play(r, 1, 120_000);
          check(r.plan().held(0) == 1 && p.live == 3, "kept: " + p.log); p.guard(1); check(p.live == 2, "the helper lowers ours");
          play(r, 0, 60_000); check(p.sentWhileHeld == 0 && p.live == 2 && r.plan() == null && p.count("back 0") == 0, "waits, and does not say it is back");
          p.guardBack(); check(p.live == 3, "the helper gives back to ours"); r.step(t += 2_500, 0, true); check(p.live == 4 && p.count("back 0") == 1 && r.plan() != null, "then the player's");
          int n = p.count("down 0"); while (p.count("down 0") == n) r.step(t += 2_500, 0, true); check(p.live == 3, "the new goal begins at the player's scale"); }
        // off, and the change cannot be sent: not said to be back, tried every 30 s, said once
        { t = 1_000_000; Phone p = new Phone(4); AdjustRun r = new AdjustRun(p); r.start(t, 1, 4, true); until(r, 1, p, "down 0"); play(r, 1, 120_000); int m = p.marks; p.resWorks = false;
          play(r, -1, 120_000); check(p.count("back 0") == 0 && p.count("failed 0") == 1 && p.marks - m <= 5 && p.live == 3, "not given back, and said so once: " + p.log);
          p.resWorks = true; play(r, -1, 30_000); check(p.live == 4 && p.count("back 0") == 1, "given back once it can"); }
        // the same with another goal: its plan waits until the old one's change is back
        { t = 1_000_000; Phone p = new Phone(4); AdjustRun r = new AdjustRun(p); r.start(t, 1, 4, true); until(r, 1, p, "down 0"); play(r, 1, 120_000); p.resWorks = false; play(r, 0, 60_000);
          check(r.plan() == null, "nothing new before the way back"); p.resWorks = true; play(r, 0, 30_000); check(p.live == 4 && r.plan() != null, "then it begins"); }
        // the same inside a test
        { t = 1_000_000; Phone p = new Phone(4); AdjustRun r = new AdjustRun(p); r.start(t, 1, 4, true); until(r, 1, p, "down 0"); int m = p.marks; p.resWorks = false;
          play(r, 1, 240_000); check(p.count("failed 0") == 1 && p.marks - m <= 9 && p.live == 3, "a way back that cannot be sent: " + p.log + " " + (p.marks - m)); p.resWorks = true; play(r, 1, 30_000); check(p.live == 4, "back"); }
        // the player picks a scale while one of ours is still to be given back: theirs stays
        { t = 1_000_000; Phone p = new Phone(4); AdjustRun r = new AdjustRun(p); r.start(t, 1, 4, true); until(r, 1, p, "down 0"); p.resWorks = false; play(r, -1, 10_000); r.took(0); p.resWorks = true; p.live = 6;
          play(r, -1, 60_000); play(r, 1, 600_000); check(p.live == 6 && p.count("back 0") == 0, "the player's pick"); }
        // the GPU clock floor goes back even while a helper holds the scale
        { t = 1_000_000; Phone p = new Phone(4); p.room = true; AdjustRun r = new AdjustRun(p); r.start(t, 1, 4, true); until(r, 1, p, "down 1"); play(r, 1, 120_000); check(p.floorOff, "kept: " + p.log);
          p.guard(1); r.step(t += 2_500, -1, true); check(!p.floorOff && p.sentWhileHeld == 0, "at once"); }
        // 30 fps held and Full game speed turned off meanwhile: back at the next step, in a test or kept, and not tried again
        for (int kept = 0; kept < 2; kept++) {
            t = 1_000_000; Phone p = new Phone(4); AdjustRun r = new AdjustRun(p); r.start(t, 2, 4, true); until(r, 2, p, "down 2"); if (kept == 1) play(r, 2, 120_000);
            check(p.capOn, "30 fps: " + p.log); p.guard(1); p.slow = true; r.step(t += 2_500, 2, true);
            check(!p.capOn && r.plan().held(2) == 0 && p.count("back 2") == 1, "no slow motion: " + p.log); p.guardBack(); p.slow = false; int n = p.count("down 2"); play(r, 2, 600_000); check(!p.capOn && p.count("down 2") == n, "not again in this run");
        }
        // the game enters a local room: a 30 of ours goes back at once; a 30 of Fps30's (theirs at the start) that it takes off there is not put on again. Also after the room
        for (int whose = 0; whose < 2; whose++) {
            t = 1_000_000; Phone p = new Phone(4); AdjustRun r = new AdjustRun(p); if (whose == 1) { r.theirs[2] = true; p.capOn = true; } r.start(t, 2, 4, true); r.closeTheirs();
            if (whose == 0) until(r, 2, p, "down 2"); else play(r, 2, 300_000);
            check(p.capOn, "at 30"); p.slow = true; if (whose == 1) p.capOn = false; r.step(t += 2_500, 2, true); check(!p.capOn, "off in the room"); int n = p.count("down 2");
            play(r, 2, 600_000); p.slow = false; play(r, 2, 900_000); check(!p.capOn && p.count("down 2") == n, "not put back in this run, whose " + whose + ": " + p.log);
        }
        // the start: asked twice, lowered once; the mark stays two minutes; what the player had is what Off gives
        { t = 50_000_000; Phone p = new Phone(4); AdjustRun r = new AdjustRun(p); r.start(t, 1, 4, true); until(r, 1, p, "down 0"); play(r, 1, 120_000); String s = p.stored;
          Phone q = new Phone(4); q.stored = s; AdjustRun n = new AdjustRun(q); check(n.start(t, 1, 4, true) == 3 && n.start(t, 1, 4, true) == 3, "once"); q.live = 3; check(q.marked, "marked");
          play(n, 1, 100_000); check(q.marked, "still marked"); play(n, 1, 25_000); check(!q.marked, "two minutes"); n.step(t += 2_500, -1, true); check(q.live == 4, "the player's");
          Phone c = new Phone(4); c.stored = s; c.closed = 0; AdjustRun z = new AdjustRun(c); check(z.start(t, 1, 4, true) == 4 && c.count("closed 0") == 1, "closed after it: not in this run");
          Phone e = new Phone(4); e.stored = s; AdjustRun o = new AdjustRun(e); check(o.start(t, 1, 4, false) == 4, "the game's own scale"); play(o, 1, 600_000); check(e.sizes.isEmpty(), "left alone"); }
        System.out.println("ok " + checks + " checks");
    }
}
