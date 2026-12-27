package dev.nxnative.android;

import java.util.Arrays;
import java.util.HashSet;
import java.util.Set;
import java.util.TreeSet;

/**
 * 3DECKER-NX: one controller for the two players of a game that wants two (Orbitals; the game option DM_PAD_DUO), after Alpine 2.0.825's SoloPads (GPL-3.0-or-later). The
 * controller stays its own player's to the host, and a second one that exists only here ({@link #SECOND}) is the other player's. What is pressed goes to one of them:
 * <ul>
 * <li>A tap of the left stick's button (L3) changes which. Held longer it is the game's button as ever.</li>
 * <li>The buttons and triggers held at that moment stay held for the one left behind, until the player comes back to them; what no finger holds then is let go.</li>
 * <li>While both sticks are clicked in, both players get everything.</li>
 * </ul>
 * Only the first controller used is shared: another real one plays as it always does. No Android classes (the numbers are KeyEvent's and MotionEvent's): DuoPadJvmTest
 */
final class DuoPad {
    static final int SECOND = 1_000_001;   // (Android's own device IDs are small)
    static final int L3 = 106, R3 = 107;
    static final int LT = 17, RT = 18, GAS = 22, BRAKE = 23;
    static final int TAP = 260;   // ms: a shorter press of L3 is a tap

    interface Out { boolean key(int device, int code, boolean down); boolean axes(int device, int[] axes, float[] values); }
    interface Later { void in(int ms, Runnable r); }

    private static final int NONE = Integer.MIN_VALUE;
    private final Out out;
    private final Later later;
    private final Runnable changed;
    private int main = NONE, turn, presses;   // turn: 0 the controller's own player, 1 the other
    private boolean both, tapping;            // both: the sticks are clicked in; tapping: L3 is down and may still be a tap
    private final Set<Integer> down = new HashSet<>();   // what the fingers hold now
    private final Set<Integer> before = new HashSet<>();   // what the waiting one held before both moved
    private final java.util.List<Set<Integer>> sent = Arrays.asList(new TreeSet<>(), new TreeSet<>());   // what each player holds in the game
    private int[] axes = {};
    private float[] last = {};
    private final float[] parked = {0, 0};   // the triggers (left, right) the waiting one was left holding
    private final boolean[] mute = {false, false};   // a trigger still held from the other's turn: the one who plays gets it once it was let go

    DuoPad(Out out, Later later, Runnable changed) { this.out = out; this.later = later; this.changed = changed; }

    /** Which player plays now: 0 the controller's own, 1 the other */
    int turn() { return turn; }
    boolean both() { return both; }

    private int device(int p) { return p == 0 ? main : SECOND; }
    private boolean mine(int device) { if (device == SECOND) return false; if (main == NONE) main = device; return main == device; }
    private boolean send(int p, int k, boolean d) { return (d ? sent.get(p).add(k) : sent.get(p).remove(k)) ? out.key(device(p), k, d) : true; }

    boolean key(int device, int code, boolean d) {
        if (!mine(device)) return out.key(device, code, d);
        if (d) { if (!down.add(code)) return true; } else down.remove(code);
        boolean stick = code == L3 || code == R3;
        if (stick && d && down.contains(L3) && down.contains(R3)) { tapping = false; send(turn, L3, false); send(turn, R3, false); together(true); return true; }
        if (both) { if (stick) { if (!d) together(false); return true; } send(0, code, d); return send(1, code, d); }
        if (code == L3) {
            if (d) { tapping = true; int n = ++presses; later.in(TAP, () -> held(n)); return true; }
            if (tapping) { tapping = false; change(); return true; }
        }
        return !d && !sent.get(turn).contains(code) || send(turn, code, d);   // (let go after a change: the one left behind keeps it)
    }

    private void held(int n) { if (tapping && n == presses) { tapping = false; send(turn, L3, true); } }

    boolean axes(int device, int[] have, float[] values) {
        if (!mine(device)) return out.axes(device, have, values);
        axes = have; last = Arrays.copyOf(values, have.length);
        for (int i = 0; i < 2; i++) if (trigger(i) < .2f) mute[i] = false;
        if (both) out.axes(device(1 - turn), axes, last.clone());
        return out.axes(device(turn), axes, playing());
    }

    /** The other player's turn */
    private void change() {
        int from = turn, to = 1 - turn;
        for (int k : new HashSet<>(sent.get(to))) if (!down.contains(k)) send(to, k, false);
        for (int i = 0; i < 2; i++) {
            boolean had = parked[i] > .3f, now = trigger(i) > .3f;
            parked[i] = now && !mute[i] ? trigger(i) : 0;
            mute[i] = now && !had;
        }
        turn = to;
        if (axes.length > 0) { out.axes(device(from), axes, resting()); out.axes(device(to), axes, playing()); }
        changed.run();
    }

    /** Both sticks clicked in, or let go: the waiting one joins with what is pressed now, then rests again with only what they were left holding */
    private void together(boolean on) {
        both = on; int w = 1 - turn;
        if (on) { before.clear(); before.addAll(sent.get(w)); for (int k : down) if (k != L3 && k != R3) send(w, k, true); }
        else for (int k : new HashSet<>(sent.get(w))) if (!before.contains(k)) send(w, k, false);
        if (axes.length > 0) out.axes(device(w), axes, on ? last.clone() : resting());
        changed.run();
    }

    /** Everything let go for both, the fingers' own state too: the in-game panel takes the controller, or the game stops */
    void release() {
        for (int p = 0; p < 2; p++) {
            if (device(p) == NONE) continue;
            for (int k : new HashSet<>(sent.get(p))) send(p, k, false);
            if (axes.length > 0) out.axes(device(p), axes, new float[axes.length]);
        }
        both = tapping = false; down.clear(); last = new float[axes.length]; Arrays.fill(parked, 0); Arrays.fill(mute, false);
    }

    /** A controller went: the next one used takes its place */
    void gone(int device) { if (device == main) { release(); main = NONE; axes = new int[0]; last = new float[0]; } }

    private static boolean is(int axis, int i) { return i == 0 ? axis == LT || axis == BRAKE : axis == RT || axis == GAS; }
    private float trigger(int i) { float m = 0; for (int a = 0; a < last.length; a++) if (is(axes[a], i)) m = Math.max(m, last[a]); return m; }
    private void put(float[] v, int i, float x) { for (int a = 0; a < axes.length; a++) if (is(axes[a], i)) v[a] = x; }
    private float[] resting() { float[] r = new float[axes.length]; put(r, 0, parked[0]); put(r, 1, parked[1]); return r; }
    private float[] playing() { float[] r = last.clone(); for (int i = 0; i < 2; i++) if (mute[i]) put(r, i, 0); return r; }
}
