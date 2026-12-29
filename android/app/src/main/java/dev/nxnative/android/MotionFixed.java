package dev.nxnative.android;

/**
 * 3DECKER-NX: the notice for a player who turned motion over (Game settings › Controls › Invert motion) while the axes of Sony's and Nintendo's controllers were read wrong. They
 * are right now (PadFrame), and an inversion that made up for them turns them wrong again. It may also be there for this device's own motion, or by choice: the app asks once
 * for each game and never clears it by itself. Pure Java, tested on the JVM (MotionFixedJvmTest)
 */
final class MotionFixed {
    static final String TITLE = "Invert motion is on";
    static final String TEXT = "PlayStation and Nintendo controllers now move the right way, so the inversion saved for this game may make them aim or tilt the wrong way. "
            + "If you turned it on to correct your controller, turn it off. If you use it for this device's own motion, keep it on.\n\nYou can change it at any time in Game settings › Controls.";
    static final String OFF = "Turn it off", KEEP = "Keep it on";

    /**
     * inverted: the axes saved for the game ("" for none); answered: the player answered already, or saved those axes with the corrected motion; ownAxes: a DM_MOTION_AXES line
     * of the player's, whose controller keeps the axes it was written for; vendor and gives: a connected controller's maker and motion (PadMotion.gives)
     */
    static boolean asks(String inverted, boolean answered, boolean ownAxes, int vendor, int gives) {
        if (inverted.isEmpty() || answered || gives == 0) return false;
        int turn = PadFrame.of(vendor, ownAxes);
        return turn == PadFrame.UPRIGHT || turn == PadFrame.SIDEWAYS;
    }

    private MotionFixed() { }
}
