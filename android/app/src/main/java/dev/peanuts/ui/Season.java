package dev.peanuts.ui;

/**
 * 3DECKER-NX: the seasons of the app's decoration by the phone's own date (Seasonal draws them). Christmas from December 1 to January 6; New Year from
 * December 31 to January 2, which wins over Christmas on those days; the rest of the year none. Plain Java, no Android: peanuts/tests/test_season.py runs
 * SeasonJvmTest on it.
 */
public final class Season {
    private Season() {}

    public static final int NONE = 0, CHRISTMAS = 1, NEW_YEAR = 2;

    /** Settings › App › Look › Seasonal decoration: by the date (the default), on in battery saver too, or off */
    public static final int AUTO = 0, ALWAYS = 1, OFF = 2;
    public static final String[] MODES = {"Automatic", "Always on", "Off"};

    /** Settings › Developer › Preview season: the date's season, or one of the two on any day */
    public static final String[] PREVIEWS = {"Auto", "Christmas", "New Year"};

    /** The season of a date (month 1..12, day 1..31) */
    public static int of(int month, int day) {
        if (month == 12 && day == 31 || month == 1 && day <= 2) return NEW_YEAR;
        if (month == 12 || month == 1 && day <= 6) return CHRISTMAS;
        return NONE;
    }

    /** The season shown: none when the decoration is off, the preview's when one is picked (1 Christmas, 2 New Year), else the date's */
    public static int shown(int mode, int preview, int month, int day) {
        if (mode == OFF) return NONE;
        if (preview == 1) return CHRISTMAS;
        if (preview == 2) return NEW_YEAR;
        return of(month, day);
    }

    /** The year New Year's decoration names: the coming one in December, the year just begun in January */
    public static int year(int year, int month) { return month == 12 ? year + 1 : year; }

    /** Whether the countdown still counts (December 31), else it says Happy {year} (January 1 and 2) */
    public static boolean counting(int month) { return month == 12; }

    /** Seconds left in the year as hours, minutes and seconds ({h, m, s}), from the time of day (seconds since midnight) of December 31 */
    public static int[] left(int secondOfDay) {
        int s = Math.max(0, 86_400 - Math.max(0, Math.min(86_400, secondOfDay)));
        return new int[] {s / 3600, s / 60 % 60, s % 60};
    }

    /** The team's good wishes (dev.nxnative.android.Wishes) on a date: CHRISTMAS from December 20 to 30, NEW_YEAR from December 31 to January 6, else NONE */
    public static int wishes(int month, int day) {
        if (month == 12 && day >= 20 && day <= 30) return CHRISTMAS;
        return month == 12 && day == 31 || month == 1 && day <= 6 ? NEW_YEAR : NONE;
    }

    /** Two digits, as the countdown shows them */
    public static String two(int v) { return v < 10 ? "0" + v : Integer.toString(v); }

    /**
     * Whether the phone's icon may change now: Android closes the app's task with its alias, and with it a page of another app that is open in it (the file access page,
     * a folder or file picker). Not until the first-run setup is over, nor while a page the app opened (opened: in a task of its own, a browser) or one on top of the
     * app's tasks (tops: their packages, null for none) is another app's
     */
    public static boolean iconMayChange(boolean setupDone, boolean opened, String own, java.util.List<String> tops) {
        if (!setupDone || opened) return false;
        for (String p : tops) if (p != null && !p.equals(own)) return false;
        return true;
    }

    /** The launcher icon's alias for a season (Home: the usual one): MainActivity's aliases in the manifest */
    public static String alias(int season) { return season == CHRISTMAS ? "HomeChristmas" : season == NEW_YEAR ? "HomeNewYear" : "Home"; }
}
