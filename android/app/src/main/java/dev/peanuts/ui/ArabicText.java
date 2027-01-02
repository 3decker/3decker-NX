package dev.peanuts.ui;

import java.util.HashMap;
import java.util.Map;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * 3DECKER-NX: Arabic sentences with other things in them, in one place (Lang calls it; the table itself has no direction characters). A game's name, a version, a
 * size or a path put into an Arabic sentence is wrapped in an isolate, so its words and signs keep their order and do not mix with the sentence's. A number takes
 * the form of the word after it (one, two, 3 to 10, 11 and more: the table only has a row for one and a row for many). And fold() makes the spellings people type
 * the same for a search. No Android classes (JVM test).
 */
public final class ArabicText {
    private ArabicText() {}

    static final char LRI = 0x2066, PDI = 0x2069, RLM = 0x200F;

    /** It has an Arabic letter */
    public static boolean has(CharSequence s) {
        if (s == null) return false;
        for (int i = 0, n = s.length(); i < n; i++) if (letter(s.charAt(i))) return true;
        return false;
    }

    private static boolean letter(char c) {
        return (c >= 0x0620 && c <= 0x064A) || (c >= 0x066E && c <= 0x06D3) || (c >= 0x0750 && c <= 0x077F) || (c >= 0xFB50 && c <= 0xFDFB) || (c >= 0xFE70 && c <= 0xFEFC);
    }

    /** A plain number needs no isolate, and counts() reads it */
    private static final Pattern NUMBER = Pattern.compile("\\d[\\d.,:]*%?");

    /** A value inside an Arabic sentence: left to right on its own. One with Arabic letters, a plain number, or one already wrapped stays as it is */
    static String isolate(String s) {
        if (s == null || s.isEmpty() || has(s) || s.indexOf(LRI) >= 0 || NUMBER.matcher(s).matches()) return s;
        boolean any = false;
        for (int i = 0; i < s.length() && !any; i++) any = Character.isLetterOrDigit(s.charAt(i));
        return any ? LRI + s + PDI : s;
    }

    // ---- Numbers with their units, versions, dates

    private static final String NUM = "[+\\-\u2212]?\\d(?:[\\d.,:]*\\d)?";
    private static final String UNIT = "(?:h|min|ms|m|sec|s|d|fps|FPS|[kMG]?Hz|[KMGT]i?B|kB|B|dB|m?Wh?|m?Ah|m?V|\u00B0[CF]?|%|\u00D7|x|px|dp|bits?)(?:/s|/h)?(?![A-Za-z])";
    private static final String SEVERAL = NUM + "(?: ?[/\u2013\u00D7-] ?" + NUM + ")*";   // "9.1/10.9", "4-8"
    /** "3 h 19 min", "8.9/10.9 GB", "61 %"; a date, a version or a size of numbers and signs ("2026-12-28", "2.0.4-dev", "1920x1080"); a number with its sign */
    private static final Pattern MEASURE = Pattern.compile("(?<![\\p{L}\\d.,:_/+\\-])(?:" + SEVERAL + " ?" + UNIT + "(?: " + SEVERAL + " ?" + UNIT + ")*"
            + "|\\d[\\w.]*(?:-[\\w.]*\\w){2,}|\\d[\\d.]*[-+](?=[\\d.]*[A-Za-z])[\\w.]*\\w|\\d+\u00D7\\d+(?:\u00D7\\d+)*|\\d[\\d.,]* / \\d[\\d.,]*|[+\\-\u2212]\\d[\\d.,]*)(?![\\p{L}\\d])");

    /**
     * Where a sentence with Arabic letters has a number whose unit or signs would leave its place: {start, end} pairs. The space between a number and a Latin unit takes
     * the sentence's direction, so "3 h 19 min" was read "h 19 min 3". One already isolated, or in the middle of Latin words ("Turnip 27 MB"), keeps its order by itself
     */
    static int[] measures(CharSequence s) {
        if (!has(s)) return NONE;
        boolean digit = false, dot = false;
        for (int i = 0, n = s.length(); i < n; i++) {
            char c = s.charAt(i), next = i + 1 < n ? s.charAt(i + 1) : ' ';
            digit |= c >= '0' && c <= '9';
            dot |= c == '.' && (next >= '0' && next <= '9' || next >= 'A' && next <= 'Z' || next >= 'a' && next <= 'z');
        }
        int[] out = digit ? found(MEASURE, s, NONE) : NONE;
        if (!dot) return out;
        int numbers = out.length;
        out = found(EXTENSION, s, out);
        if (numbers > 0 && out.length > numbers) {   // both kinds: in the order of the text
            Integer[] at = new Integer[out.length / 2];
            for (int i = 0; i < at.length; i++) at[i] = i * 2;
            int[] all = out;
            java.util.Arrays.sort(at, (a, b) -> Integer.compare(all[a], all[b]));
            out = new int[all.length];
            for (int i = 0; i < at.length; i++) { out[i * 2] = all[at[i]]; out[i * 2 + 1] = all[at[i] + 1]; }
        }
        return out;
    }

    private static int[] found(Pattern p, CharSequence s, int[] out) {
        Matcher m = p.matcher(s);
        while (m.find()) {
            if (!loose(s, m.start())) continue;
            out = java.util.Arrays.copyOf(out, out.length + 2);
            out[out.length - 2] = m.start(); out[out.length - 1] = m.end();
        }
        return out;
    }

    private static final String EXT = "\\.(?=\\d{0,2}[A-Za-z])[A-Za-z0-9]{1,8}(?![A-Za-z0-9_])";
    /**
     * A file's extension on its own, or some in a row (".nup", ".nsp/.xci"): its dot took the sentence's direction and was read after it ("nup."). One letter of the sentence may be
     * joined to it (and, in, by, for, as: "\u0648.cci"); the end of a file's name or a path is not one, so a name keeps its characters
     */
    private static final Pattern EXTENSION = Pattern.compile("(?:(?<=^[\u0648\u0641\u0628\u0644\u0643])|(?<=[\\s(\u060C\u00AB][\u0648\u0641\u0628\u0644\u0643])|(?<![\u2069\\p{L}\\p{M}\\d.,:_/\\\\)\\]*-]))" + EXT + "(?:(?:/|, ?)" + EXT + ")*", Pattern.MULTILINE);

    /** The text without the direction characters put in here: for everything that leaves the screen (the clipboard, a shared text, a file's name) */
    public static String plain(String s) {
        if (s == null || s.indexOf(LRI) < 0 && s.indexOf(PDI) < 0 && s.indexOf(RLM) < 0) return s;
        StringBuilder b = new StringBuilder(s.length());
        for (int i = 0; i < s.length(); i++) { char c = s.charAt(i); if (c != LRI && c != PDI && c != RLM) b.append(c); }
        return b.toString();
    }
    private static final int[] NONE = {};

    /** Nothing before this place holds what comes next from left to right: no isolate around it, no Latin word before it in its part of the line */
    private static boolean loose(CharSequence s, int at) {
        int depth = 0;
        for (int i = 0; i < at; i++) if (s.charAt(i) == LRI) depth++; else if (s.charAt(i) == PDI && depth > 0) depth--;
        if (depth > 0) return false;
        for (int i = at - 1; i >= 0; i--) {
            char c = s.charAt(i);
            if (c == PDI || c == RLM || c == '\n' || c == '\u00B7' || c == '\u060C' || letter(c)) return true;
            if (Character.isLetter(c)) return false;
        }
        return true;
    }

    /** The sentence with each measures() isolated; the same text when there is none */
    static String measured(String s) {
        int[] at = measures(s);
        if (at.length == 0) return s;
        StringBuilder b = new StringBuilder(s);
        for (int i = at.length - 2; i >= 0; i -= 2) b.insert(at[i + 1], PDI).insert(at[i], LRI);
        return b.toString();
    }

    /** isolate for each line of a text drawn by hand from the right */
    static String lines(String s) {
        String[] l = s.split("\n", -1);
        for (int i = 0; i < l.length; i++) l[i] = measured(isolate(l[i]));
        return String.join("\n", l);
    }

    /** A sentence of the table that starts with a Latin word: a mark before it says it is read from the right, for the places that go by the first letter (notifications) */
    static String lead(String s) {
        if (!has(s)) return s;
        String[] lines = s.split("\n", -1);
        for (int i = 0; i < lines.length; i++) if (has(lines[i]) && latinFirst(lines[i])) lines[i] = RLM + lines[i];
        return String.join("\n", lines);
    }

    private static boolean latinFirst(String s) {
        for (int i = 0; i < s.length(); i++) if (Character.isLetter(s.charAt(i))) return !letter(s.charAt(i));
        return false;
    }

    // ---- Numbers and the word after them

    /** A counted word: one, two (subject), two (after a preposition or as an object), 3 to 10, 11 to 99, and whether it is feminine */
    private static final String[][] NOUNS = {
        {"لعبة", "لعبتان", "لعبتين", "ألعاب", "لعبة", "f"}, {"ملف", "ملفان", "ملفين", "ملفات", "ملفًا", ""}, {"دقيقة", "دقيقتان", "دقيقتين", "دقائق", "دقيقة", "f"},
        {"ساعة", "ساعتان", "ساعتين", "ساعات", "ساعة", "f"}, {"ثانية", "ثانيتان", "ثانيتين", "ثوانٍ", "ثانية", "f"}, {"يوم", "يومان", "يومين", "أيام", "يومًا", ""},
        {"أسبوع", "أسبوعان", "أسبوعين", "أسابيع", "أسبوعًا", ""}, {"شهر", "شهران", "شهرين", "أشهر", "شهرًا", ""}, {"لاعب", "لاعبان", "لاعبين", "لاعبين", "لاعبًا", ""},
        {"إطار", "إطاران", "إطارين", "إطارات", "إطارًا", ""}, {"مرة", "مرتان", "مرتين", "مرات", "مرة", "f"}, {"جهاز", "جهازان", "جهازين", "أجهزة", "جهازًا", ""},
        {"مفتاح", "مفتاحان", "مفتاحين", "مفاتيح", "مفتاحًا", ""}, {"تعديل", "تعديلان", "تعديلين", "تعديلات", "تعديلًا", ""}, {"صورة", "صورتان", "صورتين", "صور", "صورة", "f"},
        {"تجهيز", "تجهيزان", "تجهيزين", "تجهيزات", "تجهيزًا", ""}, {"حرف", "حرفان", "حرفين", "أحرف", "حرفًا", ""}, {"نجمة", "نجمتان", "نجمتين", "نجوم", "نجمة", "f"},
        {"مستخدم", "مستخدمان", "مستخدمين", "مستخدمين", "مستخدمًا", ""}, {"محور", "محوران", "محورين", "محاور", "محورًا", ""}, {"نسخة", "نسختان", "نسختين", "نسخ", "نسخة", "f"},
        {"خطوة", "خطوتان", "خطوتين", "خطوات", "خطوة", "f"}, {"سطر", "سطران", "سطرين", "أسطر", "سطرًا", ""}, {"غرفة", "غرفتان", "غرفتين", "غرف", "غرفة", "f"},
        {"مجلد", "مجلدان", "مجلدين", "مجلدات", "مجلدًا", ""}, {"مظلل", "مظللان", "مظللين", "مظللات", "مظللًا", ""}, {"عنصر", "عنصران", "عنصرين", "عناصر", "عنصرًا", ""},
        {"انخفاض", "انخفاضان", "انخفاضين", "انخفاضات", "انخفاضًا", ""}, {"تقطع", "تقطعان", "تقطعين", "تقطعات", "تقطعًا", ""},
    };
    private static final Map<String, String[]> FORMS = new HashMap<>();
    private static final Pattern COUNTED;
    static {
        StringBuilder all = new StringBuilder();
        for (String[] n : NOUNS) for (int i = 0; i < 5; i++) if (FORMS.putIfAbsent(n[i], n) == null) all.append(all.length() > 0 ? "|" : "").append(n[i]);
        FORMS.put("ثوان", FORMS.get("ثانية"));
        // the number: whole, not part of a version, a range or a time, and not a Latin name's ("Switch 2"); the word: whole; then what follows it, if anything
        COUNTED = Pattern.compile("(^|[^\\d.,:/\\-\\u2013\\u2069])(\\d{1,3}(?:,\\d{3})+|\\d+) (" + all + "|ثوان)(?![\\u0621-\\u0652])");
    }
    private static final Pattern LATIN_BEFORE = Pattern.compile("[A-Za-z][\\w.'-]* ?$");
    /** The word before the number, when it makes the word after it an object ("before two days") */
    private static final Pattern OBLIQUE = Pattern.compile("(?:^|[^\\u0621-\\u0652])[وف]?(?:من|في|على|إلى|خلال|بعد|قبل|منذ|كل|عن|حتى|لمدة|مدة|آخر|أول|نحو|حوالي|بين) $");
    /** After "two files" or "one file" nothing else that would have to agree with the number may come (an adjective): then the number and the row's word stay */
    private static final Pattern FREE = Pattern.compile("^(?:$|[^ ]|  | [^\\u0621-\\u064A]| (?:من|في|على|إلى|عن|بعد|قبل|منذ|لكل|مع|و\\S*|ب\\S{4,}|ل\\S{3,})(?: |$))");

    /** The counted words of a sentence in the form of their number, whichever form the table's row had: "1 لعبة", "2 لعبة", "5 لعبة", "11 ألعاب" */
    static String counts(String s) {
        if (s == null || !has(s)) return s;
        Matcher m = COUNTED.matcher(s);
        StringBuilder b = null;
        int from = 0;
        while (m.find()) {
            int at = m.start(2);
            if (LATIN_BEFORE.matcher(s.substring(0, at)).find()) continue;
            String digits = m.group(2).replace(",", ""), number = m.group(2), word = m.group(3);
            String[] n = FORMS.get(word);
            int last = Integer.parseInt(digits.substring(Math.max(0, digits.length() - 2)));
            boolean one = digits.equals("1"), two = digits.equals("2");
            String to;
            if (one || two) {
                if (!FREE.matcher(s.substring(m.end())).find()) continue;
                to = one ? n[0] + (n[5].isEmpty() ? " واحد" : " واحدة") : OBLIQUE.matcher(s.substring(0, at)).find() ? n[2] : n[1];
            } else to = number + " " + (last >= 3 && last <= 10 ? n[3] : last >= 11 ? n[4] : n[0]);
            if (b == null) b = new StringBuilder();
            b.append(s, from, at).append(to);
            from = m.end();
        }
        return b == null ? s : b.append(s, from, s.length()).toString();
    }

    // ---- Search

    /** The same letters for the same word: without vowel marks, the long line between letters and the direction characters, with one alef, one ya, one ha, and digits 0-9 */
    public static String fold(String s) {
        if (s == null) return null;
        StringBuilder b = null;
        for (int i = 0, n = s.length(); i < n; i++) {
            char c = s.charAt(i), to = same(c);
            if (to != c && b == null) b = new StringBuilder(n).append(s, 0, i);
            if (b != null && to != 0) b.append(to);
        }
        return b == null ? s : b.toString();
    }

    /** The letter a search takes c for; 0: none */
    private static char same(char c) {
        if (c == 'đ') return 'd';   // Vietnamese, which is often typed without its marks: taking accents away leaves this letter
        if (c < 0x0610) return c;
        if ((c >= 0x0610 && c <= 0x061A) || c == 0x061C || c == 0x0640 || (c >= 0x064B && c <= 0x065F) || c == 0x0670 || c == 0x200E || c == RLM || (c >= LRI && c <= PDI)) return 0;
        if (c == 0x0622 || c == 0x0623 || c == 0x0625 || c == 0x0671) return 0x0627;   // alef with a hamza, a madda or a wasla
        if (c == 0x0624) return 0x0648;   // waw with a hamza
        if (c == 0x0626 || c == 0x0649) return 0x064A;   // ya with a hamza, alef maqsura
        if (c == 0x0629) return 0x0647;   // ta marbuta
        if (c >= 0x0660 && c <= 0x0669) return (char) ('0' + c - 0x0660);
        if (c >= 0x06F0 && c <= 0x06F9) return (char) ('0' + c - 0x06F0);
        return c;
    }
}
