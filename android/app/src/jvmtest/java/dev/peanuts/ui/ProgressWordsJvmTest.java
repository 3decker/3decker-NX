package dev.peanuts.ui;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.HashMap;
import java.util.Map;

/** 3DECKER-NX: ProgressWords with the app's own tables (args: es.tsv, pt.tsv, id.tsv, ko.tsv, th.tsv, fr.tsv, ar.tsv, vi.tsv, ru.tsv), run by dm/tools/tests/test_android_usability.py: no English word may be left */
public final class ProgressWordsJvmTest {
    private static final String[] STEPS = {"Checking the game files", "Converting the game's code", "Finding the shaders", "Making shaders for this phone", "Finishing up"};
    private static final String[] TAILS = {": 1,203 of 1,890 files", ": 12,345 of 22,852", ": 7", ": 1,203 of 1,890 files, 45 % of a large file", ": 178,174 of 178,359 files, still reading slow files (7 min)", ": 45 % of a large file", ", 40 %",
            ", step 3 of 5", ": 5 of 9, step 4 of 5, still working (no news for 4 min).", ", step 4 of 5, still working (no news for 1 h 05 min).",
            ": 1,234 of 22,782, 21,548 left, about 35 min left, step 4 of 5.", ": 5 of 9, 4 left, under a minute left", ": 5 of 9, 4 left, about 2 h 05 min left"};

    public static void main(String[] a) throws Exception {
        for (String file : a) {
            Map<String, String> m = new HashMap<>();
            for (String l : Files.readAllLines(Path.of(file), StandardCharsets.UTF_8)) { int t = l.indexOf('\t'); if (t > 0 && !l.startsWith("#")) m.put(l.substring(0, t), l.substring(t + 1)); }
            java.util.function.UnaryOperator<String> known = text -> {
                String s = text;
                String e = m.get(s);
                if (e != null || !s.matches(".*\\d.*")) return e;
                java.util.List<String> n = new java.util.ArrayList<>();
                java.util.regex.Matcher x = java.util.regex.Pattern.compile("\\d+").matcher(s = s.replaceAll("(\\d),(\\d)", "$1$2"));
                while (x.find()) n.add(x.group());
                e = m.get(s.replaceAll("\\d+", "{}"));
                for (String v : n) if (e != null) e = e.replaceFirst("\\{\\}", v);
                return e;
            };
            boolean indonesian = file.endsWith("id.tsv");   // "file" is the Indonesian word too, and "of" is "dari" there
            boolean korean = file.endsWith("ko.tsv");   // "of" is "/" there
            boolean thai = file.endsWith("th.tsv");   // "of" is "จาก" there
            boolean french = file.endsWith("fr.tsv");   // "of" is "sur" there
            boolean arabic = file.endsWith("ar.tsv");   // "of" is "من" there
            boolean vietnamese = file.endsWith("vi.tsv");   // "of" is "trên" there
            boolean russian = file.endsWith("ru.tsv");   // "of" is "из" there
            String english = "(?s).*\\b(of|step|" + (indonesian ? "files" : "files?") + "|large|still|reading|slow|working|news|for|the|left|about|under)\\b.*";
            for (String s : STEPS) for (String t : TAILS) {
                String e = ProgressWords.text(s + t, known);
                if (e == null) throw new AssertionError("not translated: " + s + t);
                if (e.matches(english) || !e.startsWith(m.get(s))) throw new AssertionError("English left: " + e);
                for (String num : t.replace(",", "").split("[^0-9]+")) if (!e.replace(",", "").contains(num)) throw new AssertionError("a number lost: " + e);
            }
            for (String s : new String[] {"37 %, 21,548 shaders left, about 35 min left, 70 kept from before", "37 %, 21,548 shaders to make", "37 %, 1,000 of 21,548 shaders", "37 %, shaders are up to date"}) {
                String e = ProgressWords.text(s, known);
                if (e == null || !e.startsWith("37 %, ") || e.matches(".*\\b(left|kept|of|to|are|up)\\b.*")) throw new AssertionError(s + ": " + e);
            }
            // not such a line, or a step the table does not know: left to the other rules
            for (String s : new String[] {"Mario waits.", "Some new step: 3 of 4", "Finding the shaders", "40 %"}) if (ProgressWords.text(s, known) != null) throw new AssertionError(s);
            if (!ProgressWords.text("making shaders for this phone: 3 of 4", known).matches(korean ? ".*3 / 4" : russian ? ".*3 из 4" : vietnamese ? ".*3 trên 4" : arabic ? ".*3 من 4" : thai ? ".*3 จาก 4" : french ? "[a-z].*3 sur 4" : indonesian ? "[a-z].*3 dari 4" : "[a-z].*3 de 4")) throw new AssertionError("lower case");
        }
        System.out.println("ok");
    }
}
