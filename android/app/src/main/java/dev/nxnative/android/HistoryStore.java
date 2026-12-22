package dev.nxnative.android;
// 3DECKER-NX: new file. Each game's history ("Lo que se ha trabajado en este juego"): the rows of assets/3decker-nx/history.tsv, which
// tools/history/history.py build writes from changes/ (one row a game a change). Read once a process, kept in memory (about 500 rows, 150 KB).

import android.content.Context;

import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

final class HistoryStore {
    private HistoryStore() {}

    static final String ASSET = "3decker-nx/history.tsv";
    static final String REPORTS = "https://github.com/3decker/3decker-NX-reports/issues/";

    /** The kinds of change, in the order of the full list's tabs after "All" (nuevo has no tab of its own: "All" shows it) */
    static final String NEW = "nuevo", FIX = "arreglo", PERF = "rendimiento", GFX = "gráficos", SOUND = "sonido", CONTROLS = "controles", STABILITY = "estabilidad";
    static final String FIXED = "arreglado", IMPROVED = "mejorado", TESTING = "en prueba", KNOWN = "problema conocido";
    static final String LOW = "gama baja", MID = "gama media", HIGH = "gama alta", ALL = "todas";

    /** One change for one game */
    static final class Entry {
        String id, version, date, game, console, kind, status, driver, es, pt, en;
        List<String> tiers = new ArrayList<>();
        List<Integer> reports = new ArrayList<>();
        boolean rebuild;
        int order;   // its place in the file (newest first)

        /** The text in the app's language ("", "es" or "pt"): Spanish when there is no other */
        String text(String lang) {
            String t = "pt".equals(lang) ? pt : "es".equals(lang) ? es : en;
            return t == null || t.isEmpty() ? es : t;
        }

        /** Whether it is about phones of this tier (null: any phone) */
        boolean forTier(String tier) { return tier == null || tiers.isEmpty() || tiers.contains(ALL) || tiers.contains(tier); }
    }

    private static volatile Map<String, List<Entry>> byGame;
    private static volatile String newest;

    /** The rows of a history.tsv (comment lines and the header skipped), in the file's order */
    static List<Entry> parse(InputStream in) throws IOException {
        List<Entry> out = new ArrayList<>();
        BufferedReader r = new BufferedReader(new InputStreamReader(in, StandardCharsets.UTF_8));
        String[] cols = null;
        for (String line; (line = r.readLine()) != null; ) {
            if (line.isEmpty() || line.startsWith("#")) continue;
            String[] c = line.split("\t", -1);
            if (cols == null) { cols = c; continue; }
            Map<String, String> m = new HashMap<>();
            for (int i = 0; i < cols.length && i < c.length; i++) m.put(cols[i], unescape(c[i]));
            Entry e = new Entry();
            e.id = m.get("id");
            e.version = m.getOrDefault("version", "");
            e.date = m.getOrDefault("date", "-");
            e.game = m.getOrDefault("game", "").toUpperCase(Locale.ROOT);
            e.console = m.getOrDefault("console", "");
            e.kind = m.getOrDefault("kind", NEW);
            e.status = m.getOrDefault("status", IMPROVED);
            e.driver = "-".equals(m.get("driver")) ? null : m.get("driver");
            e.es = m.get("es");
            e.pt = m.get("pt");
            e.en = m.get("en");
            e.rebuild = "sí".equals(m.get("rebuild"));
            for (String t : m.getOrDefault("tier", "").split(",")) if (!t.trim().isEmpty()) e.tiers.add(t.trim());
            for (String n : m.getOrDefault("reports", "").split("\\s+")) if (n.matches("\\d+")) e.reports.add(Integer.parseInt(n));
            e.order = out.size();
            out.add(e);
        }
        return out;
    }

    static String unescape(String s) {
        StringBuilder b = new StringBuilder(s.length());
        for (int i = 0; i < s.length(); i++) {
            char ch = s.charAt(i);
            if (ch == '\\' && i + 1 < s.length()) { char n = s.charAt(++i); b.append(n == 'n' ? '\n' : n); } else b.append(ch);
        }
        return b.toString();
    }

    private static void load(Context c) {
        if (byGame != null) return;
        synchronized (HistoryStore.class) {
            if (byGame != null) return;
            Map<String, List<Entry>> m = new HashMap<>();
            String top = null;
            try (InputStream in = c.getAssets().open(ASSET)) {
                for (Entry e : parse(in)) {
                    m.computeIfAbsent(e.game, k -> new ArrayList<>()).add(e);
                    if (top == null || compare(e.version, top) > 0) top = e.version;
                }
            } catch (IOException e) {
                android.util.Log.w(dev.peanuts.LogTags.APP, "history: " + e);
            }
            for (List<Entry> l : m.values()) l.sort(HistoryStore::newestFirst);
            newest = top;
            byGame = m;
        }
    }

    /** A game's changes, newest first (an empty list for none) */
    static List<Entry> of(Context c, String titleId) {
        if (titleId == null) return Collections.emptyList();
        load(c);
        List<Entry> l = byGame.get(titleId.toUpperCase(Locale.ROOT));
        return l == null ? Collections.emptyList() : l;
    }

    /** The newest version the history has (the app's own, or the one not published yet in a build of the work tree) */
    static String newest(Context c) { load(c); return newest; }

    /** The game's changes in the newest version (the page's "Improved in 1.5.5" badge), empty for none */
    static List<Entry> inNewest(Context c, String titleId) {
        String v = newest(c);
        List<Entry> out = new ArrayList<>();
        for (Entry e : of(c, titleId)) if (e.version.equals(v)) out.add(e);
        return out;
    }

    static int newestFirst(Entry a, Entry b) {
        int v = compare(b.version, a.version);
        return v != 0 ? v : Integer.compare(a.order, b.order);
    }

    /** "1.5.10" after "1.5.9" */
    static int compare(String a, String b) {
        String[] x = a.split("\\."), y = b.split("\\.");
        for (int i = 0; i < Math.max(x.length, y.length); i++) {
            int p = i < x.length ? num(x[i]) : 0, q = i < y.length ? num(y[i]) : 0;
            if (p != q) return Integer.compare(p, q);
        }
        return 0;
    }

    private static int num(String s) { try { return Integer.parseInt(s.replaceAll("\\D.*", "")); } catch (NumberFormatException e) { return 0; } }

    /**
     * The entry's title and body: the first sentence (up to its first ": " or ". ", when that is not too long) and the rest; {text, ""} for a text of one
     * sentence. Fragments are written so their first sentence says what changed for the player (changes/README.md)
     */
    static String[] split(String text) {
        if (text == null) return new String[] {"", ""};
        int colon = text.indexOf(": "), dot = text.indexOf(". ");
        int at = colon < 0 ? dot : dot < 0 ? colon : Math.min(colon, dot);
        if (at < 12 || at > 110) return new String[] {text, ""};
        String title = text.substring(0, at) + (at == dot ? "." : "");
        String rest = text.substring(at + 2).trim();
        if (!rest.isEmpty()) rest = Character.toUpperCase(rest.charAt(0)) + rest.substring(1);
        return new String[] {title, rest};
    }

    // ---- The phone's tier (the full list's "Only what affects my phone") ----

    private static final Pattern ADRENO = Pattern.compile("(?i)adreno\\D{0,8}?a?(\\d{3})\\b");
    private static final Pattern MALI = Pattern.compile("(?i)mali[- ]?g(\\d{2,3})");

    /**
     * The tier of a GPU, as changes/README.md and the Light mode define it: gama baja (Adreno 610-639, Mali-G52/G57/G76 and older, old PowerVR, or what
     * LightMode lightens), gama media (Adreno 640-739, Mali-G610 to G720, Xclipse), gama alta (Adreno 740 and newer, Immortalis, PowerVR DXT); null unknown
     */
    static String tierOf(String gpu, boolean light) {
        if (light) return LOW;
        String g = gpu == null ? "" : gpu;
        Matcher a = ADRENO.matcher(g);
        if (a.find()) {
            int n = Integer.parseInt(a.group(1));
            return n < 640 ? LOW : n < 740 ? MID : HIGH;
        }
        if (g.toLowerCase(Locale.ROOT).contains("immortalis") || g.matches("(?i).*powervr.*\\bdxt.*")) return HIGH;
        if (g.toLowerCase(Locale.ROOT).contains("xclipse")) return MID;
        Matcher m = MALI.matcher(g);
        if (m.find()) {
            int n = Integer.parseInt(m.group(1));
            return n >= 610 ? MID : LOW;
        }
        return null;
    }

    /** This phone's tier, null when the app does not know its GPU yet */
    static String phoneTier(Context c) {
        String g = GpuGl.name();
        if (g == null || g.isEmpty()) g = Prefs.of(c).getString(LightMode.GPU_KEY, "");
        if (g == null || g.isEmpty()) return null;
        return tierOf(g, LightMode.phoneTier(c) != LightMode.NONE);
    }
}
