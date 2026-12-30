// 3DECKER-NX: Season on the JVM (peanuts/tests/test_season.py); prints "ok <n>" or exits 1 naming the first case that differs
package dev.peanuts.ui;

/** The seasons by date, the preview and the Off choice, the year New Year names, the countdown and the launcher aliases */
public final class SeasonJvmTest {
    static int n;

    static void check(String what, Object got, Object want) {
        n++;
        if (!String.valueOf(got).equals(String.valueOf(want))) { System.out.println(what + ": got " + got + ", want " + want); System.exit(1); }
    }

    public static void main(String[] args) {
        // Christmas from December 1 to January 6, New Year from December 31 to January 2 (it wins), none the rest of the year
        check("Nov 30", Season.of(11, 30), Season.NONE);
        check("Dec 1", Season.of(12, 1), Season.CHRISTMAS);
        check("Dec 24", Season.of(12, 24), Season.CHRISTMAS);
        check("Dec 30", Season.of(12, 30), Season.CHRISTMAS);
        check("Dec 31", Season.of(12, 31), Season.NEW_YEAR);
        check("Jan 1", Season.of(1, 1), Season.NEW_YEAR);
        check("Jan 2", Season.of(1, 2), Season.NEW_YEAR);
        check("Jan 3", Season.of(1, 3), Season.CHRISTMAS);
        check("Jan 6", Season.of(1, 6), Season.CHRISTMAS);
        check("Jan 7", Season.of(1, 7), Season.NONE);
        check("Jul 4", Season.of(7, 4), Season.NONE);
        for (int m = 2; m <= 11; m++) for (int d = 1; d <= 31; d++) check("none " + m + "/" + d, Season.of(m, d), Season.NONE);

        // Settings: Off shows none, a preview either season on any day, Automatic and Always on the date's
        check("off in December", Season.shown(Season.OFF, 0, 12, 24), Season.NONE);
        check("off with a preview", Season.shown(Season.OFF, 1, 7, 4), Season.NONE);
        check("preview Christmas in July", Season.shown(Season.AUTO, 1, 7, 4), Season.CHRISTMAS);
        check("preview New Year at Christmas", Season.shown(Season.AUTO, 2, 12, 24), Season.NEW_YEAR);
        check("auto", Season.shown(Season.AUTO, 0, 12, 31), Season.NEW_YEAR);
        check("always", Season.shown(Season.ALWAYS, 0, 1, 5), Season.CHRISTMAS);
        check("always out of season", Season.shown(Season.ALWAYS, 0, 3, 1), Season.NONE);

        // the year shown: the coming one on December 31, the new one on January 1 and 2
        check("Dec 31 2026", Season.year(2026, 12), 2027);
        check("Jan 1 2027", Season.year(2027, 1), 2027);
        check("Jan 2 2027", Season.year(2027, 1), 2027);
        check("Dec 31 2099", Season.year(2099, 12), 2100);
        check("counts on Dec 31", Season.counting(12), true);
        check("Happy on Jan 1", Season.counting(1), false);

        // the countdown
        check("midnight", java.util.Arrays.toString(Season.left(0)), "[24, 0, 0]");
        check("18:17:43", java.util.Arrays.toString(Season.left(18 * 3600 + 17 * 60 + 43)), "[5, 42, 17]");
        check("last second", java.util.Arrays.toString(Season.left(86_399)), "[0, 0, 1]");
        check("past the end", java.util.Arrays.toString(Season.left(90_000)), "[0, 0, 0]");
        check("two digits", Season.two(5) + Season.two(42), "0542");

        // the team's wishes (Wishes): Christmas until December 30, New Year from the 31st to January 6, no other day; one season has one year
        check("wishes Dec 19", Season.wishes(12, 19), Season.NONE);
        check("wishes Dec 25", Season.wishes(12, 25), Season.CHRISTMAS);
        check("wishes Dec 30", Season.wishes(12, 30), Season.CHRISTMAS);
        check("wishes Dec 31", Season.wishes(12, 31), Season.NEW_YEAR);
        check("wishes Jan 6", Season.wishes(1, 6), Season.NEW_YEAR);
        check("wishes Jan 7", Season.wishes(1, 7), Season.NONE);
        check("wishes Jul 25", Season.wishes(7, 25), Season.NONE);
        check("wishes once a season", Season.year(2026, 12), Season.year(2027, 1));

        check("aliases", Season.alias(Season.NONE) + Season.alias(Season.CHRISTMAS) + Season.alias(Season.NEW_YEAR), "HomeHomeChristmasHomeNewYear");

        // the phone's icon: not before the setup is over, nor while another app's page the app opened is in use (it would close with the task)
        java.util.List<String> none = java.util.Collections.emptyList(), ours = java.util.Arrays.asList("own.app", null), picker = java.util.Arrays.asList("own.app", "com.android.settings");
        check("icon: left for good", Season.iconMayChange(true, false, "own.app", ours), true);
        check("icon: no task left", Season.iconMayChange(true, false, "own.app", none), true);
        check("icon: setup not over", Season.iconMayChange(false, false, "own.app", ours), false);
        check("icon: a page in the app's task", Season.iconMayChange(true, false, "own.app", picker), false);
        check("icon: a page in its own task", Season.iconMayChange(true, true, "own.app", ours), false);
        check("modes", Season.MODES.length + "," + Season.PREVIEWS.length, "3,3");
        System.out.println("ok " + n);
    }
}
