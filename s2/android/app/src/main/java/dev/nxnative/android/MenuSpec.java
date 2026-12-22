package dev.nxnative.android;

import android.content.Context;
import android.graphics.drawable.Drawable;

/**
 * 3DECKER-NX: the one layout of the in-game menus, here for the drawer (SidePanel.buildMenu). The same numbers, icon names and Stop words as the app's own
 * (android/app/src/main/java/dev/peanuts/ingame/MenuSpec.java: the Switch 1 game menu), which this module cannot see; dm/tools/tests/
 * test_android_ingame_menu_layout.py keeps the two the same.
 * <p>
 * Every menu has, where it has the entry, this order: Pause, Performance, Display, Controls, General, Send a report, Stop the game. Its header is the game's
 * name, a line with the GPU driver the game started with and a line with the title ID. Its rows are ROW_DP high for the panel's size (Small, Normal, Large),
 * never under 48 dp, each with a 24 dp icon and the label in ROW_SP. Stop asks first in the same words as the app's MenuSpec.STOP_* (here the strings
 * game_stop_the_game_2, game_the_game_ends_unsaved_progress, common_stop and game_keep_running: the test checks their English).
 */
final class MenuSpec {
    private MenuSpec() {}

    static final int ROW_MIN_DP = 48;
    private static final int[] ROW_DP = {48, 48, 56};
    static final int ICON_DP = 24, ICON_GAP_DP = 12;
    static final float ROW_SP = 15f;
    static final float TITLE_SP = 18f, DETAIL_SP = 13f;

    static final String ICON_PAUSE = "pause", ICON_RESUME = "play", ICON_PERFORMANCE = "bolt", ICON_DISPLAY = "display", ICON_CONTROLS = "controller",
            ICON_GENERAL = "settings", ICON_REPORT = "gauge", ICON_STOP = "stop";

    /** The sections' icons, in TAB_NAMES' order (Performance, Display, Controls, General) */
    static final String[] TAB_ICONS = {ICON_PERFORMANCE, ICON_DISPLAY, ICON_CONTROLS, ICON_GENERAL};

    /** A row's height in pixels for the panel's size (Prefs.panelSize; anything else reads as Normal) at density dp */
    static int rowPx(float dp, int panelSize) {
        int s = panelSize >= 0 && panelSize < ROW_DP.length ? panelSize : 1;
        return Math.round(Math.max(ROW_MIN_DP, ROW_DP[s]) * dp);
    }

    /** The app's icon of that name (S2Hooks.menuIcon: the Switch 1 menu's solid icons), else null: the caller keeps its own (Asterwake's own build) */
    static Drawable icon(Context c, String name) {
        java.util.function.BiFunction<Context, String, Drawable> f = S2Hooks.menuIcon;
        if (f == null) return null;
        try { return f.apply(c, name); } catch (RuntimeException e) { return null; }
    }
}
