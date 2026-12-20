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
    static String sendBody(Kind k, String title, String report, String what) { return sendBody(k, title, report, what, null); }

    /** The same with the game's log excerpt (logExcerpt), when the player left "Attach the log" on; null or empty: none */
    static String sendBody(Kind k, String title, String report, String what, String log) {
        return "{\"kind\":" + quote(k.key) + ",\"title\":" + quote(title) + ",\"report\":" + quote(report) + ",\"what\":" + quote(scrub(what == null ? "" : what.trim(), 3000))
                + (log == null || log.isEmpty() ? "" : ",\"log\":" + quote(log)) + "}";
    }

    /** At most this many characters of log go with a report (the Worker takes 60,000, and a GitHub comment 65,536) */
    static final int LOG_MAX = 48_000;
    static final int LOG_HEAD = 80, LOG_TAIL = 600;   // lines from the start (build, settings, device) and from the end (where a game stops)
    static final int LOG_CRASH = 100;   // 3DECKER-NX: lines kept from the last "[dm] CRASH" on (fault, fault maps, pc, crash thread, bt, stack scan: about 30 to 70 lines) up to the thread dump, which pushed them out of the tail
    // 3DECKER-NX: with the crash header also the lines that ran just before it and the last [RED] lines before it, which the thread dump pushed out of the tail too
    // (Breath of the Wild, reports #70/#71: a SIGSEGV with only the header and the dump, nothing of what the game and the host did before)
    static final int LOG_BEFORE = 40, LOG_RED = 24;
    /** Log lines never sent: the player's own ids and the key and save locations */
    private static final Pattern LOG_DROP = Pattern.compile("(?i)\\b(?:DM_UID|DM_NX_KEYS|DM_SAVE|DM_ROMFS|DM_AOC_DIR|NX_SIGN|token|password)\\b");

    private static final Pattern HEX32 = Pattern.compile("[0-9a-fA-F]{32,}");
    private static final Pattern KEYWORD = Pattern.compile("(?i)key|title|master|prod|common|aes|kek|rights");

    /** The part of a game's log a report carries: its first LOG_HEAD lines and its last LOG_TAIL, each line cleaned as Share log's digest is (no keys,
     *  long hex as <hex>) and as the report is (scrub: no paths, file names, e-mail or addresses); lines naming ids, keys or saves left out.
     *  Cut from the start of the tail when longer than LOG_MAX. Null when there is no log or it cannot be read */
    static String logExcerpt(java.io.File log) { return logExcerpt(log, LOG_MAX); }

    /** 3DECKER-NX: as logExcerpt, within max characters (a smaller one when the Worker refused the first as too big; the crash header still kept) */
    static String logExcerpt(java.io.File log, int LOG_MAX) {
        if (log == null || !log.isFile()) return null;
        java.util.List<String> head = new java.util.ArrayList<>(); java.util.ArrayDeque<String> tail = new java.util.ArrayDeque<>(); int n = 0;
        java.util.List<String> crash = new java.util.ArrayList<>(); int crashLeft = 0;
        java.util.ArrayDeque<String> before = new java.util.ArrayDeque<>(), reds = new java.util.ArrayDeque<>();   // the last lines after the head, the last [RED] lines
        java.util.List<String> pre = new java.util.ArrayList<>(), preRed = new java.util.ArrayList<>();   // as they were at the last CRASH line
        try (java.io.BufferedReader r = new java.io.BufferedReader(new java.io.InputStreamReader(new java.io.FileInputStream(log), StandardCharsets.UTF_8))) {
            for (String l; (l = r.readLine()) != null; n++) {
                if (l.contains("[dm] CRASH")) {
                    crash.clear(); crash.add(l); crashLeft = LOG_CRASH - 1;
                    pre = new java.util.ArrayList<>(before); preRed = new java.util.ArrayList<>(reds); preRed.removeAll(pre);
                }
                else if (crashLeft > 0) { if (l.startsWith("[dm] thread 0x")) crashLeft = 0; else { crash.add(l); crashLeft--; } }   // the dump's first thread ends the header
                if (n < LOG_HEAD) head.add(l);
                else {
                    tail.addLast(l); if (tail.size() > LOG_TAIL) tail.removeFirst();
                    before.addLast(l); if (before.size() > LOG_BEFORE) before.removeFirst();
                    if (l.contains("[RED]")) { reds.addLast(l); if (reds.size() > LOG_RED) reds.removeFirst(); }
                }
            }
        } catch (java.io.IOException | RuntimeException e) { return null; }
        StringBuilder h = new StringBuilder(), t = new StringBuilder();
        for (String l : head) clean(l, h);
        for (String l : tail) clean(l, t);
        int skipped = n - head.size() - tail.size();
        String mid = skipped > 0 ? "… (" + skipped + " lines not sent) …\n" : "";
        StringBuilder c = new StringBuilder();
        for (String l : crash) clean(l, c);
        if (!c.toString().isEmpty() && !preRed.isEmpty()) { c.append("… ([RED] lines before the crash) …\n"); for (String l : preRed) clean(l, c); }
        if (!c.toString().isEmpty() && !pre.isEmpty()) { c.append("… (the lines before the crash) …\n"); for (String l : pre) clean(l, c); }
        int room = LOG_MAX - h.length() - mid.length();
        if (room < 0) {   // the head cut on a line's end, never inside a line (or a character's two halves)
            int cut = h.lastIndexOf("\n", Math.max(0, LOG_MAX / 4));
            h.setLength(Math.max(0, cut + 1)); room = LOG_MAX - h.length() - mid.length();
        }
        String ts = cutTail(t.toString(), room);
        String cs = c.toString();
        // 3DECKER-NX: the crash header the tail lost goes before the tail, and the tail gives up its oldest lines for it
        String first = cs.indexOf('\n') > 0 ? cs.substring(0, cs.indexOf('\n')) : cs;
        if (cs.length() >= room / 2) {   // a header longer than half the room keeps its first lines (the CRASH line, fault, crash thread and bt come first)
            int cut = cs.lastIndexOf('\n', Math.max(0, room / 2 - 1));
            cs = cut > 0 ? cs.substring(0, cut + 1) : "";
        }
        if (!first.isEmpty() && !cs.isEmpty() && !ts.contains(first) && h.indexOf(first) < 0) {   // not when the head or the tail already has it
            String at = "… (the crash, from further up) …\n" + cs + "… (the end of the log) …\n";
            ts = at + cutTail(t.toString(), room - at.length());
        }
        return (h + mid + ts).trim();
    }

    private static String cutTail(String ts, int room) {
        if (ts.length() > room) { ts = ts.substring(ts.length() - Math.max(0, room)); int nl = ts.indexOf('\n'); if (nl >= 0) ts = ts.substring(nl + 1); }
        return ts;
    }

    private static void clean(String l, StringBuilder out) {
        if (LOG_DROP.matcher(l).find() || (HEX32.matcher(l).find() && KEYWORD.matcher(l).find())) return;   // a key's line (as LogDigest.keyLike) is never sent
        String c = HEX32.matcher(scrub(l, 500)).replaceAll("<hex>");   // whole paths first (spaces and all), then long hex
        // An environment line's value that held a path is sent as <path> alone: a path with spaces (a folder named by the player) ends the PATH match at its first space
        java.util.regex.Matcher env = ENV_PATH.matcher(c);
        if (env.find()) c = c.substring(0, env.end());
        c = PATH_REST.matcher(c).replaceAll("<path>");   // and any path's rest after a space ("<path> SWITCH/MY GAMES/game.nup; pack ..."), up to a ; or the line's end
        if (!c.isEmpty()) out.append(c).append('\n');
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

    private static final Pattern PATH_REST = Pattern.compile("<path>\\s[^;\\n]*/[^;\\n]*");
    private static final Pattern ENV_PATH = Pattern.compile("\\benv [A-Z0-9_]+=<path>");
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
