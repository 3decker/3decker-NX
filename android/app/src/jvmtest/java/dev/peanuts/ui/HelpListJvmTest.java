// 3DECKER-NX: HelpList on the JVM (peanuts/tests/test_help_list.py); args: help_words.tsv, the i18n folder; prints "ok <n>" or throws every failure at once
package dev.peanuts.ui;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

public final class HelpListJvmTest {
    private static int n;
    private static final StringBuilder bad = new StringBuilder();
    private static void ok(boolean x, String what) { n++; if (!x) bad.append('\n').append(what); }

    private static Map<String, String> words;
    private static String read(Path p) throws Exception { return new String(Files.readAllBytes(p), StandardCharsets.UTF_8); }

    private static String got(HelpList.Index ix, String q) {
        StringBuilder b = new StringBuilder();
        for (HelpList.Entry e : HelpList.find(ix, q)) b.append(b.length() > 0 ? " " : "").append(e.id);
        return b.toString();
    }

    /** Every question reaches its entry among the three shown; "=" before the id: as the first */
    private static void asks(String lang, HelpList.Index ix, String... pairs) {
        for (int i = 0; i < pairs.length; i += 2) {
            String id = pairs[i + 1], g = got(ix, pairs[i]);
            boolean first = id.startsWith("=");
            if (first) id = id.substring(1);
            ok(id.isEmpty() ? g.isEmpty() : first ? g.equals(id) || g.startsWith(id + " ") : (" " + g + " ").contains(" " + id + " "), lang + " \"" + pairs[i] + "\": want " + (id.isEmpty() ? "nothing" : id) + ", got [" + g + "]");
        }
    }

    public static void main(String[] a) throws Exception {
        words = HelpList.words(read(Paths.get(a[0])));
        Set<String> ids = new HashSet<>(), questions = new HashSet<>();
        Set<String> rows = new HashSet<>();
        for (SettingsSections.Section s : SettingsSections.ALL) for (SettingsSections.Group g : s.groups) for (SettingsSections.Row r : g.rows) rows.add(r.title);
        for (HelpList.Entry e : HelpList.ALL) {
            ok(ids.add(e.id), "twice: " + e.id);
            ok(questions.add(e.question), "question twice: " + e.question);
            ok(words.containsKey(e.id), "no words: " + e.id);
            if (e.area == null) { ok(e.row == null || rows.contains(e.row), e.id + ": Settings has no row \"" + e.row + "\""); continue; }
            ok(GameAreas.area(e.area) != null, e.id + ": a game's page has no area " + e.area);
            if (e.row != null) ok(GameAreas.place(e.row, null, null).order < 1000 && GameAreas.place(e.row, null, null).area.equals(e.area), e.id + ": " + e.area + " has no row \"" + e.row + "\"");
        }
        for (String id : words.keySet()) ok(ids.contains(id), "words of no entry: " + id);
        for (String id : HelpList.FIRST) ok(ids.contains(id), "first shown: " + id);

        Map<String, HelpList.Index> ix = new HashMap<>();
        ix.put("en", new HelpList.Index(words, s -> s));
        for (String l : a[2].split(",")) {
            Map<String, String> t = new HashMap<>();
            for (String line : read(Paths.get(a[1], l + ".tsv")).split("\r?\n")) { int k = line.indexOf('\t'); if (k > 0) t.put(line.substring(0, k), line.substring(k + 1)); }
            for (HelpList.Entry e : HelpList.ALL) for (String s : new String[] {e.question, e.answer}) ok(t.containsKey(s), l + ": not translated: " + s);
            HelpList.Index x = new HelpList.Index(words, s -> t.getOrDefault(s, s));
            ix.put(l, x);
            for (HelpList.Entry e : HelpList.ALL) asks(l, x, t.getOrDefault(e.question, e.question), e.id);   // its own question finds each one, in every language
        }
        for (HelpList.Entry e : HelpList.ALL) asks("en", ix.get("en"), e.question, e.id);

        // as players write: short, with slips, no accents, another word
        asks("en", ix.get("en"), "driver", "driver", "how do i instal a drivr", "installdriver", "backup save", "=backup", "bakcup", "backup", "game crashes", "=crash", "black scren", "=black",
                "lag", "slow", "low fps", "slow", "controler not working", "controller", "cheats", "=cheats", "ammibo", "=amiibo", "overheating", "=hot", "change languge of the app", "=applanguage", "prod.keys", "=keys",
                "firmwere", "=firmware", "add game", "=add", "where can i download games", "=where", "iphone", "=ios", "stuck at 45%", "=stuck", "tv", "=tv", "my save is gone", "=restore", "how long does building take", "prepare", "60 fps", "=fps");
        asks("es", ix.get("es"), "como agrego juegos", "=add", "juego se cierra", "=crash", "pantalla negra", "=black", "va lento", "slow", "va muy lento el juego", "=slow", "se calienta mucho", "=hot", "donde descargo juegos", "=where", "copiar partida", "backup",
                "perdi mi partida", "=restore", "cambiar idioma", "applanguage", "mando no funciona", "controller", "trucos", "=cheats", "camara lenta", "=slowmotion", "sin sonido", "=sound", "controlador gpu", "driver",
                "quitar barras negras", "=fill", "bateria", "=battery", "jugar en linea", "=online", "espacio", "space", "botones en pantalla", "touch", "reportar", "report", "como pongo mods", "=mods", "vercion incorrecta", "version");
        asks("pt", ix.get("pt"), "jogo fecha sozinho", "=crash", "tela preta", "=black", "como adicionar jogos", "=add", "celular esquenta", "=hot", "fazer backup do save", "=backup", "trapacas", "=cheats", "jogo lento", "=slow");
        asks("fr", ix.get("fr"), "ecran noir", "=black", "ajouter des jeux", "=add", "le jeu est lent", "=slow", "manette", "=controller", "changer la langue", "applanguage");
        asks("id", ix.get("id"), "layar hitam", "=black", "game lambat", "=slow", "tambah game", "=add", "hp panas", "=hot");
        asks("ko", ix.get("ko"), "검은 화면", "=black", "게임이 느려요", "slow", "치트", "=cheats", "컨트롤러 연결", "=controller");
        asks("th", ix.get("th"), "จอดำ", "=black", "เกมช้า", "slow", "เพิ่มเกม", "add");
        asks("ar", ix.get("ar"), "شاشة سوداء", "=black", "اللعبة بطيئة", "slow", "إضافة ألعاب", "=add");
        asks("en", ix.get("en"), "download roms", "=where", "game wont start", "crash", "how to use my ps5 controller", "=controller", "where are my saves stored", "=savesfolder", "game freezes at loading screen", "=black",
                "delete game", "=remove", "turn off notifications", "=smooth", "cant hear music", "=sound", "snapdragon 8 elite driver", "=driver", "mario maker 2", "=compatible", "nsz file", "=files", "co op with friend wifi", "=online");
        asks("es", ix.get("es"), "no me aparece el juego", "=missing", "el juego no abre", "crash", "cuanto tarda en preparar", "=prepare", "donde estan mis partidas", "savesfolder", "el juego va a saltos", "stutter", "como paso mis partidas de yuzu", "=import");
        // nothing it knows: it says so
        for (String l : ix.keySet()) asks(l, ix.get(l), "", "", "   ", "", "?", "", "weather tomorrow in paris", "", "pizza recipe", "", "zzzz qqqq", "", "quien gano el partido de futbol", "", "how do i", "", "bitcoin price", "", "ps2 games", "", "xbox 360", "", "sega saturn", "", "hola", "", "merci", "", "안녕하세요", "", "สวัสดี", "", "مرحبا", "");
        if (bad.length() > 0) throw new AssertionError(bad.toString());
        System.out.println("ok " + n);
    }
}
