package dev.nxnative.android;

/**
 * 3DECKER-NX: when Azahar is asked to put the 3DS touch screen on the device's second screen, and what the log says of it. Azahar asks once, in its onCreate, while the page
 * the game was started from still has its own window there. Android 17 takes one window a display (ScreenTurn, Peanuts #3405) and refuses Azahar's, and Azahar then
 * leaves that display out for the rest of the game. So it is asked again until that page's window is gone.
 * <p>
 * Plain Java, so the rule is tested on the JVM (N3dsSecondJvmTest); EmuScreens reads the facts and does what this says.
 */
final class N3dsSecond {
    static final int EVERY_MS = 300, TRIES = 30;   // nine seconds: a big game's start keeps the page before it on screen for a while
    static final int WAIT = 0, SHOWN = 1, GAVE_UP = 2;

    private int asked;

    /** The game came to the front: a new count */
    void begin() { asked = 0; }

    /** After each look: whether Azahar's window is on the second screen now */
    int looked(boolean there) {
        if (there) return SHOWN;
        return ++asked < TRIES ? WAIT : GAVE_UP;
    }

    int asked() { return asked; }

    /** Whether Azahar will put the 3DS touch screen there: its second display is on, and it shows the screen the main one does not, or the lower one */
    static boolean wanted(boolean screen, boolean on, int layout) { return screen && on && (layout == N3dsLayout.OPPOSITE || layout == N3dsLayout.BOTTOM); }

    /** Whether Azahar opens a window on the second display at all (0: its old "none") */
    static boolean opens(boolean screen, boolean on, int layout) { return screen && on && layout != 0; }

    /** The line for the log when nothing is asked of Azahar */
    static String quiet(boolean screen, boolean on, int layout) {
        return !screen ? "3DS: no second screen for this game" : !on || layout == 0 ? "3DS: the second screen is off in the 3DS settings" : null;
    }

    /** What the main screen shows, for the same line */
    static String main(N3dsLayout to) {
        if (to.act == N3dsLayout.SINGLE || to.act == N3dsLayout.KEEP && to.state == N3dsLayout.OURS) return "the main screen shows the top screen alone";
        if (to.act == N3dsLayout.CLEAR) return "the main screen shows both again";
        return to.state == N3dsLayout.PLAYERS ? "the main screen keeps the layout the player chose" : "the main screen's layout is left alone";
    }
}
