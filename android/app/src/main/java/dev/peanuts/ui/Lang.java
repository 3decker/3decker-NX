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
import java.util.Map;

/**
 * 3DECKER-NX: the app's pages in Spanish (Settings › App › App language: Automatic, English, Español). The app builds its pages in English and its code matches rows by
 * those words (SettingsSections), so nothing is changed where a text is made: once a page is laid out, each TextView whose whole text is a line of
 * assets/3decker-nx/i18n/es.tsv ("English&lt;TAB&gt;Español") shows the Spanish line instead (a text made of other words, a game's name or a log line, stays as it is).
 * Every activity of this app's own (dev.*, never Dolphin's, Cemu's or Azahar's) and every Sheet is watched. Automatic follows the phone's language.
 */
public final class Lang {
    private Lang() {}

    public static final String KEY = "app_language";
    public static final String[] CODES = {"", "en", "es"};
    public static final String[] NAMES = {"Automatic (the phone's language)", "English", "Español"};
    static final String ASSET = "3decker-nx/i18n/es.tsv";

    private static volatile Map<String, String> es;
    private static volatile Boolean on;

    public static String code(Context c) { return c.getSharedPreferences("app_language", Context.MODE_PRIVATE).getString(KEY, ""); }

    public static void code(Context c, String v) {
        c.getSharedPreferences("app_language", Context.MODE_PRIVATE).edit().putString(KEY, v).commit();
        on = null;
    }

    /** Spanish shows: picked, or Automatic on a phone set to Spanish */
    public static boolean spanish(Context c) {
        Boolean b = on;
        if (b == null) {
            String v = code(c);
            b = v.equals("es") || v.isEmpty() && "es".equals(Locale.getDefault().getLanguage());
            on = b;
        }
        return b;
    }

    /** The words for a text the code makes itself: the Spanish one when Spanish shows */
    public static String pick(Context c, String en, String esText) { return spanish(c) ? esText : en; }

    /** The Spanish line for an English one, else the English one (when Spanish shows) */
    public static String t(Context c, String en) {
        if (en == null || !spanish(c)) return en;
        String s = table(c).get(en);
        return s != null ? s : en;
    }

    static Map<String, String> table(Context c) {
        Map<String, String> m = es;
        if (m != null) return m;
        synchronized (Lang.class) {
            if (es != null) return es;
            m = parse(c);
            es = m;
            return m;
        }
    }

    private static Map<String, String> parse(Context c) {
        Map<String, String> m = new HashMap<>();
        try (BufferedReader r = new BufferedReader(new InputStreamReader(c.getAssets().open(ASSET), StandardCharsets.UTF_8))) {
            for (String line; (line = r.readLine()) != null; ) {
                if (line.isEmpty() || line.startsWith("#")) continue;
                int tab = line.indexOf('\t');
                if (tab <= 0 || tab == line.length() - 1) continue;
                m.put(unescape(line.substring(0, tab)), unescape(line.substring(tab + 1)));
            }
        } catch (IOException ignored) { /* no table: English */ }
        return m;
    }

    static String unescape(String s) { return s.replace("\\n", "\n"); }

    /** NxApp.onCreate: every activity of this app's own is watched */
    public static void install(Application app) {
        app.registerActivityLifecycleCallbacks(new Application.ActivityLifecycleCallbacks() {
            @Override public void onActivityPostCreated(Activity a, Bundle b) { if (a.getClass().getName().startsWith("dev.")) watch(a.getWindow()); }
            @Override public void onActivityCreated(Activity a, Bundle b) {}
            @Override public void onActivityStarted(Activity a) {}
            @Override public void onActivityResumed(Activity a) { on = null; }   // a choice made on another page, or the phone's language changed meanwhile
            @Override public void onActivityPaused(Activity a) {}
            @Override public void onActivityStopped(Activity a) {}
            @Override public void onActivitySaveInstanceState(Activity a, Bundle b) {}
            @Override public void onActivityDestroyed(Activity a) {}
        });
    }

    /** A window's texts follow the language after each layout (Sheet.show watches its dialog too) */
    public static void watch(Window w) {
        if (w == null) return;
        View root = w.getDecorView();
        if (!spanish(root.getContext())) { translate(root); return; }   // nothing to do in English; a later choice applies on the next page
        ViewTreeObserver.OnGlobalLayoutListener l = () -> translate(root);
        root.getViewTreeObserver().addOnGlobalLayoutListener(l);
        translate(root);
    }

    static void translate(View v) {
        if (!spanish(v.getContext())) return;
        walk(v, table(v.getContext()));
    }

    /**
     * The Spanish for a whole text: the line itself, else line by line, where a line "Label: value" or "a · b" takes the Spanish of its parts that are known
     * ("Driver: Turnip 27" → "Driver: Turnip 27", "Keys: Added" → "Claves: Agregadas"); null when nothing in it is known (pure, for the JVM test)
     */
    static String text(String s, Map<String, String> m) {
        String whole = m.get(s);
        if (whole != null) return whole;
        String[] lines = s.split("\n", -1);
        boolean any = false;
        StringBuilder b = new StringBuilder();
        for (int i = 0; i < lines.length; i++) {
            if (i > 0) b.append('\n');
            String l = lines[i], e = m.get(l);
            if (e == null) e = parts(l, ": ", m);
            if (e == null) e = parts(l, " · ", m);
            if (e != null) { any = true; b.append(e); } else b.append(l);
        }
        return any ? b.toString() : null;
    }

    private static String parts(String l, String sep, Map<String, String> m) {
        int i = l.indexOf(sep);
        if (i <= 0) return null;
        String a = l.substring(0, i), rest = l.substring(i + sep.length());
        String ea = m.get(a), er = m.get(rest);
        if (er == null && !sep.equals(": ")) er = parts(rest, sep, m);
        if (ea == null && er == null) return null;
        return (ea != null ? ea : a) + sep + (er != null ? er : rest);
    }

    private static void walk(View v, Map<String, String> m) {
        if (v instanceof ViewGroup) {
            ViewGroup g = (ViewGroup) v;
            for (int i = 0, n = g.getChildCount(); i < n; i++) walk(g.getChildAt(i), m);
        } else if (v instanceof TextView && !(v instanceof EditText)) {
            TextView t = (TextView) v;
            CharSequence s = t.getText();
            if (s == null || s.length() == 0 || s.length() > 600) return;
            if (s instanceof Spanned && ((Spanned) s).getSpans(0, s.length(), Object.class).length > 0) return;   // styled text: left as made
            String es = text(s.toString(), m);
            if (es != null) t.setText(es);
            CharSequence h = t.getHint();
            if (h != null) { String eh = m.get(h.toString()); if (eh != null) t.setHint(eh); }
            CharSequence cd = t.getContentDescription();
            if (cd != null) { String ec = m.get(cd.toString()); if (ec != null) t.setContentDescription(ec); }
        }
    }
}
