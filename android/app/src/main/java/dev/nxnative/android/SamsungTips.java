package dev.nxnative.android;

import android.content.Intent;
import android.os.Build;

/**
 * 3DECKER-NX: on a Samsung phone, once after the first game session, how to let Samsung's own game tools help instead of slowing the app down: add the app to
 * Game Launcher (so Game Booster and its Game performance setting treat it as a game, not as an app that GOS may throttle), pick a performance setting in Game
 * Booster, and pause USB PD charging while playing on the charger (the phone then runs from the charger, the battery stays cool). Game Launcher's own page opens
 * when it is installed. Nothing is changed for the player: Samsung's settings are not reachable by other apps
 */
final class SamsungTips {
    private SamsungTips() {}

    static final String GAME_LAUNCHER = "com.samsung.android.game.gamehome";

    static boolean samsung() { return "samsung".equalsIgnoreCase(Build.MANUFACTURER); }

    /** True when it showed (Home shows nothing else on this resume) */
    static boolean offer(MainActivity a) {
        if (!samsung() || Prefs.of(a).getBoolean("samsung_tips_shown", false)) return false;
        java.io.File[] played = new java.io.File(a.getFilesDir(), "perf").listFiles((d, n) -> n.endsWith(".tsv"));
        if (played == null || played.length == 0) return false;   // after a first game, when the tips mean something
        Prefs.of(a).edit().putBoolean("samsung_tips_shown", true).apply();
        show(a);
        return true;
    }

    /** The tips themselves (also from Settings › App) */
    static void show(android.app.Activity a) {
        Intent gl = a.getPackageManager().getLaunchIntentForPackage(GAME_LAUNCHER);
        dev.peanuts.ui.Sheet s = new dev.peanuts.ui.Sheet(a);
        s.setTitle(dev.peanuts.ui.Lang.any(a, "Play better on your Samsung"))
                .setMessage(dev.peanuts.ui.Lang.any(a, "1. Add 3decker-NX to Game Launcher (Game Launcher › Library › ⋮ › Add apps). Then Game Booster treats it as a game and does not slow it down like an ordinary app.")
                        + "\n\n" + dev.peanuts.ui.Lang.any(a, "2. In Game Booster (swipe up from the bottom while playing, Game Booster icon), set Game performance to Performance or Balanced.")
                        + "\n\n" + dev.peanuts.ui.Lang.any(a, "3. Playing on the charger? Turn on Pause USB PD charging in Game Booster: the phone runs from the charger and the battery stays cool. It needs a 25 W or faster charger."))
                .setNegativeButton("OK", null);
        if (gl != null) s.setPositiveButton("Open Game Launcher", (d, w) -> { try { a.startActivity(gl); } catch (RuntimeException e) { /* gone meanwhile */ } });
        s.show();
    }
}
