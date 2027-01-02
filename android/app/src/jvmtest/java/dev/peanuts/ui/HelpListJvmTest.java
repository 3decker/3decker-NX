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
                "lag", "slow", "low fps", "slow", "controler not working", "controller", "cheats", "=cheats", "ammibo", "=amiibo", "overheating", "=hot", "change languge of the app", "applanguage", "prod.keys", "=keys",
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
        asks("es", ix.get("es"), "como borro un juego", "=remove", "como elimino un juego", "=remove", "nextendo", "=online", "guardar estado", "=savestates");
        asks("pt", ix.get("pt"), "como apago um jogo", "=remove", "como excluo um jogo", "=remove");
        asks("en", ix.get("en"), "save states", "=savestates", "nextendo", "=online");
        // everyday writing: one word, slips, no accents
        asks("es", ix.get("es"), "mi juego no corre", "=compatible", "va lento", "=slow", "falla", "crash", "k hago si se traba", "crash", "se me cierra solo", "=crash", "no carga", "=black", "pantalla en negro con sonido", "=black", "como le bajo los graficos", "=slow",
                "no me lee el control", "=controller", "no vibra", "=rumble", "no detecta mi mando", "=controller", "no detecta mi juego", "=missing", "se oye entrecortado", "=sound", "donde pongo las keys", "=keys", "como instalo dlc", "=updates", "mi cel es de 4 ram", "memory", "sirve para mi cel", "=phone",
                "pasar mi partida a otro cel", "uninstall", "se borro mi avance", "=restore", "jugar con amigos", "=online", "trucos de dinero", "=cheats", "poner en espanol", "gamelanguage", "descargar driver", "=installdriver", "se ve borroso", "=sharper",
                "amibo", "=amiibo", "jugar en la tele", "=tv", "botones muy chicos", "=touch", "quitar los numeros de la pantalla", "=overlay", "bateria se acaba rapido", "=battery", "como se usa esto", "=start", "hablar con ustedes", "=askdev");
        asks("en", ix.get("en"), "game keeps crashing", "=crash", "why so laggy", "=slow", "runs slow", "=slow", "fails", "crash", "how 2 add games", "=add", "need keys", "=keys", "wher do i put firmware", "=firmware", "controller wont connect", "=controller", "my controller is not detected", "=controller", "game not detected", "=missing", "how to get 60fps", "=fps",
                "lower graphics", "=slow", "blurry", "=sharper", "overheats", "=hot", "battery dies fast", "=battery", "buttons too small", "=touch", "transfer saves from pc", "import", "lost progress", "=restore", "multiplayer", "=online",
                "how to update", "appupdate", "sound stutters", "sound", "game in japanese", "=gamelanguage", "textures missing", "=picture", "contact dev", "=askdev", "volume", "=sound");
        if (ix.containsKey("vi")) asks("vi", ix.get("vi"), "màn hình đen", "=black", "man hinh den", "=black", "game bị chậm", "slow", "thêm game", "add", "máy nóng quá", "=hot", "tay cầm", "=controller", "báo lỗi", "=report", "thời tiết hôm nay", "", "xin chào", "");
        if (ix.containsKey("ru")) asks("ru", ix.get("ru"), "чёрный экран", "=black", "игра тормозит", "=slow", "телефон греется", "=hot", "геймпад", "=controller", "пропало сохранение", "=restore", "игра вылетает", "=crash", "читы", "=cheats", "погода завтра", "", "привет", "");
        // no answer, and what is near is only named as near; with nothing near, nothing
        for (String[] x : new String[][] {{"phone restarted while building", "stuck"}, {"graficos raros", "picture"}, {"i love this app", ""}, {"pizza recipe", ""}, {"ps2 games", ""}, {"password", ""}}) {
            StringBuilder b = new StringBuilder(" ");
            for (HelpList.Entry e : HelpList.near(ix.get("es"), x[0])) b.append(e.id).append(' ');
            ok(x[1].isEmpty() ? b.length() == 1 : b.indexOf(" " + x[1] + " ") >= 0, "near \"" + x[0] + "\": got" + b);
            ok(HelpList.find(ix.get("es"), x[0]).isEmpty(), "answered: " + x[0]);
        }
        // nothing it knows: it says so
        for (String l : ix.keySet()) asks(l, ix.get(l), "", "", "   ", "", "?", "", "weather tomorrow in paris", "", "pizza recipe", "", "zzzz qqqq", "", "quien gano el partido de futbol", "", "how do i", "", "bitcoin price", "", "ps2 games", "", "xbox 360", "", "sega saturn", "", "hola", "", "hello", "", "cuanto cuesta", "", "how much does it cost", "", "quanto custa", "", "i love this app", "", "me gusta la app", "", "password", "", "keyboard and mouse", "", "merci", "", "안녕하세요", "", "สวัสดี", "", "مرحبا", "");
        if (bad.length() > 0) throw new AssertionError(bad.toString());
        System.out.println("ok " + n);
    }
}
