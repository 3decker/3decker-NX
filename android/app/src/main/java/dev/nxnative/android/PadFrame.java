package dev.nxnative.android;

/**
 * 3DECKER-NX: which way a controller's motion axes point. Android hands over what the kernel driver reports, each maker's own axes; the game's sensor is x to the right,
 * y away from the player (toward the triggers), z up out of the buttons. Measured flat, triggers up and right side down (Peanuts Native issue #748):
 * <ul>
 * <li>Sony's (DualShock 4, DualSense, and the pads that pass for one): x to the right, y up, z toward the player. Taken as they came, a controller on the table looked
 *     like one held upright: aiming worked, a tilt, a shake or a throw did not</li>
 * <li>Nintendo's (hid-nintendo): x toward the triggers, y to the left, z up. They were turned half a turn, which left pitch and roll in each other's place</li>
 * </ul>
 * Both are rotations, the same for accelerometer and gyroscope. Pure Java, tested on the JVM (PadFrameJvmTest); the same file for Switch 1 and Switch 2 games.
 */
final class PadFrame {
    static final int SONY = 0x054c, NINTENDO = 0x057e;
    static final int AS_IS = 0, UPRIGHT = 1, SIDEWAYS = 2, HALF_TURN = 3;

    /** The turn for a maker's USB vendor id. ownAxes: the player wrote DM_MOTION_AXES for it, made over the axes as they came before: those stay */
    static int of(int vendor, boolean ownAxes) {
        if (vendor == SONY) return ownAxes ? AS_IS : UPRIGHT;
        if (vendor == NINTENDO) return ownAxes ? HALF_TURN : SIDEWAYS;
        return AS_IS;
    }

    static String name(int turn) {
        return turn == UPRIGHT ? "; axes x, -z, y (Sony)" : turn == SIDEWAYS ? "; axes -y, x, z (Nintendo)" : turn == HALF_TURN ? "; axes -x, -y, z (Nintendo, with DM_MOTION_AXES)" : "";
    }

    static void turn(int turn, float[] v, float[] out) {
        float x = v[0], y = v[1], z = v[2];
        switch (turn) {
            case UPRIGHT: out[0] = x; out[1] = -z; out[2] = y; break;
            case SIDEWAYS: out[0] = -y; out[1] = x; out[2] = z; break;
            case HALF_TURN: out[0] = -x; out[1] = -y; out[2] = z; break;
            default: out[0] = x; out[1] = y; out[2] = z;
        }
    }

    private PadFrame() { }
}
