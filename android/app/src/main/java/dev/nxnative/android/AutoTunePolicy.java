package dev.nxnative.android;
// 3DECKER-NX: new file. AutoTune's rule, free of Android so the JVM test (AutoTuneJvmTest) checks it: when to take a step down the ladder, which knob, and when to give
// one back. AutoTune (the Android side) reads the inputs every POLL_MS and does what this says.

final class AutoTunePolicy {
    static final long POLL_MS = 10_000;   // the thermal forecast is read at most this often (AThermal / PowerManager.getThermalHeadroom: sooner may give NaN)
    static final long HOT_MS = 20_000, COOL_MS = 60_000, HOLD_MS = 60_000;   // hot this long for a step down, cool this long for a step up, at most one change a minute
    static final float HOT = 0.85f, COOL = 0.70f;   // the 30 s forecast: 1.0 is where the system throttles hard
    static final int RES_STEPS = 2;   // resolution scale steps the ladder may take (each one 1 step of ResScale)

    /** The knobs, in the ladder's order */
    static final int FG = 0, FLOOR = 1, RES = 2, CAP40 = 3;
    static final String[] OFF = {"frame generation off", "GPU clock floor off", "resolution scale down a step", "40 fps cap"};
    static final String[] BACK = {"frame generation back on", "GPU clock floor back", "resolution scale back up a step", "frame rate cap back"};

    /** What can be done now (AutoTune fills it every poll) */
    static final class In {
        float headroom30 = Float.NaN;   // the 30 s forecast
        boolean fgOn;          // frame generation runs (and the player has it on)
        boolean floorOn;       // a GPU clock floor is on (not DM_VK_GPU_FLOOR=0)
        boolean resCanLower;   // the resolution scale has a step below it (0.5x is the last)
        boolean gpuBound;      // GPU busy p90 over 0.8 of the frame period (nxhost_perf_status)
        boolean resAllowed;    // the player has the Heat guard on (Light mode, Battery saver): the resolution may go down without the GPU reading
        boolean cap40Can;      // a game whose speed does not depend on its frame rate, on a 120 Hz panel, with a cap above 40
    }

    private final int[] stack = new int[8];
    private int depth;
    private long hotSince = -1, coolSince = -1, lastChange = Long.MIN_VALUE / 2;

    int depth() { return depth; }
    int top() { return depth > 0 ? stack[depth - 1] : -1; }
    boolean holds(int k) { return count(k) > 0; }
    private int count(int k) { int n = 0; for (int i = 0; i < depth; i++) if (stack[i] == k) n++; return n; }

    /** The game is paused: the counts start again when it plays (the clock goes on meanwhile, so one reading after a pause would else count as minutes) */
    void pause() { hotSince = coolSince = -1; }

    /** tick's answer r could not be done: the ladder is as before it, tried again after HOLD_MS */
    void failed(int r) { if (r > 0) { if (depth > 0) depth--; } else if (r < 0 && depth < stack.length) stack[depth++] = -r - 1; }

    /** Nothing held: a new run */
    void reset() { depth = 0; hotSince = coolSince = -1; lastChange = Long.MIN_VALUE / 2; }

    /** The knob the next step down would take, -1 for none */
    int nextDown(In in) {
        if (in.fgOn && count(FG) == 0) return FG;
        if (in.floorOn && count(FLOOR) == 0) return FLOOR;
        if (in.resCanLower && (in.gpuBound || in.resAllowed) && count(RES) < RES_STEPS) return RES;
        if (in.cap40Can && count(CAP40) == 0) return CAP40;
        return -1;
    }

    /**
     * One poll at time t (ms). 0: nothing to do; k + 1: take knob k (a step down, now held); -(k + 1): give knob k back (the last one taken). A NaN forecast changes
     * nothing and stops the counts
     */
    int tick(long t, In in) {
        float h = in.headroom30;
        if (Float.isNaN(h)) { hotSince = coolSince = -1; return 0; }
        if (h >= HOT) {
            coolSince = -1;
            if (hotSince < 0) hotSince = t;
            if (t - hotSince < HOT_MS || t - lastChange < HOLD_MS || depth >= stack.length) return 0;
            int k = nextDown(in);
            if (k < 0) return 0;
            stack[depth++] = k; lastChange = t; hotSince = t;
            return k + 1;
        }
        hotSince = -1;
        if (h < COOL && depth > 0) {
            if (coolSince < 0) coolSince = t;
            if (t - coolSince < COOL_MS || t - lastChange < HOLD_MS) return 0;
            int k = stack[--depth]; lastChange = t; coolSince = t;
            return -(k + 1);
        }
        if (h >= COOL) coolSince = -1;
        return 0;
    }

    /** Everything back, newest first (AutoTune turned off while it held steps) */
    int popAll(int[] out) { int n = 0; while (depth > 0) out[n++] = stack[--depth]; return n; }
}
