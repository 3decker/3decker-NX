package dev.nxnative.android;

import java.io.BufferedOutputStream;
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.StandardCopyOption;
import java.util.function.BooleanSupplier;

/**
 * 3DECKER-NX: the copy of a log that Share log and the build log's .zip send: line by line through {@link Feedback#cleanLine}, the reports' own cleaning, so players
 * can attach it to a public issue. The log itself is only read. A line that may hold a key or an account is replaced by a line that says so; nothing is left out in
 * silence. A log of any length: read in pieces, one line in memory. Whatever goes wrong is an IOException, and then there is no copy to send. Pure Java, no Android.
 */
public final class CleanLog {
    /** Copies older than this are deleted ({@link #sweep}) */
    public static final long MAX_AGE = 24L * 3600 * 1000;
    static final String LEFT_OUT = "<a line that may hold a key or an account was left out>";
    /** A line past this many bytes is cut: a file with no line ends must not fill the memory */
    static final int LINE = 16 << 10;
    static final String CUT = " <the rest of this line was left out: it is too long>";

    private CleanLog() {}

    static Feedback.Folders folders(String[] known) { return new Feedback.Folders(known == null ? new String[0] : known, d -> new File(d).list()); }

    /** The copy of a log in dir, under the log's name; it has that name only once it is whole. stop: true when nobody waits for it any more */
    public static File copy(File log, File dir, String[] folders, BooleanSupplier stop) throws IOException {
        if (!dir.isDirectory() && !dir.mkdirs()) throw new IOException("no room for the copy");
        File out = new File(dir, log.getName()), part = File.createTempFile("copy", ".part", dir);
        try {
            try (InputStream in = new FileInputStream(log); OutputStream o = new BufferedOutputStream(new FileOutputStream(part), 64 << 10)) {
                copy(in, log.length(), o, folders(folders), stop);   // a game that runs writes on: the log as it was when this began
            }
            Files.move(part.toPath(), out.toPath(), StandardCopyOption.REPLACE_EXISTING);
            return out;
        } finally {
            part.delete();
        }
    }

    static void copy(InputStream in, long length, OutputStream out, Feedback.Folders folders, BooleanSupplier stop) throws IOException {
        byte[] buf = new byte[64 << 10], line = new byte[LINE];
        int n = 0;
        boolean cut = false;
        while (length > 0) {
            int r = in.read(buf, 0, (int) Math.min(buf.length, length));
            if (r <= 0) break;
            length -= r;
            if (stop != null && stop.getAsBoolean()) throw new IOException("stopped");
            for (int i = 0; i < r; i++) {
                if (buf[i] == '\n') { line(line, n, cut, out, folders); out.write('\n'); n = 0; cut = false; }
                else if (n < LINE) line[n++] = buf[i];
                else cut = true;
            }
        }
        if (n > 0) line(line, n, cut, out, folders);
    }

    private static void line(byte[] b, int n, boolean cut, OutputStream out, Feedback.Folders folders) throws IOException {
        boolean cr = !cut && n > 0 && b[n - 1] == '\r';
        if (cr) n--;
        if (cut) while (n > 0 && (b[n - 1] & 0xC0) == 0x80) n--;   // no half character at the cut
        String l = line(new String(b, 0, n, StandardCharsets.UTF_8), folders);
        out.write((cut ? l + CUT : l).getBytes(StandardCharsets.UTF_8));
        if (cr) out.write('\r');
    }

    /** One line; a failure of the cleaning is never a reason to send the line as it is */
    private static String line(String l, Feedback.Folders folders) throws IOException {
        try {
            String c = Feedback.cleanLine(l, 0, folders);
            return c == null ? LEFT_OUT : c;
        } catch (RuntimeException | StackOverflowError | OutOfMemoryError e) {
            throw new IOException("the private data could not be removed", e);
        }
    }

    /** A text of several lines */
    public static String text(String s, String[] folders) throws IOException { return clean(s, folders(folders)); }

    private static String clean(String s, Feedback.Folders folders) throws IOException {
        byte[] b = s.getBytes(StandardCharsets.UTF_8);
        ByteArrayOutputStream o = new ByteArrayOutputStream(b.length);
        copy(new ByteArrayInputStream(b), b.length, o, folders, null);
        return new String(o.toByteArray(), StandardCharsets.UTF_8);
    }

    /** An env.txt: each line as the engine's own "env NAME=value" line, whose path goes whole, spaces and all */
    public static String env(String s, String[] known) throws IOException {
        Feedback.Folders folders = folders(known);
        StringBuilder b = new StringBuilder();
        for (String l : s.split("\n", -1)) {
            String c = line("env " + l, folders);
            b.append(b.length() > 0 ? "\n" : "").append(c.startsWith("env ") ? c.substring(4) : c);
        }
        return b.toString();
    }

    /** A JSON text (whole, cut or damaged): each string's value is read without its escapes (a path is "\/storage\/..." there), cleaned, and written again when it changed */
    public static String json(String s, String[] known) throws IOException {
        Feedback.Folders folders = folders(known);
        StringBuilder b = new StringBuilder();
        int at = 0;
        for (int i = s.indexOf('"'); i >= 0; i = s.indexOf('"', at)) {
            StringBuilder v = new StringBuilder();
            int e = i + 1;
            for (; e < s.length() && s.charAt(e) != '"'; e++) {
                char c = s.charAt(e);
                if (c != '\\' || e + 1 >= s.length()) { v.append(c); continue; }
                c = s.charAt(++e);
                if (c == 'u' && e + 4 < s.length() && s.substring(e + 1, e + 5).matches("[0-9a-fA-F]{4}")) { v.append((char) Integer.parseInt(s.substring(e + 1, e + 5), 16)); e += 4; }
                else v.append(c == 'n' ? '\n' : c == 'r' ? '\r' : c == 't' ? '\t' : c);
            }
            e = Math.min(s.length(), e + 1);
            String value = v.toString(), c = clean(value, folders);
            b.append(s, at, i).append(c.equals(value) ? s.substring(i, e) : Feedback.quote(c));
            at = e;
        }
        return b.append(s, at, s.length()).toString();
    }

    /** Deletes the copies in dir older than a day, and what an ended process left half written */
    public static void sweep(File dir, long now) {
        File[] l = dir == null ? null : dir.listFiles();
        if (l != null) for (File f : l) if (f.isFile() && now - f.lastModified() > (f.getName().endsWith(".part") ? 3600 * 1000 : MAX_AGE)) f.delete();
    }
}
