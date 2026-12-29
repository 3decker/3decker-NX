package dev.nxnative.android;

/**
 * A wired Xbox 360 controller's USB reports (UsbPad), without Android types so the JVM test can run it (Xbox360ReportJvmTest). An input report is 20 bytes: type 0,
 * length 0x14, two bytes of buttons (the D-pad, Start, Back, the stick presses; LB, RB, Guide, A, B, X, Y), the triggers (0..255), then the sticks as signed 16-bit
 * little-endian values with up positive. What comes out is what Android gives for such a controller when its kernel drives it (xpad): the same button key codes, the
 * D-pad on the hat axes, the right stick on Z / RZ, the triggers on LTRIGGER / RTRIGGER, a stick's down positive. The controller's two motors take one value each
 * (0..255) and its ring of four lights a pattern (6..9: player 1..4 lit, 1: all blinking).
 * 3DECKER-NX: from Peanuts Native's open pull request #3658 by skirnefta (ltkien0105) with davdxpx, and davdxpx's c9beb5ec1 (GPL-3.0). The same file stands in
 * android/app and s2/android/app (a test keeps them equal)
 */
final class Xbox360Report {
    // KeyEvent's values
    static final int KEY_A = 96, KEY_B = 97, KEY_X = 99, KEY_Y = 100, KEY_L1 = 102, KEY_R1 = 103, KEY_THUMBL = 106, KEY_THUMBR = 107, KEY_START = 108,
            KEY_SELECT = 109, KEY_MODE = 110;
    // MotionEvent's values
    static final int AXIS_X = 0, AXIS_Y = 1, AXIS_Z = 11, AXIS_RZ = 14, AXIS_HAT_X = 15, AXIS_HAT_Y = 16, AXIS_LTRIGGER = 17, AXIS_RTRIGGER = 18;
    /** The axes a report gives, in the order of {@link #axes} */
    static final int[] AXES = {AXIS_X, AXIS_Y, AXIS_Z, AXIS_RZ, AXIS_LTRIGGER, AXIS_RTRIGGER, AXIS_HAT_X, AXIS_HAT_Y};
    /** The key code of each bit of the buttons word (0: none; the D-pad's four bits are the hat axes) */
    static final int[] KEYS = {0, 0, 0, 0, KEY_START, KEY_SELECT, KEY_THUMBL, KEY_THUMBR, KEY_L1, KEY_R1, KEY_MODE, 0, KEY_A, KEY_B, KEY_X, KEY_Y};
    static final int UP = 1, DOWN = 2, LEFT = 4, RIGHT = 8;   // the D-pad's bits

    private Xbox360Report() {}

    /** An input report (others, such as the lights' and the motors' answers, are left alone) */
    static boolean input(byte[] r, int n) { return n >= 14 && r[0] == 0 && (r[1] & 0xff) >= 14; }

    /** The buttons word: bit i is {@link #KEYS}[i] */
    static int buttons(byte[] r) { return (r[2] & 0xff) | (r[3] & 0xff) << 8; }

    /** The axes of {@link #AXES} into out: sticks and the hat -1..1, triggers 0..1 */
    static void axes(byte[] r, float[] out) {
        out[0] = stick(r, 6); out[1] = -stick(r, 8); out[2] = stick(r, 10); out[3] = -stick(r, 12);
        out[4] = (r[4] & 0xff) / 255f; out[5] = (r[5] & 0xff) / 255f;
        int b = buttons(r);
        out[6] = ((b & RIGHT) != 0 ? 1 : 0) - ((b & LEFT) != 0 ? 1 : 0);
        out[7] = ((b & DOWN) != 0 ? 1 : 0) - ((b & UP) != 0 ? 1 : 0);
    }

    private static float stick(byte[] r, int at) {
        int v = (short) ((r[at] & 0xff) | r[at + 1] << 8);
        return v < 0 ? v / 32768f : v / 32767f;
    }

    /** The motors: the left (big) and the right (small), 0..255 each */
    static byte[] rumble(int big, int small) { return new byte[] {0, 8, 0, (byte) clamp(big), (byte) clamp(small), 0, 0, 0}; }

    /** The ring: the player's quarter lit (0..3), all blinking without one (-1) or past the fourth */
    static byte[] lights(int player) { return new byte[] {1, 3, (byte) (player >= 0 && player < 4 ? 6 + player : 1)}; }

    private static int clamp(int v) { return Math.max(0, Math.min(255, v)); }

    /**
     * What the game has been given of a controller, so that every press has its release: keys down only from a press seen while the game may have them (live), all of
     * them up and every axis at rest when it may not (a dialog, another app, the controller gone). Android does this itself for its own controllers
     */
    static final class Given {
        private int seen, down;   // the buttons of the last report, and the keys the game holds
        private final float[] axes = new float[AXES.length];

        /** The bits of the keys to give now: those to press in the result's low 16 bits, those to let go in its high 16 */
        int keys(int buttons, boolean live) {
            int press = live ? buttons & ~seen & ~down : 0, up = live ? down & ~buttons : down;
            seen = buttons; down = (down | press) & ~up;
            return press | up << 16;
        }

        /** The axes to give now into out; false when the game has them already */
        boolean axes(float[] now, boolean live, float[] out) {
            boolean moved = false;
            for (int i = 0; i < axes.length; i++) {
                float v = live ? now[i] : 0;
                if (v != axes[i]) { axes[i] = v; moved = true; }
                out[i] = v;
            }
            return moved;
        }
    }
}
