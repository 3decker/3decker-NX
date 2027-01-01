package dev.nxnative.android;

import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * 3DECKER-NX: Ask the developer (AskDevForm asks for it): a question about the app, sent with no account to the reports Worker's /ask
 * (3decker-NX-reports worker/askdev.js), which opens an issue labeled pregunta and app and answers its number and a follow-up key. The key is kept with
 * the reports' (FollowUp.remember, category "question"), so the owner's reply on GitHub comes back as a popup at the app's start, where the player can
 * answer again. This part is pure Java (no Android): the topics, what is checked before Review and the Worker's request body.
 */
final class AskDev {
    private AskDev() {}

    /** The topics offered: the key the Worker reads and the player's words */
    static final String[][] TOPICS = {
            {"start", "Getting started"}, {"prepare", "Preparing games"}, {"performance", "Performance"},
            {"controls", "Controls"}, {"consoles", "Other consoles"}, {"other", "Other"}};
    /** The question's length the Worker takes */
    static final int MIN = 3, MAX = 2000;
    /** The newest log's excerpt sent with a question (Feedback.logExcerpt), and the smaller one when the Worker refused the first as too big */
    static final int LOG_MAX = 48_000, LOG_SMALL = 16_000;
    static final int DEVICE_MAX = 160;
    /** The category a question is remembered with (FollowUp: its popup is the developer's answer, not a report's question) */
    static final String CATEGORY = "question";

    /** A topic's key, or null when there is none of that number */
    static String topic(int i) { return i >= 0 && i < TOPICS.length ? TOPICS[i][0] : null; }

    /** What is missing before Review (the player's words, to translate), or null when the question can be reviewed */
    static String missing(String topic, String question) {
        String q = question == null ? "" : question.trim();
        if (topic == null) return "Pick a topic first";
        if (q.length() < MIN) return "Write your question first";
        if (q.length() > MAX) return "The question is too long (at most 2000 characters)";
        return null;
    }

    /** The Worker's request body: {kind: "question", source: "app", topic, lang, question, device[, log]}; the question cleaned as a report's words are
     *  (Feedback.scrubWords: no paths, file names or e-mail) and cut to MAX, the device line to DEVICE_MAX; log null or empty: none */
    static String sendBody(String topic, String lang, String question, String device, String log) {
        String q = Feedback.scrubWords(question == null ? "" : question.trim(), MAX);
        return "{\"kind\":\"question\",\"source\":\"app\",\"topic\":" + Feedback.quote(topic == null ? "other" : topic)
                + ",\"lang\":" + Feedback.quote(sentLang(lang))
                + ",\"question\":" + Feedback.quote(q) + ",\"device\":" + Feedback.quote(sentDevice(device))
                + (log == null || log.isEmpty() ? "" : ",\"log\":" + Feedback.quote(log)) + "}";
    }

    private static String sentDevice(String device) {
        String d = device == null ? "" : device.replaceAll("[\r\n]+", " ").trim();
        return d.length() > DEVICE_MAX ? d.substring(0, DEVICE_MAX) : d;
    }

    private static String sentLang(String lang) { return lang == null || lang.isEmpty() ? "en" : lang; }

    /** What "This is what will be sent" says of the phone and of the language, as sendBody sends them (Lang.web: es, pt or en, the ones the server knows). language: that word, in the
     *  player's language */
    static String about(String device, String language, String lang) { return sentDevice(device) + "\n" + language + ": " + sentLang(lang); }

    private static final Pattern NUMBER = Pattern.compile("\"number\":(\\d+)"), KEY = Pattern.compile("\"key\":\"([0-9a-f]{32})\"");

    /** The issue's number in the Worker's answer, or null */
    static String number(String reply) {
        Matcher m = NUMBER.matcher(reply == null ? "" : reply);
        return m.find() ? m.group(1) : null;
    }

    /** The follow-up key in the Worker's answer, or null (a Worker before 1.6.2's answered only the number: no answer comes back then) */
    static String key(String reply) {
        Matcher m = KEY.matcher(reply == null ? "" : reply);
        return m.find() ? m.group(1) : null;
    }
}
