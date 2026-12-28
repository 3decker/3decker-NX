package dev.nxnative.android;

/**
 * 3DECKER-NX: Swipe to look, the pure rule (TouchControls): a drag on the empty right half of the screen moves the right stick by the finger's speed, as the Switch 1
 * controls' Swipe does (StickFloat), and the stick goes back to its centre once the finger rests REST_MS. A touch waits for its first move (settle): lifted before
 * it, it is a tap and goes to the game's touchscreen. Off by default, for each game. No Android classes: SwipeLookJvmTest runs it.
 */
final class SwipeLook {
    private SwipeLook() {}

    static final int STICK = 1, DPAD = 2;   // input_map.h NXT_*
    static final int WAIT = 0, LOOK = 1, TAP = 2, NONE = 3;   // settle()
    /** No movement for this long: the stick is back at its centre */
    static final long REST_MS = 60;
    private static final long MIN_MS = 4;   // event times are whole ms: a shorter one says little
    private static final float SCALE = 0.15f, FRAME_MS = 1000 / 60f;   // 0.15 of the stick's radius in a 60 Hz frame tilts it fully

    /** The right stick's index when a touch down at (x, y) is a look: on the right half, on no control (the host's own hit test, input_map.c hit()); else -1 */
    static int pick(int n, int[] kind, int[] stick, float[] cx, float[] cy, float[] r, float x, float y, float mid) {
        int right = -1;
        if (x < mid) return -1;
        for (int i = 0; i < n; i++) {
            float grab = kind[i] == STICK ? 1.4f : kind[i] == DPAD ? 1.3f : 1;
            if (Math.hypot(x - cx[i], y - cy[i]) <= r[i] * grab) return -1;
            if (kind[i] == STICK && stick[i] == 1) right = i;
        }
        return right;
    }

    /** A waiting touch, (dx, dy) from where it came down, ms after: LOOK once it moved past slop; lifted before that, TAP within tapMs, NONE later; else WAIT */
    static int settle(float dx, float dy, long ms, boolean up, float slop, long tapMs) {
        if (Math.hypot(dx, dy) > slop) return LOOK;
        return !up ? WAIT : ms <= tapMs ? TAP : NONE;
    }

    /** The finger's movement (pixels, y down) in ms as the stick's tilt (x right, y down, at most 1 long): by speed, so a 60 and a 120 Hz screen feel the same */
    static float[] tilt(float dx, float dy, long ms, float r) {
        float k = FRAME_MS / (Math.max(MIN_MS, Math.min(ms, REST_MS)) * SCALE * r), x = dx * k, y = dy * k, m = (float) Math.hypot(x, y);
        return m > 1 ? new float[] {x / m, y / m} : new float[] {x, y};
    }
}
