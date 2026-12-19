package dev.nxnative.android;

import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.regex.Pattern;

/**
 * 3DECKER-NX: a player's report for the reports repository (FeedbackFlow asks for it): its category, a rating of 1 to 5 and the facts the app knows, as "key: value"
 * lines the weekly summary reads back (tools/reports/weekly.py in the reports repository, which parses the same keys). The link opens GitHub's issue form of that
 * category with the lines in its box "report"; nothing is sent by the app. Every value goes through {@link #scrub}: no paths, file names, addresses or e-mail.
 * Pure Java, no Android.
 */
final class Feedback {
    private Feedback() {}

    static final String REPO = "3decker/3decker-NX-reports";
    static final String NEW_ISSUE = "https://github.com/" + REPO + "/issues/new";
    static final int FORMAT = 1;
    static final int MAX_URL = 7500;   // GitHub refuses longer links: the last lines are cut first
    /** The reports Worker (3decker-NX-reports/worker): Send opens the issue for the player, no GitHub account needed. Empty: only Open GitHub */
    static final String SEND_URL = "https://3decker-nx-reports.3deckertool.workers.dev/report";

    /** The Worker's request body: {kind, title, report, what}, what scrubbed like the report */
    static String sendBody(Kind k, String title, String report, String what) {
        return "{\"kind\":" + quote(k.key) + ",\"title\":" + quote(title) + ",\"report\":" + quote(report) + ",\"what\":" + quote(scrub(what == null ? "" : what.trim(), 3000)) + "}";
    }

    static String quote(String s) {
        StringBuilder b = new StringBuilder("\"");
        for (char ch : s.toCharArray()) {
            if (ch == '"' || ch == '\\') b.append('\\').append(ch);
            else if (ch == '\n') b.append("\\n");
            else if (ch == '\r') b.append("\\r");
            else if (ch == '\t') b.append("\\t");
            else if (ch < 0x20) b.append(String.format(java.util.Locale.ROOT, "\\u%04x", (int) ch));
            else b.append(ch);
        }
        return b.append('"').toString();
    }

    /** A report's category: its key (the summary's), the issue form, the title's word and the player's words for it */
    enum Kind {
        CRASH("crash", "1_crash.yml", "Crash", "It closed or froze"),
        BUILD("build", "2_build.yml", "Build", "It did not build or import"),
        GRAPHICS("graphics", "3_graphics.yml", "Graphics", "It draws wrong"),
        PERFORMANCE("performance", "4_performance.yml", "Performance", "It runs slowly or stutters"),
        WORKS("works", "5_works.yml", "Works", "It works well");

        final String key, form, word, words;
        Kind(String key, String form, String word, String words) { this.key = key; this.form = form; this.word = word; this.words = words; }

        static Kind of(String key) {
            for (Kind k : values()) if (k.key.equals(key)) return k;
            return null;
        }
    }

    /** The rating's words, 1 to 5 */
    static final String[] STARS = {"Unplayable", "Poor", "Playable", "Good", "Great"};

    static String stars(int n) {
        StringBuilder s = new StringBuilder();
        for (int i = 0; i < n; i++) s.append('★');
        return s.toString();
    }

    private static final Pattern PATH = Pattern.compile("(?i)(?:content|file)://\\S*|(?<![\\w.])/(?:storage|sdcard|data|mnt|system|vendor|apex|proc|odm|product)(?:/\\S*)?|\\b[a-z]:[\\\\/]\\S*");
    private static final Pattern FILE = Pattern.compile("(?i)[^<>/\\\\:;=,\"'\\n]*\\.(?:nsp|nsz|xci|xcz|nca|ncz|nro|nso|npdm|rar|zip|7z|iso|wbfs|rvz|gcm|ciso|wua|wux|rpx|cia|3ds|cci|cxi|keys|log|tsv|txt|bin|dat|sav)\\b");
    private static final Pattern MAIL = Pattern.compile("[\\w.+-]+@[\\w-]+(?:\\.[\\w-]+)+");
    private static final Pattern IP = Pattern.compile("\\b\\d{1,3}(?:\\.\\d{1,3}){3}(?::\\d+)?\\b");
    private static final Pattern MAC = Pattern.compile("(?i)\\b[0-9a-f]{2}(?::[0-9a-f]{2}){5}\\b");

    /** A value without what could name the player or their files: paths, file names (spaces and all: a game file's name back to the separator before it, so a
     *  dump's or a download's tags go too), e-mail, network addresses; one line, at most max characters */
    static String scrub(String s, int max) {
        if (s == null) return "";
        String t = PATH.matcher(s).replaceAll("<path>");
        t = FILE.matcher(t).replaceAll("<file>");
        t = MAIL.matcher(t).replaceAll("<mail>");
        t = IP.matcher(t).replaceAll("<address>");
        t = MAC.matcher(t).replaceAll("<address>");
        t = t.replaceAll("[\\r\\n\\t]+", " ").replaceAll(" {2,}", " ").trim();
        return t.length() > max ? t.substring(0, max - 1).trim() + "…" : t;
    }

    /** The report's lines: format, category and rating first, then each fact (empty ones left out), each scrubbed */
    static String report(Kind k, int rating, Map<String, String> facts) {
        Map<String, String> m = new LinkedHashMap<>();
        m.put("format", String.valueOf(FORMAT));
        m.put("category", k.key);
        if (rating >= 1 && rating <= 5) m.put("rating", String.valueOf(rating));
        if (facts != null) m.putAll(facts);
        StringBuilder s = new StringBuilder();
        for (Map.Entry<String, String> e : m.entrySet()) {
            String v = scrub(e.getValue(), e.getKey().equals("settings") ? 1200 : 300);
            if (!v.isEmpty()) s.append(e.getKey()).append(": ").append(v).append('\n');
        }
        return s.toString().trim();
    }

    /** "[Performance] Super Mario Galaxy 2 · Adreno 750 · Turnip (27.0.0) · ★★★★" */
    static String title(Kind k, String game, String gpu, String driver, int rating) {
        StringBuilder t = new StringBuilder("[").append(k.word).append("] ").append(scrub(game, 80));
        if (gpu != null && !gpu.isEmpty()) t.append(" · ").append(scrub(gpu, 40));
        t.append(" · ").append(driver == null || driver.isEmpty() ? "System driver" : scrub(driver, 50));
        if (rating >= 1 && rating <= 5) t.append(" · ").append(stars(rating));
        return t.toString();
    }

    /** The issue link: the category's form, the title and the report's lines in its box, the last lines cut so the link stays under MAX_URL */
    static String url(Kind k, String title, String report) {
        String base = NEW_ISSUE + "?template=" + enc(k.form) + "&title=" + enc(title) + "&report=";
        String r = report;
        while (!r.isEmpty() && base.length() + enc(r).length() > MAX_URL) {
            int nl = r.lastIndexOf('\n');
            r = nl < 0 ? "" : r.substring(0, nl);
        }
        return base + enc(r);
    }

    /** The report's lines back, key → value (the summary's reading, here for the test) */
    static Map<String, String> parse(String report) {
        Map<String, String> m = new LinkedHashMap<>();
        if (report == null) return m;
        for (String l : report.split("\n")) {
            int i = l.indexOf(": ");
            if (i > 0 && l.substring(0, i).matches("[a-z_0-9]+")) m.put(l.substring(0, i), l.substring(i + 2).trim());
        }
        return m;
    }

    /** RAM in whole GB, as a phone's box says it (7.4 → 8) */
    static String ramGb(long bytes) {
        double gb = bytes / (1024.0 * 1024 * 1024);
        int[] sizes = {2, 3, 4, 6, 8, 12, 16, 18, 24, 32};
        for (int s : sizes) if (gb <= s + 0.25) return String.valueOf(s);
        return String.valueOf(Math.round(gb));
    }

    static String enc(String s) { return URLEncoder.encode(s, StandardCharsets.UTF_8).replace("+", "%20"); }
}
