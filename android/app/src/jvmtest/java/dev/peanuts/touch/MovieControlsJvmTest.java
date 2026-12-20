package dev.peanuts.touch;

import java.util.Arrays;

/** MovieControls on the JVM (no argument; prints "ok" or throws): which controls stay, the wait before they shrink, the touch that brings them back until the
 *  movie ends, and the reset. */
public final class MovieControlsJvmTest {
    private static void check(boolean ok, String what) { if (!ok) throw new AssertionError(what); }

    private static ControlsDoc.Control control(String id, String kind, String... presses) {
        ControlsDoc.Control c = new ControlsDoc.Control();
        c.id = id; c.kind = kind; c.presses = presses.length == 0 ? null : Arrays.asList(presses);
        return c;
    }

    public static void main(String[] args) {
        // ---- what stays: A, B, + and − (a button of the player's own that presses one too), Home and Capture; never a stick, the D-pad or a shoulder
        check(MovieControls.keep(control("a", ControlsDoc.BUTTON, "a")) && MovieControls.keep(control("plus", ControlsDoc.BUTTON, "plus"))
                && MovieControls.keep(control("minus", ControlsDoc.BUTTON, "minus")) && MovieControls.keep(control("b", ControlsDoc.BUTTON, "b")), "A, B, + and − stay");
        check(MovieControls.keep(control("extra1", ControlsDoc.BUTTON, "zr", "b")), "a button of one's own that presses B stays");
        check(MovieControls.keep(control("home", ControlsDoc.HOME)) && MovieControls.keep(control("capture", ControlsDoc.CAPTURE)), "Home and Capture stay");
        check(!MovieControls.keep(control("x", ControlsDoc.BUTTON, "x")) && !MovieControls.keep(control("zl", ControlsDoc.BUTTON, "zl")), "X and ZL go");
        check(!MovieControls.keep(control("stick_l", ControlsDoc.STICK)) && !MovieControls.keep(control("dpad", ControlsDoc.DPAD)), "sticks and the D-pad go");
        check(!MovieControls.keep(control("extra2", ControlsDoc.BUTTON)), "a button pressing nothing goes");
        check(!MovieControls.ON, "off by default");

        // ---- a movie shrinks them after COLLAPSE_MS, and its end brings them back at once
        MovieControls m = new MovieControls();
        check(!m.update(false, 0) && !m.collapsed(), "no movie: nothing changes");
        check(!m.update(true, 100) && !m.collapsed(), "a movie just started: not yet");
        check(!m.update(true, 100 + MovieControls.COLLAPSE_MS - 1) && !m.collapsed(), "just under the wait: not yet");
        check(m.update(true, 100 + MovieControls.COLLAPSE_MS) && m.collapsed(), "the wait over: shrunk, told once");
        check(!m.update(true, 5000) && m.collapsed(), "still playing: no change told");
        check(m.update(false, 5100) && !m.collapsed(), "the movie ended: back at once");
        check(!m.update(true, 5200) && !m.collapsed(), "the next movie waits again");

        // ---- a short clip never shrinks them
        MovieControls s = new MovieControls();
        s.update(true, 0); s.update(false, 600);
        check(!s.update(true, 700) && !s.update(true, 1600) && !s.collapsed(), "a stop restarts the wait");

        // ---- a touch beside the buttons left: everything back until this movie ends; the next movie shrinks them again
        MovieControls t = new MovieControls();
        check(!t.touched(), "not shrunk: a touch changes nothing");
        t.update(true, 0); t.update(true, 2000);
        check(t.collapsed() && t.touched() && !t.collapsed(), "shrunk: a touch brings them back");
        check(!t.update(true, 9000) && !t.collapsed(), "the same movie playing on: they stay back");
        t.update(false, 9100);
        t.update(true, 9200);
        check(t.update(true, 9200 + MovieControls.COLLAPSE_MS) && t.collapsed(), "the next movie: shrunk again");

        // ---- reset (the setting off, the editor open)
        check(t.reset() && !t.collapsed() && !t.reset(), "reset: back, told once");
        check(!t.update(true, 20000) && !t.collapsed(), "after a reset the wait starts again");
        System.out.println("ok");
    }
}
