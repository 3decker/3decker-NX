package dev.nxnative.android;
// 3DECKER-NX: new file. One run of a game under Automatic tuning, free of Android so AdjustRunJvmTest plays it: when a plan (AdjustPlan) may begin, the change of each answer, the mark
// before it, and the way back when it is turned off. AutoAdjust is the Side of a Switch 1 game.
// The resolution scale is always counted down from the player's own (base, given at the run's start), never from the scale of the moment: Heat guard, "When the phone gets hot" or Smart
// performance may hold that lower. While one of them holds something no plan begins, nothing is measured and no scale is sent.

final class AdjustRun {
    static final long MARK_MS = 120_000, AGAIN_MS = 30_000;

    interface Side {
        /** Another of the app's helpers has lowered something now */
        boolean holds();
        /** What was found for this game with this goal: {the line stored or null, the key it must have} */
        String[] found(int goal);
        void keep(String line);
        /** The knob whose mark the last run left, where its end speaks against it; -1: none. The mark is gone after */
        int closedBy();
        boolean mark(int k);
        void unmark();
        void read(AdjustPlan.In in, long t);
        /** The next scale down (quarters), 0 for none */
        int below(int q);
        boolean res(int q);
        boolean floor(boolean off);
        boolean cap(boolean on);
        /** 30 fps is still no slow motion here (the player can turn Full game speed off while the game runs) */
        boolean speedKept();
        /** A change was made: test, one of a test */
        void made(AdjustPlan p, int k, boolean down, boolean test);
        /** Turned off, another goal, or 30 fps no longer right: k is as the player has it */
        void back(int k);
        /** k could not be changed; down false: it is still lowered and is tried again */
        void failed(int k, boolean down);
        void closedBefore(AdjustPlan p, int k);
    }

    private final Side side;
    final boolean[] theirs = new boolean[AdjustPlan.N];   // set by the player or an env line in this run
    private final boolean[] owed = new boolean[AdjustPlan.N];   // turned off, and not given back yet
    private AdjustPlan plan;
    private String key;
    private int base;
    private long markAt, owedAt;
    private boolean looked, said;

    AdjustRun(Side side) { this.side = side; }

    AdjustPlan plan() { return plan; }

    /** The run starts with the player's own scale q (asked more than once in a start): the scale to start with, lower only where that was found good before */
    int start(long t, int goal, int q, boolean resFree) {
        base = q;
        if (goal < 0) return q;
        boolean first = plan == null;
        if (first) begin(goal);
        if (!resFree) { plan.close(AdjustPlan.RES); return q; }
        int n = first ? plan.startWith(AdjustPlan.RES) : plan.held(AdjustPlan.RES);
        if (first && n > 0 && !mark(t, AdjustPlan.RES)) { plan.close(AdjustPlan.RES); return q; }
        return down(n);
    }
    private int down(int steps) { int q = base; for (; steps > 0; steps--) { int l = side.below(q); if (l == 0) break; q = l; } return q; }

    private void begin(int goal) {
        String[] f = side.found(goal);
        key = f[1];
        plan = new AdjustPlan(goal);
        plan.load(f[0], key);
        if (!looked) {
            looked = true;
            int k = side.closedBy();
            if (k >= 0) { plan.closedAfter(k); side.closedBefore(plan, k); }
        }
        closeTheirs();
        keep();
    }
    /** What theirs says is left alone in this run */
    void closeTheirs() {
        for (int k = 0; plan != null && k < AdjustPlan.N; k++) if (theirs[k] || k == AdjustPlan.RES && base == 0) plan.close(k);
    }
    /** The player picked k while the game runs: theirs is what counts now */
    void took(int k) { theirs[k] = true; owed[k] = false; if (plan != null) plan.userTook(k); }

    private void keep() { if (plan != null && plan.takeDirty()) side.keep(plan.save(key)); }
    private boolean mark(long t, int k) { if (!side.mark(k)) return false; markAt = Math.max(1, t); return true; }
    /** The player closes the game, or the change lasted two minutes */
    void unmark() { if (markAt <= 0) return; markAt = 0; side.unmark(); }

    /** Every 2.5 s. goal -1: turned off */
    void step(long t, int goal, boolean playing) {
        if (markAt > 0 && t - markAt >= MARK_MS) unmark();
        if (plan != null && plan.goal != goal) undo(t);
        if (owing()) { if (t >= owedAt) settle(t); if (owing()) return; }
        if (goal < 0) return;
        boolean holds = side.holds();
        if (plan == null) { if (holds || !playing) return; begin(goal); }
        if (plan.held(AdjustPlan.CAP) > 0 && !side.speedKept()) {   // at once, whatever else goes on
            plan.userTook(AdjustPlan.CAP); owed[AdjustPlan.CAP] = true; said = false; settle(t);
            return;
        }
        AdjustPlan.In in = new AdjustPlan.In();
        in.playing = playing && !holds;
        if (in.playing) side.read(in, t);
        int r = plan.tick(t, in);
        if (r != 0) {
            int k = Math.abs(r) - 1; boolean down = r > 0, test = plan.trying();
            if (change(t, k, down, plan.held(k))) { said = false; side.made(plan, k, down, test); }
            else {
                plan.failed(t, r);
                if (down) unmark();
                if (down || !said) side.failed(k, down);   // (a way back is tried every AGAIN_MS, and said once)
                if (!down) said = true;
            }
        }
        keep();
    }
    private boolean change(long t, int k, boolean down, int steps) {
        boolean marked = mark(t, k);
        if (down && !marked) return false;   // (the way back does not wait for its mark)
        return k == AdjustPlan.RES ? side.res(down(steps)) : k == AdjustPlan.FLOOR ? side.floor(down) : side.cap(down);
    }

    /** Turned off, or another goal: everything as the player has it, at once; what cannot be sent now, or is a scale while another helper holds one, as soon as it can */
    void undo(long t) {
        if (plan == null) return;
        int[] ks = new int[AdjustPlan.N]; int n = plan.undoAll(ks);
        for (int i = 0; i < n; i++) owed[ks[i]] = true;
        keep();
        plan = null; said = false;
        settle(t);
    }
    private boolean owing() { for (boolean o : owed) if (o) return true; return false; }
    private void settle(long t) {
        owedAt = t;   // (only waiting for the other helper: looked at each step)
        for (int k = AdjustPlan.N - 1; k >= 0; k--) {
            if (!owed[k] || k == AdjustPlan.RES && side.holds()) continue;
            if (change(t, k, false, 0)) { owed[k] = false; side.back(k); }
            else { owedAt = t + AGAIN_MS; if (!said) { said = true; side.failed(k, false); } }
        }
    }
}
