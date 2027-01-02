package dev.nxnative.android;
// 3DECKER-NX: new file. Automatic tuning's rule (AutoAdjust is the Android side), free of Android so AdjustPlanJvmTest plays it against simulated games. It says what limits
// the game (the graphics chip, the processor, heat, or nothing), tries one change at a time as A-B-A on scenes with a similar number of draw calls, keeps it only when B beats
// both A's by more than the noise, and takes back what stops helping. tick() gets one reading and answers with at most one change; the caller makes it, or says failed().

import java.util.ArrayList;
import java.util.List;
import java.util.Locale;

final class AdjustPlan {
    /** The knobs: the resolution scale a step down, the GPU clock floor off, 30 fps */
    static final int RES = 0, FLOOR = 1, CAP = 2, N = 3;
    static final int SMOOTH = 0, BALANCED = 1, COOL = 2;
    /** What limits the game */
    static final int UNKNOWN = 0, GPU = 1, CPU = 2, HEAT = 3, ROOM = 4;
    /** What the player is told (AutoAdjust.TEXT, stored by number: only add at the end) */
    static final int SAY_NONE = 0, RES_GPU = 1, RES_HEAT = 2, FLOOR_KEPT = 3, CAP_KEPT = 4, RES_NO = 5, FLOOR_NO = 6, CAP_NO = 7, UNSURE = 8, SLOWER = 9, COOLED = 10, CLOSED = 11, ROOM_BACK = 12, CPU_LIMIT = 13, SAYS = 14;

    static final int WINDOWS = 4, MAX_TRIALS = 3, MAX_UNSURE = 2;
    static final long START_MS = 90_000, RESUME_MS = 30_000, SETTLE_MS = 10_000, ARM_MS = 120_000, GAP_MS = 120_000, COOL_MS = 120_000, ROOM_MS = 180_000;
    private static final double ALIKE = 0.15, LIGHT = 0.4, NOISE = 1.84;   // NOISE: three standard errors of the difference between 4 windows and 8

    static final class In {
        boolean playing;      // in front, not paused
        boolean still;        // no movie, no shaders being made
        boolean fresh;        // a window not seen before; the numbers below are its
        double fps, low;      // frames a second, and the rate of its slowest 1 % of frames
        double period, cap;   // the frame time the game asks for (ms), the frame limit (0: none)
        double gpu50, gpu90;  // the GPU's busy time a frame (ms)
        double draws;         // draw calls a frame: how alike two scenes are
        double mhz = Double.NaN, watts = Double.NaN;
        boolean hot, cool;    // both false where heat is not this rule's to handle, or not known
        double resUp = 1;     // pixels at the next scale up over the pixels now
        final boolean[] can = new boolean[N];   // the knob can take one (more) step now
    }

    private static final class W { double fps, low, busy, work, mhz, watts, draws, gpu90; int limit; }

    final int goal;
    private final int[] held = new int[N], known = new int[N], strikes = new int[N], unsure = new int[N];
    private final int[] when = new int[N];   // a knob found good: ALWAYS from the start, HOT only while the phone is hot, NEED once the game is short of it again
    private static final int ALWAYS = 0, HOT = 1, NEED = 2;
    private final boolean[] blocked = new boolean[N], closed = new boolean[N], returned = new boolean[N];
    private double lowRef;     // the slowest moments with the GPU clock floor on, in its trial
    private int say;
    private boolean dirty;     // something to store

    private final List<W> recent = new ArrayList<>(), a1 = new ArrayList<>(), b = new ArrayList<>(), a2 = new ArrayList<>();
    private final List<Double> draws = new ArrayList<>();
    private int phase;         // 0 none, 1 B, 2 the second A
    private int knob = -1, why, trials, capSlow, back = -1, periodRun;
    private boolean broken, told;
    private long started = -1, backAt, quiet, armAt, settled, lastEnd = Long.MIN_VALUE / 2, coolSince = -1, roomSince = -1;
    private double periodMin, periodLast;

    AdjustPlan(int goal) { this.goal = goal < SMOOTH || goal > COOL ? BALANCED : goal; }

    int held(int k) { return held[k]; }
    boolean holdsAny() { for (int h : held) if (h > 0) return true; return false; }
    boolean trying() { return phase != 0; }
    int trials() { return trials; }
    int say() { return say; }
    boolean blocked(int k) { return blocked[k]; }
    /** Whether this game's first test was announced; the caller says so once */
    boolean told() { return told; }
    void told(boolean v) { if (told != v) { told = v; dirty = true; } }
    boolean takeDirty() { boolean d = dirty; dirty = false; return d; }

    // ---- What is remembered ----
    /** One line for this game: what was found, for key (driver, app, system, goal) */
    String save(String key) {
        StringBuilder s = new StringBuilder("1|").append(key);
        for (int k = 0; k < N; k++) s.append('|').append(known[k]).append(',').append(when[k]).append(',').append(blocked[k] ? 1 : 0).append(',').append(strikes[k]);
        return s.append('|').append(String.format(Locale.ROOT, "%.1f", lowRef)).append('|').append(told ? 1 : 0).append('|').append(say).toString();
    }
    /** Reads save()'s line; another key, or a line that is not whole, leaves everything unknown */
    boolean load(String line, String key) {
        if (line == null) return false;
        String[] f = line.split("\\|", -1);
        if (f.length != N + 5 || !f[0].equals("1") || !f[1].equals(key)) return false;
        try {
            int[][] v = new int[N][4];
            for (int k = 0; k < N; k++) { String[] p = f[2 + k].split(","); if (p.length != 4) return false; for (int i = 0; i < 4; i++) v[k][i] = Integer.parseInt(p[i]); }
            double low = Double.parseDouble(f[N + 2]); int s = Integer.parseInt(f[N + 4]);
            for (int k = 0; k < N; k++) { known[k] = Math.max(0, Math.min(most(k), v[k][0])); when[k] = v[k][1] == HOT || v[k][1] == NEED ? v[k][1] : ALWAYS; blocked[k] = v[k][2] == 1; strikes[k] = v[k][3]; }
            lowRef = low; told = f[N + 3].equals("1"); say = s > SAY_NONE && s < SAYS ? s : SAY_NONE;
            return true;
        } catch (NumberFormatException e) { return false; }
    }
    /** The run starts with what was found (the resolution through the start's own line): the steps of k that are on from the first frame */
    int startWith(int k) { if (closed[k] || when[k] != ALWAYS) return 0; held[k] = known[k]; return held[k]; }
    /** The game closed by itself soon after k changed: not in this run, and after the second time not again */
    void closedAfter(int k) {
        known[k] = 0; held[k] = 0; closed[k] = true; say = CLOSED; dirty = true;
        if (++strikes[k] >= 2) blocked[k] = true;
    }

    /** Android's reason (ApplicationExitInfo) for an end with a mark: a crash (4), a native crash (5), a hang (6), a start that failed (7), an exit with an error (1), a signal other than
     *  SIGKILL (2), or not known (0). Not a close for memory (3; on some phones SIGKILL), by the player (10, 11), nor the system's others */
    static boolean blames(int reason, int status) { return reason == 0 || reason >= 4 && reason <= 7 || reason == 1 && status != 0 || reason == 2 && status != 9; }

    // ---- From the player ----
    /** The player set what k changes: theirs stays, and k rests for this run */
    void userTook(int k) {
        held[k] = 0; closed[k] = true;
        if (phase != 0) { if (knob == k) end(0, false); else broken = true; }
    }
    /** k is not this rule's in this run (the player's own setting, an env line) */
    void close(int k) { closed[k] = true; held[k] = 0; }
    /** Turned off: every step back, newest kind first. Returns how many knobs are in out */
    int undoAll(int[] out) {
        int n = 0;
        for (int k = N - 1; k >= 0; k--) if (held[k] > 0) { held[k] = 0; out[n++] = k; }
        phase = 0; knob = -1; back = -1; recent.clear();
        return n;
    }
    /** tick's answer could not be done */
    void failed(long t, int r) {
        int k = Math.abs(r) - 1;
        if (r > 0) { held[k]--; if (phase != 0) end(t, false); closed[k] = true; }
        else { held[k]++; back = k; backAt = t + AdjustRun.AGAIN_MS; if (phase != 0) broken = true; }   // (asked again, and nothing else until then)
    }

    private int most(int k) { return k != RES ? 1 : goal == SMOOTH ? 2 : 1; }

    /** What the window says, before heat */
    private int limit(In in) {
        double p = periodMin > 0 ? periodMin : in.period;
        if (in.cap > 0) p = Math.max(p, 1000 / in.cap);
        if (held[CAP] > 0) p = Math.max(p, 1000.0 / 30);
        if (!(p > 0)) return UNKNOWN;
        double share = in.gpu50 * in.fps / 1000;
        if (in.fps < 0.95 * 1000 / p) return in.gpu50 > 0.85 * p || share > 0.8 ? GPU : in.gpu90 < 0.65 * p && share < 0.65 ? CPU : UNKNOWN;
        return in.gpu90 < 0.6 * p ? ROOM : UNKNOWN;
    }
    private int[] order(int limit) {
        switch (limit) {
            case GPU: return goal == COOL ? new int[] {CAP, RES} : new int[] {RES};
            case CPU: return goal == COOL ? new int[] {CAP} : new int[0];
            case HEAT: return goal == SMOOTH ? new int[] {RES} : goal == COOL ? new int[] {FLOOR, CAP, RES} : new int[] {FLOOR, RES};
            case ROOM: return goal == COOL ? new int[] {FLOOR, CAP} : new int[] {FLOOR};
            default: return new int[0];
        }
    }

    /** One reading at t (ms). 0: nothing; k + 1: take a step of knob k; -(k + 1): give one back */
    int tick(long t, In in) {
        if (!in.playing) { quiet = t + RESUME_MS; recent.clear(); coolSince = roomSince = -1; if (phase != 0) broken = true; return 0; }
        if (started < 0) { started = t; quiet = Math.max(quiet, t + START_MS); }
        if (back >= 0) { if (t < backAt) return 0; int k = back; back = -1; if (held[k] > 0) return give(k); }
        if (phase != 0 && (broken || t - armAt > ARM_MS)) { boolean count = !broken; int k = knob; boolean on = phase == 1; end(t, count); if (count) said(UNSURE); return on ? give(k) : 0; }
        if (in.cool) { if (coolSince < 0) coolSince = t; } else coolSince = -1;
        if (!in.fresh || !in.still) return 0;
        if (!(in.fps > 0) || !(in.draws > 0) || !(in.gpu50 > 0) || !(in.period > 0)) return 0;
        draws.add(in.draws); if (draws.size() > 24) draws.remove(0);
        periodRun = Math.abs(in.period - periodLast) <= 0.02 * in.period ? periodRun + 1 : 1; periodLast = in.period;
        if (periodRun >= 3 && (periodMin == 0 || in.period < periodMin)) periodMin = in.period;
        if (t < quiet || t < settled || in.draws < LIGHT * median(draws)) return 0;   // just started or resumed, just changed, or far lighter than usual (a loading screen, a menu)
        W w = new W();
        w.fps = in.fps; w.low = in.low; w.busy = in.gpu50 * in.fps / 1000; w.mhz = in.mhz; w.work = w.busy * in.mhz; w.watts = in.watts; w.draws = in.draws; w.gpu90 = in.gpu90;
        int limit = limit(in);
        w.limit = in.hot ? HEAT : limit;
        if (phase != 0) return trial(t, w);

        // What is held and no longer good
        if (held[FLOOR] > 0) {
            if (w.low > 0 && lowRef > 0 && w.low < 0.9 * lowRef) { known[FLOOR] = 0; blocked[FLOOR] = true; said(SLOWER); return give(FLOOR, t); }
            if (limit == GPU) { closed[FLOOR] = true; said(SLOWER); return give(FLOOR, t); }   // the clock it may need comes back before anything else
        }
        if (held[CAP] > 0) {   // the phone may slow down so much at 30 that it cannot hold it
            capSlow = w.fps < 0.95 * 30 ? capSlow + 1 : 0;
            if (capSlow >= 3) { capSlow = 0; known[CAP] = 0; blocked[CAP] = true; said(SLOWER); return give(CAP, t); }
        }
        if (coolSince >= 0 && t - coolSince >= COOL_MS)
            for (int k = N - 1; k >= 0; k--) if (held[k] > 0 && when[k] == HOT && !returned[k]) { returned[k] = true; coolSince = t; said(COOLED); return give(k, t); }
        if (held[RES] > 0 && when[RES] != HOT && !returned[RES] && limit != GPU && !in.hot && w.gpu90 * in.resUp < 0.55 * (periodMin > 0 ? periodMin : in.period)) {
            if (roomSince < 0) roomSince = t;
            if (t - roomSince >= ROOM_MS) { returned[RES] = true; when[RES] = NEED; roomSince = -1; said(ROOM_BACK); return give(RES, t); }
        } else roomSince = -1;

        recent.add(w); if (recent.size() > WINDOWS) recent.remove(0);
        if (recent.size() < WINDOWS || !alike(recent)) return 0;
        for (W r : recent) if (r.limit != w.limit) return 0;
        // What was found good before, where its reason is there again: no test
        for (int k = 0; k < N; k++) {
            boolean wanted = when[k] == HOT ? w.limit == HEAT : k == RES ? w.limit == GPU : k == CAP || w.limit == ROOM || w.limit == HEAT;
            if (known[k] > held[k] && wanted && in.can[k] && !closed[k]) { if (when[k] == NEED) { when[k] = ALWAYS; dirty = true; } held[k]++; changed(t); return k + 1; }
        }
        if (w.limit == CPU && goal != COOL && say == SAY_NONE) said(CPU_LIMIT);
        if (trials >= MAX_TRIALS || t - lastEnd < GAP_MS) return 0;
        for (int k : order(w.limit)) {
            if (!in.can[k] || blocked[k] || closed[k] || unsure[k] >= MAX_UNSURE || held[k] >= most(k) || held[k] < known[k]) continue;
            if (held[k] > 0 && (when[k] == HOT) != (w.limit == HEAT)) continue;   // a second step for the same reason as the first
            a1.clear(); a1.addAll(recent); b.clear(); a2.clear();
            knob = k; why = w.limit; phase = 1; trials++; broken = false; held[k]++; changed(t);
            return k + 1;
        }
        return 0;
    }

    private int give(int k) { held[k]--; return -(k + 1); }
    private int give(int k, long t) { changed(t); return give(k); }
    private void changed(long t) { recent.clear(); armAt = t; settled = t + SETTLE_MS; roomSince = -1; capSlow = 0; }
    private void said(int what) { say = what; dirty = true; }
    private void end(long t, boolean count) { if (count && knob >= 0) unsure[knob]++; phase = 0; knob = -1; broken = false; lastEnd = t; recent.clear(); settled = t + SETTLE_MS; }

    private int trial(long t, W w) {
        if (Math.abs(w.draws - median(drawsOf(a1))) > ALIKE * median(drawsOf(a1))) return 0;   // another scene: it does not count
        if (phase == 1) {
            if (knob == FLOOR && w.low > 0 && w.low < 0.9 * mean(a1, 1)) {   // the first window with worse slow moments ends it
                blocked[FLOOR] = true; end(t, false); said(FLOOR_NO);
                return give(FLOOR);
            }
            b.add(w);
            if (b.size() < WINDOWS) return 0;
            phase = 2;
            return give(knob, t);
        }
        a2.add(w);
        if (a2.size() < WINDOWS) return 0;
        int k = knob, reason = why, v = verdict(k, reason);
        end(t, v == 0);
        if (v == 0) { said(UNSURE); return 0; }
        if (v < 0) { blocked[k] = true; said(k == RES ? RES_NO : k == FLOOR ? FLOOR_NO : CAP_NO); return 0; }
        held[k]++; known[k] = held[k]; when[k] = reason == HEAT ? HOT : ALWAYS;
        if (k == FLOOR) lowRef = Math.min(mean(a1, 1), mean(a2, 1));
        said(k == FLOOR ? FLOOR_KEPT : k == CAP ? CAP_KEPT : reason == HEAT ? RES_HEAT : RES_GPU);
        changed(t);
        return k + 1;
    }

    /** 1: clearly better, -1: not, 0: cannot be told (the two A's are not the same) */
    private int verdict(int k, int reason) {
        double fa = mean(a1, 0), fb = mean(b, 0), fc = mean(a2, 0), la = mean(a1, 1), lb = mean(b, 1), lc = mean(a2, 1);
        if (Math.abs(fa - fc) > 0.08 * (fa + fc) / 2) return 0;
        double low = Math.min(la, lc);
        if (k == CAP) return fb >= 0.95 * 30 && lb >= 0.9 * Math.min(low, 0.8 * 30) && saves(k) ? 1 : -1;
        if (lb < 0.9 * low) return -1;
        boolean faster = fb > 1.05 * Math.max(fa, fc) && fb - (fa + fc) / 2 > NOISE * sd(0);
        if (k == RES && goal != COOL && (reason != HEAT || faster)) return faster ? 1 : -1;   // (hot and with its clocks lowered, a lighter frame gives speed and not fewer watts; Cooler asks for fewer watts)
        return fb >= 0.98 * Math.min(fa, fc) && saves(k) ? 1 : -1;
    }
    /** Less power for the same: the watts where the phone gives them, else the GPU's work or clock. Neither: not proven */
    private boolean saves(int k) {
        if (all(5)) return less(5, 0.05);
        if (k == FLOOR) return all(4) && less(4, 0.15);
        return all(3) ? less(3, 0.10) : less(2, 0.10);
    }
    private boolean less(int f, double by) { double a = mean(a1, f), x = mean(b, f), c = mean(a2, f); return x < (1 - by) * Math.min(a, c) && (a + c) / 2 - x > NOISE * sd(f); }
    private boolean all(int f) { for (List<W> l : arms()) for (W w : l) if (!(get(w, f) > 0)) return false; return true; }
    private List<List<W>> arms() { List<List<W>> l = new ArrayList<>(); l.add(a1); l.add(b); l.add(a2); return l; }

    private static double get(W w, int f) { return f == 0 ? w.fps : f == 1 ? w.low : f == 2 ? w.busy : f == 3 ? w.work : f == 4 ? w.mhz : w.watts; }
    private static double mean(List<W> l, int f) { double s = 0; for (W w : l) s += get(w, f); return s / l.size(); }
    /** The spread inside the three parts, not between them */
    private double sd(int f) {
        double s = 0; int n = 0;
        for (List<W> l : arms()) { double m = mean(l, f); for (W w : l) s += (get(w, f) - m) * (get(w, f) - m); n += l.size() - 1; }
        return Math.sqrt(s / n);
    }
    private static List<Double> drawsOf(List<W> l) { List<Double> d = new ArrayList<>(); for (W w : l) d.add(w.draws); return d; }
    private static boolean alike(List<W> l) { double m = median(drawsOf(l)); for (W w : l) if (Math.abs(w.draws - m) > ALIKE * m) return false; return true; }
    private static double median(List<Double> l) { List<Double> s = new ArrayList<>(l); java.util.Collections.sort(s); return s.get(s.size() / 2); }
}
