package dev.nxnative.android;

/**
 * 3DECKER-NX: the tutorial with pictures, a page of the project's site (https://3decker.github.io/3decker-NX/tutorial/: install, add games, prepare, play, GPU drivers), in the
 * app's language. A window tells each installation once that it exists and where it stays (Settings › Help › Tutorial with pictures); asked by the owner, 2026-12-26. It waits
 * until Home is free, as Wishes does, comes after the team's thank-you and is the only window of that start. Who opened the tutorial already does not get it. The browser opens
 * the page: the app sends nothing.
 */
final class TutorialTip {
    private TutorialTip() {}

    static final String SEEN = "tutorial_tip_seen";
    private static final long WAIT_MS = 2000;   // after Wishes' wait, so its window comes first
    private static final android.os.Handler MAIN = new android.os.Handler(android.os.Looper.getMainLooper());
    private static Runnable waiting;

    static String url(android.content.Context c) { return "https://3decker.github.io/3decker-NX/tutorial/?lang=" + dev.peanuts.ui.Lang.pick(c, "en", "es", "pt"); }

    /** The page, from Help, Getting started or the window */
    static void open(MainActivity a) {
        Prefs.of(a).edit().putBoolean(SEEN, true).apply();
        a.openLink(url(a));
    }

    private static boolean due(MainActivity a) { return dev.peanuts.PeanutsPrefs.setupDone(a) && !Prefs.of(a).getBoolean(SEEN, false); }

    /** Home may be free now (OpinionForm.again's places) */
    static void again(MainActivity a) {
        if (waiting != null) MAIN.removeCallbacks(waiting);
        waiting = null;
        if (!due(a) || FollowUp.windowShown()) return;
        MAIN.postDelayed(waiting = () -> {
            waiting = null;
            if (!due(a) || FollowUp.windowShown() || FollowUp.owed() || OpinionForm.showing() || OpinionForm.busy(a) != null) return;   // again() comes back
            show(a);
        }, WAIT_MS);
    }

    private static void show(MainActivity a) {
        FollowUp.windowIsShown();
        android.util.Log.i("nxnative", "tutorial window shown");
        new dev.peanuts.ui.Sheet(a)
                .setTitle("New: a tutorial with pictures")
                .setMessage("It shows step by step how to add your games, prepare them, play, and install or change the GPU driver. You can open it whenever you want in Settings › Help › Tutorial with pictures.")
                .setNegativeButton("Not now", null)
                .setPositiveButton("See the tutorial", (d, w) -> open(a))
                .setOnDismissListener(d -> { if (!a.isChangingConfigurations()) Prefs.of(a).edit().putBoolean(SEEN, true).apply(); else FollowUp.windowGone(); })   // a fold makes the screen anew: shown again there
                .show();
    }
}
