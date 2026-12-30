package dev.peanuts.ui;

import java.util.LinkedHashMap;
import java.util.Map;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * 3DECKER-NX: when what a game needs is its update, for the game page's own card (GameSheet.missingCard). Plain Java, no Android: MissingUpdateJvmTest.
 * What the player has is named only from the stopped build's own words, which come from the game files; the scan knows version numbers only.
 */
final class MissingUpdate {
    private MissingUpdate() {}

    /**
     * Profiles whose game.tsv "v0" build row is an update's code: the surveyed base package already held that update (its README names the package's number), so a real
     * v0 base is an older game. The row itself stays: the packs' rewrite key hashes the build rows, and changing one would ask every player to prepare again.
     */
    private static final Map<String, Long> ROW0 = new LinkedHashMap<>();
    static {
        ROW0.put("01008D4007A1E000", 65536L);    // Outlast 1.0.1
        ROW0.put("010044500CF8E000", 65536L);    // Hellblade 1.1.0
        ROW0.put("01001C700873E000", 720896L);   // GOD EATER 3 2.5.1
        ROW0.put("01004A600EC0A000", 720896L);   // Immortals Fenyx Rising 1.3.4
    }

    /** The package version a build row stands for: the row's own, but for the v0 rows above */
    static long version(String titleId, long row) {
        Long v = row != 0 || titleId == null ? null : ROW0.get(titleId.toUpperCase(java.util.Locale.ROOT));
        return v == null ? row : v;
    }

    /** Whether the files that go in are older than the update the app needs: update is the chosen one's version (-1: none), base the base's, need the profile's newest build */
    static boolean missing(java.util.Set<Long> supported, long base, long update, long need) {
        if (need <= 0 || base < 0) return false;   // no build data, the base game is what it needs, or a version that was not read
        long have = update >= 0 ? update : base;
        return have < need && !supported.contains(have);
    }

    private static final Pattern HOLD = Pattern.compile("These game files hold .* (\\d[^\\s,]*), a version this app has not been tested with");

    /** The version the stopped build read in the game files (DumpLayout's sentence, in the record's message), null when it could not tell */
    static String read(String message) {
        Matcher m = message == null ? null : HOLD.matcher(message);
        return m != null && m.find() ? m.group(1) : null;
    }

    /** What a file picked as the update is; COMPRESSED: a .rar, .zip or .7z, to be extracted first (CompressedPick) */
    enum Picked { UPDATE, BASE, DLC, OTHER_GAME, UNREAD, COMPRESSED }

    /** One title in a picked file, by kind (0 base, 1 update, 2 DLC) */
    static Picked one(int kind, String appId, long version, String titleId) {
        if (appId == null || !appId.equalsIgnoreCase(titleId)) return Picked.OTHER_GAME;
        return kind == 0 ? Picked.BASE : kind == 1 ? version > 0 ? Picked.UPDATE : Picked.UNREAD : Picked.DLC;
    }

    /** Of two titles in one file, the one that says what the file is: this game's update before its base, its base before its DLC, then the rest */
    static Picked best(Picked a, Picked b) {
        if (a == null || b == null) return a == null ? b : a;
        int x = rank(a), y = rank(b);
        return x <= y ? a : b;
    }

    private static int rank(Picked p) { return p == Picked.UPDATE ? 0 : p == Picked.UNREAD ? 1 : p == Picked.BASE ? 2 : p == Picked.DLC ? 3 : 4; }
}
