package dev.nxnative.android;
// 3DECKER-NX: "When the phone gets hot" (HeatMode): when to lower the load and when to give it back, free of Android so HeatPlanJvmTest checks it. The same file in both
// launchers (Switch 1 and Switch 2): change one, change the other.
//
// The marks come from one run of Mario Kart World on a Galaxy Z Fold6 (2026-12-29): the GPU's clock limit went 1000 -> 903 MHz at a headroom of 0.62, stayed there until 0.77,
// and fell to 422 MHz between 0.78 and 0.82, 40 s later, long before Android's own status said anything. So a clock limit already lowered counts from 0.75; without one 0.80 does
// (another phone sits at 0.69-0.75 with its full clocks). Other phones are not measured.

final class HeatPlan {
    static final int NONE = 0, SMOOTH = 1, SHARP = 2;   // change nothing; a lower resolution, enlarged; the same resolution at 30 fps. Stored as these numbers
    static final long POLL_MS = 10_000, HOT_MS = 10_000, EARLY_MS = 20_000, COOL_MS = 120_000, COOL_MAX_MS = 960_000, HELD_MS = 180_000, AGAIN_MS = 600_000, RETRY_MS = 60_000;
    static final float HOT = 0.80f, EARLY = 0.75f, COOL = 0.65f, CAPPED = 0.92f, UNCAPPED = 0.90f;
    private static final int MODERATE = 2, LIGHT = 1;   // PowerManager.THERMAL_STATUS_*

    private int held;                      // what is lowered now
    private boolean released, carry, numbers;
    private long hotSince = -1, coolSince = -1, heldAt, backAt = Long.MIN_VALUE / 2, retryAt = Long.MIN_VALUE / 2, coolNeed = COOL_MS;

    int held() { return held; }
    long coolNeed() { return coolNeed; }

    static int mode(int stored) { return stored == SMOOTH || stored == SHARP ? stored : NONE; }

    /** The game is paused: the counts start again when it plays */
    void pause() { hotSince = coolSince = -1; }

    /** The player changed by hand what is held (the resolution under SMOOTH, the cap under SHARP): that stays, and nothing is done until the phone has cooled or a mode is picked */
    void userSet(int what) { if (held == what && what != NONE) { held = NONE; released = true; carry = false; } }

    /** A mode picked in the panel or in Settings */
    void picked() { released = false; retryAt = Long.MIN_VALUE / 2; }

    /** tick's answer r could not be done: as before it, tried again after RETRY_MS */
    void failed(long t, int r) { held = r > 0 ? NONE : -r; retryAt = t + RETRY_MS; }

    /**
     * One reading at time t (ms). 0: nothing to do; m &gt; 0: lower the load as mode m; -m: give mode m back (ask again at once: another mode may take its place).
     * can: the mode can be done in this game now. h: the headroom (NaN: none), status: Android's thermal status (-1: none), gpu: the GPU's clock limit over its highest (NaN: not
     * readable). Where the phone gives numbers, one missing reading changes nothing; where it gives none, the status alone decides
     */
    int tick(long t, int mode, boolean can, float h, int status, float gpu) {
        if (held != NONE && mode != held) {
            if (t < retryAt) return 0;
            int was = held;
            held = NONE; carry = mode != NONE; backAt = t;
            return -was;
        }
        boolean num = !Float.isNaN(h);
        if (num) numbers = true;
        if (carry) {   // one mode for another while it was lowered: no new wait
            carry = false;
            if (can && t >= retryAt) { held = mode; heldAt = t; hotSince = coolSince = -1; return mode; }
        }
        if (!num && numbers && status < MODERATE) return 0;
        boolean strong = num && h >= HOT || status >= MODERATE, early = num && h >= EARLY && gpu <= CAPPED;
        if (strong || early) {
            coolSince = -1;
            if (hotSince < 0) hotSince = t;
            if (held != NONE || mode == NONE || !can || released || t < retryAt || t - hotSince < (strong ? HOT_MS : EARLY_MS)) return 0;
            coolNeed = t - backAt < AGAIN_MS ? Math.min(COOL_MAX_MS, coolNeed * 2) : COOL_MS;   // hot again soon after giving it back: wait longer the next time
            held = mode; heldAt = t; hotSince = -1;
            return mode;
        }
        hotSince = -1;
        boolean cool = num ? h < COOL && !(gpu < UNCAPPED) && status <= LIGHT : status == 0;
        if (!cool) { coolSince = -1; return 0; }
        if (coolSince < 0) coolSince = t;
        if (t - coolSince >= RETRY_MS) released = false;
        if (held == NONE || t - coolSince < coolNeed || t - heldAt < HELD_MS || t < retryAt) return 0;
        int was = held;
        held = NONE; backAt = t; coolSince = -1;
        return -was;
    }

    /** Enough free RAM to draw at another size: need bytes over the mark under which Android closes apps */
    static boolean room(long avail, long threshold, boolean low, long need) { return !low && avail - threshold >= need; }

    /** The Switch 1 resolution scale (quarters) for SMOOTH from the running one: about 720p, 0.75x of a docked game's 1080p, 1x in handheld mode; 0 when it is there already */
    static int scale(int now, boolean handheld) { int to = handheld ? 4 : 3; return now > to ? to : 0; }

    /** Whether a cap in effect (0: none, below 0: not known) leaves something for 30 fps to lower */
    static boolean above30(int cap) { return cap == 0 || cap > 30; }
}
