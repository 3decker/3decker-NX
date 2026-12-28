package dev.nxnative.android;

import android.content.res.Resources;

/** The launcher's text from resources (the strings.xml files of res; English is the fallback), for the places that have no Context at hand.
 *  The Application's resources follow the app's language (Languages.apply: LocaleManager.setApplicationLocales), in every process. */
final class Tx {
    private Tx() {}

    private static Resources res() { return NxApp.app.getResources(); }

    /** A string; with arguments it is a format string with positional %1$s / %2$d */
    static String s(int id, Object... args) { return args.length == 0 ? keep(res().getString(id), id) : res().getString(id, args); }

    /** A list of labels (a string-array resource) */
    static String[] arr(int id) {
        String[] values = res().getStringArray(id);
        if (!BuildConfig.NX_FSR4 && (id == R.array.arr_upscaler_modes || id == R.array.arr_dlss_modes))
            return java.util.Arrays.copyOf(values, values.length - 1);
        return values;
    }

    /** A string that depends on a count (plurals; the language picks the form) */
    static String n(int id, int count, Object... args) { return res().getQuantityString(id, count, args); }

    /** 3DECKER-NX: where the texts asked for came from: a text to its string resources (Integer), or to its English when the code has it (S2Hooks.t). Two
     *  resources may read the same in one language, so a text can have more than one */
    private static final java.util.Map<String, java.util.Set<Object>> FROM = new java.util.concurrent.ConcurrentHashMap<>();
    private static final int KEPT = 6000;   // texts: more than the launcher has in one language; nothing grows past it

    private static volatile Resources inEnglish;   // the same resources in English (english)

    /** Remembers where a text came from (a resource's id, or its English); returns the text */
    static String keep(String text, Object from) {
        if (text == null || text.isEmpty()) return text;
        java.util.Set<Object> s = FROM.get(text);
        if (s == null) {
            if (FROM.size() >= KEPT) return text;
            s = FROM.computeIfAbsent(text, k -> java.util.concurrent.ConcurrentHashMap.newKeySet());
        }
        s.add(from);
        return text;
    }

    /** The English of a text this launcher shows, for the settings search (SettingsFind); "a · b" part by part; empty when it is not known */
    static String english(String text) {
        java.util.Set<Object> from = FROM.get(text);
        StringBuilder out = new StringBuilder();
        if (from == null) {
            if (text.contains(" · ")) for (String part : text.split(" · ")) out.append(english(part)).append(' ');
            return out.toString().trim();
        }
        if (inEnglish == null) {
            android.content.res.Configuration c = new android.content.res.Configuration(res().getConfiguration());
            c.setLocale(java.util.Locale.ENGLISH);
            inEnglish = NxApp.app.createConfigurationContext(c).getResources();
        }
        for (Object o : from) out.append(o instanceof Integer ? inEnglish.getString((Integer) o) : o.toString()).append(' ');
        return out.toString().trim();
    }
}
