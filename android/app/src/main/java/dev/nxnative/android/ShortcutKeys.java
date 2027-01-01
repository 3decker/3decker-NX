package dev.nxnative.android;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.Locale;

/**
 * 3DECKER-NX: the plain-Java side of home-screen shortcuts for every console (ConsoleShortcuts, ShortcutLaunch; JVM test ShortcutKeysJvmTest). A shortcut's
 * intent carries one extra, its key, and never a path or a document URI: a Switch game's key is its title ID ("s1-0100…", "s2-0400…"); any other game's is
 * its console and a hash of its place ("gc-1a2b3c4d5e6f7a8b"), and what that hash stands for (the place, the name, the file's name) is kept in the app's
 * private preferences (ConsoleShortcuts) by the key. No Android classes here.
 */
final class ShortcutKeys {
    private ShortcutKeys() {}

    /** The consoles' keys, as AllGamesActivity and OtherGames name them */
    static final String SWITCH = "switch", SWITCH2 = "switch2", GC = "gc", WIIU = "wiiu", N3DS = "3ds", GBA = "gba", NDS = "nds", N64 = "n64", NES = "nes", SNES = "snes", SEGA = "sega", PS1 = "ps1", PSP = "psp", DC = "dc";
    static final String WS = "ws", NGP = "ngp", LYNX = "lynx", PCE = "pce", PS2 = "ps2", SATURN = "saturn", X360 = "x360";   // 3DECKER-NX: android/smalllib (SmallFiles); android/ps2lib, android/saturnlib, android/x360lib
    /** One of the small consoles, on the Game Boy's screen too */
    private static boolean small(String console) { return WS.equals(console) || NGP.equals(console) || LYNX.equals(console) || PCE.equals(console) || PS2.equals(console) || SATURN.equals(console) || X360.equals(console); }
    private static final String S1 = "s1-", S2 = "s2-";

    /** A Switch game's key: its title ID (16 hex digits), else null */
    static String switchKey(String titleId) { return tid(titleId) == null ? null : S1 + tid(titleId); }

    /** A Switch 2 game's key, else null */
    static String switch2Key(String titleId) { return tid(titleId) == null ? null : S2 + tid(titleId); }

    /** Another console's game's key: the console, then the first 16 hex digits of SHA-256 of "console:place" (the place never shows) */
    static String otherKey(String console, String place) {
        if (!other(console) || place == null || place.isEmpty()) return null;
        try {
            byte[] d = MessageDigest.getInstance("SHA-256").digest((console + ":" + place).getBytes(StandardCharsets.UTF_8));
            StringBuilder s = new StringBuilder(console).append('-');
            for (int i = 0; i < 8; i++) s.append(String.format(Locale.ROOT, "%02x", d[i] & 0xff));
            return s.toString();
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException(e);
        }
    }

    /** The launcher's id for the shortcut: "game-" and the title ID for a Switch or Switch 2 game (the id the game's own page pins, so one replaces the other), "game-" and the key for the others */
    static String shortcutId(String key) {
        String t = titleIdOf(key);
        return "game-" + (t != null ? t : key);
    }

    /** The key's console, or null for a key of no known shape (one made by hand, or by a newer version) */
    static String console(String key) {
        if (key == null) return null;
        if (key.startsWith(S1)) return tid(key.substring(3)) != null && key.length() == 19 ? SWITCH : null;
        if (key.startsWith(S2)) return tid(key.substring(3)) != null && key.length() == 19 ? SWITCH2 : null;
        int dash = key.indexOf('-');
        if (dash <= 0) return null;
        String c = key.substring(0, dash), h = key.substring(dash + 1);
        return other(c) && h.matches("[0-9a-f]{16}") ? c : null;
    }

    /** A Switch or Switch 2 key's title ID (upper case), else null */
    static String titleIdOf(String key) {
        String c = console(key);
        return SWITCH.equals(c) || SWITCH2.equals(c) ? key.substring(3).toUpperCase(Locale.ROOT) : null;
    }

    private static boolean other(String console) { return GC.equals(console) || WIIU.equals(console) || N3DS.equals(console) || GBA.equals(console) || NDS.equals(console) || N64.equals(console) || NES.equals(console) || SNES.equals(console)
            || SEGA.equals(console) || PS1.equals(console) || PSP.equals(console) || DC.equals(console) || small(console); }

    /** The console whose screen plays this console's games: Nintendo DS, NES, Super Nintendo, Sega, PlayStation, PSP and Dreamcast games run on the Game Boy's screen (GbaActivity, :retro) */
    static String screenConsole(String console) { return NDS.equals(console) || NES.equals(console) || SNES.equals(console) || SEGA.equals(console) || PS1.equals(console) || PSP.equals(console) || DC.equals(console) || small(console) ? GBA : console; }

    private static String tid(String s) {
        if (s == null) return null;
        String t = s.trim().toUpperCase(Locale.ROOT);
        return t.matches("[0-9A-F]{16}") ? t : null;
    }

    // ---- What a key stands for (another console's game), kept in the app's private preferences ----

    /** One game a shortcut starts: its console, its place (a path or a document URI), its name, and what OtherGames.Game needs besides (file, sub, the 3DS list's JSON) */
    static final class Record {
        final String console, place, name, file, sub, azahar;
        Record(String console, String place, String name, String file, String sub, String azahar) {
            this.console = console; this.place = place; this.name = name; this.file = file; this.sub = sub; this.azahar = azahar;
        }
    }

    /** A record as one line: its fields tab-separated, a tab, a line break and a backslash escaped */
    static String encode(Record r) {
        return String.join("\t", esc(r.console), esc(r.place), esc(r.name), esc(r.file), esc(r.sub), esc(r.azahar));
    }

    /** A line made by encode, else null (another shape, or a record that names no console or place) */
    static Record decode(String line) {
        if (line == null) return null;
        String[] p = line.split("\t", -1);
        if (p.length != 6) return null;
        Record r = new Record(unesc(p[0]), unesc(p[1]), unesc(p[2]), unesc(p[3]), unesc(p[4]), unesc(p[5]));
        return other(r.console) && r.place != null && !r.place.isEmpty() ? r : null;
    }

    private static String esc(String s) {
        if (s == null) return "\\0";
        return s.replace("\\", "\\\\").replace("\t", "\\t").replace("\n", "\\n").replace("\r", "\\r");
    }

    private static String unesc(String s) {
        if ("\\0".equals(s)) return null;
        StringBuilder o = new StringBuilder(s.length());
        for (int i = 0; i < s.length(); i++) {
            char ch = s.charAt(i);
            if (ch != '\\' || i + 1 >= s.length()) { o.append(ch); continue; }
            char n = s.charAt(++i);
            o.append(n == 't' ? '\t' : n == 'n' ? '\n' : n == 'r' ? '\r' : n);
        }
        return o.toString();
    }

    // ---- One game at a time ----

    /** The console whose game screen this activity is, else null (GameActivity, Switch 2's, and the four emulators' screens AllGamesPlay counts) */
    static String consoleOfScreen(String className) {
        if (className == null) return null;
        switch (className) {
            case "dev.nxnative.android.GameActivity": return SWITCH;
            case "dev.nxnative.android.s2.GameActivity": return SWITCH2;
            case "org.dolphinemu.dolphinemu.activities.EmulationActivity": return GC;
            case "info.cemu.cemu.emulation.EmulationActivity": return WIIU;
            case "org.citra.citra_emu.activities.EmulationActivity": return N3DS;
            case "dev.nxnative.android.GbaActivity": return GBA;   // Game Boy, Nintendo DS, NES, Super Nintendo, Sega, PlayStation, PSP and Dreamcast games (screenConsole)
            case "dev.nxnative.android.N64Activity": return N64;
            default: return null;
        }
    }

    /** The process a console's game screen runs in (after the package's name) */
    static String processOf(String console) {
        switch (console) {
            case SWITCH: return ":game";
            case SWITCH2: return ":game_s2";
            case GC: return ":gc";
            case WIIU: return ":wiiu_emu";
            case N3DS: return ":n3ds";
            case GBA: case NDS: case NES: case SNES: case SEGA: case PS1: case PSP: case DC: case WS: case NGP: case LYNX: case PCE: case PS2: case SATURN: case X360: return ":retro";
            case N64: return ":n64";
            default: return null;
        }
    }

    /** What a shortcut does: start its game, hand it to the Switch side (which shows the game that runs, or says to stop it), go back to the game that runs, or say a game runs */
    enum Act { START, BACK, BUSY }

    /**
     * The one-game-at-a-time rule (GameActivity.onNewIntent's, for every console): nothing running, or a Switch or Switch 2 game asked for while a game of that same
     * console runs (its own launch shows the game that runs, or says to stop it first): START. The very game that runs: BACK. Any other: BUSY
     */
    static Act decide(String want, String running, boolean sameGame) {
        if (running == null) return Act.START;
        want = screenConsole(want);
        if (want.equals(running) && (SWITCH.equals(want) || SWITCH2.equals(want))) return Act.START;
        if (want.equals(running) && sameGame) return Act.BACK;
        return Act.BUSY;
    }
}
