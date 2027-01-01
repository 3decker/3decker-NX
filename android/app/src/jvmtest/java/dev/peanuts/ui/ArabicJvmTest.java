package dev.peanuts.ui;

import java.text.SimpleDateFormat;
import java.util.Date;
import java.util.GregorianCalendar;
import java.util.HashMap;
import java.util.Locale;
import java.util.Map;
import java.util.TimeZone;

/** 3DECKER-NX: Arabic, run by peanuts/tests/test_i18n_ar.py: names and versions inside a sentence, counted words, the search's form, dates and digits, and which
 *  windows are laid out from the right */
public final class ArabicJvmTest {
    private static final String LRI = "\u2066", PDI = "\u2069", RLM = "\u200F";

    public static void main(String[] a) {
        names();
        measures();
        extensions();
        counted();
        search();
        dates();
        direction();
        System.out.println("ok");
    }

    private static void names() {
        eq(Lang.fill("{} جاهزة.", "Zelda: Echoes (v1.0.1)"), LRI + "Zelda: Echoes (v1.0.1)" + PDI + " جاهزة.");
        eq(Lang.fill("{} جاهزة.", "لعبتي"), "لعبتي جاهزة.");
        eq(Lang.fill("اكتمل {}", "61%"), "اكتمل " + LRI + "61%" + PDI);
        eq(Lang.fill("اكتمل {} من {}", 3, "1,890"), "اكتمل 3 من 1,890");
        eq(Lang.fill("يحتاج إلى {}", "1.2 GB"), "يحتاج إلى " + LRI + "1.2 GB" + PDI);
        eq(Lang.fill("{} is ready.", "Zelda"), "Zelda is ready.");   // no other language gets a mark
        eq(Lang.fill("{} está listo.", "Zelda (v1)"), "Zelda (v1) está listo.");
        eq(ArabicText.isolate(ArabicText.isolate("v1.1")), LRI + "v1.1" + PDI);
        eq(ArabicText.isolate("…"), "…");
        eq(ArabicText.lead("Turnip هو تعريف"), RLM + "Turnip هو تعريف");
        eq(ArabicText.lead("التعريف Turnip"), "التعريف Turnip");
        eq(ArabicText.lead("سطر\nGPU هنا"), "سطر\n" + RLM + "GPU هنا");
        eq(ArabicText.lead("Turnip 27"), "Turnip 27");

        Map<String, String> m = new HashMap<>();
        m.put("Driver", "التعريف"); m.put("Ready", "جاهزة"); m.put("{} is ready.", "{} جاهزة."); m.put("{} games", "{} لعبة"); m.put("Automatic", "تلقائي"); m.put("of", "من");
        m.put("Played {} days ago", "لُعبت قبل {} يومًا");
        eq(Lang.text("Driver: Turnip 27 (R2)", m), "التعريف: " + LRI + "Turnip 27 (R2)" + PDI);
        eq(Lang.text("Driver: Automatic", m), "التعريف: تلقائي");
        eq(Lang.text("Mario Kart 8 · Ready", m), LRI + "Mario Kart 8" + PDI + " · جاهزة");
        eq(Lang.text("SGSR 1, Ready", m), LRI + "SGSR 1" + PDI + "، جاهزة");
        eq(Lang.text("Mario (v2) is ready.", m), LRI + "Mario (v2)" + PDI + " جاهزة.");
        eq(Lang.text("5 games", m), "5 ألعاب");
        eq(Lang.text("Played 2 days ago", m), "لُعبت قبل يومين");
        Map<String, String> es = new HashMap<>();   // the same lines in another language are as they were
        es.put("Driver", "Controlador"); es.put("Ready", "Listo"); es.put("{} is ready.", "{} está listo.");
        eq(Lang.text("Driver: Turnip 27 (R2)", es), "Controlador: Turnip 27 (R2)");
        eq(Lang.text("SGSR 1, Ready", es), "SGSR 1, Listo");
        eq(Lang.text("Mario (v2) is ready.", es), "Mario (v2) está listo.");
    }

    /** Numbers with a unit or signs keep their order in an Arabic sentence; | marks the isolates */
    private static void measures() {
        String[] want = {"|3 h 19 min| آخر مرة 28 ديسمبر 2026", "لُعبت |3 h 19 min|", "الحجم |16.5 MB| من |1.2 GB|", "بمعدل |60 fps|", "اكتمل |61 %|", "اكتمل |61%|", "الإصدار |2.0.4-dev|", "التعريف |27.0.0-R4-patched|",
                "في |2026-12-28|", "الدقة |1920\u00D71080|", "الحرارة |36 \u00B0C|، |-5 \u00B0C|", "الذاكرة |8.9/10.9 GB|", "الإزاحة |+5|", "الصورة |0.75x|", "مدة |4-8 min|", "Switch 2 \u00B7 |3 h 19 min| \u00B7 لعبة",
                // what keeps its order by itself, or was isolated before
                "الإصدار 2.0.4", "الساعة 14:05", "10-20 دقيقة", "3 ألعاب", "مع Turnip 27 MB", "في Switch 2", "3 h 19 min", "60 fps max", "", "لعبة"};
        for (String w : want) {
            StringBuilder b = new StringBuilder();
            boolean in = false;
            for (char c : w.toCharArray()) if (c == '|') { b.append(in ? PDI : LRI); in = !in; } else b.append(c);
            eq(ArabicText.measured(w.replace("|", "")), b.toString());
            eq(ArabicText.measured(b.toString()), b.toString());   // again at the next layout: nothing more
        }
        Map<String, String> m = new HashMap<>();
        m.put("{} MB left", "بقي {} MB"); m.put("Speed", "السرعة");
        eq(Lang.text("12 MB left", m), "بقي " + LRI + "12 MB" + PDI);
        eq(Lang.fill("بقي {} MB", 12), "بقي " + LRI + "12 MB" + PDI);
        eq(Lang.text("Speed: 60 fps", m), "السرعة: " + LRI + "60 fps" + PDI);
        eq(ArabicText.lines("لُعبت 3 h 19 min"), "لُعبت " + LRI + "3 h 19 min" + PDI);
    }

    /** A file's extension keeps its dot before it in an Arabic sentence, a file's name and a path keep their characters, and nothing that leaves the screen has a mark; | marks the isolates */
    private static void extensions() {
        String[] want = {"ملف |.nup| الخاص بك", "ألعاب |.3ds| و|.cci| و|.cxi|", "بصيغة |.wad|.", "(ملف |.7z|)", "|.nsp| أو |.nsz|، أو |.xci|", "ملف |.nsp/.xci| هنا", "ملف |.nup| حجمه |3.2 GB| و|.zip|",
                // a name, a path, a version, an address, another language: as they are
                "الملف aes_keys.txt هنا", "لعبتي.nup", "ملف/.nomedia", "افتح github.com", "الإصدار v1.0.1", "نهاية. Turnip", "خطأ...", "a .nup file", ".nup", "/storage/emulated/0/Games/.nup"};
        for (String w : want) {
            StringBuilder b = new StringBuilder();
            boolean in = false;
            for (char c : w.toCharArray()) if (c == '|') { b.append(in ? PDI : LRI); in = !in; } else b.append(c);
            String raw = w.replace("|", ""), shown = ArabicText.measured(raw);
            eq(shown, b.toString());
            eq(ArabicText.measured(shown), shown);   // again at the next layout: nothing more
            eq(ArabicText.plain(shown), raw);   // copied or shared: what was written
            eq(ArabicText.fold(shown), ArabicText.fold(raw));   // searched: the same letters
        }
        eq(ArabicText.plain(Lang.fill("{} جاهزة.", "Zelda (v1)")), "Zelda (v1) جاهزة.");
        Map<String, String> m = new HashMap<>();
        m.put("Add a .nup to {}", "أضف ملف .nup إلى {}");
        eq(Lang.text("Add a .nup to /sdcard/a.nup", m), "أضف ملف " + LRI + ".nup" + PDI + " إلى " + LRI + "/sdcard/a.nup" + PDI);
    }

    private static void counted() {
        String[][] want = {{"0 لعبة", "0 لعبة"}, {"1 لعبة", "لعبة واحدة"}, {"2 لعبة", "لعبتان"}, {"3 لعبة", "3 ألعاب"}, {"10 ألعاب", "10 ألعاب"}, {"11 ألعاب", "11 لعبة"},
                {"99 ملفات", "99 ملفًا"}, {"100 ملفًا", "100 ملف"}, {"102 ملفات", "102 ملف"}, {"103 ملفًا", "103 ملفات"}, {"1,203 ملفًا", "1,203 ملفات"}, {"1,890 ملفات", "1,890 ملفًا"},
                {"بعد 2 دقيقة", "بعد دقيقتين"}, {"بعد 1 دقيقة", "بعد دقيقة واحدة"}, {"خلال 5 دقيقة.", "خلال 5 دقائق."}, {"قبل 1 يومًا", "قبل يوم واحد"}, {"8 لاعبًا", "8 لاعبين"},
                // an adjective after one or two would have to follow: the number stays, whichever word the row had
                {"2 مفاتيح مفعلة", "2 مفاتيح مفعلة"}, {"1 مفتاح مفعل", "1 مفتاح مفعل"}, {"12 مفاتيح مفعلة", "12 مفتاحًا مفعلة"},
                // not a count: a version, a decimal, a time, a range, a name's number, another word
                {"1.5 ساعة", "1.5 ساعة"}, {"10-20 دقيقة", "10-20 دقيقة"}, {"Switch 2 لعبة", "Switch 2 لعبة"}, {"Switch 1 ملف", "Switch 1 ملف"}, {"5 ملفاتك", "5 ملفاتك"},
                {"5 games", "5 games"}};
        for (String[] w : want) eq(ArabicText.counts(w[0]), w[1]);
        for (int n = 3; n < 230; n++) {   // whichever form the table's row had, the same words
            String x = ArabicText.counts(n + " ملف");
            for (String form : new String[] {"ملفات", "ملفًا"}) eq(ArabicText.counts(n + " " + form), x);
        }
    }

    private static void search() {
        eq(ArabicText.fold("إعدادات"), ArabicText.fold("اعدادات"));
        eq(ArabicText.fold("الشاشة"), ArabicText.fold("الشاشه"));
        eq(ArabicText.fold("مستوى"), ArabicText.fold("مستوي"));
        eq(ArabicText.fold("مُحَرِّك"), "محرك");
        eq(ArabicText.fold("لـــعبة"), ArabicText.fold("لعبة"));
        eq(ArabicText.fold("٣٠ إطار"), "30 اطار");
        eq(ArabicText.fold(LRI + "Turnip" + PDI), "Turnip");
        String plain = "núcleos ไทย 한국어";
        if (ArabicText.fold(plain) != plain) throw new AssertionError("another language's text changed");
        if (!SettingsSearch.matches("الإعدادات المتقدمة", SettingsSearch.words("اعدادات متقدمه"))) throw new AssertionError("the settings' search");
    }

    private static void dates() {
        TimeZone.setDefault(TimeZone.getTimeZone("UTC"));
        Date day = new GregorianCalendar(2026, 11, 28, 14, 5).getTime();
        for (String tag : new String[] {"ar", "ar-EG", "ar-SA", "ar-EG-u-nu-arab", "ar-SA-u-ca-islamic-umalqura-nu-arab"}) {
            Locale l = Locale.forLanguageTag(tag), p = Lang.plain(l);
            date(tag, new SimpleDateFormat(Lang.datePattern("ar", "d MMM yyyy") + ", HH:mm", p).format(day), "28", "2026", "14:05", "ديسمبر");
            Locale.setDefault(l);
            Lang.plainDefault();
            Locale d = Locale.getDefault();
            date(tag, String.format(d, "%,d %d", 12345, 67), "67");
            date(tag, java.text.NumberFormat.getIntegerInstance().format(12345), "12");
            if (!d.getLanguage().equals("ar") || !d.getCountry().equals(l.getCountry())) throw new AssertionError(tag + ": the default's language or country changed: " + d);
            Lang.plainDefault();
            if (!d.equals(Locale.getDefault())) throw new AssertionError(tag + ": changed twice");
        }
        eq(Lang.datePattern("ar", "d MMM"), "d MMMM");
        eq(Lang.datePattern("ar", "d MMMM yyyy"), "d MMMM yyyy");
        eq(Lang.datePattern("fr", "d MMM yyyy"), "d MMM yyyy");
    }

    private static void date(String tag, String s, String... want) {
        for (String w : want) if (!s.contains(w)) throw new AssertionError(tag + ": " + w + " not in " + s);
        if (s.matches(".*[\u0660-\u0669\u06F0-\u06F9].*")) throw new AssertionError(tag + ": Arabic-Indic digits: " + s);
    }

    private static void direction() {
        for (String l : Lang.CODES) if (Rtl.rtl(l) != l.equals("ar")) throw new AssertionError("direction of " + l);
        for (String page : new String[] {"dev.nxnative.android.MainActivity", "dev.peanuts.ui.SettingsPage", "dev.peanuts.controllers.ControllersActivity"})
            if (!Rtl.page(page)) throw new AssertionError(page);
        for (String game : new String[] {"dev.nxnative.android.GameActivity", "dev.nxnative.android.GbaActivity", "dev.nxnative.android.N64Activity", "dev.peanuts.CompanionScreen",
                "org.dolphinemu.dolphinemu.activities.EmulationActivity", "info.cemu.cemu.MainActivity"}) if (Rtl.page(game)) throw new AssertionError(game);
        // FOCUS_LEFT 17, FOCUS_RIGHT 66, FOCUS_DOWN 130; DPAD_LEFT 21, DPAD_RIGHT 22, DPAD_DOWN 20
        if (Rtl.focus(17) != 66 || Rtl.focus(66) != 17 || Rtl.focus(130) != 130) throw new AssertionError("focus");
        if (Rtl.key(21) != 22 || Rtl.key(22) != 21 || Rtl.key(20) != 20) throw new AssertionError("keys");
    }

    private static void eq(String is, String want) { if (!want.equals(is)) throw new AssertionError("\"" + is + "\" instead of \"" + want + "\""); }
}
