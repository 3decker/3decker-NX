package dev.peanuts.ui;

import java.util.function.UnaryOperator;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * 3DECKER-NX: a preparation's progress line in the app's language: "Finding the shaders: 1,203 of 1,890 files, 45 % of a large file, step 3 of 5, still working (no news
 * for 4 min)". Its step is one of a few sentences with a row in the table, but the counts after it change all the time and no row can hold them: the step came out in
 * the language and the rest ("of 1,890 files", "step 3 of 5") in English, on the build card and its notification. Each tail is taken off, turned and put back.
 * known: a text's row (or a "{}" row), else null. No Android classes (JVM test).
 */
final class ProgressWords {
    private ProgressWords() {}

    private static final String N = "\\d[\\d.,\\u00A0\\u202F]*";
    private static final Pattern TAIL = Pattern.compile("(.+), (still working \\(no news for .+\\)|still reading slow files \\(\\d+ min\\)|step " + N + " of " + N + "|\\d{1,3} %( of a large file)?"
            + "|" + N + " left|under a minute left|about \\d+ (?:h \\d+ )?min left|" + N + " shaders left|" + N + " shaders to make|" + N + " of " + N + " shaders|shaders are up to date|" + N + " kept from before)", Pattern.DOTALL);
    private static final Pattern COUNT = Pattern.compile("(.+): (?:(" + N + ") of (" + N + ")( files?)?|(" + N + "|\\d{1,3} % of a large file))");
    private static final Pattern OF = Pattern.compile("(step )?(" + N + ") of (" + N + ")");
    private static final String LARGE = " of a large file";

    /** The line in the language, or null when it is no such line or its step has no row */
    static String text(String l, UnaryOperator<String> known) {
        if (l.startsWith("Step ")) return null;   // the notification's own line, "Step 4 of 5, 61 %": it has a row
        if (l.endsWith(".")) { String e = text(l.substring(0, l.length() - 1), known); return e == null ? null : e + "."; }
        Matcher t = TAIL.matcher(l);
        if (t.matches()) {
            String head = t.group(1).matches("\\d{1,3} %") ? t.group(1) : head(t.group(1), known), tail = tail(t.group(2), known);
            return head == null || tail == null ? null : head + ", " + tail;
        }
        Matcher c = COUNT.matcher(l);
        if (!c.matches()) return null;
        String head = head(c.group(1), known);
        if (head == null) return null;
        if (c.group(5) != null) { String e = tail(c.group(5), known); return e == null ? null : head + ": " + e; }
        String of = known.apply("of"), files = c.group(4) == null ? "" : known.apply(c.group(4).trim());
        return of == null || files == null ? null : head + ": " + c.group(2) + " " + of + " " + c.group(3) + (files.isEmpty() ? "" : " " + files);
    }

    private static String head(String l, UnaryOperator<String> known) {
        String e = text(l, known);
        if (e == null) e = known.apply(l);
        if (e == null && !l.isEmpty() && Character.isLowerCase(l.charAt(0))) {   // "Stopped at making shaders for this phone: 12 of 40"
            e = head(Character.toUpperCase(l.charAt(0)) + l.substring(1), known);
            if (e != null && !e.isEmpty()) e = Character.toLowerCase(e.charAt(0)) + e.substring(1);
        }
        return e;
    }

    private static String tail(String s, UnaryOperator<String> known) {
        if (s.endsWith(LARGE)) { String e = known.apply("of a large file"); return e == null ? null : s.substring(0, s.length() - LARGE.length()) + " " + e; }
        Matcher m = OF.matcher(s);
        if (m.matches()) {
            String step = m.group(1) == null ? "" : known.apply("step"), of = known.apply("of");
            return step == null || of == null ? null : (step.isEmpty() ? "" : step + " ") + m.group(2) + " " + of + " " + m.group(3);
        }
        return s.matches("[\\d.,\\u00A0\\u202F]+|\\d{1,3} %") ? s : known.apply(s);   // a number or a percentage stays
    }
}
