package dev.nxnative.android;

import android.app.Activity;

/**
 * 3DECKER-NX: a window tells each installation once that a game can be prepared on a PC (PcGuide says when), and the way to its guide from there, a game's Build area
 * (GameSheet) and a Switch 2 game's page (S2Hooks.pcGuide). It waits until Home is free, as TutorialTip does, one window a start, never over a game. The browser opens
 * the page: the app sends nothing.
 */
public final class PcTip {
    private PcTip() {}

    private static final String SEEN = "pc_tip_seen";
    private static final long WAIT_MS = 3000;   // after the thank-you's, the tutorial's and the language question's waits
    private static final android.os.Handler MAIN = new android.os.Handler(android.os.Looper.getMainLooper());
    private static Runnable waiting;

    /** The guide in the browser; where there is none (a TV), its address, to open on the PC. Who opened it does not get the window */
    public static void open(Activity a) {
        Prefs.of(a).edit().putBoolean(SEEN, true).apply();
        try { a.startActivity(new android.content.Intent(android.content.Intent.ACTION_VIEW, android.net.Uri.parse(PcGuide.url(dev.peanuts.ui.Lang.lang(a))))); }
        catch (android.content.ActivityNotFoundException e) {
            new dev.peanuts.ui.Sheet(a).setTitle("Prepare your games on a PC").setMessage(dev.peanuts.ui.Lang.format(a, "Open this address on your PC: {}", PcGuide.ADDRESS))
                    .setPositiveButton("OK", null).show();
        }
    }

    private static boolean due(MainActivity a) {
        return PcGuide.window(PcGuide.ANNOUNCED, dev.peanuts.PeanutsPrefs.setupDone(a), dev.peanuts.PeanutsPrefs.hasKeys(a), Prefs.of(a).getBoolean(TutorialTip.SEEN, false), Prefs.of(a).getBoolean(SEEN, false));
    }

    /** Home may be free now (OpinionForm.again's places) */
    static void again(MainActivity a) {
        if (waiting != null) MAIN.removeCallbacks(waiting);
        waiting = null;
        if (!PcGuide.ANNOUNCED || FollowUp.windowShown() || !due(a)) return;
        MAIN.postDelayed(waiting = () -> {
            waiting = null;
            if (!due(a) || FollowUp.windowShown() || FollowUp.owed() || OpinionForm.showing() || OpinionForm.busy(a) != null) return;   // again() comes back
            show(a);
        }, WAIT_MS);
    }

    private static void show(MainActivity a) {
        FollowUp.windowIsShown();
        new dev.peanuts.ui.Sheet(a)
                .setTitle("New: prepare your games on a PC")
                .setMessage("If a game takes long to prepare on this phone, a Windows PC usually does it much faster. The program is called 3decker-NX PC. It is an early version, and its guide shows every step. You also find the guide where you prepare a game.")
                .setNegativeButton("Not now", null)
                .setPositiveButton("See the guide", (d, w) -> open(a))
                .setOnDismissListener(d -> { if (!a.isChangingConfigurations()) Prefs.of(a).edit().putBoolean(SEEN, true).apply(); else FollowUp.windowGone(); })   // a fold makes the screen anew: shown again there
                .show();
    }
}
