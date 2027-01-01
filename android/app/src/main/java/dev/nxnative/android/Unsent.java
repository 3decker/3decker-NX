package dev.nxnative.android;

import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStreamReader;
import java.io.OutputStreamWriter;
import java.io.Reader;
import java.io.Writer;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.StandardCopyOption;
import java.util.ArrayList;
import java.util.List;
import java.util.Properties;

/**
 * 3DECKER-NX (report #1179): the reports whose Send did not work, kept on the phone as they were to be sent, so the app can offer them when it opens again (UnsentOffer).
 * Nothing here sends anything: a kept report goes only when the player presses Send on it. Each is one file of a folder that no backup takes (Context.getNoBackupFilesDir),
 * written whole: the in-game menu's Send a report runs in the game's process. The newest MAX, for KEEP_MS at most. The player's words are kept as a report carries them
 * (Feedback.scrubWords), and the log is the excerpt that would have gone, never the file. Also the answers to the developer's questions that could not be sent (FollowUp).
 * Pure Java, no Android
 */
final class Unsent {
    private Unsent() {}

    static final int MAX = 3;
    static final long KEEP_MS = 14L * 24 * 60 * 60 * 1000;   // from the first time it could not be sent
    /** A post takes no longer than this (three tries of FeedbackFlow.post at their worst): one older whose end nobody wrote was cut off with the app */
    static final long SENDING_MS = 3L * 60 * 1000;
    /** One that failed since the app opened is not offered again at once: at the next start, or later in a very long one */
    static final long REST_MS = 60L * 60 * 1000;
    private static final String END = ".report", PART = ".tmp";

    static final class One {
        final String kind, title, report, what, log;   // kind: Feedback.Kind's name; log: null when none went
        final int cont;                                // the earlier report it continues; 0: none
        final long at, tried;                          // the first and the last time it was tried
        final boolean sending;
        final File file;

        One(String kind, String title, String report, String what, String log, int cont, long at, long tried, boolean sending, File file) {
            this.kind = kind; this.title = title; this.report = report; this.what = what; this.log = log; this.cont = cont; this.at = at; this.tried = tried; this.sending = sending; this.file = file;
        }

        boolean same(String title, String report, String what) { return this.title.equals(title) && Feedback.withoutLog(this.report).equals(Feedback.withoutLog(report)) && this.what.equals(words(what)); }
    }

    private static String words(String what) { return Feedback.scrubWords(what == null ? "" : what.trim(), 3000); }

    /** The report kept, in the place of the same one if it was kept already (its age goes on). sending: its Send runs now; written before it, so a report is not lost when the app closes meanwhile */
    static synchronized void keep(File dir, Feedback.Kind k, String title, String report, String what, String log, int cont, long now, boolean sending) throws IOException {
        long at = now;
        File to = null;
        for (One o : list(dir, now)) if (o.same(title, report, what)) { at = o.at; to = o.file; break; }
        if (!dir.isDirectory() && !dir.mkdirs()) throw new IOException("cannot make " + dir);
        for (int i = 0; to == null; i++) { File f = new File(dir, now + "-" + i + END); if (!f.exists()) to = f; }
        Properties p = new Properties();
        p.setProperty("kind", k.name()); p.setProperty("title", title); p.setProperty("report", report); p.setProperty("what", words(what));
        if (log != null && !log.isEmpty()) p.setProperty("log", log);
        p.setProperty("continues", String.valueOf(cont)); p.setProperty("at", String.valueOf(at)); p.setProperty("tried", String.valueOf(now)); p.setProperty("sending", String.valueOf(sending));
        File part = new File(dir, to.getName() + PART);
        try (Writer w = new OutputStreamWriter(new FileOutputStream(part), StandardCharsets.UTF_8)) { p.store(w, null); }
        catch (IOException e) { part.delete(); throw e; }
        Files.move(part.toPath(), to.toPath(), StandardCopyOption.REPLACE_EXISTING);
        list(dir, now);   // the oldest of too many goes
    }

    /** It was sent, or the player deleted it */
    static synchronized void forget(File dir, String title, String report, String what, long now) {
        for (One o : list(dir, now)) if (o.same(title, report, what)) o.file.delete();
    }

    /** What is kept, the newest first; what is too old, too many or cannot be read is deleted */
    static synchronized List<One> list(File dir, long now) {
        List<One> l = new ArrayList<>();
        File[] files = dir.listFiles();
        if (files == null) return l;
        for (File f : files) {
            if (!f.getName().endsWith(END)) { if (now - f.lastModified() > SENDING_MS) f.delete(); continue; }   // a write that was cut off
            One o = read(f);
            if (o == null || now - o.at > KEEP_MS) f.delete(); else l.add(o);
        }
        l.sort((x, y) -> x.at != y.at ? Long.compare(y.at, x.at) : y.file.getName().compareTo(x.file.getName()));
        while (l.size() > MAX) l.remove(l.size() - 1).file.delete();
        return l;
    }

    private static One read(File f) {
        Properties p = new Properties();
        try (Reader r = new InputStreamReader(Files.newInputStream(f.toPath()), StandardCharsets.UTF_8)) {
            p.load(r);
            String kind = p.getProperty("kind", ""), title = p.getProperty("title"), report = p.getProperty("report");
            Feedback.Kind.valueOf(kind);
            if (title == null || report == null) return null;
            // 3DECKER-NX: one kept by a version of before 2.1.6 still has the game's memory in its log, and which amiibo was placed
            return new One(kind, title, Feedback.NoMemory.text(Feedback.amiibo(report)), p.getProperty("what", ""), Feedback.NoMemory.text(Feedback.amiibo(p.getProperty("log"))), Integer.parseInt(p.getProperty("continues", "0")),
                    Long.parseLong(p.getProperty("at")), Long.parseLong(p.getProperty("tried")), Boolean.parseBoolean(p.getProperty("sending")), f);
        } catch (IOException | IllegalArgumentException e) { return null; }
    }

    /** The one to offer now, the oldest first; null: none. started: when this process began */
    static One due(File dir, long now, long started) {
        List<One> l = list(dir, now);
        for (int i = l.size() - 1; i >= 0; i--) {
            One o = l.get(i);
            long ago = now - o.tried;
            if (o.sending && ago >= 0 && ago < SENDING_MS) continue;   // on its way (the game's process may be sending it)
            if (o.tried < started || ago > REST_MS || ago < 0) return o;
        }
        return null;
    }

    /** A kept log within max characters: its first lines and its last ones (FeedbackFlow.send asks for a smaller one when the first was too big) */
    static String part(String log, int max) {
        if (log == null || log.length() <= max) return log;
        String cut = "\n… lines not sent …\n";
        int head = log.lastIndexOf('\n', max / 4), tail = log.indexOf('\n', log.length() - (max - Math.max(head, 0) - cut.length()));
        return (head > 0 ? log.substring(0, head) : "") + cut + log.substring(tail < 0 ? log.length() - max / 2 : tail + 1);
    }

    // ---- The answers to the developer's questions (FollowUp): one line each, "report:comment|time|words" ----

    /** The words of an answer that could not be sent; "" when there are none, or they are too old */
    static String answer(String kept, String q, long now) {
        for (String l : kept.split("\n")) {
            String[] f = l.split("\\|", 3);
            if (f.length == 3 && f[0].equals(q) && fresh(f[1], now)) return f[2];
        }
        return "";
    }

    /** The answers kept with this one, the newest MAX; words null or empty: without it */
    static String withAnswer(String kept, String q, String words, long now) {
        StringBuilder b = new StringBuilder();
        int n = 0;
        if (words != null && !words.trim().isEmpty()) { b.append(q).append('|').append(now).append('|').append(words.trim().replace('\n', ' ')); n++; }
        for (String l : kept.split("\n")) {
            String[] f = l.split("\\|", 3);
            if (f.length < 3 || f[0].equals(q) || n >= MAX || !fresh(f[1], now)) continue;
            b.append(n++ > 0 ? "\n" : "").append(l);
        }
        return b.toString();
    }

    private static boolean fresh(String at, long now) {
        try { return now - Long.parseLong(at) <= KEEP_MS; } catch (NumberFormatException e) { return false; }
    }
}
