package dev.peanuts.ui;

import java.nio.file.Files;
import java.nio.file.Paths;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.regex.Pattern;

/** 3DECKER-NX: a table's {} rows and whole English sentences, run by peanuts/tests/test_i18n_sentences.py: args = the history's English texts, the games' names, then each language's table */
public final class LangTextJvmTest {
    private static final Pattern ENGLISH = Pattern.compile("(?:(?<![\\p{L}])[a-z][a-z']+[,.;:]? ){3}[a-z][a-z']+");

    public static void main(String[] a) throws Exception {
        List<String> history = Files.readAllLines(Paths.get(a[0])), names = Files.readAllLines(Paths.get(a[1]));
        for (String n : names) if (Lang.prose(n)) throw new AssertionError("a game's name taken for a sentence: " + n);
        int bad = 0;
        StringBuilder first = new StringBuilder();
        for (int i = 2; i < a.length; i++) {
            Map<String, String> m = table(a[i]);
            for (String h : history) for (String line : Lang.unescape(h).split("\n")) {
                String e = m.containsKey(line) ? null : Lang.pattern(line, m);
                if (e != null && ENGLISH.matcher(e).find() && bad++ < 5) first.append("\n").append(a[i]).append(": ").append(e);
            }
            String said = "Preparing the shaders should no longer close the game with Turnip drivers";
            if (Lang.text(said, m) != null) throw new AssertionError(a[i] + ": " + Lang.text(said, m));
            // Quick update's question (Library.askAppUpdate), whole, with and without its time: no line stays in English
            String keeps = "This does not change the game's version. To add a newer game update, tap Import again on the game's page: it needs your original game file (NSP or XCI) and the update file, both in your folders.";
            for (String time : new String[] {"", "\nHere it takes about 3 to 6 min."}) {
                String q = Lang.text("An app update changed how Pikmin 4 is built. Update makes only what changed and keeps the rest of your build." + time
                        + "\nYour game files and saves stay as they are.\n" + keeps, m);
                if (q == null || !q.contains("Pikmin 4") || !q.endsWith("\n" + m.get(keeps)) || q.contains("Here it") || q.contains("Your game") || q.contains("An app update"))
                    throw new AssertionError(a[i] + ": " + q);
            }
            for (String n : names) {   // a name fits as before
                String e = Lang.text("Preparing " + n, m);
                if (e == null || !e.contains(n)) throw new AssertionError(a[i] + ": Preparing " + n + ": " + e);
            }
        }
        if (bad > 0) throw new AssertionError(bad + " sentences half translated:" + first);
        Map<String, String> m = new HashMap<>();
        m.put("On {}", "Sur {}"); m.put("{} is ready.", "{} est prêt."); m.put("Not installed: {}", "Pas installé : {}"); m.put("{} Nothing was changed.", "{} Rien n'a changé.");
        m.put("Folder: {}\nThe one before ({}) is kept.", "Dossier : {}\nCelui d'avant ({}) est conservé."); m.put("Folder", "Dossier");
        eq(Lang.text("On some phones, importing stopped at once", m), null);
        eq(Lang.text("On Mario Kart 8 Deluxe", m), "Sur Mario Kart 8 Deluxe");
        eq(Lang.text("The file that was picked is ready.", m), null);
        eq(Lang.text("Milk inside a bag of milk and Milk outside a bag of milk is ready.", m), "Milk inside a bag of milk and Milk outside a bag of milk est prêt.");
        // a reason or a sentence of its own stays in English beside the translated one
        eq(Lang.text("Not installed: the connection was closed by the other side", m), "Pas installé : the connection was closed by the other side");
        eq(Lang.text("The file could not be read. Nothing was changed.", m), "The file could not be read. Rien n'a changé.");
        eq(Lang.text("Folder: /a\nThe one before (/b) is kept.", m), "Dossier : /a\nCelui d'avant (/b) est conservé.");
        eq(Lang.text("On Zelda\nmore", m), "Sur Zelda\nmore");
        System.out.println("ok");
    }

    private static Map<String, String> table(String file) throws Exception {
        Map<String, String> m = new HashMap<>();
        for (String l : Files.readAllLines(Paths.get(file))) {
            int tab = l.indexOf('\t');
            if (!l.startsWith("#") && tab > 0 && tab < l.length() - 1) m.put(Lang.unescape(l.substring(0, tab)), Lang.unescape(l.substring(tab + 1)));
        }
        return m;
    }

    private static void eq(String is, String want) { if (want == null ? is != null : !want.equals(is)) throw new AssertionError("\"" + is + "\" instead of \"" + want + "\""); }
}
