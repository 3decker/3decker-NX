package dev.peanuts.display;

import android.app.Activity;
import android.content.Context;
import android.view.Display;
import android.view.WindowManager;

/**
 * The running game's display mode request: frame generation's output rate when it is on (RunningDisplayPolicy.framegenMode), 60 Hz for a held 30 fps cap
 * (RunningDisplayPolicy.mode), else on the device's own screen a mode the game's frame rate falls on evenly (even, RunningDisplayPolicy.evenMode), else on a
 * TV or monitor 60 Hz when it runs 30 or 50 Hz (tv). 3DECKER-NX: on the device's own screen a game that holds a steady 60, 30, 20 or 15 fps with frame generation off
 * gets the 60 Hz mode instead of the fastest even one (slow, DM_DISPLAY_SLOW, or a live page on a 60 Hz second screen: RunningDisplayPolicy.matchesPage), and the fastest even mode again once it stops holding its rate.
 */
public final class RunningDisplayMode {
    public void update(Activity activity, String status, int frameGenerationEnabled) {
        update(activity, status, frameGenerationEnabled, 0, 0);
    }

    /** target / mult: frame generation's target rate (0: a fixed multiplier) and multiplier, the rate the window shows then (RunningDisplayPolicy.shownRate) */
    public void update(Activity activity, String status, int frameGenerationEnabled, int target, int mult) {
        update(activity, status, frameGenerationEnabled, target, mult, Float.NaN);
    }

    /** measured: the game's frames a second now (Native.fps' first; NaN: no reading), for the slow rule (slow) */
    public void update(Activity activity, String status, int frameGenerationEnabled, int target, int mult, float measured) {
        update(activity, status, frameGenerationEnabled, target, mult, measured, 0);
    }

    /** secondHz: the refresh rate of the device's second screen while a live page is drawn there (Companion.livePageHz), 0: none */
    public void update(Activity activity, String status, int frameGenerationEnabled, int target, int mult, float measured, float secondHz) {
        Display display = dev.nxnative.android.Compat.display(activity);
        int selected = 0;
        if (display != null) {
            Display.Mode current = display.getMode();
            Display.Mode[] supported = display.getSupportedModes();
            RunningDisplayPolicy.Mode[] modes = new RunningDisplayPolicy.Mode[supported.length];
            for (int i = 0; i < supported.length; i++) {
                Display.Mode mode = supported[i];
                modes[i] = new RunningDisplayPolicy.Mode(mode.getModeId(), mode.getPhysicalWidth(), mode.getPhysicalHeight(), mode.getRefreshRate());
            }
            int cap = RunningDisplayPolicy.effectiveCap(status);
            selected = RunningDisplayPolicy.mode(cap, frameGenerationEnabled, current.getPhysicalWidth(), current.getPhysicalHeight(), modes);
            if (selected == 0 && !dev.peanuts.Screens.onTv(activity)) {   // a TV keeps its own rule: its mode switches are slow and each is a moment of black
                if (frameGenerationEnabled != 0) {
                    slow(0, Float.NaN, null, null);
                    selected = RunningDisplayPolicy.framegenMode(RunningDisplayPolicy.shownRate(RunningDisplayPolicy.contentRate(status), frameGenerationEnabled, mult, target),
                            activity.getWindow().getAttributes().preferredDisplayModeId, current.getPhysicalWidth(), current.getPhysicalHeight(), current.getRefreshRate(), modes);
                } else {
                    int rate = RunningDisplayPolicy.contentRate(status), was = slowId;
                    page = !RunningDisplayPolicy.slowAllowed(status) && RunningDisplayPolicy.matchesPage(rate, secondHz);
                    selected = slow(page || RunningDisplayPolicy.slowAllowed(status) ? rate : 0, measured, current, modes);
                    if (selected == 0 && was != 0)   // the game stopped holding its rate: the fastest even mode at once (a released request can leave the panel at 60 Hz)
                        selected = RunningDisplayPolicy.evenMode(rate, frameGenerationEnabled, current.getPhysicalWidth(), current.getPhysicalHeight(), 0, 0, 0, modes);
                    else if (selected == 0)
                        selected = even(rate, frameGenerationEnabled, current, activity.getWindow().getAttributes().preferredDisplayModeId, modes);
                }
            } else slow(0, Float.NaN, null, null);
            if (selected == 0 && frameGenerationEnabled == 0) selected = tv(activity, display, modes);
        }
        apply(activity, selected);
    }

    /** 3DECKER-NX: a Switch 2 game that asks for the slow mode (S2Hooks.runningDisplay, one game per process): {its status, its measured frames a second, a log line's taker}; null: it no longer asks */
    @SuppressWarnings("unchecked")
    public void switch2(Activity activity, Object[] x) {
        if (x == null) { clear(activity); return; }
        log = (java.util.function.Consumer<String>) x[2];
        update(activity, (String) x[0], 0, 0, 0, (Float) x[1]);
    }

    /** Below this rate (0: none) the even mode is looked for: the rate of an even mode the display did not take within WAIT updates of the request */
    private float ceiling;
    private int waited, rate, sinceCeiling, retryAfter = RETRY;
    private static final int WAIT = 4;   // updates (500 ms each, GameActivity.fpsTick): a mode switch takes well under a second
    private static final int RETRY = 60, RETRY_MAX = 480;   // updates: a ceiling is dropped after 30 s, then after twice as long each time, at most 4 minutes

    /**
     * The even mode for the game's rate (RunningDisplayPolicy.evenMode). A request the display has not followed after WAIT updates (a user's peak refresh rate below it
     * outranks a window's request) gives way to the next slower even mode, so a 60 fps game under a 90 Hz limit gets 60 Hz instead of staying on 90.
     */
    private int even(int rate, int frameGenerationEnabled, Display.Mode current, int requested, RunningDisplayPolicy.Mode[] modes) {
        // A refusal need not last (a slow switch, battery saver, a thermal limit): a new rate starts from the fastest even mode again, and a ceiling is dropped after
        // RETRY updates, then after twice as long each time, so a display that keeps refusing is not asked every 30 s. The retry asks the fastest even mode whatever
        // the step-down left: neither the slower mode it asked nor an even rate the panel runs keeps it (evenMode would keep both)
        boolean retry = false;
        if (rate != this.rate) { this.rate = rate; ceiling = 0; waited = 0; sinceCeiling = 0; retryAfter = RETRY; }
        else if (ceiling > 0 && ++sinceCeiling >= retryAfter) { ceiling = 0; sinceCeiling = 0; retryAfter = Math.min(retryAfter * 2, RETRY_MAX); retry = true; }
        int id = RunningDisplayPolicy.evenMode(rate, frameGenerationEnabled, current.getPhysicalWidth(), current.getPhysicalHeight(), retry ? 0 : current.getRefreshRate(), retry ? 0 : requested, ceiling, modes);
        if (id == 0 || id != requested || RunningDisplayPolicy.evenFor(current.getRefreshRate(), rate)) { waited = 0; return id; }
        if (++waited < WAIT) return id;
        waited = 0;
        for (RunningDisplayPolicy.Mode m : modes) if (m.id == id) ceiling = m.hz;
        sinceCeiling = 0;
        int lower = RunningDisplayPolicy.evenMode(rate, frameGenerationEnabled, current.getPhysicalWidth(), current.getPhysicalHeight(), current.getRefreshRate(), requested, ceiling, modes);
        return lower;
    }

    /** 3DECKER-NX: false turns the slow rule off for this window (the tests; a run turns it off with DM_DISPLAY_SLOW=0, the status' sixth field, RunningDisplayPolicy.slowAllowed) */
    private boolean slowOn = true;
    public void slowOn(boolean on) { slowOn = on; }
    /** 3DECKER-NX: a line for the run's log when the slow mode is asked or given up (GameActivity: Native.note); null: none */
    public java.util.function.Consumer<String> log;
    private boolean page;   // the slow mode is asked for the second screen's live page, not for DM_DISPLAY_SLOW
    private int slowId, slowRate, steadyN, missN, steadyNeed = STEADY;
    private static final int STEADY = 20, STEADY_MAX = 240;   // updates (500 ms each): 10 s of a steady rate before the slow mode, twice as long after each give-up, at most 2 min
    private static final int MISS = 4;                         // updates below the rate (2 s) give it up

    /**
     * The slow mode (RunningDisplayPolicy.slowMode) once the game's measured rate has held its rate (RunningDisplayPolicy.steady) for steadyNeed updates; given up after MISS
     * updates in a row below it, so a game that misses frames gets the faster even mode back (at 60 Hz a late frame waits a whole 16.7 ms refresh, at 120 Hz 8.3 ms). 0: none.
     * A new rate, frame generation, a TV, a missing 60 Hz mode or DM_DISPLAY_SLOW=0 start the count again
     */
    private int slow(int rate, float measured, Display.Mode current, RunningDisplayPolicy.Mode[] modes) {
        int id = slowOn && current != null ? RunningDisplayPolicy.slowMode(rate, 0, current.getPhysicalWidth(), current.getPhysicalHeight(), modes) : 0;
        if (page && id != 0 && id == slowId && rate != slowRate) { slowRate = rate; missN = 0; }   // the game's own switch between 60 and 30 keeps the page's match
        if (id == 0 || rate != slowRate) {
            if (slowId != 0 && log != null) log.accept("display: the " + slowRate + " fps rate's 60 Hz request released (rate now " + rate + " fps)");
            slowRate = rate; steadyN = 0; missN = 0; slowId = 0; steadyNeed = STEADY;
            if (id == 0) return 0;
        }
        boolean ok = RunningDisplayPolicy.steady(measured, rate);
        if (slowId != 0) {
            missN = ok ? 0 : missN + 1;
            if (missN < MISS) return slowId;
            slowId = 0; missN = 0; steadyN = 0; steadyNeed = Math.min(steadyNeed * 2, STEADY_MAX);
            if (log != null) log.accept("display: " + rate + " fps not held (" + measured + " fps for 2 s): back to the fastest even mode, the 60 Hz request again after " + steadyNeed / 2 + " s steady");
            return 0;
        }
        steadyN = ok ? steadyN + 1 : 0;
        if (steadyN < steadyNeed) return 0;
        slowId = id; missN = 0;
        if (log != null) log.accept("display: 60 Hz for a steady " + rate + " fps (" + measured + " fps; " + (page ? "the second screen draws a live page at 60 Hz)" : "DM_DISPLAY_SLOW=0 keeps the fastest even mode)"));
        return slowId;
    }

    /** Released while the game is paused or in the background; on a TV the 60 Hz request stays, so the TV does not switch its mode back and forth (each switch is a moment of black) */
    public void clear(Activity activity) {
        ceiling = 0; waited = 0; rate = 0; sinceCeiling = 0; retryAfter = RETRY;   // the next start asks the fastest even mode again
        slowId = 0; slowRate = 0; steadyN = 0; missN = 0; steadyNeed = STEADY;   // 3DECKER-NX: and the slow mode only after a steady rate again
        Display display = dev.nxnative.android.Compat.display(activity);
        apply(activity, display == null || activity.isFinishing() ? 0 : tv(activity, display, null));
    }

    /** Play on the TV (#358): 60 Hz on a TV or monitor that runs 30 or 50 Hz (RunningDisplayPolicy.tvMode); 0 elsewhere */
    private static int tv(Activity activity, Display display, RunningDisplayPolicy.Mode[] modes) {
        if (!dev.peanuts.Screens.onTv(activity)) return 0;
        Display.Mode current = display.getMode();
        if (modes == null) {
            Display.Mode[] supported = display.getSupportedModes();
            modes = new RunningDisplayPolicy.Mode[supported.length];
            for (int i = 0; i < supported.length; i++) modes[i] = new RunningDisplayPolicy.Mode(supported[i].getModeId(), supported[i].getPhysicalWidth(), supported[i].getPhysicalHeight(), supported[i].getRefreshRate());
        }
        int requested = activity.getWindow().getAttributes().preferredDisplayModeId;
        if (requested != 0) for (RunningDisplayPolicy.Mode m : modes) if (m.id == requested && RunningDisplayPolicy.evenFor60(m.hz)) return requested;   // the display already runs what was asked
        return RunningDisplayPolicy.tvMode(current.getPhysicalWidth(), current.getPhysicalHeight(), current.getRefreshRate(), modes);
    }

    /** Release the window request before an in-app FG enable; the display switch itself is asynchronous. */
    public static void beforeFrameGeneration(Context context, boolean enabled) {
        if (enabled && context instanceof Activity) apply((Activity) context, 0);
    }

    private static void apply(Activity activity, int mode) {
        WindowManager.LayoutParams attributes = activity.getWindow().getAttributes();
        if (attributes.preferredDisplayModeId == mode) return;
        attributes.preferredDisplayModeId = mode;
        activity.getWindow().setAttributes(attributes);
    }
}
