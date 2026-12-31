package dev.nxnative.android;

import dev.peanuts.ui.Kofi;

/**
 * 3DECKER-NX: a window that tells each installation once that the project can be supported on Ko-fi (asked by the owner, 2026-12-29; once more in 2.1.3). When: DonateRule. It counts as seen the
 * moment it shows, so a fold or a closed app does not bring it back; the page stays in Settings › About. Kofi.WINDOW turns off this window alone. The browser opens the
 * page: the app sends nothing.
 */
final class DonateAsk {
    private DonateAsk() {}

    private static final String SEEN = "donate_seen_213";   // 2.1.3 asks once more, with new words: who saw the first window ("donate_seen") sees this one, once
    private static final long WAIT_MS = 2250;   // after the thank-you's and the tutorial's waits, before the language question's
    private static final android.os.Handler MAIN = new android.os.Handler(android.os.Looper.getMainLooper());
    private static final DonateRule RULE = new DonateRule();
    private static Runnable waiting;

    /** Home opens (its resume) */
    static void opened() { RULE.opened(); }
    /** Another window is over Home, or was */
    static void covered() { RULE.covered(); stop(); }
    /** A game was asked for: by a card, a shortcut, a frontend or another program */
    static void starting() { RULE.starting(); stop(); }
    /** Home is no longer in front */
    static void left() { RULE.left(); stop(); }

    private static void stop() {
        if (waiting != null) MAIN.removeCallbacks(waiting);
        waiting = null;
    }

    private static boolean due(MainActivity a) {
        return DonateRule.due(Kofi.WINDOW, Kofi.page(Kofi.USER), dev.peanuts.PeanutsPrefs.setupDone(a), Prefs.of(a).getBoolean(SEEN, false));
    }

    /** Home may be free now (OpinionForm.again's places) */
    static void again(MainActivity a) {
        stop();
        if (BuildConfig.NX_TEST && new java.io.File(a.getExternalFilesDir(null), "donate-again").delete()) Prefs.of(a).edit().remove(SEEN).commit();   // the test app only: the window once more
        if (!RULE.may(due(a), FollowUp.windowShown())) return;
        MAIN.postDelayed(waiting = () -> {
            waiting = null;
            if (RULE.now(due(a), FollowUp.windowShown(), FollowUp.owed() || OpinionForm.showing(), a.resumed && a.onHome() && !a.advancedOpen, OpinionForm.busy(a) != null)) show(a);
        }, WAIT_MS);
    }

    private static void show(MainActivity a) {
        Prefs.of(a).edit().putBoolean(SEEN, true).commit();   // before it shows
        FollowUp.windowIsShown();
        java.util.Calendar c = java.util.Calendar.getInstance();
        boolean newYear = DonateRule.newYear(c.get(java.util.Calendar.MONTH) + 1, c.get(java.util.Calendar.DAY_OF_MONTH));   // the greeting of 2.1.3; who installs it later reads the plain words
        new dev.peanuts.ui.Sheet(a)
                .setTitle(newYear ? "Happy New Year!" : "Support 3decker-NX")
                .setMessage(newYear ? "Thank you for being part of 3decker-NX. Your reports and your kind words made it better. We wish you and your family a new year full of health, joy and good games.\n\nIf you want to help us bring improvements more often, your support pays for the tools, the server and test phones. Donating is voluntary and unlocks nothing extra: the app stays free and complete for everyone.\n\nYou can find this later in Settings › About."
                        : "Thank you for playing with 3decker-NX. It is free and complete for everyone. If you want to, your support pays for the tools, the server and test phones, and helps us bring improvements more often. Donating is voluntary and unlocks nothing extra.\n\nYou can find this later in Settings › About.")
                .setNegativeButton("Not now", null)
                .setPositiveButton("Donate on Ko-fi", (d, w) -> a.openLink(Kofi.page(Kofi.USER)))
                .show();
    }
}
