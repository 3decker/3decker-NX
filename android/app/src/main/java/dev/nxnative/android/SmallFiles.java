package dev.nxnative.android;

import java.util.Locale;

/**
 * 3DECKER-NX: what the files of the small consoles say (Small, android/smalllib): which console a file is for, whether its bytes can be that console's cartridge (a
 * wrong file is told so before the core gets it), and which way up its picture is. Pure, for the JVM test (dm/tools/tests/test_android_small.py)
 */
final class SmallFiles {
    private SmallFiles() {}

    static final String WS = "ws", NGP = "ngp";

    /** The game's own console for its box and its card's badge, by its file's extension: WonderSwan WS or WSC (Color), Neo Geo Pocket NGP or NGC (Color). Null for another file */
    static String kind(String console, String fileName) {
        String n = fileName == null ? "" : fileName.toLowerCase(Locale.ROOT);
        if (WS.equals(console)) return n.endsWith(".wsc") ? "WSC" : n.endsWith(".ws") ? "WS" : null;
        if (NGP.equals(console)) return n.endsWith(".ngc") ? "NGC" : n.endsWith(".ngp") ? "NGP" : null;
        return null;
    }

    /** The console that has this file's extension, or null */
    static String console(String fileName) {
        for (String c : new String[] {WS, NGP}) if (kind(c, fileName) != null) return c;
        return null;
    }

    /** A game file's name for its saves: the Color version of a game often has the same name but for its extension */
    static String saveName(String fileName) {
        String s = GbaFiles.saveName(fileName), c = console(fileName), k = c == null ? null : kind(c, fileName);
        return "WSC".equals(k) || "NGC".equals(k) ? s + " [" + k + "]" : s;
    }

    /** Whether these bytes can be a cartridge of that console */
    static boolean image(String console, byte[] b) {
        if (b == null) return false;
        if (WS.equals(console)) return wonderSwan(b);
        if (NGP.equals(console)) return neoGeoPocket(b);
        return false;
    }

    /** A WonderSwan cartridge ends with the jump the console starts at (a far one, 0xEA, 16 bytes before the end) and its header; the core takes 64 KB and up */
    private static boolean wonderSwan(byte[] b) { return b.length >= 1 << 16 && b.length <= 16 << 20 && (b[b.length - 16] & 0xFF) == 0xEA; }

    /** A Neo Geo Pocket cartridge starts with one of two lines (28 letters) and is up to 4 MB, its two chips' size */
    private static boolean neoGeoPocket(byte[] b) {
        if (b.length < 256 || b.length > 4 << 20) return false;
        String s = new String(b, 0, 28, java.nio.charset.StandardCharsets.ISO_8859_1);
        return s.equals("COPYRIGHT BY SNK CORPORATION") || s.equals(" LICENSED BY SNK CORPORATION");
    }

    /** Whether the game is played with the console held upright: its header's own bit */
    static boolean upright(String console, byte[] b) { return b != null && WS.equals(console) && wonderSwan(b) && (b[b.length - 4] & 1) != 0; }
}
