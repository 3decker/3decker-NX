package dev.nxnative.android;

/**
 * 3DECKER-NX: the USB reports of a DualShock 4, a DualSense and a DualSense Edge (UsbPad), without Android types so the JVM test can run it (PsReportJvmTest).
 * An input report is 64 bytes, id 1. What comes out of it has Xbox360Report's shape (its buttons word, its axes), so the rest of UsbPad is the same for both kinds,
 * and the motion in the units and axes Android gives for these controllers (m/s² and rad/s; PadFrame turns them to the game's).
 * Written for this app from the layouts in Linux's hid-playstation.c (GPL-2.0-or-later) and SDL's SDL_hidapi_ps4.c / SDL_hidapi_ps5.c (zlib); no code of either.
 * The same file stands in android/app and s2/android/app (a test keeps them equal)
 */
final class PsReport {
    static final int SONY = 0x054c;
    static final int NONE = 0, DS4 = 1, DUALSENSE = 2, EDGE = 3;
    static final int SIZE = 64;
    static final int FIRMWARE_ID = 0x20, FIRMWARE_SIZE = 64;   // the DualSense's: which way its motors are driven

    /** The controllers read here, by their USB ids. Not Sony's DualShock 4 adapter (its reports go on without a controller) nor other makers' */
    static int kind(int vendor, int product) {
        if (vendor != SONY) return NONE;
        return product == 0x05c4 || product == 0x09cc ? DS4 : product == 0x0ce6 ? DUALSENSE : product == 0x0df2 ? EDGE : NONE;
    }

    final int kind;
    private final int gyroAt, accAt;
    private boolean newMotors;   // a DualSense of firmware 2.21 or later, and every Edge
    // One count of each axis in rad/s and m/s², and the accelerometer's zero; without a usable calibration the nominal scale (16 a degree/s, 8192 a g)
    private static final float RAD = (float) (Math.PI / 180), G = 9.80665f, GYRO = 1 / 16f, ACC = 1 / 8192f;
    private final float[] gyro = {GYRO * RAD, GYRO * RAD, GYRO * RAD}, acc = {ACC * G, ACC * G, ACC * G}, zero = new float[3];

    PsReport(int kind) {
        this.kind = kind;
        gyroAt = kind == DS4 ? 13 : 16; accAt = gyroAt + 6;
        newMotors = kind == EDGE;
    }

    /** A whole input report; anything else is left alone */
    static boolean input(byte[] r, int n) { return n == SIZE && r[0] == 1; }

    private static int u8(byte[] r, int at) { return r[at] & 0xff; }
    private static int s16(byte[] r, int at) { return (short) (u8(r, at) | r[at + 1] << 8); }

    // The hat's eight places from up, clockwise; past them: at rest
    private static final int[] HAT = {Xbox360Report.UP, Xbox360Report.UP | Xbox360Report.RIGHT, Xbox360Report.RIGHT, Xbox360Report.RIGHT | Xbox360Report.DOWN,
            Xbox360Report.DOWN, Xbox360Report.DOWN | Xbox360Report.LEFT, Xbox360Report.LEFT, Xbox360Report.LEFT | Xbox360Report.UP};

    /** Xbox360Report's buttons word: Cross is A, Circle B, Square X, Triangle Y, Create / Share Select, Options Start, PS Mode */
    int buttons(byte[] r) {
        int at = kind == DS4 ? 5 : 8, b0 = u8(r, at), b1 = u8(r, at + 1), b2 = u8(r, at + 2), hat = b0 & 15;
        int w = hat < 8 ? HAT[hat] : 0;
        if ((b0 & 0x10) != 0) w |= 1 << 14;   // Square
        if ((b0 & 0x20) != 0) w |= 1 << 12;   // Cross
        if ((b0 & 0x40) != 0) w |= 1 << 13;   // Circle
        if ((b0 & 0x80) != 0) w |= 1 << 15;   // Triangle
        if ((b1 & 0x01) != 0) w |= 1 << 8;    // L1
        if ((b1 & 0x02) != 0) w |= 1 << 9;    // R1
        if ((b1 & 0x10) != 0) w |= 1 << 5;    // Create, Share
        if ((b1 & 0x20) != 0) w |= 1 << 4;    // Options
        if ((b1 & 0x40) != 0) w |= 1 << 6;    // L3
        if ((b1 & 0x80) != 0) w |= 1 << 7;    // R3
        if ((b2 & 0x01) != 0) w |= 1 << 10;   // PS
        return w;
    }

    /** The axes of Xbox360Report.AXES into out: down positive on the sticks, as this controller has them; L2 and R2 come as the triggers, as from the Xbox kind */
    void axes(byte[] r, float[] out) {
        for (int i = 0; i < 4; i++) out[i] = stick(u8(r, 1 + i));
        int t = kind == DS4 ? 8 : 5, b = buttons(r);
        out[4] = u8(r, t) / 255f; out[5] = u8(r, t + 1) / 255f;
        out[6] = ((b & Xbox360Report.RIGHT) != 0 ? 1 : 0) - ((b & Xbox360Report.LEFT) != 0 ? 1 : 0);
        out[7] = ((b & Xbox360Report.DOWN) != 0 ? 1 : 0) - ((b & Xbox360Report.UP) != 0 ? 1 : 0);
    }

    private static float stick(int v) { return Math.max(-1, (v - 128) / 127f); }

    /** The controller's own axes: a in m/s², w in rad/s */
    void motion(byte[] r, float[] a, float[] w) {
        for (int i = 0; i < 3; i++) {
            w[i] = s16(r, gyroAt + 2 * i) * gyro[i];
            a[i] = (s16(r, accAt + 2 * i) - zero[i]) * acc[i];
        }
    }

    /** The sensors' clock: a new value in every new sample (its unit differs by kind) */
    long clock(byte[] r) {
        return kind == DS4 ? u8(r, 10) | u8(r, 11) << 8 : u8(r, 28) | u8(r, 29) << 8 | u8(r, 30) << 16 | (long) u8(r, 31) << 24;
    }

    /** The calibration's feature report over USB: its id and size */
    int calibrationId() { return kind == DS4 ? 0x02 : 0x05; }
    int calibrationSize() { return kind == DS4 ? 37 : 41; }

    /**
     * The calibration read from the controller; false: not usable (a copy of a controller can give zeros or nonsense), and the nominal scale stays for all of it.
     * The gyroscope's own zero is not taken off, as Linux's driver does not: the host takes the rest offset off by itself (pad_motion.h)
     */
    boolean calibrate(byte[] f, int n) {
        if (n < 35 || u8(f, 0) != calibrationId()) return false;
        float[] g = new float[3], a = new float[3], z = new float[3];
        float speed = s16(f, 19) + s16(f, 21);
        for (int i = 0; i < 3; i++) {
            int bias = s16(f, 1 + 2 * i), plus = s16(f, 7 + 4 * i), minus = s16(f, 9 + 4 * i), up = s16(f, 23 + 4 * i), down = s16(f, 25 + 4 * i);
            float turn = Math.abs(plus - bias) + Math.abs(minus - bias), range = up - down;
            if (turn == 0 || range == 0) return false;
            g[i] = speed / turn; a[i] = 2 / range; z[i] = up - range / 2;
            if (!near(g[i], GYRO) || !near(a[i], ACC) || Math.abs(z[i]) > 1024) return false;
        }
        for (int i = 0; i < 3; i++) { gyro[i] = g[i] * RAD; acc[i] = a[i] * G; zero[i] = z[i]; }
        return true;
    }

    private static boolean near(float v, float nominal) { return v > nominal / 2 && v < nominal * 1.5f; }

    /** The DualSense's firmware report: from 2.21 on its motors have another switch */
    void firmware(byte[] f, int n) {
        if (kind == DUALSENSE && n >= 46 && u8(f, 0) == FIRMWARE_ID) newMotors = (u8(f, 44) | u8(f, 45) << 8) >= 0x0215;
    }

    /** The motors: the left (big) and the right (small), 0..255 each. Nothing else of the controller is touched (its lights, its triggers) */
    byte[] rumble(int big, int small) {
        byte[] b = new byte[kind == DS4 ? 32 : 48];
        if (kind == DS4) { b[0] = 5; b[1] = 1; b[4] = (byte) clamp(small); b[5] = (byte) clamp(big); return b; }
        b[0] = 2; b[1] = (byte) (newMotors ? 2 : 3); b[3] = (byte) clamp(small); b[4] = (byte) clamp(big);
        if (newMotors) b[39] = 4;
        return b;
    }

    private static int clamp(int v) { return Math.max(0, Math.min(255, v)); }
}
