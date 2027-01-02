package dev.peanuts.ui;

import android.app.Activity;
import android.app.Application;
import android.content.Context;
import android.os.Bundle;
import android.text.Spanned;
import android.view.View;
import android.view.ViewGroup;
import android.view.ViewTreeObserver;
import android.view.Window;
import android.widget.EditText;
import android.widget.TextView;

import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.util.HashMap;
import java.util.Locale;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;

/**
 * 3DECKER-NX: the app's pages in Spanish (Settings › App › App language: Automatic, English, Español). The app builds its pages in English and its code matches rows by
 * those words (SettingsSections), so nothing is changed where a text is made: once a page is laid out, each TextView whose whole text is a line of
 * assets/3decker-nx/i18n/es.tsv ("English&lt;TAB&gt;Español") shows the Spanish line instead (a text made of other words, a game's name or a log line, stays as it is).
 * Every activity of this app's own (dev.*, never Dolphin's, Cemu's or Azahar's) and every Sheet is watched. Automatic follows the phone's language.
 * Portuguese (Brazil) works the same way from assets/3decker-nx/i18n/pt.tsv ("English&lt;TAB&gt;Português"); texts the code makes as English/Spanish pairs
 * (pick, spanish()) show their English words there, which the table then translates when it has them.
 * Indonesian works as Portuguese does, from assets/3decker-nx/i18n/id.tsv. Its code here is "id"; Android may still report the old "in", which is read as "id".
 * Korean works the same way, from assets/3decker-nx/i18n/ko.tsv.
 * Thai works the same way, from assets/3decker-nx/i18n/th.tsv; its dates keep the Gregorian year and Arabic digits (plain).
 * French works the same way, from assets/3decker-nx/i18n/fr.tsv.
 * Arabic works the same way, from assets/3decker-nx/i18n/ar.tsv; its pages are laid out from the right (Rtl), a name or a version inside a sentence keeps its own
 * order and a counted word takes its number's form (ArabicText), and its dates are Gregorian with the digits 0-9 (plain).
 * Vietnamese works the same way, from assets/3decker-nx/i18n/vi.tsv, and so does Russian, from ru.tsv, where a counted word takes its number's form (RussianText).
 */
public final class Lang {
    private Lang() {}

    public static final String KEY = "app_language";
    public static final String[] CODES = {"", "en", "es", "pt", "id", "ko", "th", "fr", "ar", "vi", "ru"};
    public static final String[] NAMES = {"Automatic (the phone's language)", "English", "Español", "Português (Brasil)", "Bahasa Indonesia", "한국어", "ไทย", "Français", "العربية", "Tiếng Việt", "Русский"};
    static final String ASSET = "3decker-nx/i18n/es.tsv";
    static final String ASSET_PT = "3decker-nx/i18n/pt.tsv";
    static final String ASSET_ID = "3decker-nx/i18n/id.tsv";
    static final String ASSET_KO = "3decker-nx/i18n/ko.tsv";
    static final String ASSET_TH = "3decker-nx/i18n/th.tsv";
    static final String ASSET_FR = "3decker-nx/i18n/fr.tsv";
    static final String ASSET_AR = "3decker-nx/i18n/ar.tsv";
    static final String ASSET_VI = "3decker-nx/i18n/vi.tsv";
    static final String ASSET_RU = "3decker-nx/i18n/ru.tsv";
    /** 3DECKER-NX: the English texts of the code that players read with other words (prepare, never build). Not a language of its own: lang() stays "" in English */
    static final String ASSET_EN = "3decker-nx/english.tsv";
    /** The middle dot between spaces, to split a line by, not to show (the launcher's own screens join with PUi.joined) */
    private static final String DOT_SEP = " " + (char) 0xB7 + " ";
    private static final String STATUS_DOT = (char) 0x25CF + "  ";   // PUi.status

    private static volatile Map<String, String> es, pt, id, ko, th, fr, ar, vi, ru, en;
    private static volatile Boolean on;
    /** The language shown: "es", "pt", "id", "ko", "th", "fr", "ar", "vi", "ru" or "" (English) */
    private static volatile String shown;

    /**
     * 3DECKER-NX: the choice as Android's own per-app language too (Android 13+, LocaleManager), so the screens this app does not walk follow it: the 3DS (Azahar's
     * es and pt-BR resources), GameCube and Wii (Dolphin's) and anything else built from Android resources. Automatic: none, the phone's language. Set only when it
     * differs (a change recreates the open pages). Older Android: nothing (those screens stay in the phone's language)
     */
    private static boolean appLocaleUnset(Context c) {
        if (android.os.Build.VERSION.SDK_INT < 33) return false;
        try { android.app.LocaleManager lm = c.getSystemService(android.app.LocaleManager.class); return lm != null && lm.getApplicationLocales().isEmpty(); }
        catch (RuntimeException e) { return false; }
    }

    /** Arabic with the digits 0-9, as the games, the logs and the rest of the app write them */
    private static final String AR = "ar-u-nu-latn";

    static void appLocale(Context c, String v) {
        if (android.os.Build.VERSION.SDK_INT < 33) return;
        try {
            android.app.LocaleManager lm = c.getSystemService(android.app.LocaleManager.class);
            if (lm == null) return;
            android.os.LocaleList want = v == null || v.isEmpty() ? android.os.LocaleList.getEmptyLocaleList() : android.os.LocaleList.forLanguageTags("pt".equals(v) ? "pt-BR" : "ar".equals(v) ? AR : v);
            if (!lm.getApplicationLocales().equals(want)) lm.setApplicationLocales(want);
        } catch (RuntimeException e) { /* a system without per-app languages */ }
    }

    /**
     * 3DECKER-NX: Android 13+'s per-app language is the one source after the first start of this version. Once, a choice made before it is handed to Android
     * (appLocale); after that, a language set elsewhere (the Switch 2 module's own picker, s2 Languages, or Android's Settings > App languages) is read back
     * into this app's choice, so "System default" picked there is not undone at the next start by the old value here
     */
    private static void syncLocale(Context c) {
        if (android.os.Build.VERSION.SDK_INT < 33) return;
        android.content.SharedPreferences p = prefs(c);
        if (!p.getBoolean("locale_synced", false)) {
            if (!code(c).isEmpty() && appLocaleUnset(c)) appLocale(c, code(c));
            p.edit().putBoolean("locale_synced", true).commit();
            return;
        }
        String sys;
        try {
            android.app.LocaleManager lm = c.getSystemService(android.app.LocaleManager.class);
            if (lm == null) return;
            android.os.LocaleList l = lm.getApplicationLocales();
            sys = l.isEmpty() ? "" : modern(l.get(0).getLanguage());
        } catch (RuntimeException e) { return; }
        if (!sys.isEmpty() && !java.util.Arrays.asList(CODES).contains(sys)) return;   // a language this app has no table for: its own choice stays
        if (!sys.equals(code(c))) p.edit().putString(KEY, sys).commit();   // 3DECKER-NX: each process runs this at its start (Prefs.open, commit)
    }

    /** 3DECKER-NX: Java and Android before 15 name Indonesian "in", the code it had before 1989; the app's tables and choice use "id" */
    static String modern(String language) { return "in".equals(language) ? "id" : language; }

    /** 3DECKER-NX: the language choice's file, as Prefs.open opens a file more than one process writes (MODE_MULTI_PROCESS: read again when another process
     *  wrote it). Every process runs syncLocale at its start; the launcher's picker writes it too. Not through Prefs (this class builds alone for the JVM tests) */
    @SuppressWarnings("deprecation")
    private static android.content.SharedPreferences prefs(Context c) { return dev.peanuts.SafePrefs.open(c, "app_language"); }

    public static String code(Context c) { return prefs(c).getString(KEY, ""); }

    public static void code(Context c, String v) {
        prefs(c).edit().putString(KEY, v).commit();
        on = null; shown = null;
        appLocale(c, v);
        synchronized (memo) { memo.clear(); }
    }

    /** Spanish shows: picked, or Automatic on a phone set to Spanish */
    /** The language the pages show: "es", "pt", "id", "ko", "th", "fr", "ar", "vi", "ru", or "" for English (picked, or Automatic by the phone's language) */
    public static String lang(Context c) {
        String l = shown;
        if (l == null) {
            String v = code(c);
            if (v.isEmpty()) v = Locale.getDefault().getLanguage();
            v = modern(v);
            l = v.equals("es") || v.equals("pt") || v.equals("id") || v.equals("ko") || v.equals("th") || v.equals("fr") || v.equals("ar") || v.equals("vi") || v.equals("ru") ? v : "";
            shown = l;
        }
        return l;
    }

    /** 3DECKER-NX: the language as the reports server and the web pages know it: they have es, pt and en, so Indonesian, Korean, Thai, French, Arabic, Vietnamese and Russian go as "en" ("" stays: English) */
    public static String web(Context c) { String l = lang(c); return l.equals("id") || l.equals("ko") || l.equals("th") || l.equals("fr") || l.equals("ar") || l.equals("vi") || l.equals("ru") ? "en" : l; }

    /** A language other than English shows (Spanish, Portuguese, Indonesian, Korean, Thai, French, Arabic, Vietnamese or Russian) */
    public static boolean translated(Context c) { return !lang(c).isEmpty(); }

    static Locale locale(Context c) { return locale(lang(c)); }

    private static Locale locale(String l) {
        return l.equals("es") ? new Locale("es") : l.equals("pt") ? new Locale("pt", "BR") : l.equals("id") ? new Locale("id", "ID")
                : l.equals("ko") ? new Locale("ko", "KR") : l.equals("th") ? new Locale("th")
                : l.equals("fr") ? new Locale("fr", "FR") : l.equals("ar") ? Locale.forLanguageTag(AR) : l.equals("vi") ? new Locale("vi", "VN") : l.equals("ru") ? new Locale("ru", "RU") : plain(Locale.getDefault());
    }

    /** 3DECKER-NX: a Thai locale as the app writes dates with it: no country and no numeral or calendar extensions, so the year stays Gregorian (th_TH is the
     *  Buddhist calendar in some Javas) and the digits Arabic (th_TH_TH, or a phone asking for Thai numerals). An Arabic locale keeps its country (its month names) and
     *  gets the digits 0-9 and the Gregorian calendar. Other locales as they are (pure, for the JVM test) */
    static Locale plain(Locale l) {
        if (!"ar".equals(l.getLanguage())) return "th".equals(l.getLanguage()) ? new Locale("th") : l;
        try { return new Locale.Builder().setLanguage("ar").setRegion(l.getCountry()).setUnicodeLocaleKeyword("nu", "latn").build(); }
        catch (java.util.IllformedLocaleException e) { return Locale.forLanguageTag(AR); }
    }

    /** 3DECKER-NX: the process's default locale without Thai or Arabic-Indic numerals or calendar, its country kept: the numbers and dates the code formats with it stay in
     *  Arabic digits (ProgressWords reads them back). Android sets the default again when the configuration changes, so this runs again on each page */
    static void plainDefault() {
        Locale d = Locale.getDefault();
        boolean arabic = "ar".equals(d.getLanguage());
        if (!arabic && !"th".equals(d.getLanguage())) return;
        Locale want = arabic ? plain(d) : new Locale("th", d.getCountry());
        if (!d.equals(want)) Locale.setDefault(want);
    }

    public static boolean spanish(Context c) {
        Boolean b = on;
        if (b == null) {
            String v = code(c);
            b = "es".equals(lang(c));
            on = b;
        }
        return b;
    }

    /** A date as the app's language writes it ("18 dic 2026" in Spanish, else the phone's own form), not the phone's language */
    public static String date(Context c, long ms) {
        Locale l = locale(c);
        if ("ar".equals(lang(c))) return date(c, "d MMM yyyy", ms);   // the medium form is only numbers there
        return java.text.DateFormat.getDateInstance(java.text.DateFormat.MEDIUM, l).format(new java.util.Date(ms));
    }

    private static volatile Context appContext;

    /** As date(Context, ms), for code without a Context of its own (the app's, set by install) */
    public static String date(long ms) {
        Context c = appContext;
        return c != null ? date(c, ms) : java.text.DateFormat.getDateInstance(java.text.DateFormat.MEDIUM).format(new java.util.Date(ms));
    }

    /** A date pattern ("d MMM") in the app's language */
    public static String date(Context c, String pattern, long ms) {
        return new java.text.SimpleDateFormat(datePattern(lang(c), pattern), locale(c)).format(new java.util.Date(ms));
    }

    /** 3DECKER-NX: the time of day as the phone writes it, 12 or 24 hours; in Arabic with the app's digits (0-9) whatever the phone's are */
    public static String time(Context c, long ms) {
        java.util.Date d = new java.util.Date(ms);
        if (!"ar".equals(lang(c))) return android.text.format.DateFormat.getTimeFormat(c).format(d);
        return new java.text.SimpleDateFormat(android.text.format.DateFormat.is24HourFormat(c) ? "HH:mm" : "h:mm a", locale(c)).format(d);
    }

    /** 3DECKER-NX: Korean writes the year first and names the month and day ("2026년 12월 28일"): the app's "d MMM" patterns take its order. Arabic has no short month
     *  names: the whole one ("28 ديسمبر 2026"). Vietnamese sets the year apart ("28 thg 12, 2026", "28 tháng 12 năm 2026") */
    public static String datePattern(String language, String pattern) {
        if ("ar".equals(language)) return pattern.replaceAll("(?<!M)MMM(?!M)", "MMMM");
        if ("es".equals(language) || "pt".equals(language)) return pattern.replaceAll("(?<!M)MMMM(?!M)( yyyy)?", "'de' MMMM$1").replace("MMMM yyyy", "MMMM 'de' yyyy");   // "28 de diciembre de 2026"
        if ("vi".equals(language)) return pattern.replace("MMMM yyyy", "MMMM 'năm' yyyy").replace("MMM yyyy", "MMM, yyyy");
        if (!"ko".equals(language)) return pattern;
        pattern = pattern.replace("MMMM", "MMM");
        return "d MMM yyyy".equals(pattern) ? "yyyy년 M월 d일" : "d MMM".equals(pattern) ? "M월 d일" : pattern;
    }

    /** 3DECKER-NX: as date(Context, pattern, ms), for code without a Context of its own (the app's, set by install) */
    public static String date(String pattern, long ms) {
        Context c = appContext;
        return c != null ? date(c, pattern, ms) : new java.text.SimpleDateFormat(pattern, Locale.getDefault()).format(new java.util.Date(ms));
    }

    /** 3DECKER-NX: a day the code has as year, month and day (a release's), in the app's language; in English its months are English whatever the phone's language */
    public static String day(java.time.LocalDate d, String pattern) {
        Context c = appContext;
        return day(d, pattern, c == null ? "" : lang(c));
    }

    static String day(java.time.LocalDate d, String pattern, String language) {
        return d.format(java.time.format.DateTimeFormatter.ofPattern(datePattern(language, pattern), language.isEmpty() ? Locale.ENGLISH : locale(language)));
    }

    /** 3DECKER-NX: the language of the table in use, for the dates inside a text made in English (when); "" until one is read */
    static volatile String dates = "";

    private static final String MONTHS = "Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec";
    private static final java.util.regex.Pattern DAY = java.util.regex.Pattern.compile("(\\d{1,2}) (" + MONTHS + ")( \\d{4})?(,? \\d{1,2}:\\d{2})?");
    private static final java.util.regex.Pattern WHEN = java.util.regex.Pattern.compile("(?:(today|yesterday)|on (\\d{1,2} (?:" + MONTHS + ")(?: \\d{4})?)) at (\\d{1,2}:\\d{2})");
    private static final java.util.regex.Pattern ENDED = java.util.regex.Pattern.compile("(.+?) ((?:today|yesterday|on \\d{1,2} (?:" + MONTHS + ")(?: \\d{4})?) at \\d{1,2}:\\d{2})(?: after (.+))?");

    /** 3DECKER-NX: a date the code writes in English and nothing else, "28 Dec 01:37" (GameFiles.name) or "yesterday at 21:05" (LogChoice.when), in the app's language; null for any other text */
    static String when(String s, Map<String, String> m) {
        String l = dates;
        if (l.isEmpty() || s.length() > 40) return null;
        java.util.regex.Matcher x = WHEN.matcher(s);
        if (x.matches()) {
            String row = m.get(x.group(1) != null ? x.group(1) + " at {}" : "on {} at {}");
            if (row == null) return null;
            return x.group(1) != null ? fill(row, x.group(3)) : fill(row, when(x.group(2), m), x.group(3));
        }
        x = DAY.matcher(s);
        if (!x.matches()) return null;
        try {
            java.time.LocalDate d = java.time.LocalDate.of(x.group(3) == null ? 2024 : Integer.parseInt(x.group(3).trim()), MONTHS.indexOf(x.group(2)) / 4 + 1, Integer.parseInt(x.group(1)));   // 2024: a 29 Feb without its year
            return day(d, x.group(3) == null ? "d MMM" : "d MMM yyyy", l) + (x.group(4) == null ? "" : x.group(4));
        } catch (java.time.DateTimeException e) { return null; }
    }

    /** 3DECKER-NX: how and when a run or a build ended, "Finished today at 14:32 after 18 min" (LogChoice): how it ended in the table's words, then when and how long */
    private static String ended(String s, Map<String, String> m) {
        java.util.regex.Matcher x = ENDED.matcher(s);
        if (!x.matches()) return null;
        String how = known(x.group(1), m), at = when(x.group(2), m), after = x.group(3) == null ? "" : m.get("after {}");
        return how == null || at == null || after == null ? null : how + ", " + at + (after.isEmpty() ? "" : ", " + fill(after, x.group(3)));
    }

    /** The words for a text the code makes itself: the Spanish one when Spanish shows */
    /** "3 of 20" in the app's language (a spoken position: a card in a list, a tab) */
    public static String of(Context c, int i, int n) { return i + " " + any(c, "of") + " " + n; }

    public static String pick(Context c, String en, String esText) { return spanish(c) ? esText : any(c, en); }   // 3DECKER-NX: any (the table's {} rows too: a text made from parts), not t

    /** 3DECKER-NX: a text the code makes from parts, written in each language (Portuguese and Spanish as given, Indonesian, Korean, Thai, French, Arabic, Vietnamese and Russian from their tables, English otherwise) */
    public static String pick(Context c, String en, String esText, String ptText) {
        String l = lang(c);
        if (l.equals("id")) return en.matches("\\d+ games") ? en.substring(0, en.length() - 1) : any(c, en);   // Indonesian has one form for one and many
        if (l.equals("ko") || l.equals("th") || l.equals("vi")) return en.matches("\\d+ games") ? any(c, "1 game").replace("1", en.substring(0, en.indexOf(' '))) : any(c, en);
        if (l.equals("fr")) return en.matches("\\d+ games") ? en.substring(0, en.indexOf(' ')) + any(c, " games") : any(c, en);   // French has its own plural
        if (l.equals("ar")) return en.matches("\\d+ games") ? ArabicText.counts(en.substring(0, en.indexOf(' ')) + " لعبة") : any(c, en);   // and Arabic a form for each number
        if (l.equals("ru")) return en.matches("\\d+ games") ? RussianText.counts(en.substring(0, en.indexOf(' ')) + " игр") : any(c, en);   // Russian too
        return l.equals("pt") ? ptText : spanish(c) ? esText : any(c, en);
    }

    /** The Spanish line for an English one, else the English one (when Spanish shows) */
    public static String t(Context c, String en) {
        if (en == null) return en;
        String s = table(c).get(en);
        return s != null ? s : en;
    }

    /** As t, with the table's parts and {} rows too: for text a page styles itself (Spanned), which the walk leaves as made */
    public static String any(Context c, String en) {
        if (en == null || en.isEmpty()) return en;
        String s = cached(en, table(c));
        return s != null ? s : en;
    }

    /**
     * 3DECKER-NX: a sentence made from parts, in the app's language: the table's row for the English template ("{} is ready."), each {} filled in order with
     * the values. In English the template is filled as written, so the English text is the same as the code would join it
     */
    public static String format(Context c, String en, Object... values) { return fill(c == null ? en : any(c, en), values); }

    /** As format(Context, …), for code without a Context of its own (the app's, set by install) */
    public static String format(String en, Object... values) { return format(appContext, en, values); }

    /** A counted word takes its number's form, in the two languages where that is more than one and many */
    private static String numbered(String s) { return RussianText.counts(ArabicText.counts(s)); }

    static String fill(String template, Object... values) {
        if (template == null || values.length == 0) return template;
        boolean arabic = ArabicText.has(template);
        StringBuilder b = new StringBuilder();
        int from = 0;
        for (Object v : values) {
            int i = template.indexOf("{}", from);
            if (i < 0) break;
            b.append(template, from, i).append(arabic ? ArabicText.isolate(String.valueOf(v)) : v);
            from = i + 2;
        }
        String s = b.append(template, from, template.length()).toString();
        return arabic ? ArabicText.measured(ArabicText.counts(s)) : RussianText.counts(s);
    }

    static Map<String, String> table(Context c) {
        String l = lang(c);
        dates = l;
        boolean p = l.equals("pt"), i = l.equals("id"), k = l.equals("ko"), h = l.equals("th"), f = l.equals("fr"), a = l.equals("ar"), v = l.equals("vi"), r = l.equals("ru"), e = l.isEmpty();
        Map<String, String> m = e ? en : r ? ru : v ? vi : a ? ar : f ? fr : h ? th : k ? ko : i ? id : p ? pt : es;
        if (m != null) return m;
        synchronized (Lang.class) {
            m = e ? en : r ? ru : v ? vi : a ? ar : f ? fr : h ? th : k ? ko : i ? id : p ? pt : es;
            if (m != null) return m;
            m = parse(c, e ? ASSET_EN : r ? ASSET_RU : v ? ASSET_VI : a ? ASSET_AR : f ? ASSET_FR : h ? ASSET_TH : k ? ASSET_KO : i ? ASSET_ID : p ? ASSET_PT : ASSET);
            if (e) en = m; else if (r) ru = m; else if (v) vi = m; else if (a) ar = m; else if (f) fr = m; else if (h) th = m; else if (k) ko = m; else if (i) id = m; else if (p) pt = m; else es = m;
            return m;
        }
    }

    private static Map<String, String> parse(Context c, String asset) {
        Map<String, String> m = new HashMap<>();
        try (BufferedReader r = new BufferedReader(new InputStreamReader(c.getAssets().open(asset), StandardCharsets.UTF_8))) {
            for (String line; (line = r.readLine()) != null; ) {
                if (line.isEmpty() || line.startsWith("#")) continue;
                int tab = line.indexOf('\t');
                if (tab <= 0 || tab == line.length() - 1) continue;
                m.put(unescape(line.substring(0, tab)), ArabicText.measured(ArabicText.lead(unescape(line.substring(tab + 1)))));
            }
        } catch (IOException ignored) { /* no table: English */ }
        return m;
    }

    static String unescape(String s) { return s.replace("\\n", "\n"); }

    /** NxApp.onCreate: every activity of this app's own is watched */
    public static void install(Application app) {
        appContext = app;
        plainDefault();
        syncLocale(app);   // 3DECKER-NX: one language for the whole app (second audit B12)
        Rtl.follow(app);
        app.registerActivityLifecycleCallbacks(new Application.ActivityLifecycleCallbacks() {
            @Override public void onActivityPostCreated(Activity a, Bundle b) {
                Rtl.activity(a);
                if (a.getClass().getName().startsWith("dev.")) translated(a.getWindow());
            }
            @Override public void onActivityCreated(Activity a, Bundle b) { plainDefault(); Rtl.config(a); }
            @Override public void onActivityPreCreated(Activity a, Bundle b) { plainDefault(); Rtl.config(a); }
            @Override public void onActivityStarted(Activity a) {}
            @Override public void onActivityResumed(Activity a) {   // a choice made on another page, or the phone's language changed meanwhile
                plainDefault();
                String before = shown;
                on = null; shown = null;
                if (before != null && !before.equals(lang(a))) synchronized (memo) { memo.clear(); }
                Rtl.config(a);
            }   // a choice made on another page, or the phone's language changed meanwhile
            @Override public void onActivityPaused(Activity a) {}
            @Override public void onActivityStopped(Activity a) {}
            @Override public void onActivitySaveInstanceState(Activity a, Bundle b) {}
            @Override public void onActivityDestroyed(Activity a) {}
        });
    }

    /** A window's texts follow the language after each layout (Sheet.show watches its dialog too), and its direction from before it is shown */
    public static void watch(Window w) { Rtl.window(w); translated(w); }

    private static void translated(Window w) {
        if (w == null) return;
        View root = w.getDecorView();
        ViewTreeObserver.OnGlobalLayoutListener l = () -> translate(root);
        root.getViewTreeObserver().addOnGlobalLayoutListener(l);
        translate(root);
    }

    static void translate(View v) {
        walk(v, table(v.getContext()));
    }

    /**
     * The Spanish for a whole text: the line itself, else line by line, where a line "Label: value" or "a · b" takes the Spanish of its parts that are known
     * ("Driver: Turnip 27" → "Driver: Turnip 27", "Keys: Added" → "Claves: Agregadas"); null when nothing in it is known (pure, for the JVM test)
     */
    static String text(String s, Map<String, String> m) {
        String whole = m.get(s);
        if (whole != null) return whole;
        if (s.startsWith(STATUS_DOT)) {   // 3DECKER-NX: PUi.status's line ("●  Installed from this file"): the dot stays, the words take the table's row
            String rest = text(s.substring(STATUS_DOT.length()), m);
            return rest == null ? null : STATUS_DOT + rest;
        }
        String[] lines = s.split("\n", -1);
        if (lines.length > 1) { String e = pattern(s, m); if (e != null) return ArabicText.measured(numbered(e)); }   // 3DECKER-NX: a row of several lines with {} in it
        boolean any = false;
        StringBuilder b = new StringBuilder();
        for (int i = 0; i < lines.length; i++) {
            if (i > 0) b.append('\n');
            String l = lines[i], e = m.get(l);
            if (e == null) e = ProgressWords.text(l, x -> known(x, m));   // 3DECKER-NX: a step with its counts, before the loose rows ("{}: {}")
            if (e == null) e = when(l, m);
            if (e == null) e = ended(l, m);
            if (e == null) e = pattern(l, m);
            if (e == null) e = parts(l, ": ", m);
            if (e == null) e = parts(l, DOT_SEP, m);   // 3DECKER-NX: a line of parts joined by a middle dot, as texts made elsewhere still are
            if (e == null) e = list(l, m);
            if (e == null) e = percent(l, m);
            if (e == null) e = count(l, m);
            if (e == null) e = place(l, m);   // 3DECKER-NX: "1 of 19" alone (the controller set-up's count)
            if (e == null) e = sentences(l, m);
            if (e != null) { any = true; b.append(ArabicText.measured(numbered(e))); } else b.append(l);
        }
        return any ? b.toString() : null;
    }

    /**
     * 3DECKER-NX: a line of several sentences put together by the code ("Converting the game's code." + " The build goes on if you leave the app."): each one in the table's
     * words, and only when all of them are known, so a line is never left half in English. The longest known piece goes first: a row may hold two sentences
     */
    private static String sentences(String l, Map<String, String> m) {
        java.util.List<Integer> ends = new ArrayList<>();
        java.util.regex.Matcher x = SENTENCE.matcher(l);
        while (x.find()) ends.add(x.end());
        if (ends.isEmpty() || ends.size() > 10 || !ENGLISH.matcher(l).find()) return null;
        ends.add(l.length());
        StringBuilder b = new StringBuilder();
        int from = 0;
        while (from < l.length()) {
            String e = null;
            for (int k = ends.size() - 1; k >= 0 && ends.get(k) > from; k--) {
                String s = l.substring(from, ends.get(k)).trim();
                if (from == 0 && k == ends.size() - 1) continue;   // the whole line: tried already
                e = sentence(s, m);
                if (e != null) { from = ends.get(k); break; }
            }
            if (e == null) return null;
            b.append(b.length() == 0 ? "" : " ").append(e);
        }
        return b.toString();
    }

    /** A small word only English has: a text already in the player's language (every layout walks those too, the history's included) is not tried sentence by sentence, which took 6 times as long as the rest of text() */
    private static final java.util.regex.Pattern ENGLISH = java.util.regex.Pattern.compile("\\b(?:[Tt]he|[Tt]his|[Tt]hat|[Tt]hey|[Ii]t|[Ii]ts|[Yy]ou|[Yy]our|with|of|to|and|or|from|is|are|was|be|not|goes|builds|waits?)\\b");
    private static final java.util.regex.Pattern SENTENCE = java.util.regex.Pattern.compile("[.!?] (?=[\\p{Lu}0-9])");

    private static String sentence(String s, Map<String, String> m) {
        String e = m.get(s);
        if (e != null || !s.endsWith(".")) return e != null ? e : known(s, m);
        String l = s.substring(0, s.length() - 1);   // a step's name with the full stop the page puts after it
        e = known(l, m);
        if (e == null) e = ProgressWords.text(l, k -> known(k, m));
        if (e == null) e = count(l, m);
        if (e == null) return known(s, m);
        return THAI.matcher(e).find() ? e : e + ".";   // Thai ends a sentence with a space
    }

    private static final java.util.regex.Pattern THAI = java.util.regex.Pattern.compile("[\\u0E00-\\u0E7F]");

    /** 3DECKER-NX: "2 of 5", a place in the queue: "of" from the table, the numbers kept */
    private static String place(String s, Map<String, String> m) {
        java.util.regex.Matcher x = PLACE.matcher(s);
        String of = m.get("of");
        return of == null || !x.matches() ? null : x.group(1) + " " + of + " " + x.group(2);
    }

    private static final java.util.regex.Pattern PLACE = java.util.regex.Pattern.compile("(\\d[\\d.,]*) of (\\d[\\d.,]*)");

    private static String known(String s, Map<String, String> m) { String e = m.get(s); return e != null ? e : pattern(s, m); }

    /** 3DECKER-NX: a step with its progress after it, "Converting the game's code (61 %)" (BuildService's notification): the step in the table's words, the number kept */
    private static String percent(String l, Map<String, String> m) {
        java.util.regex.Matcher x = PERCENT.matcher(l);
        if (!x.matches()) return null;
        String head = x.group(1), e = m.get(head);
        if (e == null) e = pattern(head, m);
        if (e == null) e = parts(head, ": ", m);
        return e == null ? null : e + x.group(2);
    }

    /** 3DECKER-NX: a step with a count after it, "Finishing the graphics setup: 0 of 2": the step in the table's words, "of" from the table, the numbers kept */
    private static String count(String l, Map<String, String> m) {
        java.util.regex.Matcher x = COUNT.matcher(l);
        String of = m.get("of");
        if (!x.matches() || of == null) return null;
        String head = x.group(1), e = m.get(head);
        if (e == null) e = pattern(head, m);
        return e == null ? null : e + ": " + x.group(2) + " " + of + " " + x.group(3);
    }

    private static final java.util.regex.Pattern COUNT = java.util.regex.Pattern.compile("(.+?): (\\d[\\d.,]*) of (\\d[\\d.,]*)");

    private static final java.util.regex.Pattern PERCENT = java.util.regex.Pattern.compile("(.+?)( \\(\\d{1,3} ?%\\))");

    private static String parts(String l, String sep, Map<String, String> m) {
        int i = l.indexOf(sep);
        if (i <= 0) return null;
        String a = l.substring(0, i), rest = l.substring(i + sep.length());
        String ea = m.get(a), er = m.get(rest);
        if (er == null) er = pattern(rest, m);
        if (er == null && !sep.equals(": ")) er = parts(rest, sep, m);
        if (ea == null && er == null) return null;
        return beside(ea != null ? ea : a, er) + sep + beside(er != null ? er : rest, ea);
    }

    /** One part of a line made of parts: in an Arabic line, a name or a version keeps its own order (other: the part beside it, null when that one is as made) */
    private static String beside(String part, String other) { return ArabicText.has(other) ? ArabicText.isolate(part) : part; }

    /**
     * "a, b, c" whose parts are all known, or names and numbers ("SGSR 1, Game owned" → "SGSR 1, Juego propio"); null otherwise, so an English sentence with a
     * comma in it is never left half translated
     */
    private static String list(String l, Map<String, String> m) {
        if (!l.contains(", ")) return null;
        String[] p = l.split(", ", -1);
        boolean any = false, arabic = false;
        StringBuilder b = new StringBuilder();
        for (int i = 0; i < p.length; i++) {
            String e = m.get(p[i]);
            if (e == null) e = pattern(p[i], m);   // 3DECKER-NX: a part with a number in it ("1 switch on")
            if (e == null) e = place(p[i], m);
            if (e == null && NAME.matcher(p[i]).find()) return null;   // an English word not in the table
            if (e != null) any = true;
            p[i] = e != null ? e : p[i];
            arabic |= ArabicText.has(p[i]);
        }
        for (int i = 0; i < p.length; i++) b.append(i == 0 ? "" : arabic ? "، " : ", ").append(arabic ? ArabicText.isolate(p[i]) : p[i]);
        return any ? b.toString() : null;
    }

    /**
     * A row whose English has {} in it ("To {}", "amiibo in {}") matches a line with anything there; its Spanish takes the same pieces in order, each one in
     * Spanish too when the table has it ("As in Settings: {}" with "Custom" → "Como en Ajustes: Personalizado"). Null when no row matches. A piece that is English
     * prose the table does not have is no name: "Preparing {}" does not take "Preparing the shaders should no longer close the game", which stays whole (fits)
     */
    static String pattern(String l, Map<String, String> m) {
        boolean several = l.indexOf('\n') >= 0;
        for (Object[] p : patterns(m)) {
            if (several && !(Boolean) p[4]) continue;   // several lines at once: only for a row that has them
            java.util.regex.Matcher x = ((java.util.regex.Pattern) p[0]).matcher(l);
            if (!x.matches()) continue;
            String[] to = ((String) p[1]).split("\\{\\}", -1);
            boolean arabic = ArabicText.has((String) p[1]);
            StringBuilder b = new StringBuilder(to[0]);
            boolean fits = true;
            for (int i = 1; i < to.length; i++) {
                String g = i <= x.groupCount() ? x.group(i) : "";
                String e = m.get(g);
                if (e == null) e = place(g, m);
                if (e == null) e = when(g, m);   // 3DECKER-NX: "Log, 28 Dec 01:37"
                if (e == null && g.startsWith("about ")) e = pattern(g, m);   // 3DECKER-NX: "It takes about 1 hour 5 minutes."
                if (e == null && g.startsWith(" ")) { String v = m.get(g.substring(1)); if (v != null) e = " " + v; }   // 3DECKER-NX: "The build stopped.{}": a note after its space
                if (e == null && !g.equals(l)) e = ProgressWords.text(g, k -> { String v = m.get(k); return v != null ? v : k.matches("still working.*|.*\\d.*") ? pattern(k, m) : null; });   // 3DECKER-NX: "Stopped at {}. Tap Resume…"
                if (e == null && i > 1 && i == to.length - 1 && !g.equals(l) && g.endsWith(".") && ((boolean[]) p[3])[i - 1] && prose(g)) {   // 3DECKER-NX: "{} is ready to play. {}": the sentences after it, when all are known
                    e = sentences(g, m); if (e == null) e = sentence(g, m);
                }
                if (e == null && !g.equals(l) && ((boolean[]) p[5])[i - 1]) e = reason(g, m);   // 3DECKER-NX: "This layout cannot be used: {}.": why, with its own row
                if (e == null) { e = g; if (i <= x.groupCount() && !((boolean[]) p[3])[i - 1] && prose(g)) { fits = false; break; } }
                b.append(arabic ? ArabicText.isolate(e) : e).append(to[i]);
            }
            if (fits) return b.toString();
        }
        return null;
    }

    /**
     * 3DECKER-NX: whether each {} of a row stands as a sentence or a value of its own ("Not installed: {}", "{} Nothing was changed.", "{}. {}. Do not unplug."): what is there
     * may be a sentence in English, a reason from the system. Any other {} is a part of the row's own sentence ("On {}", "{} is ready.")
     */
    static boolean[] whole(String[] bits) {
        boolean[] out = new boolean[bits.length - 1];
        for (int i = 0; i < out.length; i++) {
            boolean before = bits[i].isEmpty() ? i == 0 : bits[i].matches("(?s).*(?:[:.!?;]\\s|[(\\n\"\u201C\u00AB]|\\u00B7 )");
            String after = bits[i + 1];
            out[i] = before && (after.isEmpty() || after.matches("(?s)(?:[.:;!?)\\n\"\u201D\u00BB]| [(\\u00B7]| \\p{Lu}).*"));
        }
        return out;
    }

    /** 3DECKER-NX: English words of a sentence that a game's, a driver's or a file's name does not have in small letters */
    private static final java.util.Set<String> VERBS = new java.util.HashSet<>(java.util.Arrays.asList(("should would could can cannot may might must will is are was were be been has have had does do did"
            + " it its this that these those there they them their when while if because so but not longer now still already again only than then which who you your we our until after before"
            + " works work stopped stops goes gets keeps shows asks uses needs takes made said say says what how show draws find finds closed closes caused recommends helps loses costs opens open choose tap turn press").split(" ")));

    /** 3DECKER-NX: an English sentence or a piece of one, not a name ("The Legend of Zelda: Breath of the Wild", "Milk inside a bag of milk"): three words in small letters (two in a piece that starts with none in capitals), with one of VERBS among them, or an article first ("the app with a friend") */
    static boolean prose(String s) {
        int small = 0;
        boolean verb = false;
        for (String w : s.split("\\s+")) {
            String bare = w.replaceAll("^[(\"\u201C\u00AB]+|[.,:;!?)\"\u201D\u00BB]+$", "");
            if (!SMALL.matcher(bare).matches()) continue;
            small++;
            verb |= VERBS.contains(bare);
        }
        return verb && small >= 2 && !s.isEmpty() && !Character.isUpperCase(s.charAt(0)) || small >= 3 && (verb || s.matches("(?s)(?:to|the|a|an|some|each|every|your|this) .*"));
    }
    private static final java.util.regex.Pattern SMALL = java.util.regex.Pattern.compile("[a-z][a-z'\u2019]*");

    /** The {} of a row that stand after ": " or " (", where a reason or a list goes ("Not restored: {}.", "not removed ({})") */
    private static boolean[] reasons(String[] bits) {
        boolean[] r = new boolean[bits.length - 1];
        for (int i = 0; i < r.length; i++) r[i] = bits[i].endsWith(": ") || bits[i].endsWith(" (");
        return r;
    }

    /** A reason inside a sentence, by its own row: one, or several with "; ", ", " or " / " between them that are all known. Only what starts in lower case or with a count, so a name stays as it is; null otherwise */
    private static String reason(String g, Map<String, String> m) {
        if (g.isEmpty() || !Character.isLowerCase(g.charAt(0)) && !Character.isDigit(g.charAt(0)) || g.indexOf(' ') < 0) return null;
        for (String sep : new String[] {"; ", ", ", " / "}) {   // " / ": Profile.supportedList
            List<String> parts = outside(g, sep);
            if (parts.size() < 2) continue;
            List<String> said = new ArrayList<>();
            boolean known = false, all = true;
            for (String one : parts) {
                String e = m.get(one);
                if (e == null) e = pattern(one, m);
                if (e != null) known = true; else if (NAME.matcher(one).find()) { all = false; break; }   // (a name or a count needs no row: "2 DLC")
                said.add(e != null ? e : one);
            }
            if (known && all) return String.join(!ArabicText.has(String.join("", said)) ? sep : sep.equals(", ") ? "\u060C " : "\u061B ", said);
        }
        return pattern(g, m);
    }

    /** s cut at sep, not inside brackets */
    private static List<String> outside(String s, String sep) {
        List<String> out = new ArrayList<>();
        int depth = 0, from = 0;
        for (int i = 0; i < s.length(); i++) {
            char c = s.charAt(i);
            if (c == '(') depth++; else if (c == ')') depth--;
            else if (depth == 0 && s.startsWith(sep, i)) { out.add(s.substring(from, i)); from = i + sep.length(); i = from - 1; }
        }
        out.add(s.substring(from));
        return out;
    }

    private static volatile Map<String, String> patternsOf;
    private static volatile List<Object[]> patterns = new ArrayList<>();

    private static List<Object[]> patterns(Map<String, String> m) {
        if (patternsOf == m) return patterns;
        List<Object[]> out = new ArrayList<>();
        for (Map.Entry<String, String> e : m.entrySet()) {
            String k = e.getKey();
            if (!k.contains("{}")) continue;
            StringBuilder r = new StringBuilder();
            String[] bits = k.split("\\{\\}", -1);
            for (int i = 0; i < bits.length; i++) { if (i > 0) r.append(optional(bits, i) ? "(.*?)" : "(.+?)"); r.append(java.util.regex.Pattern.quote(bits[i])); }
            out.add(new Object[] {java.util.regex.Pattern.compile(r.toString(), java.util.regex.Pattern.DOTALL), e.getValue(), k.length(), whole(bits), k.indexOf('\n') >= 0, reasons(bits)});
        }
        out.sort((a, b) -> Integer.compare((Integer) b[2], (Integer) a[2]));   // the longest (most specific) English first
        patterns = out;
        patternsOf = m;
        return out;
    }

    /**
     * 3DECKER-NX: whether the {} before bits[i] may hold nothing: one put right after a sentence's end and before a space or the end of the text ("Added {}.{}", "Every
     * game is built.{}"), which is where the code adds a note only when there is one. Without it the plain sentence stayed in English
     */
    private static boolean optional(String[] bits, int i) {
        return bits[i - 1].matches("(?s).*[.!?…”)]") && (i == bits.length - 1 && bits[i].isEmpty() || bits[i].startsWith(" ") || bits[i].startsWith("\n"));
    }

    /** A lower-case word of 2+ letters: English text, not a name or a number ("SGSR 1", "Turnip v27.0.0", "1x") */
    private static final java.util.regex.Pattern NAME = java.util.regex.Pattern.compile("(^|[\\s(])[a-z]{2,}\\b");

    /** text() remembered: every layout walks every text again, a Spanish one included, and most of them match no row */
    private static final Map<String, String> memo = new HashMap<>();
    private static final String MISS = "\u0000";

    private static String cached(String s, Map<String, String> m) {
        synchronized (memo) {
            String e = memo.get(s);
            if (e != null) return e == MISS ? null : e;
        }
        String e = text(s, m);
        synchronized (memo) {
            if (memo.size() > 4000) memo.clear();
            memo.put(s, e == null ? MISS : e);
        }
        return e;
    }

    /** A card's spoken name, "Label. summary" (SettingsPage, GameSheet): each side on its own; null when neither is known */
    private static String spoken(String d, Map<String, String> m) {
        String whole = cached(d, m);
        int i = d.indexOf(". ");
        if (i <= 0 || m.containsKey(d)) return whole;
        String a = d.substring(0, i), rest = d.substring(i + 2);
        String ea = m.get(a), er = cached(rest, m);
        if (ea == null && a.length() <= 40) ea = pattern(a, m);   // 3DECKER-NX: a short first sentence made from parts ("Update 1.5.4", "About, 3decker-NX")
        if (ea == null && er == null) return whole;
        return beside(ea != null ? ea : a, er) + ". " + beside(er != null ? er : rest, ea);
    }

    /**
     * 3DECKER-NX: a text written by people that the tables do not hold in parts (the changes of a game's history): the table's row for all of it when there is one, else as
     * it is, whole. The walk leaves it alone, so "Sound: …" does not come out with its first word translated and the rest in English
     */
    public static CharSequence made(Context c, String s) {
        android.text.SpannableString x = new android.text.SpannableString(t(c, s));
        x.setSpan(new Made(), 0, x.length(), Spanned.SPAN_INCLUSIVE_INCLUSIVE);
        return x;
    }
    /** 3DECKER-NX: a person's name: never looked up, so one that is also a word of the app stays as its owner wrote it */
    static CharSequence name(String s) {
        android.text.SpannableString x = new android.text.SpannableString(s);
        x.setSpan(new Made(), 0, x.length(), Spanned.SPAN_INCLUSIVE_INCLUSIVE);
        return x;
    }
    /** 3DECKER-NX: what is going to be sent, shown byte for byte: a log or a report's line with a word of the app in it ("cheats off") is not put in the language */
    public static CharSequence exact(String s) { return name(s); }
    private static final class Made extends android.text.style.CharacterStyle { @Override public void updateDrawState(android.text.TextPaint p) { /* the mark alone */ } }

    /** Text with a style or a link in it; a selectable text's own selection marks are not a style */
    private static boolean styled(CharSequence s) {
        if (!(s instanceof Spanned)) return false;
        Spanned p = (Spanned) s;
        return p.getSpans(0, s.length(), android.text.style.CharacterStyle.class).length > 0
                || p.getSpans(0, s.length(), android.text.style.ParagraphStyle.class).length > 0
                || p.getSpans(0, s.length(), android.text.style.ReplacementSpan.class).length > 0;
    }

    /** 3DECKER-NX: the views whose English stays as the code writes it (a game's page, whose words its owner keeps) */
    private static final java.util.Set<View> AS_WRITTEN = java.util.Collections.newSetFromMap(new java.util.WeakHashMap<>());

    static void asWritten(View v) { AS_WRITTEN.add(v); }

    private static void walk(View v, Map<String, String> m) {
        if (m == en && AS_WRITTEN.contains(v)) return;
        CharSequence d = v instanceof TextView ? null : v.getContentDescription();   // an icon button's or a card's spoken name
        if (d != null && d.length() > 0 && d.length() <= 600) { String ed = spoken(d.toString(), m); if (ed != null) v.setContentDescription(ed); }
        if (v instanceof ViewGroup) {
            ViewGroup g = (ViewGroup) v;
            for (int i = 0, n = g.getChildCount(); i < n; i++) walk(g.getChildAt(i), m);
        } else if (v instanceof EditText) {   // what is typed stays; the hint follows the language
            CharSequence h = ((EditText) v).getHint();
            if (h != null) { String eh = cached(h.toString(), m); if (eh != null) ((EditText) v).setHint(eh); }
            if (m == ar) Rtl.text((EditText) v);
        } else if (v instanceof TextView) {
            TextView t = (TextView) v;
            if (m == ar) Rtl.text(t);
            CharSequence s = t.getText();
            if (s == null || s.length() == 0 || s.length() > 600) return;
            if (styled(s)) return;   // styled text: left as made (a page puts it in the language itself: Lang.any)
            String es = cached(s.toString(), m);
            if (es != null) { t.setText(es); if (m == ar) Rtl.text(t); }
            CharSequence h = t.getHint();
            if (h != null) { String eh = m.get(h.toString()); if (eh != null) t.setHint(eh); }
            CharSequence cd = t.getContentDescription();
            if (cd != null) { String ec = cached(cd.toString(), m); if (ec != null) t.setContentDescription(ec); }
        }
    }
}
