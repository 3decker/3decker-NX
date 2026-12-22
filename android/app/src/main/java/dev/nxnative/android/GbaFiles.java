package dev.nxnative.android;

import java.nio.charset.StandardCharsets;
import java.util.Locale;

/** 3DECKER-NX: what a Game Boy game's file says (Gba), and a Nintendo DS one's (Nds), pure, for the JVM test (dm/tools/tests/test_android_console_swipe.py) */
final class GbaFiles {
    private GbaFiles() {}

    /** "GBA", "GBC" or "GB" by a file name's extension; null for any other (pure) */
    static String kind(String fileName) {
        String n = fileName == null ? "" : fileName.toLowerCase(Locale.ROOT);
        return n.endsWith(".gba") ? "GBA" : n.endsWith(".gbc") ? "GBC" : n.endsWith(".gb") ? "GB" : null;
    }

    /** 3DECKER-NX: a Nintendo DS game's file name (.nds; a DSi-only .dsi is not one this core starts from a folder) (pure) */
    static boolean ndsGame(String fileName) {
        return fileName != null && fileName.toLowerCase(Locale.ROOT).endsWith(".nds");
    }

    /**
     * The name of a .zip's first entry, read from its first local file header (signature PK\3\4, the name's length at 26, the name at 30): enough to tell a
     * zipped Game Boy game from any other .zip without reading the whole archive (pure)
     */
    static String zipFirstName(byte[] head, int n) {
        if (head == null || n < 30 || head[0] != 'P' || head[1] != 'K' || head[2] != 3 || head[3] != 4) return null;
        int len = (head[26] & 0xFF) | (head[27] & 0xFF) << 8;
        if (len <= 0 || 30 + len > n) return null;
        return new String(head, 30, len, StandardCharsets.UTF_8);
    }

    /** A game's file name for its saves: its own name without the extension, with only safe characters (pure) */
    static String saveName(String fileName) {
        String s = fileName == null ? "game" : fileName;
        int dot = s.lastIndexOf('.');
        if (dot > 0) s = s.substring(0, dot);
        s = s.replaceAll("[\\\\/:*?\"<>|\\x00-\\x1F]", "_").trim();
        return s.isEmpty() ? "game" : s;
    }
}
