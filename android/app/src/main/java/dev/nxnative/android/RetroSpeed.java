package dev.nxnative.android;

/** 3DECKER-NX: how fast a game can go in fast forward (RetroPlay), for every console on LibretroDroid. No Android classes: RetroStateJvmTest runs it */
final class RetroSpeed {
    static final int[] SPEEDS = {2, 3, 4};
    static final int USUAL = 2, MAX = 4;

    private RetroSpeed() {}

    static int of(int kept) { return Math.max(USUAL, Math.min(MAX, kept)); }

    /**
     * The most the sound output takes. LibretroDroid hands each request of the output (callbackMs of sound) that many times its length out of a buffer of four
     * video frames, 66 ms at 60 Hz, and does not check: a longer one is written past the buffer's end. Bluetooth, HDMI and casting ask for long pieces and Android does not say
     * how long (slow): 2x, as it always was
     */
    static int audioMax(double callbackMs, boolean slow) {
        if (slow || !(callbackMs > 0)) return USUAL;
        return of((int) (60 / callbackMs));
    }

    /** The speed to go on with after a few seconds at this one with so many pictures a second: under 30 the phone cannot keep it up */
    static int sustained(int speed, double pictures) { return speed > USUAL && pictures < 30 ? speed - 1 : speed; }
}
