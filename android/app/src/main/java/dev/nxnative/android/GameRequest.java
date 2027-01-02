package dev.nxnative.android;

import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * 3DECKER-NX: Request this game, the pure part (no Android: GameRequestJvmTest runs it, dm/tools/tests/test_game_request.py). A game the player added that has
 * no profile yet (Switch 1, or Switch 2) is kept on the phone as a "Not supported yet" card (GameRequestUi, All consoles); its request goes with no account to
 * the reports Worker's /request (tools/reports/worker/request.js), which keeps one issue per title ID (label pedido-juego) and counts the players who asked.
 * What is sent: the game's name (its file's name without the extension and without any [...] tag), title ID, version, console, the app's version, the phone's
 * model and its GPU; never a path, a document address or a file name with its tags, or anything read from the game. The name in the app's list of games goes before the file's (named).
 * The cards: one line each, tab-separated (title ID, console, name, version, file, added, requested), in the app's settings only; the file is the path or the
 * document address the app was given, so the card can be added again when a profile ships (never sent).
 */
final class GameRequest {
    private GameRequest() {}

    static final String URL = Feedback.SEND_URL.isEmpty() ? "" : Feedback.SEND_URL.replaceAll("/report$", "/request");
    static final String COUNT_URL = URL.isEmpty() ? "" : URL + "/count";
    static final String SWITCH1 = "Switch 1", SWITCH2 = "Switch 2";
    static final int NAME_MAX = 120, VERSION_MAX = 40, DEVICE_MAX = 80, GPU_MAX = 80;

    private static final Pattern ID = Pattern.compile("0[14]00[0-9A-F]{12}");
    private static final Pattern NUMBER = Pattern.compile("\"count\":(\\d{1,9})");

    /** A card: a game added without a profile */
    static final class Entry {
        final String titleId, console, name, version, file;
        final long added;
        final boolean part;   // the title ID given was an update's or an add-on's (baseId): the file is not the game itself
        boolean requested;   // sent from this phone already (the button then says so; the Worker counts a phone once anyway)

        Entry(String titleId, String console, String name, String version, String file, long added, boolean requested) {
            this(baseId(titleId == null ? "" : titleId), console, name, version, file, added, requested, !baseId(titleId == null ? "" : titleId).equalsIgnoreCase(titleId == null ? "" : titleId));
        }

        private Entry(String titleId, String console, String name, String version, String file, long added, boolean requested, boolean part) {
            this.titleId = titleId;
            this.part = part;
            this.console = this.titleId.startsWith("04") || SWITCH2.equals(console) && !this.titleId.startsWith("01") ? SWITCH2 : SWITCH1;   // the title ID says it: the Switch 2 side asks for a Switch 1 game too (one tried there)
            this.name = field(name);
            this.version = field(version);
            this.file = field(file);
            this.added = added;
            this.requested = requested;
        }

        /** The same card with the name that the app's list has: it goes before the file's. Null or empty: this one as it is */
        Entry named(String known) {
            String n = cleanName(known);
            if (n.isEmpty() || validId(n)) return this;
            return new Entry(titleId, console, n, version, file, added, requested, part);
        }

        /** The name a card and the request show: the file's name cleaned (cleanName), else the title ID */
        String shown() { String n = cleanName(name); return n.isEmpty() ? titleId : n; }
    }

    private static String field(String s) { return s == null ? "" : s.replaceAll("[\\t\\r\\n]+", " ").trim(); }

    /** Whether id is a game's title ID (Switch 1: 01…, Switch 2: 04…) */
    static boolean validId(String id) { return id != null && ID.matcher(id.toUpperCase(Locale.ROOT)).matches(); }

    /**
     * The game's title ID, upper case, for an update's (0x800 set) or an add-on's (the game's + 0x1000 + its number): a file of one of them alone was requested as a
     * game with no profile, also when the app has the game (reports #3424, #2553). A program's own ID (the game's + 1 to 15) and any other text stay as they are
     */
    static String baseId(String id) {
        if (!validId(id)) return id == null ? null : id.toUpperCase(Locale.ROOT);
        long v = Long.parseLong(id, 16);
        if ((v & 0xFFF) != 0) v = (v & 0x1000) != 0 ? (v - 0x1000) & ~0xFFFL : v & ~0x800L;
        return String.format(Locale.ROOT, "%016X", v);
    }

    /**
     * Title IDs that no Nintendo game has: the ones PC tools give a Switch 2 game they convert into a package for the original Switch (Ounce2NX's
     * games/&lt;game&gt;/profile.ini title_id, and packages made with it), each with the Switch 2 game's own ID. The app runs that game, not the converted package, so
     * asking for a profile of it makes no sense (Donkey Kong Bananza, #517; Mario Kart World, #642; Pokemon Pokopia, #438)
     */
    private static final String[][] CONVERTED = {
            {"01001CD475D56000", "040074A01BF12000"}, {"0100FDE6BB0E2000", "040074A01BF12000"},   // Donkey Kong Bananza
            {"01001CE75E3C2000", "0400C3F00006E000"},   // Mario Kart World
            {"0100289584648000", "0400A3A01EE4C000"},   // Pokemon Pokopia
            {"01004065F04FC000", "0400D4201C6EA000"},   // Mario Tennis Fever
            {"01003B3F305EA000", "0400486024DEC000"}, {"0100F605C3CA0000", "0400486024DEC000"},   // The Legend of Zelda: Ocarina of Time
            {"0100502C8CDC6000", "040041E0212AE000"},   // Fast Fusion
            {"0100DAF710194000", "040091C0232EE000"}, {"0100523ACE3CE000", "040091C0232EE000"},   // Persona 3 Reload (#5495, #1502)
    };

    /** The Switch 2 game's title ID for a package converted for the original Switch (CONVERTED); null for any other title ID */
    static String converted(String id) {
        for (String[] c : CONVERTED) if (c[0].equalsIgnoreCase(id)) return c[1];
        return null;
    }

    /** A file's name as a game's name: no extension, no [...] or {...} tag (title ID, version, region codes of dump tools), spaces as one; at most NAME_MAX */
    static String cleanName(String name) {
        if (name == null) return "";
        String n = name.replaceAll("(?i)\\.(nsp|xci|nup|nsz|xcz)$", "").replaceAll("\\[[^\\]]*\\]|\\{[^}]*\\}", " ").replace('_', ' ')
                .replaceAll("[\\p{Cntrl}]", " ").replaceAll("\\s+", " ").trim();
        n = n.replaceAll("[\\s\\-+·]+$", "").trim();
        String own = Feedback.siteTags(n);   // the web site a file names is not the game's name; a name that is only that: none
        if (!own.equals(n)) n = own.equals("Game") ? "" : own;
        return n.length() > NAME_MAX ? n.substring(0, NAME_MAX).trim() : n;
    }

    /** A version as sent: letters, digits, dots, spaces, + and -; at most VERSION_MAX */
    static String cleanVersion(String v) {
        if (v == null) return "";
        String s = v.replaceAll("[^0-9A-Za-z.+ \\-]", "").trim();
        return s.length() > VERSION_MAX ? s.substring(0, VERSION_MAX) : s;
    }

    private static String cut(String s, int max) {
        String t = s == null ? "" : s.replaceAll("[\\p{Cntrl}]+", " ").trim();
        return t.length() > max ? t.substring(0, max) : t;
    }

    /** The request's JSON for the Worker's /request */
    static String sendBody(Entry e, String app, String device, String gpu) {
        return "{\"kind\":\"game_request\",\"title_id\":" + Feedback.quote(e.titleId) + ",\"name\":" + Feedback.quote(e.shown())
                + ",\"version\":" + Feedback.quote(cleanVersion(e.version)) + ",\"console\":" + Feedback.quote(e.console)
                + ",\"app\":" + Feedback.quote(cut(app, 40)) + ",\"device\":" + Feedback.quote(cut(device, DEVICE_MAX)) + ",\"gpu\":" + Feedback.quote(cut(gpu, GPU_MAX)) + "}";
    }

    /** The players who asked for it, in the Worker's answer ({"count": n}); -1 when it says none */
    static int count(String reply) {
        Matcher m = NUMBER.matcher(reply == null ? "" : reply);
        return m.find() ? Integer.parseInt(m.group(1)) : -1;
    }

    /** The count's address for a title ID */
    static String countUrl(String titleId) { return COUNT_URL.isEmpty() ? "" : COUNT_URL + "?id=" + titleId.toUpperCase(Locale.ROOT); }

    /** What All consoles does with a card, by where the game itself is listed now: see {@link #place} */
    enum Place { SHOW, HIDE, REMOVE }

    /**
     * A card goes once its own console's list has the game. A Switch 1 game that only the Switch 2 side lists is one tried without a profile: its card waits out of sight and
     * comes back once this app has the profile (supported), to offer Add it now. titleIds in upper case
     */
    static Place place(Entry e, java.util.Set<String> onSwitch1, java.util.Set<String> onSwitch2, boolean supported) {
        if (onSwitch1.contains(e.titleId)) return Place.REMOVE;
        if (!onSwitch2.contains(e.titleId)) return Place.SHOW;
        return SWITCH2.equals(e.console) ? Place.REMOVE : supported ? Place.SHOW : Place.HIDE;
    }

    // ---- the cards' store: one line each ----

    static String format(List<Entry> list) {
        StringBuilder b = new StringBuilder();
        for (Entry e : list)
            b.append(e.titleId).append('\t').append(e.console).append('\t').append(e.name).append('\t').append(e.version).append('\t').append(e.file)
                    .append('\t').append(e.added).append('\t').append(e.requested ? 1 : 0).append('\n');
        return b.toString();
    }

    static List<Entry> parse(String text) {
        List<Entry> out = new ArrayList<>();
        if (text == null) return out;
        for (String line : text.split("\n")) {
            String[] c = line.split("\t", -1);
            if (c.length < 7 || !validId(c[0])) continue;
            long added;
            try { added = Long.parseLong(c[5]); } catch (NumberFormatException x) { added = 0; }
            out.add(new Entry(c[0], c[1], c[2], c[3], c[4], added, "1".equals(c[6])));
        }
        return out;
    }

    /** The list with e in it: in the place of a card of the same title ID (keeping whether it was requested), else first */
    static List<Entry> put(List<Entry> list, Entry e) {
        List<Entry> out = new ArrayList<>();
        boolean asked = e.requested;
        for (Entry x : list) if (x.titleId.equals(e.titleId)) asked |= x.requested; else out.add(x);
        e.requested = asked;
        out.add(0, e);
        return out;
    }

    /** The list without the card of this title ID */
    static List<Entry> without(List<Entry> list, String titleId) {
        List<Entry> out = new ArrayList<>();
        for (Entry x : list) if (!x.titleId.equalsIgnoreCase(titleId)) out.add(x);
        return out;
    }
}
