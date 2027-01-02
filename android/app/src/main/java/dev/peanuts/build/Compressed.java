package dev.peanuts.build;

import java.io.File;
import java.util.Locale;

/**
 * Compressed game files, .nsz and .xcz (issue #149): what the build says about them. The importer (dm/peanuts/import, nx_ncz.c) does the work: it unpacks a
 * solid file into a temporary file beside the .nup and checks every compressed NCA against its SHA-256 before it writes, reporting those as the steps
 * "unpack/&lt;file&gt;" and "check/&lt;file&gt;" ahead of the writer's own. Plain Java (JVM-tested: peanuts/tests/test_compressed.py).
 */
public final class Compressed {
    private Compressed() {}

    /** An .nsz or .xcz file: imported like an .nsp or .xci, rebuilt and checked on the way */
    public static boolean is(File f) {
        if (f == null) return false;
        String n = f.getName().toLowerCase(Locale.ROOT);
        return n.endsWith(".nsz") || n.endsWith(".xcz");
    }

    /** The type in the game sheet's words: "NSZ", "XCZ", "XCI", or "" for an NSP */
    public static String kind(File f) {
        String n = f == null ? "" : f.getName().toLowerCase(Locale.ROOT);
        return n.endsWith(".nsz") ? "NSZ" : n.endsWith(".xcz") ? "XCZ" : n.endsWith(".xci") ? "XCI" : "";
    }

    static boolean prep(String step) { return step != null && (step.startsWith("unpack/") || step.startsWith("check/")); }

    /**
     * The card's detail for an importer step: "Unpacking Game.nsz: 37 %", "Checking Game.xcz: 12 %", "Reading the game files" (probe), else "Importing the game
     * files: 25 %". The writer's own steps (base/romfs, update/&lt;v&gt;/exefs, addon/&lt;id&gt;/romfs, toc) take turns as it writes, so they share one sentence
     */
    public static String stepText(String step, long done, long total) {
        String pct = total > 0 ? String.format(Locale.ROOT, ": %d %%", Math.min(100, done * 100 / total)) : "";
        if (step != null && step.startsWith("unpack/")) return "Unpacking " + step.substring(7) + pct;
        if (step != null && step.startsWith("check/")) return "Checking " + step.substring(6) + pct;
        if ("probe".equals(step)) return "Reading the game files" + pct;
        return "Importing the game files" + pct;
    }

    /**
     * Where the import is on the bar (0 to end - 1): unpacking and checking first, in proportion to their bytes against the .nup's (nupBytes, the probe's
     * size; 0 unknown: they then take a third), then the writer. The writer's own done/total count only its bytes, so the two parts never meet in the middle.
     */
    public static int percent(String step, long done, long total, long prepBytes, long nupBytes, int end) {
        int last = end - 1;
        int share = prepBytes <= 0 ? 0 : nupBytes <= 0 ? last / 3 : (int) Math.min(last - 1, Math.max(1, last * prepBytes / (prepBytes + nupBytes)));
        long frac = total > 0 ? Math.max(0, Math.min(total, done)) : 0, of = Math.max(1, total);
        if (prep(step)) return (int) (share * frac / of);
        if ("probe".equals(step)) return 0;   // before anything: the bar starts at its start
        if (total <= 0) return share;
        return share + (int) ((last - share) * frac / of);
    }

    private static final String LEAVE_OUT = " Or leave only this DLC out: on the game's page, under Game files, tap Choose beside DLC. The game and its other DLC do not need it.";

    /** 3DECKER-NX: for the screen: the DLC that the importer's message names ("&lt;file&gt;: the DLC &lt;id&gt; is damaged: ...", or without "is damaged"); LeftDlc reads it there again */
    private static String dlcId(String message) {
        java.util.regex.Matcher m = java.util.regex.Pattern.compile(": the DLC ([0-9a-fA-F]{16})(?: is damaged)?: ").matcher(message);
        return m.find() ? " This DLC's ID is " + m.group(1).toUpperCase(Locale.ROOT) + "." : "";
    }

    /** What the importer's messages about a game file whose bytes do not match its own checksums say after the file and its part (nx_verify.c, nximport.c) */
    static final String DAMAGED = " is damaged: ";

    /**
     * An importer error about a compressed file, or about a game file that was cut off, is damaged or is no dump at all, in a player's words (what did not finish, that nothing
     * changed when unchanged, what to do), or null when it is not one. The importer's own message goes to the log as it is.
     */
    public static String failure(String message, String name, boolean unchanged) { return failure(message, name, unchanged, FOR_LOG); }

    /** 3DECKER-NX (issue #157): what the whole part of the file is against the SHA-256 its title's metadata records (nximport_check_whole) */
    static final int AS_MADE = 1, ALTERED = 2;
    /** A damaged file: the copy, or the file it was copied from (14 reports of FIFA 23, from nine phone models, stop at one same byte: another copy of that file does not help) */
    private static final String CHANGED = " It may have changed when it was copied or downloaded, or it may already have been like that. Copy the file again, then build the game again."
            + " If it stops again at the same point, the file itself is the problem: dump it again from your console.";
    private static final int FOR_LOG = -1;   // the words of the build log, which reports carry: without what only the screen says

    /**
     * The screen's words in place of what log says from "from" on. The build log keeps the words it has had since 2.1.4: a report carries that line, and leaves out every line with a
     * newer text until the project's owner agreed to it (dm/tools/report_lines.py)
     */
    private static String changed(String log, String from, String end, int whole) { return whole == FOR_LOG ? log : log.substring(0, log.lastIndexOf(from)) + end + CHANGED; }

    /** The same for the screen only, with what the whole part says (AS_MADE, ALTERED; 0: not known) and that one DLC can stay out. Never for the log: reports carry it */
    static String failure(String message, String name, boolean unchanged, int whole) {
        if (message == null) return null;
        String m = message.toLowerCase(Locale.ROOT), file = fileIn(message);
        String game = name == null || name.isEmpty() ? "the game" : name, same = unchanged ? " Nothing was changed." : "";
        // any game file shorter than the contents its own table lists (nx_nca.c): Retry cannot help, a new copy does (issues #488, #674)
        if (m.contains("lies outside its file"))
            return fileIn(message, "A game file") + " is cut off, so " + game + " was not imported." + same
                    + " The file is shorter than its own contents say, so it was not copied or downloaded completely. Copy the file again, then build the game again.";
        // 3DECKER-NX: a kind of encryption the importer has no reader for (nx_verify.c, nx_nca.c; 2, 5 and 6 are the ones a good file can have): not a damaged file
        if (java.util.regex.Pattern.compile("uses encryption type [256] ").matcher(m).find())
            return fileIn(message, "A game file") + " uses a kind of encryption this app does not read, so " + game + " was not imported." + same
                    + " This does not mean that the file is damaged, so copying it again does not help. Please send a report, so we know about it."
                    + (m.contains(": the dlc ") && whole != FOR_LOG ? LEAVE_OUT + dlcId(message) : "");
        // PEANUTS (#1524): a file that does not begin as a dump does (nx_nca.c: no PFS0, XCI or NCA header, "<path>: not an NSP, XCI or NCA"): the same file
        // stops the same way at every Retry, and the card said only "Tap Retry". The importer names the file by its path; the card by its name
        if (m.contains(": not an nsp, xci or nca")) {
            String f = fileIn(message, "A game file");
            return f.substring(Math.max(f.lastIndexOf('/'), f.lastIndexOf('\\')) + 1) + " is not a game dump the app can read, so " + game + " was not imported." + same
                    + " It does not begin as an NSP, XCI or NCA file does: it may be another kind of file with a game's name, or a download that has not finished."
                    + " Copy the file from your own dump again, then build the game again.";
        }
        // 3DECKER-NX (report #470): the game's code in this file is encrypted with a title key the file does not bring (nx_nca.c key_why; its meta NCA, which has none,
        // reads fine, so the library shows the file as good). The card said "The import stopped. Tap Retry", and Retry stops the same way
        if (m.contains("no ticket for its rights id"))
            return fileIn(message, "A game file") + " has no ticket, so " + game + " was not imported." + same + " The ticket holds the key that opens the game's code, and"
                    + " your keys do not have it either. Dump this file again from your console with its ticket, then build the game again.";
        if (m.contains("ticket is personalized"))
            return fileIn(message, "A game file") + " has a ticket made for one console only, so " + game + " was not imported." + same + " The app cannot read that kind of"
                    + " ticket. Dump this file again with a common ticket (many dump tools call this standard crypto), then build the game again.";
        // 3DECKER-NX (reports #470, #526, #527): the other ends an import of a base and its update has, each said as what it is and what to do
        if (m.contains("the base is not the one this update was made for") || m.contains("must be among the inputs"))
            return fileIn(message, "The update") + " does not fit the base game you picked, so " + game + " was not imported." + same
                    + " It changes parts that base game does not have. Pick the base game and the update of the same region, then build the game again.";
        if (m.contains("is not in the file, which lists it"))
            return fileIn(message, "A game file") + " is missing one of its parts, so " + game + " was not imported." + same
                    + " Its own list names a part that is not in it, so it was not dumped or copied completely. Dump it again from your console, then build the game again.";
        if (m.contains("key generation ") && m.contains(" out of range"))
            return fileIn(message, "A game file") + " uses keys newer than this app knows, so " + game + " was not imported." + same
                    + " Look for an app update in Settings, then build the game again.";
        if (m.contains("read failed at ") || m.contains("read beyond the end of the file"))
            return fileIn(message, "A game file") + " could not be read to its end, so " + game + " was not imported." + same
                    + " This happens when a memory card or USB drive is taken out or fails. Copy the game files to the phone's storage, then build the game again.";
        boolean compressed = m.contains(".ncz") || m.contains(".nsz") || m.contains(".xcz") || m.contains("compressed");
        // an uncompressed game file whose bytes do not match the checksums its own hash layers hold ("<file>: the update v<n> is damaged: <why>", issue #561):
        // the same file stops the same way at every Retry
        boolean dlc = m.contains(": the dlc ");
        if (!compressed && m.contains(DAMAGED) && whole == ALTERED)
            return fileIn(message, "A game file") + " is damaged or was changed, so " + game + " was not imported." + same + " It is not the file its own list describes."
                    + " Get it again from your own copy, then build the game again." + (dlc ? LEAVE_OUT + dlcId(message) : "");
        if (!compressed && m.contains(DAMAGED) && whole == AS_MADE)
            return fileIn(message, "A game file") + " could not be opened, so " + game + " was not imported." + same + " The file is as it was made, so copying it again does not"
                    + " help: its key is wrong, or the app reads this file wrongly. Check your keys, or make a new dump from your console." + (dlc ? LEAVE_OUT + dlcId(message) : "");
        if (!compressed && m.contains(DAMAGED))
            return changed(fileIn(message, "A game file") + " is damaged, so " + game + " was not imported." + same
                    + " Its contents do not match the checksums inside it, so it changed when it was copied or downloaded. Copy the file again, or dump it again from"
                    + " your console, then build the game again.", ", so it changed", ".", whole)
                    // 3DECKER-NX (issue #157): one DLC of many stops the whole game, and nothing said that it can stay out (nximport.c title_what: "<file>: the DLC <id>")
                    + (dlc && whole != FOR_LOG ? LEAVE_OUT + dlcId(message) : "");
        // PEANUTS (#1697, #1745, #1750): a title's meta NCA that does not read as an NCA, which the importer tells apart by the file's other NCAs (nx_nca.c
        // meta_not_nca). The card said "Tap Retry", which never helps; one whose keys read none of the file's NCAs is Compressed.keys'
        // 3DECKER-NX: a content NCA the same way: the title's meta NCA has read with these keys by then
        if (m.contains("does not read as an nca") && m.contains("other ncas read with the same keys") || !compressed && !m.contains(".cnmt.nca") && m.contains(": not an nca (wrong header key"))
            return changed(fileIn(message, "A game file") + " is damaged, so " + game + " was not imported." + same + " One part of it does not read as game data, while its"
                    + " other parts read with your keys, so your keys are fine. It likely changed when it was copied or downloaded. Copy the file again, or dump it again"
                    + " from your console, then build the game again.", " It likely", "", whole);
        if (m.contains("does not read as an nca") && m.contains("header is not encrypted"))
            return fileIn(message, "A game file") + " was changed by a tool after it was dumped, so " + game + " was not imported." + same + " Its parts are stored"
                    + " decrypted, and the app reads game files only as the console dumps them. Dump the game again from your console, then build the game again.";
        // a table inside the file that does not add up, or a kind of section the importer has no reader for
        if (!compressed && (m.contains(" bktr ") || m.contains("relocation") || m.contains("subsection") || m.contains("encryption type") || m.contains("compression table")
                || m.contains("lies outside the nca") || m.contains("romfs directory") || m.contains("romfs file") || m.contains("too small for an nca")))
            return fileIn(message, "A game file") + " holds data the app cannot read, so " + game + " was not imported." + same
                    + " It is damaged, or a tool changed it after it was dumped. Dump it again from your console, then build the game again. If it stops again, share the"
                    + " build log with a bug report: it says which part.";
        if (!compressed) return null;
        if (m.contains("keys inside"))
            return file + " does not match your keys, so " + game + " was not imported." + same + " Compress the game again from your own dump, or build from the uncompressed file.";
        if (m.contains("zstd window") || m.contains("ncz layout") || m.contains("block layout") || m.contains("blocks, more than"))
            return file + " was compressed with settings the app cannot read, so " + game + " was not imported." + same + " Compress it again with nsz's default settings, or build from the uncompressed file.";
        if (m.contains("checksum") || m.contains("cut off") || m.contains("damaged") || m.contains("does not decompress") || m.contains("not a compressed nca"))
            return file + " is damaged or incomplete, so " + game + " was not imported." + same + " Copy or compress the file again, or build from the uncompressed file.";
        return null;
    }

    /**
     * An importer error about a game file the player's prod.keys cannot open ("&lt;file&gt;: &lt;nca&gt;: prod.keys has no key_area_key_application_0c", issue #1427) in a
     * player's words, or null when it is not one. The same keys stop the same way at every Retry: new keys mend it, then Retry
     */
    /**
     * PEANUTS (report #228): the importer's "belongs to another game: its file holds the update of <title ID>" (nximport.c), as the card's message; null
     * for any other failure
     */
    public static String otherGame(String message, String name) {
        if (message == null) return null;
        int k = message.indexOf("its file holds the update of ");
        if (k < 0 || !message.contains("belongs to another game")) return null;
        String tid = message.substring(k + 29).split("[\\s,.]", 2)[0].toUpperCase(Locale.ROOT), game = name == null || name.isEmpty() ? "this game" : name;
        return "The update file you picked is for another game (" + tid + "), not " + game + ". Pick this game's update on its page, or build without an update, then tap Retry.";
    }

    public static String keys(String message, String name, boolean unchanged) {
        if (message == null) return null;
        // PEANUTS (#1697, #1745, #1750): no NCA of the file reads with the keys' header key (nx_nca.c meta_not_nca): the keys, or a file that is no dump.
        // A player whose keys build other games has the second; new keys mend the first, then Retry
        if (message.contains("(wrong header key, or not a dump?)")) {
            String game = name == null || name.isEmpty() ? "the game" : name;
            return fileIn(message, "A game file") + " does not open with your keys, so " + game + " was not imported." + (unchanged ? " Nothing was changed." : "")
                    + " None of its parts read with your keys. If those keys build your other games, the file is not a dump the app can"
                    + " read, so dump the game again from your console. If no game builds, dump the keys again from your console, pick them in Settings › Console ›"
                    + " Keys, then tap Retry.";
        }
        int k = message.indexOf("prod.keys has no ");
        if (k < 0) return null;
        String key = message.substring(k + 17).split("[\\s(]", 2)[0], game = name == null || name.isEmpty() ? "the game" : name;
        return fileIn(message, "A game file") + " needs a key your prod.keys does not have (" + key + "), so " + game + " was not imported." + (unchanged ? " Nothing was changed." : "")
                + " Your keys come from an older firmware than this file needs. Dump the keys again from your console after updating it, pick them in Settings › Console › Keys,"
                + " then tap Retry.";
    }

    /** The file an importer message names first (its messages start "<file name>: " or "<file name> is"), else "The compressed game file" */
    static String fileIn(String message) { return fileIn(message, "The compressed game file"); }

    /** The same, with another name for a file it cannot name */
    static String fileIn(String message, String otherwise) {
        int c = message.indexOf(": "), s = message.indexOf(" is ");
        int end = c < 0 ? s : s < 0 ? c : Math.min(c, s);
        String f = end > 0 ? message.substring(0, end).trim() : "";
        String l = f.toLowerCase(Locale.ROOT);
        return l.endsWith(".nsz") || l.endsWith(".xcz") || l.endsWith(".nsp") || l.endsWith(".xci") ? f : otherwise;
    }
}
