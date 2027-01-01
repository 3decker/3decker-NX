// 3DECKER-NX: GameRowSearch on the JVM (peanuts/tests/test_settings_search.py); prints "ok <n>" or throws
package dev.peanuts.ui;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.TreeSet;
import java.util.function.UnaryOperator;

public final class GameRowSearchJvmTest {
    private static int n;

    private static void eq(Object want, Object got) {
        n++;
        if (!String.valueOf(want).equals(String.valueOf(got))) throw new AssertionError("\nwant: " + want + "\n got: " + got);
    }

    private static final Map<String, String> ES = new HashMap<>();
    static {
        ES.put("Processor cores", "N\u00facleos del procesador");
        ES.put("Advanced", "Avanzado");
        ES.put("Graphics", "Gr\u00e1ficos");
        ES.put("Speed", "Velocidad");
        ES.put("Frame rate cap", "L\u00edmite de FPS");
        ES.put(GameHelp.of("Rumble"), "Deja que este juego haga vibrar el control.");
    }

    private static List<String> find(UnaryOperator<String> lang, String q) {
        List<String> keys = new ArrayList<>(), titles = new ArrayList<>(), texts = new ArrayList<>();
        for (GameAreas.Area ar : GameAreas.ALL)
            for (String g : GameAreas.groups(ar.key))
                for (String t : new TreeSet<>(GameAreas.titles())) {
                    GameAreas.Place p = GameAreas.place(t, null, null);
                    if (!p.area.equals(ar.key) || !p.group.equals(g)) continue;
                    keys.add(t);
                    titles.add(lang.apply(t));
                    texts.add(GameRowSearch.text(t, ar.label, g, GameRowSearch.help(t), t.equals("Upscaler") ? "SGSR 1" : null, lang));
                }
        List<String> out = new ArrayList<>();
        for (int i : SettingsSearch.find(titles, texts, q)) out.add(keys.get(i));
        return out;
    }

    public static void main(String[] a) {
        UnaryOperator<String> en = s -> s, es = s -> ES.getOrDefault(s, s);
        // the first letters, with or without accents, in the app's language and in English
        for (String q : new String[] {"nucleos", "n\u00fac", "procesador", "processor", "use fast cores", "small cores"}) eq("Processor cores", find(es, q).get(0));
        eq("[Processor cores]", find(es, "nucleos"));
        eq("Processor cores", find(en, "proc").get(0));
        eq("Rumble", find(es, "vibrar").get(0));          // what it does, translated
        eq("[Upscaler]", find(en, "sgsr 1"));             // its value now
        eq("Frame rate cap", find(es, "limite").get(0));
        eq(true, find(es, "velocidad").contains("Frame rate cap"));   // its group
        eq(true, find(en, "graphics").contains("Resolution"));        // its area
        eq("[]", find(en, "nothing like this"));
        eq("[]", find(en, " "));
        // every row the page's table knows is found by its own name, first letters included
        for (String t : GameAreas.titles()) {
            eq(true, find(en, t).contains(t));
            eq(true, find(en, t.substring(0, Math.min(4, t.length())).trim()).contains(t));
        }
        // what a row does: the game page's words first, Settings' for a row only it explains
        eq(GameHelp.of("Upscaler"), GameRowSearch.help("Upscaler"));
        eq(GameHelp.of("CRT filter"), GameRowSearch.help("CRT filter"));   // 3DECKER-NX: the page has its own line for it now
        eq(SettingsHelp.of("Heat guard").text, GameRowSearch.help("Heat guard"));
        eq(null, GameRowSearch.help("No such row"));
        eq(null, GameRowSearch.help(null));
        // where it is
        eq("Gr\u00e1ficos, Velocidad", GameRowSearch.where("Frame rate cap", "Graphics", "Speed", es));
        eq("Avanzado", GameRowSearch.where("Processor cores", "Advanced", "Advanced", es));
        eq("Graphics", GameRowSearch.where("CRT filter", "Graphics", GameAreas.MORE, en));
        eq("Graphics", GameRowSearch.where("CRT filter", "Graphics", null, en));
        eq(null, GameRowSearch.where("Companion", "Companion", null, en));
        // hidden or unavailable rows stay out; a switch another option holds on stays in
        eq(Arrays.asList(true, true, true, true), Arrays.asList(GameRowSearch.offered(true, null, true), GameRowSearch.offered(true, false, true),
                GameRowSearch.offered(true, true, true), GameRowSearch.offered(true, true, false)));
        eq(Arrays.asList(false, false, false), Arrays.asList(GameRowSearch.offered(false, null, true), GameRowSearch.offered(false, true, true), GameRowSearch.offered(true, false, false)));
        System.out.println("ok " + n);
    }
}
