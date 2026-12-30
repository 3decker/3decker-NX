package dev.nxnative.android;

import android.app.Activity;

import java.util.function.BiConsumer;
import java.util.function.Consumer;

/**
 * 3DECKER-NX: the panel's 60 Hz mode for a game that asks for it (DM_DISPLAY_SLOW, else its profile's display_slow: the sixth field of Native.fpsCapStatus). The app's own rule
 * for its Switch 1 games decides (S2Hooks.runningDisplay: dev.peanuts.display.RunningDisplayMode), so this launcher has no copy of it. A game that does not ask, or frame
 * generation on (its images need the faster panel), leaves the window without a request.
 */
final class SteadyDisplay {
    private boolean asking;

    /** Every GameActivity.fpsTick. status: Native.fpsCapStatus, null while the game is paused; frameGen: Native.frameGenStatus; fps: the game's measured frames a second (NaN: no reading) */
    void tick(BiConsumer<Activity, Object[]> rule, Activity a, String status, String frameGen, float fps, Consumer<String> log) {
        if (rule == null) return;
        boolean ask = asks(status) && !generates(frameGen);
        if (!ask && !asking) return;
        asking = ask;
        rule.accept(a, ask ? new Object[] {status, fps, log} : null);
    }

    static boolean asks(String status) {
        String[] f = status == null ? new String[0] : status.trim().split("\\s+");
        return f.length > 5 && f[5].equals("1");
    }

    private static boolean generates(String s) { return s != null && (s.startsWith("1") || s.startsWith("2")); }
}
