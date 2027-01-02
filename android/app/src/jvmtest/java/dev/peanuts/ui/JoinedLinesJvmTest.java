package dev.peanuts.ui;

import java.nio.file.Files;
import java.nio.file.Paths;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * 3DECKER-NX: lines the code makes from parts, looked up as the pages look them up (Lang.text): args = the lines (one per line), then each language's table. A line fails
 * when the table does not have it, or when a word of the English line in small letters is still there (peanuts/tests/test_controllers_text.py)
 */
public final class JoinedLinesJvmTest {
    private static final Pattern WORD = Pattern.compile("(?<![\\p{L}'’-])[A-Za-z][a-z]*(?:-[a-z]+)*[a-z](?![\\p{L}'’])"), MARK = Pattern.compile("[\\p{Cf}]");
    /** Words that are the same in a language, by its table's file name */
    private static final Map<String, Set<String>> SAME = new HashMap<>();
    static { SAME.put("es", set("stick", "sticks", "no")); SAME.put("fr", set("stick", "sticks", "zone", "triangle")); SAME.put("id", set("stick", "d-pad", "game", "trigger")); SAME.put("pt", set("a", "layout")); SAME.put("th", set("d-pad")); SAME.put("vi", set("d-pad", "game")); }
    private static Set<String> set(String... s) { return new HashSet<>(Arrays.asList(s)); }
    /** Names of controllers, consoles and buttons, as they are written on them: not English to translate */
    private static final Set<String> NAMES = set("wireless", "controller", "bitdo", "pro", "pad", "xbox", "playstation", "nintendo", "switch", "start", "select", "menu", "view", "options", "create", "home");

    private static Set<String> words(String s) {
        Set<String> w = new HashSet<>();
        for (Matcher x = WORD.matcher(s); x.find(); ) w.add(x.group().toLowerCase(java.util.Locale.ROOT));
        return w;
    }

    public static void main(String[] a) throws Exception {
        List<String> lines = Files.readAllLines(Paths.get(a[0])), bad = new ArrayList<>();
        for (int i = 1; i < a.length; i++) {
            String lang = Paths.get(a[i]).getFileName().toString().replace(".tsv", "");
            Map<String, String> m = new HashMap<>();
            for (String l : Files.readAllLines(Paths.get(a[i]))) {
                int tab = l.indexOf('\t');
                if (!l.startsWith("#") && tab > 0 && tab < l.length() - 1) m.put(Lang.unescape(l.substring(0, tab)), Lang.unescape(l.substring(tab + 1)));
            }
            for (String l : lines) {
                Set<String> left = words(l);
                left.removeAll(NAMES);
                left.removeAll(SAME.getOrDefault(lang, set()));
                if (left.isEmpty()) continue;   // names on the buttons, numbers
                String e = Lang.text(l, m);
                if (e == null) { bad.add(lang + ": no row: " + l); continue; }
                left.retainAll(words(MARK.matcher(e).replaceAll("")));
                if (!left.isEmpty()) bad.add(lang + ": " + left + " left in English: " + l + " -> " + e);
            }
        }
        if (!bad.isEmpty()) throw new AssertionError(bad.size() + " lines:\n" + String.join("\n", bad));
        System.out.println("ok " + lines.size());
    }
}
