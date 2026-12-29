package dev.nxnative.android;

/** Xbox360Report on the JVM (dm/tools/tests/test_android_usbpad.py): a wired Xbox 360 controller's reports read as Android reads such a controller. Prints "ok" or throws */
public final class Xbox360ReportJvmTest {
    private static void check(boolean c, String what) { if (!c) throw new AssertionError(what); }
    private static boolean near(float a, float b) { return Math.abs(a - b) < 1e-4f; }

    private static byte[] report(int buttons, int lt, int rt, int lx, int ly, int rx, int ry) {
        byte[] r = new byte[20];
        r[1] = 0x14; r[2] = (byte) buttons; r[3] = (byte) (buttons >> 8); r[4] = (byte) lt; r[5] = (byte) rt;
        int[] s = {lx, ly, rx, ry};
        for (int i = 0; i < 4; i++) { r[6 + 2 * i] = (byte) s[i]; r[7 + 2 * i] = (byte) (s[i] >> 8); }
        return r;
    }

    public static void main(String[] args) {
        float[] ax = new float[Xbox360Report.AXES.length];

        byte[] rest = report(0, 0, 0, 0, 0, 0, 0);
        check(Xbox360Report.input(rest, 20), "an input report");
        check(!Xbox360Report.input(new byte[] {1, 3, 6}, 3), "the lights' answer is not input");
        check(!Xbox360Report.input(rest, 8), "a short read is not input");
        Xbox360Report.axes(rest, ax);
        for (float v : ax) check(v == 0, "at rest every axis is 0");

        // A, B, X, Y, LB, RB, Guide, Start, Back, the stick presses: the key codes Android gives
        int[] bits = {12, 13, 14, 15, 8, 9, 10, 4, 5, 6, 7};
        int[] codes = {96, 97, 99, 100, 102, 103, 110, 108, 109, 106, 107};
        for (int i = 0; i < bits.length; i++) {
            byte[] r = report(1 << bits[i], 0, 0, 0, 0, 0, 0);
            check(Xbox360Report.buttons(r) == 1 << bits[i], "bit " + bits[i]);
            check(Xbox360Report.KEYS[bits[i]] == codes[i], "bit " + bits[i] + " is key " + codes[i]);
        }
        for (int b = 0; b < 4; b++) check(Xbox360Report.KEYS[b] == 0, "the D-pad is no key");
        check(Xbox360Report.KEYS[11] == 0, "bit 11 is unused");

        // The D-pad on the hat: right and down positive
        Xbox360Report.axes(report(Xbox360Report.RIGHT | Xbox360Report.UP, 0, 0, 0, 0, 0, 0), ax);
        check(ax[6] == 1 && ax[7] == -1, "up-right");
        Xbox360Report.axes(report(Xbox360Report.LEFT | Xbox360Report.DOWN, 0, 0, 0, 0, 0, 0), ax);
        check(ax[6] == -1 && ax[7] == 1, "down-left");

        // Sticks: full range each way, up on the controller is negative Y on Android; triggers 0..1
        Xbox360Report.axes(report(0, 255, 128, 32767, 32767, -32768, -32768), ax);
        check(near(ax[0], 1) && near(ax[1], -1), "left stick right and up");
        check(near(ax[2], -1) && near(ax[3], 1), "right stick left and down");
        check(near(ax[4], 1) && near(ax[5], 128 / 255f), "triggers");
        check(Xbox360Report.AXES[2] == Xbox360Report.AXIS_Z && Xbox360Report.AXES[3] == Xbox360Report.AXIS_RZ, "the right stick on Z / RZ");

        // The motors and the lights
        byte[] m = Xbox360Report.rumble(300, -5);
        check(m.length == 8 && m[1] == 8 && (m[3] & 0xff) == 255 && m[4] == 0, "rumble clamped");
        check(Xbox360Report.lights(0)[2] == 6 && Xbox360Report.lights(3)[2] == 9, "players 1..4 lit");
        check(Xbox360Report.lights(-1)[2] == 1 && Xbox360Report.lights(5)[2] == 1, "no player, or past the fourth: blinking");

        // What the game is given: every press has its release
        Xbox360Report.Given g = new Xbox360Report.Given();
        int A = 1 << 12, B = 1 << 13;
        check(g.keys(A, true) == A, "A pressed");
        check(g.keys(A, true) == 0, "held: nothing new");
        check(g.keys(A | B, true) == B, "B too");
        check(g.keys(A | B, false) == (A | B) << 16, "a dialog or the unplugged cable: both let go");
        check(g.keys(A | B, false) == 0, "once");
        check(g.keys(A | B, true) == 0, "still held when the focus is back: no press the player did not make");
        check(g.keys(B, true) == 0, "its release was given already");
        check(g.keys(A | B, true) == A && g.keys(0, true) == A << 16, "a new press and its release");
        check(g.keys(A, false) == 0 && g.keys(0, true) == 0, "pressed behind a dialog: never given");
        float[] now = {1, 0, 0, 0, 0.5f, 0, 0, 0}, out = new float[8];
        check(g.axes(now, true, out) && out[0] == 1 && out[4] == 0.5f, "a stick and a trigger");
        check(!g.axes(now, true, out), "unchanged");
        check(g.axes(now, false, out) && out[0] == 0 && out[4] == 0, "let go");
        check(g.axes(now, true, out) && out[0] == 1, "and back");
        System.out.println("ok");
    }
}
