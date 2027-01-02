package dev.peanuts.ui;

import java.text.Normalizer;
import java.time.LocalDate;
import java.util.Arrays;
import java.util.Locale;

/** 3DECKER-NX: Vietnamese, run by peanuts/tests/test_i18n_vi.py: its dates, and a search typed without accents */
public final class VietnameseJvmTest {
    public static void main(String[] a) {
        eq(Lang.datePattern("vi", "d MMM"), "d MMM");
        eq(Lang.datePattern("vi", "d MMM yyyy"), "d MMM, yyyy");
        eq(Lang.datePattern("vi", "d MMMM yyyy"), "d MMMM 'năm' yyyy");
        eq(Lang.day(LocalDate.of(2026, 12, 28), "d MMMM yyyy", "vi").toLowerCase(Locale.ROOT), "28 tháng 12 năm 2026");
        eq(fold("Đặt lại"), "dat lai");   // as AllGamesActivity, CompatList and SettingsSearch fold a text
        eq(fold("Độ phân giải"), fold("do phan giai"));
        int i = Arrays.asList(Lang.CODES).indexOf("vi");
        eq(Lang.NAMES[i], "Tiếng Việt");
        if (Lang.CODES.length != Lang.NAMES.length) throw new AssertionError("a name for each language");
        System.out.println("ok");
    }

    private static String fold(String s) { return ArabicText.fold(Normalizer.normalize(s, Normalizer.Form.NFD).replaceAll("\\p{M}+", "").toLowerCase(Locale.ROOT)); }

    private static void eq(String got, String want) { if (!want.equals(got)) throw new AssertionError(got + " instead of " + want); }
}
