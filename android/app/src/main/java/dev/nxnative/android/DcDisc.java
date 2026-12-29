package dev.nxnative.android;

import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * 3DECKER-NX: what the files of a Dreamcast game say (Dc): which tracks a .gdi names, the name a game goes by, and why the core did not start one. Pure, for the JVM
 * test (dm/tools/tests/test_android_dc.py).
 */
final class DcDisc {
    private DcDisc() {}

    /** Where a GD-ROM's own data starts: the tracks before it are the ones a CD player sees, much alike on every disc */
    private static final int HIGH_DENSITY = 45000;

    /** A track's line: number, start, kind (4 data, 0 sound), bytes a sector, file (in quotes when it has spaces) and offset */
    private static final Pattern TRACK = Pattern.compile("^\\s*\\d+\\s+(\\d+)\\s+(\\d+)\\s+\\d+\\s+(?:\"([^\"]+)\"|([^\\s\"]+))(?:\\s.*)?$");

    private static List<Matcher> tracks(String gdi) {
        List<Matcher> out = new ArrayList<>();
        for (String line : (gdi == null ? "" : gdi).split("\\R")) {
            Matcher m = TRACK.matcher(line);
            if (m.matches()) out.add(m);
        }
        return out;
    }

    private static String file(Matcher m) { return m.group(3) != null ? m.group(3) : m.group(4); }

    /** The files a .gdi names, in order, each once; empty for a file that is no such description */
    static List<String> gdiFiles(String gdi) {
        List<String> out = new ArrayList<>();
        for (Matcher m : tracks(gdi)) if (!out.contains(file(m))) out.add(file(m));
        return out;
    }

    /** The track that tells one game from another: the first data one of the disc's own area, else the first; null when there is none */
    static String gdiGame(String gdi) {
        List<Matcher> all = tracks(gdi);
        for (Matcher m : all) {
            String at = m.group(1);
            if (m.group(2).equals("4") && (at.length() > 9 || Integer.parseInt(at) >= HIGH_DENSITY)) return file(m);
        }
        return all.isEmpty() ? null : file(all.get(0));
    }

    /** disc.gdi, game.cue, track.gdi...: names that say nothing */
    private static final Pattern PLAIN = Pattern.compile("(?i)(?:disc|disk|game|track|image|cd|dc|gd|gdi)[ _-]*(\\d*)\\.(gdi|cue|chd|cdi|m3u)");

    /** The name a game's file goes by: for one that says nothing, its folder's (path: a file's, or a document's URI with its slashes as %2F) with the disc's number */
    static String fileName(String name, String path) {
        Matcher m = PLAIN.matcher(name == null ? "" : name);
        if (!m.matches() || path == null) return name;
        String p;
        try { p = path.startsWith("content://") ? java.net.URLDecoder.decode(path.substring(path.lastIndexOf('/') + 1).replace("+", "%2B"), "UTF-8") : path; }
        catch (java.io.UnsupportedEncodingException | IllegalArgumentException e) { return name; }
        int end = p.lastIndexOf('/');
        if (end < 0) return name;
        String dir = p.substring(Math.max(p.lastIndexOf('/', end - 1), p.lastIndexOf(':', end - 1)) + 1, end).trim();
        if (dir.isEmpty()) return name;
        return dir + (m.group(1).isEmpty() ? "" : " (Disc " + m.group(1) + ")") + "." + m.group(2).toLowerCase(Locale.ROOT);
    }

    /** The words for the player (English, for Lang.any) from what the core wrote when a game did not start or stopped (android/dclib's patch); started: it had begun */
    static String why(String reason, boolean started) {
        String r = reason == null ? "" : reason;
        if (r.contains("Not a Dreamcast disc")) return "This disc is not a Dreamcast game.";
        if (started && !r.contains("bootfile")) return "The game stopped with an error. Your saved games are kept.";
        return "This file could not be read as a Dreamcast game. It may be damaged or incomplete.";
    }

    /** The core's word for the language its games ask the console for (reicast_language) */
    static String language(String code) {
        switch (code == null ? "" : code.toLowerCase(Locale.ROOT)) {
            case "ja": return "Japanese";
            case "de": return "German";
            case "fr": return "French";
            case "es": return "Spanish";
            case "it": return "Italian";
            default: return "English";
        }
    }
}
