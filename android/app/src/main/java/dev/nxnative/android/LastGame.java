package dev.nxnative.android;

/**
 * 3DECKER-NX: the game played last on any console, noted when it starts (Switch 2: S2Game.start and S2's played; the others: OtherGames.start) and again each time Home knows it
 * for certain. Home's Continue shows it at once at a cold start, while the other consoles' games are still being read: it showed the Switch 1 game played last there until
 * then, and a quick tap opened that one. A Switch 1 game needs no note: its library is there at once with its time. One line in the launcher's settings, which every start reads
 * anyway. No Android in the class but for its two ends, so the rule is checked on the JVM (test_android_last_game.py).
 */
final class LastGame {
    final long at;
    final String key, console, kind, name;   // HomeFront.Entry's

    LastGame(long at, String key, String console, String kind, String name) { this.at = at; this.key = flat(key); this.console = flat(console); this.kind = flat(kind); this.name = flat(name); }

    private static String flat(String s) { return s == null ? "" : s.replace('\t', ' ').replace('\n', ' '); }

    String text() { return at + "\t" + key + "\t" + console + "\t" + kind + "\t" + name; }

    /** null for none, or a text that is not one */
    static LastGame parse(String s) {
        String[] p = s == null ? new String[0] : s.split("\t", 5);
        if (p.length < 5 || p[1].isEmpty() || p[4].isEmpty()) return null;
        try { return new LastGame(Long.parseLong(p[0]), p[1], p[2], p[3], p[4]); } catch (NumberFormatException e) { return null; }
    }

    boolean switch1() { return key.startsWith("s:"); }

    static final int WAIT = 0, SWITCH1 = 1, THIS = 2;

    /**
     * What Continue shows before the other consoles' games are read: the Switch 1 library's last game, the one noted, or nothing yet (an install from before this, a game
     * that is gone, a hidden console). s1, s1At: that library's last game, null for none; s1Open: it is still open; open2: the Switch 2 game still open, null for none;
     * shown: the noted game's console is on Home
     */
    static int early(LastGame noted, String s1, long s1At, boolean s1Open, String open2, boolean shown) {
        if (s1 != null && s1Open) return SWITCH1;
        if (noted == null) return WAIT;
        if (open2 != null) return shown && noted.of2(open2) ? THIS : WAIT;
        if (s1 != null && (noted.key.equalsIgnoreCase("s:" + s1) || s1At >= noted.at)) return SWITCH1;
        return shown && !noted.switch1() ? THIS : WAIT;
    }

    /** Whether it is the Switch 2 game with this title ID */
    boolean of2(String titleId) { return key.regionMatches(true, 0, "s2:" + titleId + "|", 0, titleId.length() + 4); }

    // ---- Kept ----
    static final String PREF = "front_last_game";

    static LastGame read(android.content.Context c) { return parse(Prefs.of(c).getString(PREF, null)); }

    /** null: none any more */
    static void keep(android.content.Context c, LastGame g) {
        String now = g == null ? null : g.text();
        if (java.util.Objects.equals(now, Prefs.of(c).getString(PREF, null))) return;
        if (now == null) Prefs.of(c).edit().remove(PREF).apply(); else Prefs.of(c).edit().putString(PREF, now).apply();
    }

    /** A Switch 2 game started, by whatever way (S2Hooks.played, in the game's process): its entry in the list; the start from Home just noted the same with its own pack */
    static void played2(android.content.Context c, String titleId) {
        if (titleId == null) return;
        long now = System.currentTimeMillis();
        LastGame had = read(c);
        if (had != null && had.of2(titleId) && Math.abs(now - had.at) < 120_000) return;
        AllGamesActivity.S2Game best = null;
        for (AllGamesActivity.S2Game g : AllGamesActivity.s2Games(c)) if (g.titleId.equalsIgnoreCase(titleId) && (best == null || g.used > best.used)) best = g;
        if (best != null) keep(c, best.noted(now));
    }
}
