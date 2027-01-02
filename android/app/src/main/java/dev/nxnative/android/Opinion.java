package dev.nxnative.android;

/**
 * 3DECKER-NX: how the app itself is going for the player (OpinionForm asks): 1 to 5 stars and a comment, sent with no account to the reports Worker's /opinion
 * (tools/reports/worker/opinion.js), which adds it to that week's issue. This part is pure Java (no Android): when to ask and the request's body.
 */
final class Opinion {
    private Opinion() {}

    static final int TEXT_MAX = 1000;
    /** "Would you recommend it to a friend?": what goes ("" when not answered) and the words */
    static final String[] RECOMMEND = {"yes", "maybe", "no"}, RECOMMEND_WORDS = {"Yes", "Maybe", "No"};
    /** The main problem of someone who gives 1, 2 or 3 stars: what goes, and the words. One has to be picked to send those stars (ready); 4 and 5 stars send none */
    static final String[] WHY = {"start", "slow", "crash", "picture", "hard", "other"},
            WHY_WORDS = {"My game does not open", "It runs slowly", "It closes by itself", "The picture or sound is wrong", "It is hard to use", "Something else"};
    static boolean asksWhy(int stars) { return stars >= 1 && stars <= 3; }
    /** Whether it can be sent: stars, and with 1 to 3 of them the problem, in a few words when it is something else */
    static boolean ready(int stars, String why, String text) {
        return stars >= 1 && (!asksWhy(stars) || !why.isEmpty() && (!why.equals("other") || text != null && text.trim().length() >= 3));
    }
    static final long EVERY_MS = 7L * 24 * 3600 * 1000;
    /** When one that could not be sent is offered again, as it was written */
    static final long AGAIN_MS = 20L * 3600 * 1000;
    /** 2026-12-25, 08:40 to 13:04 UTC: the page took 100 opinions a day and refused every one sent then. Nothing of them was kept on the phone, only when it asked */
    static final long FULL_FROM = 1_798_188_000_000L, FULL_TO = 1_798_203_840_000L;

    /** The window last showed while the page was full: what the player sent then did not arrive, so they are asked once more (showing it moves askedAt on) */
    static boolean lost(long askedAt) { return askedAt >= FULL_FROM && askedAt < FULL_TO; }

    /**
     * Whether Home asks now: at least a week after it last showed (or Does it work now?, WorksNow, did), whatever was updated meanwhile; when it never did, right after an
     * update of the app, and in a new installation a week after it. off: Don't ask again. askedAt: when it last showed (0: never). installed, updated: Android's first
     * install and last update times (the same in a new installation). kept: one that could not be sent waits on the phone (AGAIN_MS)
     */
    static boolean due(boolean off, boolean kept, long askedAt, long installed, long updated, long now) {
        return notDue(off, kept, askedAt, installed, updated, now) == null;
    }

    /** Why it is not time (due's rule), for the log; null: it is time */
    static String notDue(boolean off, boolean kept, long askedAt, long installed, long updated, long now) {
        if (off) return "Don't ask again was picked";
        if (askedAt == 0) return updated > installed || now - installed >= EVERY_MS ? null : "new installation, " + hours(now - installed) + " h ago";
        if (now - askedAt >= EVERY_MS || askedAt - now > EVERY_MS) return null;   // the second: the phone's clock was ahead that time
        if (lost(askedAt) || kept && now - askedAt >= AGAIN_MS) return null;
        return "already shown " + hours(now - askedAt) + " h ago, less than a week";
    }
    private static long hours(long ms) { return ms / 3_600_000; }

    /** What goes with the stars, one "key: value" a line, as the form shows it */
    static String lines(int stars, String recommend, String why, String app, String device, String gpu, String android, String lang) {
        return "stars: " + (stars < 1 ? "-" : String.valueOf(stars)) + (recommend.isEmpty() ? "" : "\nrecommend: " + recommend) + (why.isEmpty() || !asksWhy(stars) ? "" : "\nproblem: " + why) + "\napp: " + app + "\ndevice: " + device + (gpu.isEmpty() ? "" : "\ngpu: " + gpu) + "\nandroid: " + android + "\nlang: " + lang;
    }

    /**
     * The Worker's request body; the comment cleaned as a report's words are (no paths, file names or e-mail) and cut to TEXT_MAX. id: a random number of this
     * installation, made for the opinions only (OpinionForm.id), so that the last opinion of each counts and the earlier ones do not
     */
    static String sendBody(int stars, String recommend, String why, String text, String id, String app, String device, String gpu, String android, String lang) {
        String t = Feedback.scrubWords(text == null ? "" : text.trim(), TEXT_MAX);
        if (t.length() > TEXT_MAX) t = t.substring(0, TEXT_MAX);
        return "{\"kind\":\"opinion\",\"stars\":" + stars + (recommend.isEmpty() ? "" : ",\"recommend\":" + Feedback.quote(recommend)) + (why.isEmpty() || !asksWhy(stars) ? "" : ",\"problem\":" + Feedback.quote(why)) + ",\"text\":" + Feedback.quote(t) + ",\"id\":" + Feedback.quote(id) + ",\"app\":" + Feedback.quote(app) + ",\"device\":" + Feedback.quote(device)
                + ",\"gpu\":" + Feedback.quote(gpu) + ",\"android\":" + Feedback.quote(android) + ",\"lang\":" + Feedback.quote(lang) + "}";
    }

    // ---- The survey (asked by the owner, 2027-01-01): what players like most and least of the app, not whether a game runs. It goes as an opinion (the same route and limits),
    // its choices as one line of fixed words at the start of the comment, which tools/release/survey.py counts ----

    /** What can be picked, as it goes and in the app's words; NONE is only for the second list */
    static final String[] PARTS = {"interface", "games", "settings", "mods", "textures", "controls", "consoles", "screens", "saves", "updates", "chat", "support", "help", "translation", "other"},
            PARTS_WORDS = {"Look and menus", "Adding and preparing games", "Game settings", "Mods and cheats", "Textures and covers", "Touch controls and controllers", "Other consoles",
                    "Second screen and companions", "Saves and backups", "Updates", "Help chat", "Support and answers to reports", "Help and tutorial", "Translation to my language", "Something else"};
    static final String NONE = "none", NONE_WORDS = "Nothing, I like it all";
    static final int PICKS = 3, SAYS_MAX = 400, OFFERS = 2;

    /** Whether the survey takes the place of the week's opinion window (notDue says when): never once sent, and by itself at most OFFERS times */
    static boolean survey(boolean sent, int offered) { return !sent && offered < OFFERS; }

    /** picked with key on or off: no more than PICKS, and NONE goes with no other */
    static void pick(java.util.Set<String> picked, String key, boolean on) {
        if (!on) { picked.remove(key); return; }
        if (key.equals(NONE)) picked.clear(); else picked.remove(NONE);
        if (picked.size() < PICKS) picked.add(key);
    }
    static boolean full(java.util.Set<String> picked) { return picked.size() >= PICKS; }
    static boolean surveyReady(int stars, java.util.Set<String> likes, java.util.Set<String> dislikes) { return stars >= 1 && !(likes.isEmpty() && dislikes.isEmpty()); }

    /** The comment: "[survey 1] likes: interface, chat | dislikes: mods | lang: fr | why: ... | change: ...", "-" where nothing was picked. lang: the app's own, as the route knows only es, en and pt */
    static String surveyText(java.util.Set<String> likes, java.util.Set<String> dislikes, String lang, String why, String change) {
        return "[survey 1] likes: " + keys(likes) + " | dislikes: " + keys(dislikes) + " | lang: " + (lang.isEmpty() ? "en" : lang) + says("why", why) + says("change", change);
    }
    private static String keys(java.util.Set<String> picked) {
        StringBuilder b = new StringBuilder();
        for (String k : PARTS) if (picked.contains(k)) b.append(b.length() > 0 ? ", " : "").append(k);
        return b.length() > 0 ? b.toString() : picked.contains(NONE) ? NONE : "-";
    }
    private static String says(String key, String words) {
        String s = Feedback.scrubWords(words == null ? "" : words.trim(), SAYS_MAX).replace('|', '/');
        return s.isEmpty() ? "" : " | " + key + ": " + s;
    }

    static final int THANKS_MAX = 500;
    /** What the team's thank-you window sends (Wishes), all of it. The version is its three numbers, "-test" after them from the test app, which is not counted */
    static String thanksBody(String id, String version, boolean test, String text) {
        java.util.regex.Matcher m = java.util.regex.Pattern.compile("^\\d+\\.\\d+\\.\\d+").matcher(version);
        String t = Feedback.scrubWords(text == null ? "" : text.trim(), THANKS_MAX);
        return "{\"id\":" + Feedback.quote(id) + ",\"app\":" + Feedback.quote((m.find() ? m.group() : "0.0.0") + (test ? "-test" : "")) + ",\"text\":" + Feedback.quote(t) + "}";
    }
}
