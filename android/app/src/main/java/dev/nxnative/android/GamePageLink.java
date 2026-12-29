package dev.nxnative.android;

import android.app.Activity;
import android.content.Intent;

/**
 * 3DECKER-NX: All consoles' ways to a Switch 1 game and back. Its page, asked for from a screen that is not Home (All consoles): the page is part of MainActivity, so an intent takes the title ID
 * there. MainActivity is singleTask and closes the screen above it, so the intent also carries the way back: Back on the page opens All consoles again, on the
 * console and the search it had. dm/tools/tests/test_android_game_page_link.py runs it on the JVM
 */
final class GamePageLink {
    private GamePageLink() {}

    static final String PAGE = "tdx_switch1_page", AREA = "tdx_switch1_page_area", BACK = "tdx_switch1_page_back";

    /** On FrontendLaunch's intent, and handed on to the game's: All consoles started it, so its end shows All consoles, which waits below it in the app's task */
    static final String OWN = "tdx_own_page";

    /** A game's end sends the app behind what started it only for a real frontend or a home screen shortcut (GameActivity.backToFrontend) */
    static boolean toFrontend(Intent game) { return game.getBooleanExtra("frontend", false) && !game.getBooleanExtra(OWN, false); }

    /** Opens the page through MainActivity from any other screen; false on MainActivity itself, which shows it where it is */
    static boolean open(Activity act, String titleId, String area) {
        if (act instanceof MainActivity) return false;
        Intent i = new Intent(act, MainActivity.class).addFlags(Intent.FLAG_ACTIVITY_CLEAR_TOP | Intent.FLAG_ACTIVITY_SINGLE_TOP).putExtra(PAGE, titleId);
        if (area != null) i.putExtra(AREA, area);
        if (act instanceof AllGamesActivity) i.putExtra(BACK, ((AllGamesActivity) act).place());
        act.startActivity(i);
        return true;
    }

    /** MainActivity's intent: true when it asks for a page, which shows now, with its way back */
    static boolean take(MainActivity a, Intent i) {
        String id = i.getStringExtra(PAGE);
        if (id == null) return false;
        GamePagePort.open(a, id, i.getStringExtra(AREA));
        if (a.settingsGame != null && a.settingsGame.titleId.equalsIgnoreCase(id)) a.pageBack = i.getStringArrayExtra(BACK);
        else android.util.Log.w(dev.peanuts.LogTags.APP, "no page for " + id + ": the library does not know it");
        return true;
    }
}
