package dev.peanuts.ui;

import java.text.SimpleDateFormat;
import java.util.Date;
import java.util.GregorianCalendar;
import java.util.Locale;
import java.util.TimeZone;

/** 3DECKER-NX: dates and numbers with Thai, run by peanuts/tests/test_i18n_th.py: a Thai phone can ask for the Buddhist calendar or Thai digits, and the app keeps the
 *  Gregorian year and Arabic digits */
public final class ThaiDatesJvmTest {
    public static void main(String[] a) {
        TimeZone.setDefault(TimeZone.getTimeZone("UTC"));
        Date day = new GregorianCalendar(2026, 11, 28, 14, 5).getTime();
        Locale[] thai = {new Locale("th"), new Locale("th", "TH"), new Locale("th", "TH", "TH"), Locale.forLanguageTag("th-TH-u-nu-thai"),
                Locale.forLanguageTag("th-TH-u-ca-buddhist-nu-thai")};
        for (Locale l : thai) {
            Locale.setDefault(l);
            // what Lang writes dates with, in Thai and when another language shows on a Thai phone
            Locale p = Lang.plain(l);
            check(l, new SimpleDateFormat("d MMM yyyy, HH:mm", p).format(day), "28", "2026", "14:05");
            check(l, java.text.DateFormat.getDateInstance(java.text.DateFormat.MEDIUM, p).format(day), "28", "2026");
            // and what the rest of the code formats with the default locale, after Lang.install's plainDefault
            Lang.plainDefault();
            check(l, String.format(Locale.getDefault(), "%,d of %d", 12345, 67), "12,345", "67");
            if (!"th".equals(Locale.getDefault().getLanguage()) || !l.getCountry().equals(Locale.getDefault().getCountry()))
                throw new AssertionError(l + ": the default's language or country changed: " + Locale.getDefault());
        }
        for (Locale l : new Locale[] {Locale.US, new Locale("ko", "KR"), Locale.forLanguageTag("fa-IR-u-nu-arabext")}) {
            Locale.setDefault(l);
            Lang.plainDefault();
            if (Lang.plain(l) != l || !Locale.getDefault().equals(l)) throw new AssertionError("another language's locale changed: " + l);
        }
        if (!"d MMM yyyy".equals(Lang.datePattern("th", "d MMM yyyy"))) throw new AssertionError("pattern");
        System.out.println("ok");
    }

    private static void check(Locale l, String s, String... want) {
        for (String w : want) if (!s.contains(w)) throw new AssertionError(l + ": " + w + " not in " + s);
        if (s.matches(".*[\\u0E50-\\u0E59].*") || s.contains("2569")) throw new AssertionError(l + ": Thai digits or a Buddhist year: " + s);
    }
}
