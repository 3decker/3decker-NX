package dev.nxnative.android;

import java.text.Collator;
import java.util.Comparator;
import java.util.Locale;
import java.util.function.Function;
import java.util.function.ToLongFunction;

/**
 * 3DECKER-NX: the two orders of All consoles, on its page and as Home's All (discussion 56): last played first, the default, or by name. Names sort by the rules of the app's language
 * (Android's collator), not by character codes, which put an accented or an n with tilde after Z and a Thai name under the vowel written before its first letter. Plain Java:
 * GameOrderJvmTest checks it (dm/tools/tests/test_android_all_consoles_sort.py)
 */
final class GameOrder {
    private GameOrder() {}

    static final String[] LABELS = {"Last played", "Name A–Z"};

    /** By name; names the language's rules hold equal (only spaces or marks it ignores) keep one order. lang: Lang.lang, "" for English */
    static Comparator<String> names(String lang) {
        Collator c = Collator.getInstance(lang.isEmpty() ? Locale.ENGLISH : Locale.forLanguageTag(lang));
        c.setDecomposition(Collator.CANONICAL_DECOMPOSITION);   // a file's name can have its accents apart
        return ((Comparator<String>) c::compare).thenComparing(String::compareToIgnoreCase).thenComparing(Comparator.naturalOrder());
    }

    /** recent: the largest time first, the games never played after them by name; else by name alone */
    static <T> Comparator<T> order(boolean recent, String lang, Function<T, String> name, ToLongFunction<T> last) {
        Comparator<T> az = Comparator.comparing(name, names(lang));
        return recent ? Comparator.comparingLong(last).reversed().thenComparing(az) : az;
    }
}
