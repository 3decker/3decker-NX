package dev.nxnative.android;

/**
 * 3DECKER-NX: when Home shows the window about donating (DonateAsk): once for each installation, over a free Home only. One opening of Home is from a resume to the next:
 * another window seen in it, or a game that starts, leaves this one for a later opening. Plain Java: tools/release/test_kofi.py runs DonateRuleJvmTest on it.
 */
final class DonateRule {
    private boolean covered;    // another window was over Home in this opening
    private boolean starting;   // a game was asked for and Home is still in front

    void opened() { covered = false; }
    void covered() { covered = true; }
    void starting() { starting = true; }
    void left() { starting = false; }

    /** on: Kofi.WINDOW; page: Kofi.page, null while there is none; setupDone: the welcome steps are over; seen: it was shown once */
    static boolean due(boolean on, String page, boolean setupDone, boolean seen) { return on && page != null && setupDone && !seen; }

    /** The days of the New Year greeting, by the phone's date: December 24 to January 15 */
    static boolean newYear(int month, int day) { return month == 12 && day >= 24 || month == 1 && day <= 15; }

    /** Worth waiting for a free Home; shown: another of Home's windows showed in this start of the app */
    boolean may(boolean due, boolean shown) { return due && !shown && !covered && !starting; }

    /** Now: home: Home itself is in front, not Settings or a game's page; first: a window about a report comes first; busy: something else is over Home or a game runs */
    boolean now(boolean due, boolean shown, boolean first, boolean home, boolean busy) {
        if (!may(due, shown) || first || !home) return false;
        if (busy) covered = true;
        return !busy;
    }
}
