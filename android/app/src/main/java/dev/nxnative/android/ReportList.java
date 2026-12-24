package dev.nxnative.android;

import java.util.ArrayList;
import java.util.Collection;
import java.util.List;
import java.util.Locale;

/**
 * 3DECKER-NX: the reports this phone sent, as FollowUp keeps them (one a line, newest first), and what is decided from them: the words of the developer's window
 * (a question, or news that need no answer), "Is this the same problem as your report #N?" in the report form, and "Does it work now?" after a game ran
 * (WorksNow). The list stays on the phone. No Android classes (JVM test).
 */
final class ReportList {
    private ReportList() {}

    static final String FOLLOW_UP = "followup", SOUND = "sound";
    /** The kinds of report that tell a problem (Feedback.Kind's keys) */
    static final List<String> PROBLEMS = List.of("crash", "build", "graphics", "performance");

    /** "number|key|title id|category|app version|extra": the last two from 1.8.0 on (a report without them was sent by an older app); extra: SOUND, or FOLLOW_UP for an answer to WorksNow */
    static final class Entry {
        final String n, key, tid, category, version, extra;
        Entry(String line) {
            String[] f = line.split("\\|", -1);
            n = f[0]; key = f.length > 1 ? f[1] : ""; tid = f.length > 2 ? f[2] : ""; category = f.length > 3 ? f[3] : "";
            version = f.length > 4 ? f[4] : ""; extra = f.length > 5 ? f[5] : "";
        }
    }

    static List<Entry> parse(String kept) {
        List<Entry> out = new ArrayList<>();
        for (String l : (kept == null ? "" : kept).split("\n")) if (l.matches("\\d{1,7}\\|.*\\|.*")) out.add(new Entry(l));
        return out;
    }

    /** A sent report's line of the list, from its own lines (game, category, app, problem, follow_up) */
    static String line(String n, String key, String report) {
        String r = report == null ? "" : report;
        return n + "|" + key + "|" + find(r, "(?m)^game: .*\\(([0-9A-Fa-f]{16})\\)") + "|" + find(r, "(?m)^category: ([a-z]+)$") + "|" + find(r, "(?m)^app: 3decker-NX (\\d[0-9.]*)") + "|"
                + (!find(r, "(?m)^(follow_up): ").isEmpty() ? FOLLOW_UP : find(r, "(?m)^problem: (sound)$"));
    }
    private static String find(String s, String re) {
        java.util.regex.Matcher m = java.util.regex.Pattern.compile(re).matcher(s);
        return m.find() ? m.group(1) : "";
    }

    /** This phone's newest report of a problem of this game (the same kind first) for "Is this the same problem as your report #N?", or null */
    static Entry earlier(String kept, String tid, String category) {
        if (tid == null || tid.isEmpty() || !PROBLEMS.contains(category)) return null;
        Entry other = null;
        for (Entry e : parse(kept)) {
            if (!tid.equalsIgnoreCase(e.tid) || !PROBLEMS.contains(e.category)) continue;
            if (category.equals(e.category)) return e;
            if (other == null) other = e;
        }
        return other;
    }

    // ---- Does it work now? (WorksNow) ----

    /** About ten minutes of play: the game runs, and does not close as it did */
    static final int RAN_SECONDS = 570;

    /** The newest report of a problem of this game that an older app version sent, not asked about yet and itself not an answer to that question; null: none */
    static Entry worksNow(String kept, String tid, String version, int seconds, boolean closedByPlayer, Collection<String> asked) {
        if (tid == null || tid.isEmpty() || seconds < RAN_SECONDS || !closedByPlayer) return null;
        for (Entry e : parse(kept))
            if (tid.equalsIgnoreCase(e.tid) && PROBLEMS.contains(e.category) && !FOLLOW_UP.equals(e.extra) && !asked.contains(e.n) && older(e.version, version)) return e;
        return null;
    }

    /** That report and this phone's other ones of the same game and kind from an older app: one answer is for all of them, so none is asked about again */
    static List<String> same(String kept, Entry about, String version) {
        List<String> out = new ArrayList<>();
        for (Entry e : parse(kept))
            if (about.tid.equalsIgnoreCase(e.tid) && about.category.equals(e.category) && about.extra.equals(e.extra) && older(e.version, version)) out.add(e.n);
        return out;
    }

    /** Version a before b, by their numbers; "": from before 1.8.0, older than any app that asks */
    static boolean older(String a, String b) {
        if (a.isEmpty()) return true;
        String[] x = a.split("\\."), y = b.replaceAll("[^0-9.].*", "").split("\\.");
        for (int i = 0; i < Math.max(x.length, y.length); i++) {
            int p = number(x, i), q = number(y, i);
            if (p != q) return p < q;
        }
        return false;
    }
    private static int number(String[] v, int i) { try { return i < v.length ? Integer.parseInt(v[i]) : 0; } catch (NumberFormatException e) { return 0; } }

    /** What the player told then, with the game's name for the {} */
    static String told(Entry e) {
        if (SOUND.equals(e.extra)) return "You told us before that the sound of {} was wrong. Does it work now?";
        switch (e.category) {
            case "build": return "You told us before that {} did not finish preparing. Now it is prepared and it ran. Does it work now?";
            case "graphics": return "You told us before that {} looked wrong. Does it work now?";
            case "performance": return "You told us before that {} ran slowly. Does it work now?";
            default: return "You told us before that {} closed or did not open. Does it work now?";
        }
    }

    static final String[] ANSWERS = {"fixed", "better", "same"}, ANSWER_WORDS = {"Yes", "Better, but not completely", "Still the same"};

    /** The answer's report is one of a game that works, or of the same kind of problem as the first */
    static Feedback.Kind kind(Entry e, String answer) {
        if ("fixed".equals(answer)) return Feedback.Kind.WORKS;
        if (SOUND.equals(e.extra)) return Feedback.Kind.SOUND;
        Feedback.Kind k = Feedback.Kind.of(e.category);
        return k == null ? Feedback.Kind.CRASH : k;
    }

    // ---- The developer's window (FollowUp) ----

    static final String QUESTION = "question", REPORT = "report", NEWS = "news";

    /** What the Worker's ask is: the answer to the player's own question, something asked about a report, or news that need no answer (its kind, else the category kept) */
    static String kindOf(String kind, String category) {
        if (QUESTION.equals(kind) || QUESTION.equals(category)) return QUESTION;
        return NEWS.equals(kind) ? NEWS : REPORT;
    }
    /** News never show for a report that said the game works */
    static boolean shows(String kind, String category) { return !NEWS.equals(kind) || !"works".equals(category); }

    /** Whether the developer's words ask something (a question mark outside a link) */
    static boolean asks(String text) { return text != null && text.replaceAll("https?://\\S+", "").indexOf('?') >= 0; }

    /** The window's title, the line over the developer's words and the notification's title, each with the report's number for the {} */
    static String title(String kind, String text) {
        return QUESTION.equals(kind) ? "Answer from the developer" : NEWS.equals(kind) ? "News about your report" : asks(text) ? "We need more information" : "The developer wrote to you";
    }
    static String heading(String kind, String text) {
        return QUESTION.equals(kind) ? "The developer answered your question #{}:" : NEWS.equals(kind) ? "The developer has news about your report #{}:"
                : asks(text) ? "The developer has a question about your report #{}:" : "The developer wrote about your report #{}:";
    }
    static String notice(String kind, String text) {
        String h = heading(kind, text);
        return h.substring(0, h.length() - 1);
    }

    /** What Still happens puts before the player's words: the app version it happens with, so the developer sees whether it already has the fix */
    static String still(String version, String text) {
        return ("Sigue pasando / Still happens (3decker-NX " + version + ")\n\n" + (text == null ? "" : text.trim())).trim().replaceAll("\\s+$", "");
    }

    /** The low ratings' reasons, in the order they are sent (low_reasons: sound, heat) */
    static final String[] REASONS = {"sound", "heat", "slow", "picture", "closes", "other"},
            REASON_WORDS = {"The sound", "The phone gets hot", "It runs slowly", "The picture", "It closes", "Something else"};
    /** A game that "works" with this many stars or fewer: what was wrong is asked */
    static final int LOW = 3;

    static String reasons(boolean[] on) {
        StringBuilder s = new StringBuilder();
        for (int i = 0; i < REASONS.length; i++) if (on[i]) s.append(s.length() > 0 ? ", " : "").append(REASONS[i]);
        return s.toString().toLowerCase(Locale.ROOT);
    }
}
