package dev.nxnative.android;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import java.util.zip.ZipEntry;
import java.util.zip.ZipInputStream;

/**
 * 3DECKER-NX: Report from another emulator (OtherEmuReport asks for it): a game the player ran in another app (Cherry Native, Peanuts Native, Eden, Citron...),
 * with that app's own logs and pictures picked on the phone. This part is pure Java (no Android): the answers offered, the report's "key: value" lines, the
 * title, the text of a picked log (a .txt or .log read at its start and end, a Word file's words) cleaned as a game log is (Feedback.textExcerpt: no paths,
 * file names, e-mail, addresses or keys) and the Worker's request body. The Worker's route is /other (3decker-NX-reports worker/otheremu.js).
 */
final class OtherEmu {
    private OtherEmu() {}

    /** The Switch emulators for Android players name most; "Other" asks for its name */
    static final String[] EMULATORS = {"Cherry Native", "Peanuts Native", "Asterwake", "Eden", "Citron", "Sudachi", "Yuzu", "Suyu", "Kenji-NX", "Strato", "Skyline"};
    static final String OTHER = "Other";
    static final String[] CONSOLES = {"Switch 1", "Switch 2", "Other console"};

    /** What happened there: its key (the report's result line), the label the Worker adds and the player's words */
    enum Result {
        WORKS("works", "works", "Works"),
        CRASH("crash", "crash", "Crashes"),
        GRAPHICS("graphics", "graphics", "Graphics problem"),
        SLOW("slow", "performance", "Slow"),
        NO_START("no_start", "no-arranca", "Won't start");

        final String key, label, words;
        Result(String key, String label, String words) { this.key = key; this.label = label; this.words = words; }

        static Result of(String key) {
            for (Result r : values()) if (r.key.equals(key)) return r;
            return null;
        }
    }

    /** All the logs' text a report carries, together (the Worker takes 530,000 characters) */
    static final int LOG_TOTAL = 512 * 1024;
    /** A picked log is read at its first and last this many bytes (a big emulator log keeps how it started and how it ended) */
    static final int READ_HEAD = 1 << 20, READ_TAIL = 1 << 20;
    /** A Word file's document.xml is read up to this many bytes */
    static final int DOCX_XML_MAX = 16 << 20;
    static final int MAX_IMAGES = 3, MAX_LOGS = 5;
    /** A picture is sent as a JPEG of at most this side and size (the Worker refuses bigger) */
    static final int IMAGE_SIDE = 1280, IMAGE_MAX_BYTES = 700 * 1024;

    /** The report's lines: format and category first, then each fact (empty ones left out), each scrubbed as a game report's (Feedback.scrub) */
    static String report(Result r, Map<String, String> facts) {
        Map<String, String> m = new LinkedHashMap<>();
        m.put("format", String.valueOf(Feedback.FORMAT));
        m.put("category", "other_emu");
        m.put("result", r.key);
        if (facts != null) m.putAll(facts);
        StringBuilder s = new StringBuilder();
        for (Map.Entry<String, String> e : m.entrySet()) {
            String v = Feedback.scrub(e.getValue(), 300);
            if (!v.isEmpty()) s.append(e.getKey()).append(": ").append(v).append('\n');
        }
        return s.toString().trim();
    }

    /** "[Other emulator] Mario Kart World · Cherry Native 1.2.0 · Mali-G720" */
    static String title(String game, String emulator, String version, String gpu) {
        StringBuilder t = new StringBuilder("[Other emulator] ").append(Feedback.scrub(game, 80));
        String e = Feedback.scrub(((emulator == null ? "" : emulator) + " " + (version == null ? "" : version)).trim(), 60);
        if (!e.isEmpty()) t.append(" · ").append(e);
        if (gpu != null && !gpu.trim().isEmpty()) t.append(" · ").append(Feedback.scrub(gpu.replace("Qualcomm ", "").replace("(TM) ", ""), 40));
        return t.toString();
    }

    /** The Worker's request body: {kind, title, report, what, log?, images?}; what scrubbed as a report's words, each picture a JPEG in base64 */
    static String sendBody(String title, String report, String what, String log, List<String> imagesBase64) {
        StringBuilder b = new StringBuilder("{\"kind\":\"other_emu\",\"title\":").append(Feedback.quote(title)).append(",\"report\":").append(Feedback.quote(report))
                .append(",\"what\":").append(Feedback.quote(Feedback.scrubWords(what == null ? "" : what.trim(), 3000)));
        if (log != null && !log.isEmpty()) b.append(",\"log\":").append(Feedback.quote(log));
        if (imagesBase64 != null && !imagesBase64.isEmpty()) {
            b.append(",\"images\":[");
            for (int i = 0; i < imagesBase64.size(); i++) b.append(i == 0 ? "" : ",").append('"').append(imagesBase64.get(i)).append('"');
            b.append(']');
        }
        return b.append('}').toString();
    }

    /** The logs' text a report carries: each log under its own line ("===== Log 2 (docx) ====="), cleaned, its start and end kept within its share of max */
    static String logs(List<String> texts, List<String> kinds, int max) {
        if (texts == null || texts.isEmpty()) return "";
        StringBuilder out = new StringBuilder();
        int n = texts.size();
        for (int i = 0; i < n; i++) {
            String head = "===== Log " + (i + 1) + " (" + kinds.get(i) + ") =====\n";
            int share = (max - out.length()) / (n - i) - head.length() - 2;
            String x = Feedback.textExcerpt(texts.get(i), share);
            if (x.isEmpty()) x = "(empty after cleaning)";
            out.append(head).append(x).append("\n\n");
        }
        String s = out.toString().trim();
        return s.length() > max ? s.substring(0, max) : s;
    }

    /** A picked log's text: all of it when it is small, else its first head bytes and its last tail bytes with a line between (cut on whole lines) */
    static String readHeadTail(InputStream in, int head, int tail) throws IOException {
        byte[] h = new byte[head];
        int got = 0;
        for (int r; got < head && (r = in.read(h, got, head - got)) > 0; ) got += r;
        if (got < head) return text(h, 0, got);
        byte[] ring = new byte[tail];
        long more = 0;
        int at = 0;
        byte[] buf = new byte[64 * 1024];
        for (int r; (r = in.read(buf)) > 0; ) {
            for (int i = 0; i < r; i++) { ring[at] = buf[i]; at = (at + 1) % tail; }
            more += r;
        }
        if (more == 0) return text(h, 0, got);
        byte[] t;
        if (more < tail) t = java.util.Arrays.copyOf(ring, (int) more);
        else { t = new byte[tail]; System.arraycopy(ring, at, t, 0, tail - at); System.arraycopy(ring, 0, t, tail - at, at); }
        String a = text(h, 0, got), b = text(t, 0, t.length);
        if (more <= tail) return a + b;
        int cut = a.lastIndexOf('\n');
        if (cut > 0) a = a.substring(0, cut + 1);
        int nl = b.indexOf('\n');
        if (nl >= 0) b = b.substring(nl + 1);
        return a + "… (" + ((more - tail) / 1024) + " KB in the middle not read) …\n" + b;
    }

    private static String text(byte[] b, int from, int len) {
        int start = from;
        if (len - from >= 3 && (b[0] & 0xff) == 0xEF && (b[1] & 0xff) == 0xBB && (b[2] & 0xff) == 0xBF) start += 3;   // a UTF-8 BOM
        return new String(b, start, len - start, StandardCharsets.UTF_8);
    }

    /** Whether the first bytes of a file read as text (no NUL byte), so a picked file that is not a log is refused, not sent as noise */
    static boolean looksText(String s) {
        int n = Math.min(s.length(), 8192);
        for (int i = 0; i < n; i++) if (s.charAt(i) == 0) return false;
        return true;
    }

    /** A Word file's (.docx) words: its word/document.xml, a paragraph a line; null when it has none */
    static String docxText(InputStream in) throws IOException {
        ZipInputStream z = new ZipInputStream(in);
        for (ZipEntry e; (e = z.getNextEntry()) != null; ) {
            if (!"word/document.xml".equals(e.getName())) continue;
            ByteArrayOutputStream out = new ByteArrayOutputStream();
            byte[] buf = new byte[64 * 1024];
            for (int r; (r = z.read(buf)) > 0 && out.size() < DOCX_XML_MAX; ) out.write(buf, 0, r);
            return xmlText(new String(out.toByteArray(), StandardCharsets.UTF_8));
        }
        return null;
    }

    private static final Pattern PARA_END = Pattern.compile("</w:p>|<w:br\\b[^>]*/>|<w:cr\\b[^>]*/>");
    private static final Pattern TAB = Pattern.compile("<w:tab\\b[^>]*/>");
    private static final Pattern TAG = Pattern.compile("<[^>]*>");
    private static final Pattern ENTITY = Pattern.compile("&(#x[0-9a-fA-F]+|#\\d+|lt|gt|quot|apos|amp);");

    /** Word's XML as text: a paragraph's end and a line break a new line, a tab a tab, the rest of the tags gone, the XML escapes read back */
    static String xmlText(String xml) {
        String t = PARA_END.matcher(xml).replaceAll("\n");
        t = TAB.matcher(t).replaceAll("\t");
        t = TAG.matcher(t).replaceAll("");
        Matcher m = ENTITY.matcher(t);
        StringBuffer s = new StringBuffer();   // the matcher takes a StringBuilder only from Android 14: before it, a picked Word log ended the app (NoSuchMethodError)
        while (m.find()) {
            String g = m.group(1), r;
            switch (g) {
                case "lt": r = "<"; break;
                case "gt": r = ">"; break;
                case "quot": r = "\""; break;
                case "apos": r = "'"; break;
                case "amp": r = "&"; break;
                default:
                    try { int cp = g.startsWith("#x") ? Integer.parseInt(g.substring(2), 16) : Integer.parseInt(g.substring(1)); r = new String(Character.toChars(cp)); }
                    catch (RuntimeException e) { r = ""; }
            }
            m.appendReplacement(s, Matcher.quoteReplacement(r));
        }
        m.appendTail(s);
        return s.toString().trim();
    }

    /** What a picked file is, from its name's extension and its type: "image", "docx" or "text" (a log, or anything read as text) */
    static String kind(String name, String mime) {
        String n = name == null ? "" : name.toLowerCase(java.util.Locale.ROOT), t = mime == null ? "" : mime.toLowerCase(java.util.Locale.ROOT);
        if (t.startsWith("image/") || n.matches(".*\\.(jpe?g|png|webp|heic|heif|gif|bmp)$")) return "image";
        if (n.endsWith(".docx") || t.equals("application/vnd.openxmlformats-officedocument.wordprocessingml.document")) return "docx";
        return "text";
    }

    /** The short name of a picked log's type for the report ("log", "txt", "docx"; "text" for anything else): never the file's own name */
    static String logType(String name, String kind) {
        if ("docx".equals(kind)) return "docx";
        String n = name == null ? "" : name.toLowerCase(java.util.Locale.ROOT);
        if (n.endsWith(".log")) return "log";
        if (n.endsWith(".txt")) return "txt";
        return "text";
    }
}
