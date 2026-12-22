package dev.peanuts.ingame;

import android.content.Context;

/**
 * 3DECKER-NX: the one layout of the in-game menus: the Switch 1 game menu (GameMenu), the one menu's Game rows (GameRows) and the Switch 2 drawer
 * (s2/android/app/src/main/java/dev/nxnative/android/MenuSpec.java holds the same numbers: the Switch 2 side is its own module and cannot see this class;
 * dm/tools/tests/test_android_ingame_menu_layout.py keeps the two the same).
 * <p>
 * Every menu has, where it has the entry, this order: Pause, Performance, Display, Controls, General, Send a report, Stop the game. Its header is the game's
 * name, a line with the GPU driver the game started with and a line with the title ID. Its rows are ROW_DP high for the panel's size (Prefs.panelSize: Small,
 * Normal, Large), never under 48 dp (a touch target), each with a 24 dp icon (the solid pis_* icons: ICON_*) and the label in ROW_SP. Stop asks first in
 * the same words (STOP_*).
 */
public final class MenuSpec {
    private MenuSpec() {}

    /** A row's height by the panel's size (Small, Normal, Large); a row is never lower than ROW_MIN_DP */
    public static final int ROW_MIN_DP = 48;
    private static final int[] ROW_DP = {48, 48, 56};
    /** The row's icon, the gap from it to the label, and the label's size (sp, times the panel's text size) */
    public static final int ICON_DP = 24, ICON_GAP_DP = 12;
    public static final float ROW_SP = 15f;
    /** The header: the game's name, then the driver and title ID lines (sp, times the panel's text size) */
    public static final float TITLE_SP = 18f, DETAIL_SP = 13f;

    /** The icons (Look.icon names: res drawable pis_<name>) of the entries the menus share */
    public static final String ICON_PAUSE = "pause", ICON_RESUME = "play", ICON_PERFORMANCE = "bolt", ICON_DISPLAY = "display", ICON_CONTROLS = "controller",
            ICON_GENERAL = "settings", ICON_REPORT = "gauge", ICON_STOP = "stop";

    /** Stop asks first: the question, what it means, the safe choice and Stop (the quick menu's General › Stop the game says the same) */
    public static final String STOP_TITLE = "Stop the game?", STOP_MESSAGE = "The game ends; unsaved progress is lost. The log stays for Share log.",
            STOP_KEEP = "Keep running", STOP_CONFIRM = "Stop";

    /** A row's height in pixels for the panel's size (Prefs.panelSize; anything else reads as Normal) */
    public static int rowPx(Context c, int panelSize) {
        int s = panelSize >= 0 && panelSize < ROW_DP.length ? panelSize : 1;
        return Look.dp(c, Math.max(ROW_MIN_DP, ROW_DP[s]));
    }

    /** The header's driver line: "GPU driver: <its name>", or the phone's own (driver null) */
    public static String driverLine(Context c, String driver) {
        return driver == null || driver.isEmpty() ? dev.peanuts.ui.Lang.any(c, "GPU driver: system") : dev.peanuts.ui.Lang.format(c, "GPU driver: {}", driver);
    }
}
