package dev.nxnative.android;

/** PadFrame on the JVM (dm/tools/tests/test_android_padorder.py): the poses measured in Peanuts Native issue #748. Prints "ok" or throws */
public final class PadFrameJvmTest {
    private static void is(String what, int turn, float[] raw, float x, float y, float z) {
        float[] o = new float[3];
        PadFrame.turn(turn, raw, o);
        if (Math.abs(o[0] - x) + Math.abs(o[1] - y) + Math.abs(o[2] - z) > 1e-6f) throw new AssertionError(what + ": " + o[0] + " " + o[1] + " " + o[2]);
    }
    private static float[] v(float x, float y, float z) { return new float[] {x, y, z}; }

    public static void main(String[] args) {
        // the game's sensor: flat 0 0 -1, triggers up 0 -1 0, right side down +1 0 0 (the direction of gravity)
        int sony = PadFrame.of(PadFrame.SONY, false), nin = PadFrame.of(PadFrame.NINTENDO, false);
        is("Sony, flat", sony, v(0, -1, 0), 0, 0, -1);
        is("Sony, triggers up", sony, v(0, 0, 1), 0, -1, 0);
        is("Sony, right side down", sony, v(1, 0, 0), 1, 0, 0);
        is("Nintendo, flat", nin, v(0, 0, -1), 0, 0, -1);
        is("Nintendo, triggers up", nin, v(-1, 0, 0), 0, -1, 0);
        is("Nintendo, right side down", nin, v(0, -1, 0), 1, 0, 0);
        // both are rotations (determinant 1): the gyroscope's rates turn with them
        for (int turn : new int[] {PadFrame.AS_IS, PadFrame.UPRIGHT, PadFrame.SIDEWAYS, PadFrame.HALF_TURN}) {
            float[] a = new float[3], b = new float[3], c = new float[3];
            PadFrame.turn(turn, v(1, 0, 0), a); PadFrame.turn(turn, v(0, 1, 0), b); PadFrame.turn(turn, v(0, 0, 1), c);
            float det = a[0] * (b[1] * c[2] - b[2] * c[1]) - b[0] * (a[1] * c[2] - a[2] * c[1]) + c[0] * (a[1] * b[2] - a[2] * b[1]);
            if (Math.abs(det - 1) > 1e-6f) throw new AssertionError("turn " + turn + " is no rotation");
        }
        // the player's own DM_MOTION_AXES was made over the axes as they came; other makers' stay as they come
        if (PadFrame.of(PadFrame.SONY, true) != PadFrame.AS_IS || PadFrame.of(PadFrame.NINTENDO, true) != PadFrame.HALF_TURN || PadFrame.of(0x2dc8, false) != PadFrame.AS_IS) throw new AssertionError("of");
        System.out.println("ok");
    }
}
