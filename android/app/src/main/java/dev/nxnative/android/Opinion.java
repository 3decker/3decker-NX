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
    static final long EVERY_MS = 7L * 24 * 3600 * 1000;

    /**
     * Whether Home asks now: right after an update of the app, then once a week; a new installation, a week after it. off: Don't ask again. version, askedVersion: the
     * app's now and when it was last asked (null: never); askedAt: when that was. installed, updated: Android's first install and last update times (the same in a
     * new installation)
     */
    static boolean due(boolean off, String version, String askedVersion, long askedAt, long installed, long updated, long now) {
        return notDue(off, version, askedVersion, askedAt, installed, updated, now) == null;
    }

    /** Why it is not time (due's rule), for the log; null: it is time */
    static String notDue(boolean off, String version, String askedVersion, long askedAt, long installed, long updated, long now) {
        if (off) return "Don't ask again was picked";
        if (askedVersion == null) return updated > installed || now - installed >= EVERY_MS ? null : "new installation, " + hours(now - installed) + " h ago";
        if (!askedVersion.equals(version)) return null;
        if (now - askedAt >= EVERY_MS || askedAt - now > EVERY_MS) return null;   // the second: the phone's clock was ahead that time
        return "already shown in this version (" + version + ") " + hours(now - askedAt) + " h ago";
    }
    private static long hours(long ms) { return ms / 3_600_000; }

    /** What goes with the stars, one "key: value" a line, as the form shows it */
    static String lines(int stars, String recommend, String app, String device, String gpu, String android, String lang) {
        return "stars: " + (stars < 1 ? "-" : String.valueOf(stars)) + (recommend.isEmpty() ? "" : "\nrecommend: " + recommend) + "\napp: " + app + "\ndevice: " + device + (gpu.isEmpty() ? "" : "\ngpu: " + gpu) + "\nandroid: " + android + "\nlang: " + lang;
    }

    /** The Worker's request body; the comment cleaned as a report's words are (no paths, file names or e-mail) and cut to TEXT_MAX */
    static String sendBody(int stars, String recommend, String text, String app, String device, String gpu, String android, String lang) {
        String t = Feedback.scrubWords(text == null ? "" : text.trim(), TEXT_MAX);
        if (t.length() > TEXT_MAX) t = t.substring(0, TEXT_MAX);
        return "{\"kind\":\"opinion\",\"stars\":" + stars + (recommend.isEmpty() ? "" : ",\"recommend\":" + Feedback.quote(recommend)) + ",\"text\":" + Feedback.quote(t) + ",\"app\":" + Feedback.quote(app) + ",\"device\":" + Feedback.quote(device)
                + ",\"gpu\":" + Feedback.quote(gpu) + ",\"android\":" + Feedback.quote(android) + ",\"lang\":" + Feedback.quote(lang) + "}";
    }
}
