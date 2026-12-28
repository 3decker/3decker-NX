package dev.nxnative.android;

import java.util.ArrayList;
import java.util.List;

/**
 * 3DECKER-NX: the team's answers to a comment this player sent with their stars (OpinionForm) or with their thank-you (Wishes), as the phone keeps them, and when the app asks
 * for them (TeamReplies; the Worker's reply.js). No Android classes (JVM test).
 */
final class Replies {
    private Replies() {}

    /** The app asks at most once a day, and stops half a year after the last comment */
    static final long EVERY_MS = 24L * 3600 * 1000, FOR_MS = 180L * 24 * 3600 * 1000;
    static final int KEEP = 20;          // the newest answers kept
    static final int ABOUT_SHOWN = 300;  // of the player's own words over an answer
    private static final String[] LANGS = {"es", "en", "pt", "any"};   // any: the team wrote one text for every language

    static final class Reply {
        int n; String day = "", about = ""; boolean opinion, seen;
        final String[] text = {"", "", "", ""};   // LANGS' order
        void text(String lang, String s) { for (int i = 0; i < LANGS.length; i++) if (LANGS[i].equals(lang)) text[i] = s; }
        /** The app's language, else English, the one for everybody, or whichever there is */
        String text(String lang) {
            for (String want : new String[] {lang, "en", "any", "es", "pt"})
                for (int i = 0; i < LANGS.length; i++) if (LANGS[i].equals(want) && !text[i].isEmpty()) return text[i];
            return "";
        }
    }

    /** Whether the player may have an answer to a comment of one kind: its number is on the phone, and a comment went with it. said: the last comment ("": none was written);
     *  null: sent by an app that did not keep it, so there may be one */
    static boolean mayHave(String id, String said) { return id.matches("[0-9a-f]{32}") && (said == null || !said.isEmpty()); }

    /** Whether to ask now. askedAt: the last time (0: never); from: the last comment, or the first start that knew of answers (0: not noted yet) */
    static boolean time(long askedAt, long from, long now) {
        if (from != 0 && now - from >= FOR_MS) return false;
        return askedAt == 0 || now - askedAt >= EVERY_MS || askedAt > now;   // the last: the phone's clock was ahead that time
    }

    /** The question: the numbers it may have an answer for ("" for none) and the last answer the phone has */
    static String body(String opinionId, String thanksId, int after) {
        return "{" + (opinionId.isEmpty() ? "" : "\"o\":\"" + opinionId + "\",") + (thanksId.isEmpty() ? "" : "\"t\":\"" + thanksId + "\",") + "\"after\":" + after + "}";
    }

    // ---- What the phone keeps: one answer a line, newest last, its fields apart by tabs ----

    private static String esc(String s) { return s.replace("\\", "\\\\").replace("\t", "\\t").replace("\r", "").replace("\n", "\\n"); }
    private static String plain(String s) {
        StringBuilder b = new StringBuilder();
        for (int i = 0; i < s.length(); i++) {
            char c = s.charAt(i);
            if (c == '\\' && i + 1 < s.length()) { char d = s.charAt(++i); b.append(d == 't' ? '\t' : d == 'n' ? '\n' : d); } else b.append(c);
        }
        return b.toString();
    }

    static List<Reply> read(String kept) {
        List<Reply> out = new ArrayList<>();
        for (String l : kept.split("\n")) {
            String[] f = l.split("\t", -1);
            if (f.length < 9 || !f[0].matches("\\d{1,9}")) continue;
            Reply r = new Reply();
            r.n = Integer.parseInt(f[0]); r.seen = f[1].equals("1"); r.opinion = f[2].equals("o"); r.day = plain(f[3]); r.about = plain(f[4]);
            for (int i = 0; i < 4; i++) r.text[i] = plain(f[5 + i]);
            out.add(r);
        }
        return out;
    }

    static String write(List<Reply> all) {
        StringBuilder b = new StringBuilder();
        for (Reply r : all.subList(Math.max(0, all.size() - KEEP), all.size())) {
            if (b.length() > 0) b.append('\n');
            b.append(r.n).append('\t').append(r.seen ? '1' : '0').append('\t').append(r.opinion ? 'o' : 't').append('\t').append(esc(r.day)).append('\t').append(esc(r.about));
            for (String t : r.text) b.append('\t').append(esc(t));
        }
        return b.toString();
    }

    /** One that came: kept once; without words it is nothing. said: the player's last comment of that kind, for an answer that does not say which one it is about */
    static void add(List<Reply> all, Reply r, String said) {
        if (r.n <= 0 || r.text("").isEmpty()) return;
        for (Reply x : all) if (x.n == r.n) return;
        if (r.about.isEmpty() && said != null) r.about = said;
        all.add(r);
    }

    static int last(List<Reply> all) { int n = 0; for (Reply r : all) n = Math.max(n, r.n); return n; }

    /** The first one not shown yet; null: none */
    static Reply next(List<Reply> all) { for (Reply r : all) if (!r.seen) return r; return null; }

    /** The player's words over the answer, cut when long */
    static String quote(String about) {
        String s = about.trim();
        if (s.length() > ABOUT_SHOWN) {
            int at = Character.isHighSurrogate(s.charAt(ABOUT_SHOWN - 1)) ? ABOUT_SHOWN - 1 : ABOUT_SHOWN;   // not through an emoji
            s = s.substring(0, at).trim() + "…";
        }
        return "“" + s + "”";
    }
}
