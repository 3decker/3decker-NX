package dev.nxnative.android;

/**
 * 3DECKER-NX: a controller with buttons of the player's own (N64PadMap) while a Nintendo 64 game runs: its keys, triggers, hat and right stick in, the core's RetroPad
 * keys and the C buttons' stick out. A controller with the usual buttons does not go through here (N64Activity). No Android classes: N64PadMapJvmTest runs it.
 */
final class N64Pad {
    /** What goes to the core */
    interface Out {
        void key(boolean down, int retroKey);
        /** The right stick, which the core reads as the C buttons: -1..1, up and left negative */
        void c(float x, float y);
    }

    /**
     * Which sources are held. A controller may send a trigger or the D-pad as a key, as an axis or as both: the source is held while either is, so it is
     * pressed once and let go once
     */
    static final class Held {
        interface On { void change(int src, boolean down); }

        private final boolean[] key = new boolean[N64PadMap.SOURCES], axis = new boolean[N64PadMap.SOURCES];
        private final On on;

        Held(On on) { this.on = on; }

        boolean is(int src) { return src != N64PadMap.NONE && (key[src] || axis[src]); }

        void key(int src, boolean down) { set(key, src, down); }

        /** The triggers, 0..1, and the hat, -1..1. A trigger is pressed past half way and let go under 0.3 */
        void axes(float lt, float rt, float hatX, float hatY) {
            set(axis, L2, lt > (axis[L2] ? 0.3f : 0.5f));
            set(axis, R2, rt > (axis[R2] ? 0.3f : 0.5f));
            set(axis, LEFT, hatX < -0.5f);
            set(axis, RIGHT, hatX > 0.5f);
            set(axis, UP, hatY < -0.5f);
            set(axis, DOWN, hatY > 0.5f);
        }

        void clear() { java.util.Arrays.fill(key, false); java.util.Arrays.fill(axis, false); }

        private void set(boolean[] of, int src, boolean down) {
            boolean was = is(src);
            of[src] = down;
            if (is(src) != was) on.change(src, !was);
        }
    }

    private static final int L2 = PadMap.source("BUTTON_L2"), R2 = PadMap.source("BUTTON_R2"),
            UP = PadMap.source("DPAD_UP"), DOWN = PadMap.source("DPAD_DOWN"), LEFT = PadMap.source("DPAD_LEFT"), RIGHT = PadMap.source("DPAD_RIGHT");

    /** KeyEvent's codes of the RetroPad button the core reads as each Nintendo 64 button (N64Bridge); the C buttons are the right stick */
    private static final int[] RETRO = {97, 100, 104, 108, 102, 103, 19, 20, 21, 22};

    private final N64PadMap map;
    private final Out out;
    private final Held held = new Held(this::change);
    private float x, y;   // the right stick itself

    N64Pad(N64PadMap map, Out out) { this.map = map; this.out = out; }

    /**
     * What a source sends when no Nintendo 64 button has it: the right and top face buttons, the right trigger and Select go to the core as they always did (it makes
     * C buttons of the face buttons while the right trigger is held); 0 for nothing
     */
    private static int spare(int src) {
        switch (PadMap.SOURCES[src]) {
            case "BUTTON_B": return 96;
            case "BUTTON_Y": return 99;
            case "BUTTON_R2": return 105;
            case "BUTTON_SELECT": return 109;
            default: return 0;
        }
    }

    /** Whether a key is the game's: the usual buttons always, a stick's press and the like once they press something */
    boolean takes(int keycode) {
        int s = N64PadMap.sourceOfKey(keycode);
        if (s == N64PadMap.NONE) return false;
        String n = PadMap.SOURCES[s];
        boolean extra = n.startsWith("BUTTON_THUMB") || n.equals("BUTTON_C") || n.equals("BUTTON_Z");
        return !extra || map.target(s) != N64PadMap.NONE;
    }

    void key(int keycode, boolean down) { if (takes(keycode)) held.key(N64PadMap.sourceOfKey(keycode), down); }

    void axes(float lt, float rt, float hatX, float hatY) { held.axes(lt, rt, hatX, hatY); }

    void stick(float x, float y) { this.x = x; this.y = y; c(); }

    /** Everything at rest, without a word to the core: the game screen has let go of it all itself */
    void clear() { held.clear(); x = y = 0; }

    private void change(int src, boolean down) {
        int t = map.target(src);
        if (t != N64PadMap.NONE && N64PadMap.isC(t)) { c(); return; }
        int k = t == N64PadMap.NONE ? spare(src) : RETRO[t];
        if (k != 0) out.key(down, k);
    }

    private boolean held(int target) { return held.is(map.source[target]); }

    private void c() { out.c(way(N64PadMap.C_LEFT, N64PadMap.C_RIGHT, x), way(N64PadMap.C_UP, N64PadMap.C_DOWN, y)); }

    /** One direction of the C buttons: the buttons held, else the stick */
    private float way(int minus, int plus, float stick) {
        boolean a = held(minus), b = held(plus);
        return a || b ? (b ? 1 : 0) - (a ? 1 : 0) : stick;
    }
}
