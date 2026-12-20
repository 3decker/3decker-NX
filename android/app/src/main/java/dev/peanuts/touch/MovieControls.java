package dev.peanuts.touch;

import java.util.Arrays;
import java.util.List;

/**
 * Fewer controls during movies (Settings › On-screen controller › Show, pref "movie"; for every game or a game's own): while a game movie plays (the host's
 * movie state, the one DM_LSFG_MOVIE pauses frame generation by: a video decoder handed out a picture in the last half second) the controls shrink to the
 * buttons that skip or pause a movie, A, B, + and − (and Home and Capture, the launcher's own), so the picture is free. A movie has to play COLLAPSE_MS
 * before they shrink (a short clip in a menu does not flicker them), and they come back at once when it ends. A touch beside the buttons left brings
 * everything back until that movie ends (a menu with a moving background is a movie to the host too). Off by default. Pure Java: checked on the JVM
 * (MovieControlsJvmTest).
 */
public final class MovieControls {
    /** The setting's default: off (a game's menu drawn over a movie would lose its D-pad and sticks until a touch brings them back) */
    public static final boolean ON = false;
    /** How long a movie plays before the controls shrink, ms */
    public static final long COLLAPSE_MS = 1000;
    /** How often the view asks the host, ms */
    public static final long POLL_MS = 250;
    /** The Switch buttons a control that stays has one of: what skips or pauses a movie */
    public static final List<String> KEEP = Arrays.asList("a", "b", "plus", "minus");

    private long since = -1;   // when this movie was first seen playing (-1: none playing)
    private boolean collapsed, waived;

    /** Whether a control stays drawn while the controls are shrunk: a button that presses A, B, + or −, Home and Capture */
    public static boolean keep(ControlsDoc.Control c) {
        if (ControlsDoc.HOME.equals(c.kind) || ControlsDoc.CAPTURE.equals(c.kind)) return true;
        if (!ControlsDoc.BUTTON.equals(c.kind) || c.presses == null) return false;
        for (String p : c.presses) if (KEEP.contains(p)) return true;
        return false;
    }

    /** The host's movie state at now (ms); true when the controls shrink or come back */
    public boolean update(boolean playing, long now) {
        if (!playing) { since = -1; waived = false; return set(false); }
        if (since < 0) since = now;
        return set(!waived && now - since >= COLLAPSE_MS);
    }

    /** A touch on none of the buttons left: true when it brings every control back (until this movie ends) */
    public boolean touched() {
        if (!collapsed) return false;
        waived = true;
        return set(false);
    }

    /** The setting turned off, or the editor opened: everything shows; true when that is a change */
    public boolean reset() { since = -1; waived = false; return set(false); }

    /** The controls are shrunk now */
    public boolean collapsed() { return collapsed; }

    private boolean set(boolean on) {
        if (collapsed == on) return false;
        collapsed = on;
        return true;
    }
}
