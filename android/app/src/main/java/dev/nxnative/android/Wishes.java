package dev.nxnative.android;

import java.time.LocalDate;

import dev.peanuts.ui.Season;

/**
 * 3DECKER-NX: the team's Christmas and New Year wishes: one window on Home, once each season, in the app's language (asked by the owner, 2026-12-25). From
 * December 20 to January 6 by the phone's date (Season.wishes). It waits until Home is free, as the opinion window does, and is the only window of that start.
 * Nothing is sent. The year it was seen is kept (the coming year's, so December and January count as one season).
 */
final class Wishes {
    private Wishes() {}

    private static final String SEEN = "wishes_seen_year";
    private static final long WAIT_MS = 1500;   // after a window about a report (FollowUp.again), which comes first
    private static final android.os.Handler MAIN = new android.os.Handler(android.os.Looper.getMainLooper());
    private static Runnable waiting;

    private static int due(MainActivity a) {
        LocalDate d = LocalDate.now();
        int w = Season.wishes(d.getMonthValue(), d.getDayOfMonth());
        if (w == Season.NONE || !dev.peanuts.PeanutsPrefs.setupDone(a)) return Season.NONE;
        return Prefs.of(a).getInt(SEEN, 0) == Season.year(d.getYear(), d.getMonthValue()) ? Season.NONE : w;
    }

    /** Home may be free now (OpinionForm.again's places) */
    static void again(MainActivity a) {
        if (waiting != null) MAIN.removeCallbacks(waiting);
        waiting = null;
        if (due(a) == Season.NONE || FollowUp.windowShown()) return;
        MAIN.postDelayed(waiting = () -> {
            waiting = null;
            int w = due(a);
            if (w == Season.NONE || FollowUp.windowShown() || FollowUp.owed() || OpinionForm.showing() || OpinionForm.busy(a) != null) return;   // again() comes back
            show(a, w);
        }, WAIT_MS);
    }

    private static void show(MainActivity a, int w) {
        LocalDate d = LocalDate.now();
        int year = Season.year(d.getYear(), d.getMonthValue());
        FollowUp.windowIsShown();
        new dev.peanuts.ui.Sheet(a)
                .setTitle(dev.peanuts.ui.Lang.any(a, w == Season.CHRISTMAS ? "🎄 Merry Christmas!" : "🎆 Happy New Year!"))
                .setMessage(dev.peanuts.ui.Lang.any(a, "Thank you for playing with 3decker-NX, for your reports and for your kind words. They help us make the app better every day.")
                        + "\n\n" + dev.peanuts.ui.Lang.any(a, "We wish you health, peace and many happy moments with the people you love. May the new year bring you everything good, and plenty of games.")
                        + "\n\n" + dev.peanuts.ui.Lang.any(a, "With love, the 3decker-NX team") + " ❤️")
                .setPositiveButton("Thank you!", null)
                .setOnDismissListener(x -> {
                    if (a.isChangingConfigurations()) FollowUp.windowGone();   // a fold took it down: again on the new screen
                    else Prefs.of(a).edit().putInt(SEEN, year).apply();
                }).show();
    }
}
