package dev.nxnative.android;

import java.util.Locale;

/**
 * 3DECKER-NX: what the files of the small consoles say (Small, android/smalllib): which console a file is for, whether its bytes can be that console's cartridge (a
 * wrong file is told so before the core gets it), and which way up its picture is. Pure, for the JVM test (dm/tools/tests/test_android_small.py)
 */
final class SmallFiles {
    private SmallFiles() {}

    static final String WS = "ws", NGP = "ngp", LYNX = "lynx", PCE = "pce";
    static final String SATURN = "saturn";   // 3DECKER-NX: Saturn, off, the same
    static final String X360 = "x360";   // 3DECKER-NX: X360, off, the same
    static final String PS2 = "ps2";   // 3DECKER-NX: Ps2, off: in the table for the app's lists, on a core of its own

    /** The game's own console for its box and its card's badge, by its file's extension: WonderSwan WS or WSC (Color), Neo Geo Pocket NGP or NGC (Color), Atari LYNX, PC Engine PCE. Null for another file */
    static String kind(String console, String fileName) {
        String n = fileName == null ? "" : fileName.toLowerCase(Locale.ROOT);
        if (WS.equals(console)) return n.endsWith(".wsc") ? "WSC" : n.endsWith(".ws") ? "WS" : null;
        if (NGP.equals(console)) return n.endsWith(".ngc") ? "NGC" : n.endsWith(".ngp") ? "NGP" : null;
        if (LYNX.equals(console)) return n.endsWith(".lnx") || n.endsWith(".lyx") ? "LYNX" : null;
        if (PCE.equals(console)) return n.endsWith(".pce") ? "PCE" : null;
        if (SATURN.equals(console)) return n.endsWith(".cue") || n.endsWith(".chd") || n.endsWith(".iso") ? "SAT" : null;
        if (X360.equals(console)) return n.endsWith(".iso") || n.endsWith(".zar") || n.endsWith(".xex") ? "X360" : null;
        if (PS2.equals(console)) return n.endsWith(".iso") || n.endsWith(".chd") || n.endsWith(".cso") || n.endsWith(".zso") || n.endsWith(".m3u") ? "PS2" : null;
        return null;
    }

    /** The console that has this file's extension, or null */
    static String console(String fileName) {
        for (String c : new String[] {WS, NGP, LYNX, PCE}) if (kind(c, fileName) != null) return c;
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
        if (LYNX.equals(console)) return lynx(b);
        if (PCE.equals(console)) return pcEngine(b, false) || pcEngine(b, true);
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

    private static boolean lynxHeader(byte[] b) { return b != null && b.length > 128 && b[0] == 'L' && b[1] == 'Y' && b[2] == 'N' && b[3] == 'X'; }

    /**
     * An Atari Lynx cartridge: a file with a header of 64 bytes (.lnx: the page sizes of its two chips are what the core knows, and there is a first one), or its bytes alone
     * (.lyx: 128, 256 or 512 KB, and the first byte tells one to five blocks of its loader). A few of the first cartridges have zeros for a loader and need the console's
     * own BIOS: they are not taken
     */
    private static boolean lynx(byte[] b) {
        int at = 0;
        if (lynxHeader(b)) {
            int one = b[4] & 0xFF | (b[5] & 0xFF) << 8, two = b[6] & 0xFF | (b[7] & 0xFF) << 8;
            if (b[8] != 1 || b[9] != 0 || one == 0 || !page(one) || !page(two)) return false;
            at = 64;
        } else if (b.length != 128 << 10 && b.length != 256 << 10 && b.length != 512 << 10) return false;
        return (b[at] & 0xFF) >= 256 - 5;
    }

    private static boolean page(int size) { return size == 0 || size == 0x100 || size == 0x200 || size == 0x400 || size == 0x800; }

    /**
     * A PC Engine cartridge: whole blocks of 8 KB, up to the largest one's 2.5 MB, after a header of 512 bytes some files have. The console starts at the address the
     * first block ends with, which is in that block (0xE000 and up). backwards: the bits of each byte the other way round, as some dumps of American cartridges have them
     */
    private static boolean pcEngine(byte[] b, boolean backwards) {
        int at = b.length & 0x200, size = b.length - at;
        if (size < 0x2000 || size > 0x280000 || size % 0x2000 != 0) return false;
        int start = b[at + 0x1FFF] & 0xFF;
        return (backwards ? Integer.reverse(start) >>> 24 : start) >= 0xE0;
    }

    /** The bytes the core is given: a PC Engine file with its bits backwards is put right, any other is as it is */
    static byte[] ready(String console, byte[] b) {
        if (!PCE.equals(console) || b == null || pcEngine(b, false) || !pcEngine(b, true)) return b;
        byte[] out = new byte[b.length];
        for (int i = 0; i < b.length; i++) out[i] = (byte) (Integer.reverse(b[i]) >>> 24);
        return out;
    }

    /** Whether a Lynx game's file does not say which way up it is (the core knows some of those) */
    static boolean unsaid(String console, byte[] b) { return LYNX.equals(console) && !lynxHeader(b); }

    /** How the console is held for the game, as its header says: 0 sideways, 1 upright, turned to the left; 2 (Atari Lynx) to the right */
    static int held(String console, byte[] b) {
        if (!image(console, b)) return 0;
        if (WS.equals(console)) return b[b.length - 4] & 1;
        return LYNX.equals(console) && lynxHeader(b) && (b[58] == 1 || b[58] == 2) ? b[58] : 0;
    }

    /** Whether a battery's bytes are what they are before any game writes them: zeros, 0xFF in a Lynx's chip or in the 32 KB of a PC Engine cartridge with its own
     *  memory; the PC Engine's 2 KB start with 8 bytes the core puts there, "HUBM" the first */
    static boolean blank(String console, byte[] b) {
        if (b == null) return true;
        boolean pce = PCE.equals(console), full = LYNX.equals(console) || pce && b.length == 32 << 10;
        int from = pce && b.length == 2 << 10 && b[0] == 'H' && b[1] == 'U' && b[2] == 'B' && b[3] == 'M' ? 8 : 0;
        for (int i = from; i < b.length; i++) if (b[i] != 0 && !(full && b[i] == (byte) 0xFF)) return false;
        return true;
    }
}
