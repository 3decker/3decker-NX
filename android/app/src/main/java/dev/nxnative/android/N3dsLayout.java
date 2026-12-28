package dev.nxnative.android;

/**
 * 3DECKER-NX: the 3DS picture on a handheld with two screens. Azahar puts the touch screen on the device's second screen by itself, but the main one keeps its usual
 * layout, which has both, so the touch screen shows twice and the top one is smaller. While the player has chosen no layout, the main screen gets the top screen alone;
 * back to Azahar's own choice when the second screen is gone (a clip-on taken off), or the touch screen would be nowhere. A layout the player picks is never touched.
 * <p>
 * Plain Java, so the rule is tested on the JVM (N3dsLayoutJvmTest); EmuScreens reads the facts and writes the setting.
 */
final class N3dsLayout {
    /** What the app did: nothing yet; it set the layout; the player chose one, for good */
    static final int NEVER = 0, OURS = 1, PLAYERS = 2;
    static final int KEEP = 0, SINGLE = 1, CLEAR = 2;
    /** Azahar's ScreenLayout.SINGLE_SCREEN, and the second display's REVERSE_PRIMARY (its default: the screen the main one does not show) and BOTTOM_SCREEN */
    static final int SINGLE_SCREEN = 1, OPPOSITE = 4, BOTTOM = 2;

    final int act, state;

    private N3dsLayout(int act, int state) { this.act = act; this.state = state; }

    /**
     * @param state   what was kept from the last start (NEVER, OURS, PLAYERS)
     * @param global  the layout in Azahar's settings, null when it is not set
     * @param game    the game has a layout of its own
     * @param touch   the second screen will show the 3DS touch screen
     */
    static N3dsLayout of(int state, Integer global, boolean game, boolean touch) {
        if (state == PLAYERS) return new N3dsLayout(KEEP, PLAYERS);
        if (state == OURS) {
            if (global == null || global != SINGLE_SCREEN) return new N3dsLayout(KEEP, PLAYERS);   // changed since: the player's
            return touch ? new N3dsLayout(KEEP, OURS) : new N3dsLayout(CLEAR, NEVER);
        }
        if (global != null) return new N3dsLayout(KEEP, PLAYERS);
        return touch && !game ? new N3dsLayout(SINGLE, OURS) : new N3dsLayout(KEEP, NEVER);
    }
}
