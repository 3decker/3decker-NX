package dev.peanuts.ui;

import java.util.HashMap;
import java.util.Map;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * 3DECKER-NX: a counted word in a Russian sentence takes its number's form (1 файл, 2 файла, 5 файлов, 21 файл), which the English texts do not tell apart: the table
 * only has a row for one and a row for many. Lang calls it where it calls ArabicText.counts. It changes only a word of the list below, right after a number, and only
 * when the word is in one of its three forms, so "1 игру" or "2 файлами" stay as the table writes them. No Android classes (JVM test).
 */
final class RussianText {
    private RussianText() {}

    /** One, two to four, five and more; and one after a verb or "через" when it is another word (1 минуту). The second is also the form of one after "из", "для"… */
    private static final String[][] WORDS = {
        {"игра", "игры", "игр", "игру"}, {"файл", "файла", "файлов"}, {"папка", "папки", "папок", "папку"}, {"сохранение", "сохранения", "сохранений"},
        {"копия", "копии", "копий", "копию"}, {"шейдер", "шейдера", "шейдеров"}, {"минута", "минуты", "минут", "минуту"}, {"секунда", "секунды", "секунд", "секунду"},
        {"час", "часа", "часов"}, {"день", "дня", "дней"}, {"кадр", "кадра", "кадров"}, {"мод", "мода", "модов"}, {"чит", "чита", "читов"}, {"драйвер", "драйвера", "драйверов"},
        {"устройство", "устройства", "устройств"}, {"игрок", "игрока", "игроков"}, {"пользователь", "пользователя", "пользователей"}, {"отчёт", "отчёта", "отчётов"},
        {"комплект", "комплекта", "комплектов"}, {"страница", "страницы", "страниц", "страницу"}, {"настройка", "настройки", "настроек", "настройку"},
        {"кнопка", "кнопки", "кнопок", "кнопку"}, {"версия", "версии", "версий", "версию"}, {"раз", "раза", "раз"}, {"шаг", "шага", "шагов"},
        {"обновление", "обновления", "обновлений"}, {"подготовка", "подготовки", "подготовок", "подготовку"}, {"место", "места", "мест"}, {"изменение", "изменения", "изменений"},
        {"ошибка", "ошибки", "ошибок", "ошибку"}, {"геймпад", "геймпада", "геймпадов"}, {"переключатель", "переключателя", "переключателей"}, {"строка", "строки", "строк", "строку"},
        {"звезда", "звезды", "звёзд", "звезду"}, {"телефон", "телефона", "телефонов"}, {"часть", "части", "частей"}, {"рывок", "рывка", "рывков"},
        {"картинка", "картинки", "картинок", "картинку"}, {"экран", "экрана", "экранов"}, {"символ", "символа", "символов"}, {"буква", "буквы", "букв", "букву"},
        {"текстура", "текстуры", "текстур", "текстуру"}, {"скин", "скина", "скинов"}, {"нажатие", "нажатия", "нажатий"}, {"предмет", "предмета", "предметов"},
        {"друг", "друга", "друзей", "друга"}, {"комната", "комнаты", "комнат", "комнату"}, {"ось", "оси", "осей"}, {"пиксель", "пикселя", "пикселей"},
        {"эмулятор", "эмулятора", "эмуляторов"}, {"этап", "этапа", "этапов"}, {"процент", "процента", "процентов"}, {"элемент", "элемента", "элементов"},
        {"объект", "объекта", "объектов"}, {"журнал", "журнала", "журналов"}, {"байт", "байта", "байт"}, {"сборка", "сборки", "сборок", "сборку"}, {"запуск", "запуска", "запусков"},
        {"сеанс", "сеанса", "сеансов"}, {"консоль", "консоли", "консолей"}, {"пакет", "пакета", "пакетов"}, {"состояние", "состояния", "состояний"}, {"диск", "диска", "дисков"},
    };
    private static final Map<String, String[]> FORMS = new HashMap<>();
    static {
        for (String[] w : WORDS) for (int i = 0; i < 3; i++) FORMS.put(w[i], w);
    }

    /** Not a part of a version, a date or a name ("Pikmin 4 игрока", "2.1 файла", «2 игра»); "1,203" is one number */
    private static final Pattern COUNTED = Pattern.compile("(?<![\\p{L}\\d.,:_/×«-])(\\d{1,3}(?:[,\\u00A0\\u202F]\\d{3})+|\\d+)([ \\u00A0])([а-яё]+)(?![\\p{L}-])");
    private static final Pattern NAME_BEFORE = Pattern.compile("[A-Za-z][\\w'’&!+.-]*[ \\u00A0]$");
    private static final Pattern OF = Pattern.compile("(?:^|[^\\p{L}])(?:из|у|для|около|до|более|менее|больше|меньше|без|от|после|кроме|свыше)[ \\u00A0]$", Pattern.CASE_INSENSITIVE | Pattern.UNICODE_CASE);
    private static final Pattern OBJECT = Pattern.compile("(?:^|[^\\p{L}])(?:через|на|за|спустя|\\p{L}+(?:ть|ите|йте))[ \\u00A0]$", Pattern.CASE_INSENSITIVE | Pattern.UNICODE_CASE);

    private static boolean has(String s) {
        for (int i = 0, n = s.length(); i < n; i++) { char c = s.charAt(i); if (c >= 'А' && c <= 'ё') return true; }
        return false;
    }

    static String counts(String s) {
        if (s == null || !has(s)) return s;
        Matcher m = COUNTED.matcher(s);
        StringBuilder b = null;
        int from = 0;
        while (m.find()) {
            String[] f = FORMS.get(m.group(3));
            if (f == null) continue;
            String before = s.substring(0, m.start());
            if (NAME_BEFORE.matcher(before).find()) continue;
            String digits = m.group(1).replaceAll("\\D", "");
            int two = Integer.parseInt(digits.substring(Math.max(0, digits.length() - 2))), last = two % 10;
            boolean teen = two >= 11 && two <= 14, one = last == 1 && !teen, few = last >= 2 && last <= 4 && !teen;
            String to;
            if (OF.matcher(before).find()) to = one ? f[1] : f[2];
            else if (one) to = f.length > 3 && OBJECT.matcher(before).find() ? f[3] : f[0];
            else to = few ? f[1] : f[2];
            if (b == null) b = new StringBuilder();
            b.append(s, from, m.start(3)).append(to);
            from = m.end(3);
        }
        return b == null ? s : b.append(s, from, s.length()).toString();
    }
}
