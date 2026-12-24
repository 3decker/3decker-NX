package dev.nxnative.android;

import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * 3DECKER-NX: what the files of a Sega or PlayStation game say (Sega, Ps1): which console a cartridge is for, which files a .cue or .m3u names, and which BIOS a
 * Sega CD disc asks for. Pure, for the JVM test (dm/tools/tests/test_android_sega_ps1.py).
 */
final class DiscFiles {
    private DiscFiles() {}

    static final String GENESIS = "GEN", MASTER_SYSTEM = "SMS", GAME_GEAR = "GG", SEGA_CD = "SCD", X32 = "32X";

    private static String lower(String s) { return s == null ? "" : s.toLowerCase(Locale.ROOT); }

    /** A Sega file's console by its extension; null for any other. A .md and a .bin are only maybe a Genesis game: genesisHeader has the last word */
    static String segaKind(String fileName) {
        String n = lower(fileName);
        if (n.endsWith(".md") || n.endsWith(".gen") || n.endsWith(".smd") || n.endsWith(".bin")) return GENESIS;
        if (n.endsWith(".sms")) return MASTER_SYSTEM;
        if (n.endsWith(".gg")) return GAME_GEAR;
        if (n.endsWith(".32x")) return X32;
        if (disc(n)) return SEGA_CD;
        return null;
    }

    /** A cartridge's file (one a .zip may hold) */
    static boolean segaCartridge(String fileName) {
        String k = segaKind(fileName);
        return k != null && !SEGA_CD.equals(k);
    }

    /** Files whose name another kind of file has too: a text in Markdown, a disc's track */
    static boolean doubtful(String fileName) { String n = lower(fileName); return n.endsWith(".md") || n.endsWith(".bin"); }

    static boolean disc(String fileName) {
        String n = lower(fileName);
        return n.endsWith(".cue") || n.endsWith(".chd") || n.endsWith(".iso") || n.endsWith(".m3u");
    }

    /** A Genesis cartridge's header: the console's name at 0x100, "SEGA" there or one byte later (n: how many bytes of b are the file's). A Sega CD's data track in
     *  2048-byte sectors has it there too, but starts with "SEGADISCSYSTEM" or the like, where a cartridge has its stack's address */
    static boolean genesisHeader(byte[] b, int n) {
        if (b == null || n < 0x110 || new String(b, 0, 4, StandardCharsets.ISO_8859_1).equals("SEGA")) return false;
        String s = new String(b, 0x100, 0x10, StandardCharsets.ISO_8859_1);
        return s.startsWith("SEGA") || s.startsWith(" SEGA");
    }

    /** Whether these bytes can be a cartridge of that console at all: not empty, not a text, and a Genesis .md or .bin with its header */
    static boolean cartridge(String fileName, byte[] b) {
        if (b == null || b.length < 0x400 || b.length > 32 << 20) return false;
        return !doubtful(fileName) || genesisHeader(b, b.length);
    }

    private static final Pattern CUE_FILE = Pattern.compile("^\\s*FILE\\s+(?:\"([^\"]+)\"|(\\S+))", Pattern.CASE_INSENSITIVE | Pattern.MULTILINE);

    /** The files a .cue names, in order, each once */
    static List<String> cueFiles(String cue) {
        List<String> out = new ArrayList<>();
        Matcher m = CUE_FILE.matcher(cue == null ? "" : cue);
        while (m.find()) {
            String f = m.group(1) != null ? m.group(1) : m.group(2);
            if (!out.contains(f)) out.add(f);
        }
        return out;
    }

    /** The discs an .m3u names, in order: its lines but for comments, without a label after "|" */
    static List<String> playlist(String m3u) {
        List<String> out = new ArrayList<>();
        for (String line : (m3u == null ? "" : m3u.replace("\uFEFF", "")).split("\\R")) {
            String l = line.trim();
            if (l.isEmpty() || l.startsWith("#")) continue;
            int bar = l.indexOf('|');
            if (bar > 0) l = l.substring(0, bar).trim();
            out.add(l);
        }
        return out;
    }

    private static final Pattern DISC_NUMBER = Pattern.compile("\\s*[(\\[](?:disc|disk|disco|cd)\\s*\\d+(?:\\s*of\\s*\\d+)?[)\\]]", Pattern.CASE_INSENSITIVE);

    /** A game file's name for its saves: the discs of one game ("(Disc 1)", "(Disc 2)", or their .m3u) share a memory card, as on the console */
    static String saveName(String fileName) {
        String s = GbaFiles.saveName(fileName), one = DISC_NUMBER.matcher(s).replaceAll("").trim();
        return one.isEmpty() ? s : one;
    }

    /** The same for a Sega game, with its console but for Genesis and Sega CD: one game often has the same file name on several ("Game (USA).md", "Game (USA).sms") */
    static String segaSaveName(String fileName, String kind) {
        String s = saveName(fileName);
        return MASTER_SYSTEM.equals(kind) || GAME_GEAR.equals(kind) || X32.equals(kind) ? s + " [" + kind + "]" : s;
    }

    /** All zeros: the core's memory for a cartridge that has no battery */
    static boolean blank(byte[] b) {
        if (b != null) for (byte x : b) if (x != 0) return false;
        return true;
    }

    /** A name inside a .cue or .m3u that stays in the same folder; a path to somewhere else is not opened */
    static boolean sibling(String name) { return name != null && !name.isEmpty() && name.indexOf('/') < 0 && name.indexOf('\\') < 0 && !name.equals("..") && !name.equals("."); }

    /** A .chd starts with this word, a CSO or an encrypted file does not */
    static boolean chd(byte[] b) { return b != null && b.length >= 8 && new String(b, 0, 8, StandardCharsets.US_ASCII).equals("MComprHD"); }

    /** Where a disc's first sector's data starts in an image: 16 bytes in for a raw 2352-byte sector (its sync mark), else at once */
    static int dataStart(byte[] b) {
        if (b == null || b.length < 16) return 0;
        for (int i = 1; i <= 10; i++) if ((b[i] & 0xFF) != 0xFF) return 0;
        return b[0] == 0 && b[11] == 0 ? 16 : 0;
    }

    /**
     * The BIOS file BlastEm's core asks for with a Sega CD disc, by the same byte of the disc's start-up code it looks at (0x20B of the first sector's data): U, E or J;
     * null when the sector does not tell (a .chd is packed)
     */
    static String segaCdBios(byte[] firstSector) {
        int at = dataStart(firstSector) + 0x20B;
        if (firstSector == null || firstSector.length <= at) return null;
        switch (firstSector[at] & 0xFF) {
            case 0x7A: return "bios_CD_U.bin";
            case 0x64: return "bios_CD_E.bin";
            case 0xA1: return "bios_CD_J.bin";
            default: return null;
        }
    }

    /** A Sega CD BIOS is 128 KB and carries the console's name as a cartridge does */
    static boolean segaCdBiosImage(byte[] b) { return b != null && b.length == 128 << 10 && genesisHeader(b, b.length); }

    /** A PlayStation BIOS is 512 KB */
    static boolean ps1BiosSize(long size) { return size == 512 << 10; }

    /** The game's folder in a document id ("primary:Games/PS1/A.cue" → "primary:Games/PS1"); null when the provider's ids are not paths */
    static String folderOf(String documentId) {
        int slash = documentId == null ? -1 : documentId.lastIndexOf('/'), colon = documentId == null ? -1 : documentId.indexOf(':');
        if (colon < 0) return null;
        return slash > colon ? documentId.substring(0, slash) : documentId.substring(0, colon + 1);
    }

    /** A document's id for a file beside another ("primary:Games/PS1" and "A.bin"; the storage's own root ends in ":") */
    static String beside(String folderId, String name) { return folderId.endsWith(":") ? folderId + name : folderId + "/" + name; }

    /** The plain path of a document of the phone's own storage provider ("primary:Games/A.cue"), for a player who gave the app All files access; null for others */
    static String plainPath(String documentId, String primary) {
        int colon = documentId == null ? -1 : documentId.indexOf(':');
        if (colon <= 0) return null;
        String volume = documentId.substring(0, colon), rest = documentId.substring(colon + 1);
        if (volume.equals("primary")) return primary + "/" + rest;
        return volume.matches("[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}") ? "/storage/" + volume + "/" + rest : null;
    }
}
