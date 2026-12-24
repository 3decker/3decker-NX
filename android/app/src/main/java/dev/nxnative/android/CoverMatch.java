package dev.nxnative.android;

import java.nio.charset.StandardCharsets;
import java.text.Normalizer;
import java.util.ArrayList;
import java.util.Collection;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Set;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * 3DECKER-NX: finds a Game Boy, Nintendo DS, Nintendo 64, NES, Super Nintendo, Sega or PlayStation game's box in a libretro-thumbnails Named_Boxarts list when the game file is not named the
 * collection's way ("Paper Mario 64.z64" for "Paper Mario (USA)", "The Legend of Zelda - Spirit Tracks.nds" for "Legend of Zelda, The - Spirit Tracks (USA)
 * (En,Fr,Es)"). Both names are reduced to a plain title (norm) and compared; an equal title wins, the best region first; else a careful word match; else none.
 * The ROM's own header title is a second key when the file's name finds nothing. Pure Java (no Android), for the JVM test; GameArt fetches the lists.
 */
final class CoverMatch {
    private CoverMatch() {}

    private static final Pattern TAGS = Pattern.compile("\\([^)]*\\)|\\[[^\\]]*\\]");
    private static final Pattern EXT = Pattern.compile("\\.[A-Za-z0-9]{1,4}$");
    private static final Pattern ARTICLE = Pattern.compile("(?i)^(.+?),\\s*(the|a|an)$");
    private static final Pattern MARKS = Pattern.compile("\\p{M}+");
    private static final String[] ROMAN = {"ii", "2", "iii", "3", "iv", "4", "vi", "6", "vii", "7", "viii", "8", "ix", "9"};

    /** A name reduced to its plain title: lower case, no extension, no (tags) or [tags], no punctuation, "X, The" as "X", roman numerals as digits */
    static String norm(String name) {
        if (name == null) return "";
        String n = name.trim();
        if (n.toLowerCase(Locale.ROOT).endsWith(".png")) n = n.substring(0, n.length() - 4);
        n = EXT.matcher(n).replaceFirst("");
        n = TAGS.matcher(n).replaceAll(" ");
        n = MARKS.matcher(Normalizer.normalize(n, Normalizer.Form.NFD)).replaceAll("");
        n = n.replace('_', ' ');
        // "Legend of Zelda, The - Spirit Tracks": each part's trailing article back in front
        StringBuilder parts = new StringBuilder();
        for (String p : n.split("\\s+-\\s+|:\\s+")) {
            String t = p.trim();
            Matcher m = ARTICLE.matcher(t);
            if (m.matches()) t = m.group(2) + " " + m.group(1);
            parts.append(t).append(' ');
        }
        n = parts.toString().toLowerCase(Locale.ROOT).replace("&", " ").replaceAll("['\u2019`]", "").replaceAll("[^a-z0-9]+", " ").trim();
        if (n.startsWith("the ")) n = n.substring(4);
        StringBuilder out = new StringBuilder();
        for (String w : n.split(" ")) {
            if (w.isEmpty() || "version".equals(w)) continue;   // "Pokemon - Emerald Version" is "pokemon emerald"
            for (int i = 0; i < ROMAN.length; i += 2) if (ROMAN[i].equals(w)) { w = ROMAN[i + 1]; break; }
            if (out.length() > 0) out.append(' ');
            out.append(w);
        }
        return out.toString();
    }

    private static final Pattern PLAIN_TAG = Pattern.compile("\\((?:[A-Z][a-z](?:-[A-Z][a-z])?(?:,[A-Z][a-z](?:-[A-Z][a-z])?)*|Rev [0-9A-Z.]+|v[0-9.]+[a-z]?)\\)");

    /**
     * How good a box of the same title is: lower is better. Not a beta, prototype, demo or the like; then USA, World, Europe, Japan; then the fewest tags
     * besides its region, languages and revision ("(USA) (En,Fr,Es)" before "(USA) (DPAD)"); then the shortest
     */
    static int rank(String name) {
        StringBuilder tags = new StringBuilder();
        Matcher m = TAGS.matcher(name);
        int extra = -1;   // the first tag is the region
        while (m.find()) {
            tags.append(m.group().toLowerCase(Locale.ROOT)).append(' ');
            if (!PLAIN_TAG.matcher(m.group()).matches()) extra++;
        }
        String t = tags.toString();
        int r = 0;
        if (t.matches(".*\\b(beta|proto|prototype|demo|kiosk|sample|pirate|hack|unl|aftermarket|homebrew)\\b.*")) r += 10000;
        r += t.contains("usa") ? 0 : t.contains("world") ? 1000 : t.contains("europe") ? 2000 : t.contains("japan") ? 3000 : 4000;
        return r + 100 * Math.max(0, extra) + Math.min(99, t.length());
    }

    /** A list's names (without ".png") with their plain titles worked out once */
    static final class Index {
        final String[] names, norms;
        final String[][] words;
        final String[] compact, main;

        Index(Collection<String> list) {
            int n = list.size();
            names = new String[n]; norms = new String[n]; words = new String[n][]; compact = new String[n]; main = new String[n];
            int i = 0;
            for (String s : list) {
                String name = s.endsWith(".png") ? s.substring(0, s.length() - 4) : s;
                names[i] = name;
                norms[i] = norm(name);
                words[i] = norms[i].isEmpty() ? new String[0] : norms[i].split(" ");
                compact[i] = norms[i].replace(" ", "");
                String[] parts = TAGS.matcher(name).replaceAll(" ").trim().split("\\s+-\\s+|:\\s+", 2);
                main[i] = parts.length == 2 ? norm(parts[0]) : null;   // "Super Mario Land 2 - 6 Golden Coins": "super mario land 2"
                i++;
            }
        }
    }

    /** The best box name for a game file of this sub (GB, GBC, GBA, NDS, N64, NES, SNES, GEN, SMS, GG, SCD, 32X, PS1), else null */
    static String best(Index ix, String file, String sub) {
        if (ix == null) return null;
        String key = norm(file);
        if (key.isEmpty()) return null;
        String shorter = "N64".equals(sub) && key.endsWith(" 64") ? key.substring(0, key.length() - 3) : null;   // "Paper Mario 64" is "Paper Mario"
        if (shorter != null && shorter.isEmpty()) shorter = null;
        String[] keys = shorter == null ? new String[] {key} : new String[] {key, shorter};
        for (String k : keys) { String hit = same(ix, ix.norms, k); if (hit != null) return hit; }
        for (String k : keys) { String hit = same(ix, ix.compact, k.replace(" ", "")); if (hit != null) return hit; }   // "Fire Red" is "FireRed"
        for (String k : keys) { if (k.indexOf(' ') < 0) continue; String hit = mainTitle(ix, k); if (hit != null) return hit; }
        for (String k : keys) { String hit = words(ix, k); if (hit != null) return hit; }
        return null;
    }

    /** The best-ranked name whose plain title (in these titles) is key */
    private static String same(Index ix, String[] titles, String key) {
        String best = null;
        int bestRank = Integer.MAX_VALUE;
        for (int i = 0; i < ix.names.length; i++) {
            if (!key.equals(titles[i])) continue;
            int r = rank(ix.names[i]);
            if (r < bestRank) { bestRank = r; best = ix.names[i]; }
        }
        return best;
    }

    /**
     * The one title whose part before its subtitle is key ("Super Mario Land 2" for "Super Mario Land 2 - 6 Golden Coins"), or the one such title released in
     * the USA or World (its Japanese subtitle is another title); two such titles: none ("Pokemon Mystery Dungeon" alone says not which)
     */
    private static String mainTitle(Index ix, String key) {
        Set<String> titles = new HashSet<>(), west = new HashSet<>();
        String best = null, bestWest = null;
        int bestRank = Integer.MAX_VALUE, bestWestRank = Integer.MAX_VALUE;
        for (int i = 0; i < ix.names.length; i++) {
            if (!key.equals(ix.main[i])) continue;
            int r = rank(ix.names[i]);
            titles.add(ix.norms[i]);
            if (r < bestRank) { bestRank = r; best = ix.names[i]; }
            if (r < 2000) { west.add(ix.norms[i]); if (r < bestWestRank) { bestWestRank = r; bestWest = ix.names[i]; } }
        }
        return titles.size() == 1 ? best : west.size() == 1 ? bestWest : null;
    }

    /** Every word of the shorter title in the longer, at least two of them, and the shorter at least 80% of the longer's words; the closest, best region */
    private static String words(Index ix, String key) {
        String[] k = key.split(" ");
        Set<String> ks = new HashSet<>(java.util.Arrays.asList(k));
        String best = null;
        double bestRatio = 0;
        int bestRank = Integer.MAX_VALUE;
        for (int i = 0; i < ix.names.length; i++) {
            String[] w = ix.words[i];
            if (w.length == 0) continue;
            Set<String> ws = new HashSet<>(java.util.Arrays.asList(w));
            Set<String> small = ks.size() <= ws.size() ? ks : ws, big = small == ks ? ws : ks;
            if (small.size() < 2 || !big.containsAll(small)) continue;
            double ratio = (double) small.size() / big.size();
            if (ratio < 0.8) continue;
            int r = rank(ix.names[i]);
            if (ratio > bestRatio || ratio == bestRatio && r < bestRank) { bestRatio = ratio; bestRank = r; best = ix.names[i]; }
        }
        return best;
    }

    /**
     * The box for a ROM's own header title (byHeader): the same plain title, or, the title filling its whole field (cut short), the one title it begins;
     * else null. Spaces do not count ("SUPERMARIO64" is "Super Mario 64 DS"'s start)
     */
    static String byTitle(Index ix, String title, boolean cut) {
        if (ix == null || title == null) return null;
        String key = norm(title).replace(" ", "");
        if (key.length() < 4) return null;
        String best = null, bestNorm = null;
        int bestRank = Integer.MAX_VALUE;
        for (int i = 0; i < ix.names.length; i++) {
            String c = ix.compact[i];
            if (!(cut ? c.startsWith(key) : c.equals(key))) continue;
            if (bestNorm != null && !bestNorm.equals(ix.norms[i])) {
                if (!cut) continue;
                return null;   // cut short and the start of two titles: not sure which
            }
            int r = rank(ix.names[i]);
            if (r < bestRank) { bestRank = r; best = ix.names[i]; bestNorm = ix.norms[i]; }
        }
        return best;
    }

    // ---- a ROM's header title ----

    /** How many header bytes byHeader needs */
    static final int HEADER = 0x150;

    /** The title field's length in a sub's header (a title that fills it may be cut short) */
    static int titleField(String sub) {
        return "GBA".equals(sub) || "NDS".equals(sub) ? 12 : "N64".equals(sub) ? 20 : 16;
    }

    /** The title in a ROM's header (its first HEADER bytes): GBA at 0xA0, NDS at 0, GB/GBC at 0x134, N64 at 0x20 (any byte order); null when it is not one */
    static String headerTitle(String sub, byte[] h) {
        if (sub == null || h == null) return null;
        switch (sub) {
            case "GBA":
                if (h.length < 0xBE || (h[0xB2] & 0xFF) != 0x96) return null;   // the header's fixed value
                return ascii(h, 0xA0, 12);
            case "NDS":
                if (h.length < 0x10) return null;
                for (int i = 0x0C; i < 0x10; i++) if (!Character.isLetterOrDigit((char) (h[i] & 0xFF)) || (h[i] & 0x80) != 0) return null;   // its game code
                return ascii(h, 0, 12);
            case "GB": case "GBC":
                if (h.length < 0x144 || (h[0x104] & 0xFF) != 0xCE || (h[0x105] & 0xFF) != 0xED) return null;   // the Nintendo logo's first bytes
                return ascii(h, 0x134, "GBC".equals(sub) || (h[0x143] & 0x80) != 0 ? 11 : 16);
            case "N64": {
                if (h.length < 0x40) return null;
                byte[] b = new byte[0x40];
                int m = (h[0] & 0xFF) << 24 | (h[1] & 0xFF) << 16 | (h[2] & 0xFF) << 8 | (h[3] & 0xFF);
                for (int i = 0; i < 0x40; i++) {
                    if (m == 0x80371240) b[i] = h[i];   // .z64
                    else if (m == 0x37804012) b[i] = h[i ^ 1];   // .v64: 16-bit swapped
                    else if (m == 0x40123780) b[i] = h[i ^ 3];   // .n64: 32-bit swapped
                    else return null;
                }
                return ascii(b, 0x20, 20);
            }
            default: return null;
        }
    }

    /** Printable ASCII up to the first NUL, trimmed; null when empty or holding other bytes */
    private static String ascii(byte[] b, int at, int len) {
        int end = at;
        while (end < at + len && b[end] != 0) end++;
        for (int i = at; i < end; i++) if ((b[i] & 0xFF) < 0x20 || (b[i] & 0xFF) > 0x7E) return null;
        String s = new String(b, at, end - at, StandardCharsets.US_ASCII).trim();
        return s.isEmpty() ? null : s;
    }

    /** Whether a header title filled its whole field (so may be cut short) */
    static boolean cut(String sub, String title) {
        return title != null && title.length() >= ("GB".equals(sub) || "GBC".equals(sub) ? 11 : titleField(sub));
    }

    // ---- GitHub's git trees answer ----

    private static final Pattern ENTRY = Pattern.compile("\\{\\s*\"path\"\\s*:\\s*\"((?:[^\"\\\\]|\\\\.)*)\"\\s*,\\s*\"mode\"\\s*:\\s*\"(\\d+)\"\\s*,\\s*\"type\"\\s*:\\s*\"(\\w+)\"\\s*,\\s*\"sha\"\\s*:\\s*\"([0-9a-f]+)\"");

    /** A tree's entry of this name: its sha (a folder's), else null */
    static String treeSha(String json, String path) {
        if (json == null) return null;
        Matcher m = ENTRY.matcher(json);
        while (m.find()) if (path.equals(unescape(m.group(1))) && "tree".equals(m.group(3))) return m.group(4);
        return null;
    }

    /** Whether GitHub cut the tree short */
    static boolean truncated(String json) { return json != null && json.matches("(?s).*\"truncated\"\\s*:\\s*true.*"); }

    /** A tree's pictures: plain files ending .png (a link, mode 120000, would download as its target's name, not a picture) */
    static List<String> treePngs(String json) {
        List<String> out = new ArrayList<>();
        if (json == null) return out;
        Matcher m = ENTRY.matcher(json);
        while (m.find()) {
            String p = unescape(m.group(1));
            if ("100644".equals(m.group(2)) && "blob".equals(m.group(3)) && p.endsWith(".png") && p.indexOf('\n') < 0) out.add(p.substring(0, p.length() - 4));
        }
        return out;
    }

    static String unescape(String s) {
        if (s.indexOf('\\') < 0) return s;
        StringBuilder b = new StringBuilder();
        for (int i = 0; i < s.length(); i++) {
            char c = s.charAt(i);
            if (c != '\\' || i + 1 >= s.length()) { b.append(c); continue; }
            char e = s.charAt(++i);
            switch (e) {
                case 'n': b.append('\n'); break;
                case 't': b.append('\t'); break;
                case 'r': b.append('\r'); break;
                case 'b': b.append('\b'); break;
                case 'f': b.append('\f'); break;
                case 'u':
                    if (i + 4 < s.length()) { b.append((char) Integer.parseInt(s.substring(i + 1, i + 5), 16)); i += 4; }
                    break;
                default: b.append(e);
            }
        }
        return b.toString();
    }
}
