package dev.nxnative.android;

import android.app.Activity;
import android.app.AlertDialog;
import android.widget.LinearLayout;

/**
 * 3DECKER-NX: Getting started, a short sheet for a new player: what to do first and in which order (keys and firmware, only for Switch games; a games
 * folder; Prepare, once per Switch game; Play, and the two in-game menus), each step marked Done when it is. Shown once, on the first Home after the
 * setup for a player who has not seen the Home tour yet (a new install: an older player who saw the tour is not interrupted); the Home tour follows when
 * the sheet closes. Settings › Help › Getting started opens it again. Nothing is downloaded: it reads only what the app has (the keys file, the
 * firmware's fonts, the folder list).
 */
final class GettingStarted {
    private GettingStarted() {}

    static final String SHOWN = "getting_started_shown";
    private static AlertDialog showing;

    /** Home was built: the sheet once, for a new player (setup done, Home tour not seen yet); true while it shows (Home's tour waits for it, then = after it) */
    static boolean maybe(MainActivity a, Runnable then) {
        if (showing != null && showing.isShowing()) return true;
        if (Prefs.of(a).getBoolean(SHOWN, false) || !dev.peanuts.PeanutsPrefs.setupDone(a) || Prefs.of(a).getBoolean(HomeTour.DONE, false)) return false;
        Prefs.of(a).edit().putBoolean(SHOWN, true).apply();
        show(a, then);
        return true;
    }

    /** The sheet; after: when it closes (null: nothing) */
    static void show(MainActivity a, Runnable after) {
        boolean keys = dev.peanuts.PeanutsPrefs.hasKeys(a), firmware = dev.peanuts.PeanutsPrefs.hasFonts(a);
        boolean folder = !dev.peanuts.folders.FolderKinds.GAMES.list(a).isEmpty();
        dev.peanuts.ui.Sheet.Body box = new dev.peanuts.ui.Sheet.Body(a);
        box.text("Four steps to your first game. You can open this again in Settings › Help › Getting started.");
        step(a, box, "1. Keys and firmware (Switch games only)",
                "Switch and Switch 2 games need your console's keys (prod.keys) and its firmware: Settings › Console. Games of the other consoles don't need them.",
                keys && firmware);
        step(a, box, "2. Add your games folder",
                "Pick the folder where your game files are, with Add games on Home or Settings › Library › Add folder. The app finds the games in it by itself.",
                folder);
        step(a, box, "3. Prepare each Switch game once",
                "Before its first start, a Switch game is prepared for your phone. It takes a few minutes and goes on with the screen off and when you leave the app; charge the phone if you can. After that it opens fast.",
                false);
        step(a, box, "4. Play",
                "Tap a game, then Play. While you play, tap the left edge of the screen near the top for the game menu, and the right edge for quick settings.",
                false);
        box.note("Something not working? Settings › Help › Readiness check says whether your phone is ready, and Share log sends what happened.");
        box.group(dev.peanuts.ui.PUi.listCard(a)).addView(new Ui.Setting(a, "📖", "Tutorial with pictures", v -> TutorialTip.open(a))
                .value("Step by step: add games, play, change the GPU driver (opens the browser)").chevron(a).view);
        if (after == null) {   // from Settings: the tour of Home too (after the setup it follows by itself)
            LinearLayout card = box.group(dev.peanuts.ui.PUi.listCard(a));
            card.addView(new Ui.Setting(a, "🧭", "Show the Home tour", v -> {
                if (showing != null) showing.dismiss();
                a.page(false);
                HomeTour.again(a);
            }).value("What each part of Home does").chevron(a).view);
        }
        showing = new dev.peanuts.ui.Sheet(a).setTitle("Getting started").setView(box)
                .setPositiveButton("Got it", null)
                .setNeutralButton("Open Settings", (d, w) -> a.page(true))
                .setOnDismissListener(d -> { showing = null; if (after != null) after.run(); })
                .show();
    }

    /** One step: its heading, what to do, and Done once it is done */
    private static void step(Activity a, dev.peanuts.ui.Sheet.Body box, String title, String text, boolean done) {
        box.group(dev.peanuts.ui.Sheet.heading(a, title));
        box.note(text);
        if (done) box.note("Done");
    }
}
