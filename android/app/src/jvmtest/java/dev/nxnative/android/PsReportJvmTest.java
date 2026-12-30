package dev.nxnative.android;

/**
 * PsReport on the JVM (dm/tools/tests/test_android_psusb.py): a DualShock 4's and a DualSense's USB reports, made up here by the layouts in Linux's hid-playstation.c
 * and SDL's PS4 / PS5 drivers, read as Android reads such a controller, and their motion as the game gets it (PadFrame). Prints "ok" or throws
 */
public final class PsReportJvmTest {
    private static final float G = 9.80665f, RAD = (float) (Math.PI / 180);
    private static void check(boolean c, String what) { if (!c) throw new AssertionError(what); }
    private static boolean near(float a, float b, float by) { return Math.abs(a - b) <= by; }
    private static void put(byte[] r, int at, int v) { r[at] = (byte) v; r[at + 1] = (byte) (v >> 8); }

    /** The fields by name, each kind's places written out here on their own (not PsReport's) */
    private static byte[] report(int kind, int[] sticks, int l2, int r2, int b0, int b1, int b2, int[] gyro, int[] acc) {
        byte[] r = new byte[64];
        boolean four = kind == PsReport.DS4;
        r[0] = 1;
        for (int i = 0; i < 4; i++) r[1 + i] = (byte) sticks[i];
        r[four ? 8 : 5] = (byte) l2; r[four ? 9 : 6] = (byte) r2;
        r[four ? 5 : 8] = (byte) b0; r[four ? 6 : 9] = (byte) b1; r[four ? 7 : 10] = (byte) b2;
        for (int i = 0; i < 3; i++) { put(r, (four ? 13 : 16) + 2 * i, gyro[i]); put(r, (four ? 19 : 22) + 2 * i, acc[i]); }
        return r;
    }
    private static final int[] MID = {128, 128, 128, 128}, NIL = {0, 0, 0};
    private static byte[] rest(int kind) { return report(kind, MID, 0, 0, 8, 0, 0, NIL, new int[] {0, 8192, 0}); }

    /** A calibration of a real controller's size: gyro ±540 degrees/s at about 8700 counts, accelerometer about ±8100 with its zero off by offset */
    private static byte[] calibration(PsReport p, int plus, int up, int offset) {
        byte[] f = new byte[p.calibrationSize()];
        f[0] = (byte) p.calibrationId();
        for (int i = 0; i < 3; i++) { put(f, 1 + 2 * i, 3); put(f, 7 + 4 * i, plus + 3); put(f, 9 + 4 * i, 3 - plus); put(f, 23 + 4 * i, up + offset); put(f, 25 + 4 * i, offset - up); }
        put(f, 19, 540); put(f, 21, 540);
        return f;
    }

    public static void main(String[] args) {
        check(PsReport.kind(0x054c, 0x05c4) == PsReport.DS4 && PsReport.kind(0x054c, 0x09cc) == PsReport.DS4, "both DualShock 4");
        check(PsReport.kind(0x054c, 0x0ce6) == PsReport.DUALSENSE && PsReport.kind(0x054c, 0x0df2) == PsReport.EDGE, "DualSense, Edge");
        check(PsReport.kind(0x054c, 0x0268) == PsReport.NONE && PsReport.kind(0x054c, 0x0ba0) == PsReport.NONE && PsReport.kind(0x045e, 0x0ce6) == PsReport.NONE, "no other");
        for (int kind : new int[] {PsReport.DS4, PsReport.DUALSENSE, PsReport.EDGE}) one(kind);
        motors();
        System.out.println("ok");
    }

    private static void one(int kind) {
        PsReport p = new PsReport(kind);
        String k = "kind " + kind + ": ";
        float[] ax = new float[Xbox360Report.AXES.length], a = new float[3], w = new float[3], g = new float[3];
        byte[] r = rest(kind);
        check(PsReport.input(r, 64), k + "an input report");
        check(!PsReport.input(r, 63) && !PsReport.input(r, -1) && !PsReport.input(r, 10), k + "a short read, or none, is not input");
        byte[] other = r.clone(); other[0] = 0x31;
        check(!PsReport.input(other, 64), k + "another report is not input");
        check(p.buttons(r) == 0, k + "nothing pressed");
        p.axes(r, ax);
        for (float v : ax) check(v == 0, k + "at rest every axis is 0");

        // Each button alone: byte, bit, and the key Android gives for it
        int[][] all = {{0, 0x10, 99}, {0, 0x20, 96}, {0, 0x40, 97}, {0, 0x80, 100}, {1, 1, 102}, {1, 2, 103}, {1, 0x10, 109}, {1, 0x20, 108}, {1, 0x40, 106}, {1, 0x80, 107}, {2, 1, 110}};
        for (int[] b : all) {
            int word = p.buttons(report(kind, MID, 0, 0, 8 | (b[0] == 0 ? b[1] : 0), b[0] == 1 ? b[1] : 0, b[0] == 2 ? b[1] : 0, NIL, NIL));
            check(Integer.bitCount(word) == 1 && Xbox360Report.KEYS[Integer.numberOfTrailingZeros(word)] == b[2], k + "byte " + b[0] + " bit " + b[1] + " is key " + b[2]);
        }
        check(p.buttons(report(kind, MID, 0, 0, 8, 0x0c, 0xfe, NIL, NIL)) == 0, k + "the triggers' bits, the touchpad's press, the microphone's button and the counter are no keys");
        int[][] hat = {{0, -1}, {1, -1}, {1, 0}, {1, 1}, {0, 1}, {-1, 1}, {-1, 0}, {-1, -1}};
        for (int i = 0; i < 16; i++) {
            p.axes(report(kind, MID, 0, 0, i, 0, 0, NIL, NIL), ax);
            check(ax[6] == (i < 8 ? hat[i][0] : 0) && ax[7] == (i < 8 ? hat[i][1] : 0), k + "D-pad " + i);
        }
        p.axes(report(kind, new int[] {255, 0, 0, 255}, 255, 51, 8, 0, 0, NIL, NIL), ax);
        check(ax[0] == 1 && ax[1] == -1 && ax[2] == -1 && ax[3] == 1, k + "left stick right and up, right stick left and down");
        check(ax[4] == 1 && near(ax[5], 0.2f, 1e-4f), k + "L2 and R2, each its own");

        // Motion without a calibration: 8192 a g, 16 a degree/s; each axis its own place and sign
        p.motion(report(kind, MID, 0, 0, 8, 0, 0, new int[] {1600, -3200, 160}, new int[] {8192, -4096, 2048}), a, w);
        check(near(w[0], 100 * RAD, 1e-3f) && near(w[1], -200 * RAD, 1e-3f) && near(w[2], 10 * RAD, 1e-3f), k + "gyroscope");
        check(near(a[0], G, 1e-2f) && near(a[1], -G / 2, 1e-2f) && near(a[2], G / 4, 1e-2f), k + "accelerometer");

        // With one: the controller's own scale, and the accelerometer's zero taken off
        check(p.calibrate(calibration(p, 8700, 8100, 200), p.calibrationSize()), k + "a calibration");
        p.motion(report(kind, MID, 0, 0, 8, 0, 0, new int[] {8700, 0, -8700}, new int[] {200, 8300, -7900}), a, w);
        check(near(w[0], 540 * RAD, 1e-2f) && w[1] == 0 && near(w[2], -540 * RAD, 1e-2f), k + "calibrated gyroscope");
        check(near(a[0], 0, 1e-2f) && near(a[1], G, 1e-2f) && near(a[2], -G, 1e-2f), k + "calibrated accelerometer");

        // The game's frame (PadFrame): x right, y toward the triggers, z up. Sony's y is up out of the buttons, its z toward the player
        int turn = PadFrame.of(PsReport.SONY, false);
        PadFrame.turn(turn, a = motion(kind, new int[] {0, 8192, 0}), g);
        check(near(g[0], 0, 0.01f) && near(g[1], 0, 0.01f) && near(g[2], G, 0.01f), k + "flat on the table: gravity's answer straight up");
        PadFrame.turn(turn, motion(kind, new int[] {0, 0, -8192}), g);
        check(near(g[1], G, 0.01f) && near(g[2], 0, 0.01f), k + "triggers up");
        PadFrame.turn(turn, motion(kind, new int[] {-8192, 0, 0}), g);
        check(near(g[0], -G, 0.01f), k + "right side down");

        // Nonsense is not taken, and leaves the scale as it was
        PsReport n = new PsReport(kind);
        check(!n.calibrate(new byte[n.calibrationSize()], n.calibrationSize()), k + "all zeros");
        byte[] zeros = new byte[n.calibrationSize()]; zeros[0] = (byte) n.calibrationId();
        check(!n.calibrate(zeros, zeros.length), k + "zeros under the right id");
        check(!n.calibrate(calibration(n, 8700, 8100, 0), -1) && !n.calibrate(calibration(n, 8700, 8100, 0), 20), k + "a failed or short read");
        check(!n.calibrate(calibration(n, 2000, 8100, 0), n.calibrationSize()), k + "a gyroscope four times too fast");
        check(!n.calibrate(calibration(n, 8700, 1000, 0), n.calibrationSize()), k + "an accelerometer eight times too strong");
        check(!n.calibrate(calibration(n, 8700, 8100, 3000), n.calibrationSize()), k + "a zero far off");
        byte[] turned = calibration(n, 8700, 8100, 0); turned[0] = 0x55;
        check(!n.calibrate(turned, turned.length), k + "another report");
        n.motion(rest(kind), a, w);
        check(near(a[1], G, 1e-3f), k + "the nominal scale stays");

        byte[] t = rest(kind);
        if (kind == PsReport.DS4) put(t, 10, 0xfffe); else { put(t, 28, 0xfffe); put(t, 30, 0xffff); }
        check(p.clock(t) == (kind == PsReport.DS4 ? 0xfffeL : 0xfffffffeL), k + "the sensors' clock has no sign");
    }

    private static float[] motion(int kind, int[] acc) { float[] a = new float[3]; new PsReport(kind).motion(report(kind, MID, 0, 0, 8, 0, 0, NIL, acc), a, new float[3]); return a; }

    private static void motors() {
        byte[] b = new PsReport(PsReport.DS4).rumble(300, 7);
        check(b.length == 32 && b[0] == 5 && b[1] == 1 && b[4] == 7 && (b[5] & 0xff) == 255, "DualShock 4 motors, clamped");
        for (int i = 6; i < 32; i++) check(b[i] == 0, "its lights are left alone");
        PsReport s = new PsReport(PsReport.DUALSENSE);
        b = s.rumble(200, -5);
        check(b.length == 48 && b[0] == 2 && b[1] == 3 && b[2] == 0 && b[3] == 0 && (b[4] & 0xff) == 200 && b[39] == 0, "DualSense motors, first firmware");
        byte[] f = new byte[64]; f[0] = 0x20; put(f, 44, 0x0214);
        s.firmware(f, 64); check(s.rumble(1, 1)[39] == 0, "firmware 2.20");
        put(f, 44, 0x0215);
        s.firmware(f, -1); check(s.rumble(1, 1)[39] == 0, "a firmware report that did not come");
        s.firmware(f, 64); b = s.rumble(1, 1);
        check(b[1] == 2 && b[39] == 4 && b[3] == 1 && b[4] == 1, "firmware 2.21: the other switch");
        check(new PsReport(PsReport.EDGE).rumble(1, 1)[39] == 4, "an Edge always has it");
    }
}
