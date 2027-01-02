package dev.peanuts.ui;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Paths;
import java.text.Normalizer;
import java.time.LocalDate;
import java.util.Arrays;
import java.util.Locale;

/** 3DECKER-NX: Russian, run by peanuts/tests/test_i18n_ru.py (args: ru.tsv): the form of a counted word, its dates, and a search typed with е for ё */
public final class RussianJvmTest {
    public static void main(String[] a) throws Exception {
        String[][] files = {{"1", "файл"}, {"2", "файла"}, {"4", "файла"}, {"5", "файлов"}, {"0", "файлов"}, {"11", "файлов"}, {"12", "файлов"}, {"14", "файлов"}, {"21", "файл"},
            {"22", "файла"}, {"100", "файлов"}, {"101", "файл"}, {"111", "файлов"}, {"112", "файлов"}, {"1,203", "файла"}, {"1,211", "файлов"}, {"12,345", "файлов"}};
        for (String[] f : files) eq(Lang.fill("{} файлов", f[0]), f[0] + " " + f[1]);
        eq(Lang.fill("{} из {} файлов", 3, 21), "3 из 21 файла");
        eq(Lang.fill("{} из {} файлов", 3, 22), "3 из 22 файлов");
        eq(Lang.fill("до {} игроков", 1), "до 1 игрока");
        eq(Lang.fill("Подготовить {} игр?", 21), "Подготовить 21 игру?");
        eq(Lang.fill("Подготовить {} игр?", 3), "Подготовить 3 игры?");
        eq(Lang.fill("Осталось примерно {} часов {} минут", 21, 31), "Осталось примерно 21 час 31 минута");
        eq(Lang.fill("{} раз", 3), "3 раза");
        eq(Lang.fill("{} раз", 11), "11 раз");
        // A name that ends in a number, a version and a word of another form stay as they are
        eq(Lang.fill("{} игры", "Pikmin 4"), "Pikmin 4 игры");
        eq(Lang.fill("Версия {} файлов", "2.1.4"), "Версия 2.1.4 файлов");
        eq(RussianText.counts("Подготовить 1 игру?"), "Подготовить 1 игру?");
        eq(RussianText.counts("2 файлами"), "2 файлами");
        eq(Lang.fill("Удалить «{}»?", "2 игра"), "Удалить «2 игра»?");   // a name a player typed
        eq(RussianText.counts("5 games"), "5 games");
        eq(RussianText.counts(null), null);
        // No row of the table with its number written in it changes: each is already right
        int rows = 0;
        for (String l : Files.readAllLines(Paths.get(a[0]), StandardCharsets.UTF_8)) {
            int tab = l.indexOf('\t');
            if (l.startsWith("#") || tab < 0) continue;
            rows++;
            String v = l.substring(tab + 1).replace("\\n", "\n");
            eq(RussianText.counts(v), v);
        }
        if (rows < 8000) throw new AssertionError(rows + " rows");
        eq(Lang.datePattern("ru", "d MMMM yyyy"), "d MMMM yyyy");
        eq(Lang.day(LocalDate.of(2026, 12, 28), "d MMMM yyyy", "ru"), "28 декабря 2026");
        eq(fold("Ещё не подготовлено"), fold("еще не подготовлено"));   // as AllGamesActivity, CompatList and SettingsSearch fold a text
        eq(Lang.NAMES[Arrays.asList(Lang.CODES).indexOf("ru")], "Русский");
        if (Lang.CODES.length != Lang.NAMES.length) throw new AssertionError("a name for each language");
        System.out.println("ok");
    }

    private static String fold(String s) { return ArabicText.fold(Normalizer.normalize(s, Normalizer.Form.NFD).replaceAll("\\p{M}+", "").toLowerCase(Locale.ROOT)); }

    private static void eq(String got, String want) { if (!java.util.Objects.equals(want, got)) throw new AssertionError(got + " instead of " + want); }
}
