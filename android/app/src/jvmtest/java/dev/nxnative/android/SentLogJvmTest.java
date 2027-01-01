package dev.nxnative.android;

import java.io.File;
import java.io.FileOutputStream;
import java.nio.charset.StandardCharsets;

/** test_sent_log.py: args: a log, a folder. Writes what the window shows, and the bodies that Send makes after the game wrote more in its log */
public final class SentLogJvmTest {
    public static void main(String[] a) throws Exception {
        File log = new File(a[0]), out = new File(a[1]);
        SentLog l = SentLog.of(log);
        String shown = l.text();
        write(new File(out, "shown"), shown == null ? "" : shown);
        try (FileOutputStream f = new FileOutputStream(log, true)) { f.write("[dm] a line of later\n".getBytes(StandardCharsets.UTF_8)); }
        write(new File(out, "body"), body(l.text()));
        write(new File(out, "small"), body(Unsent.part(l.text(), 16_000)));
        File kept = new File(out, "kept");
        Unsent.keep(kept, Feedback.Kind.CRASH, "t", "r: 1", "", shown, 0, 1000, false);
        SentLog k = SentLog.kept(Unsent.list(kept, 2000).get(0).log);
        write(new File(out, "keptbody"), body(k == null ? null : k.text()));
        write(new File(out, "none"), body(SentLog.of(null) == null && SentLog.kept(null) == null ? null : "x"));
    }

    private static String body(String log) { return Feedback.sendBody(Feedback.Kind.CRASH, "t", "r: 1", "", log, 0); }

    private static void write(File f, String s) throws Exception { try (FileOutputStream o = new FileOutputStream(f)) { o.write(s.getBytes(StandardCharsets.UTF_8)); } }
}
