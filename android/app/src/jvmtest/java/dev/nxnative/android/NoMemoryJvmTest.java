package dev.nxnative.android;

import java.io.File;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.LinkedHashMap;
import java.util.Map;

/** test_android_no_memory.py: args: a log, a folder. What a report, a kept one and Share log's copy say of it */
public final class NoMemoryJvmTest {
    public static void main(String[] a) throws Exception {
        File log = new File(a[0]), out = new File(a[1]);
        String raw = new String(Files.readAllBytes(log.toPath()), StandardCharsets.UTF_8), x = Feedback.logExcerpt(log);
        write(out, "excerpt", x);
        write(out, "again", Feedback.NoMemory.text(x));
        write(out, "picked", Feedback.textExcerpt(raw, 400_000));
        StringBuilder lines = new StringBuilder(), share = new StringBuilder();
        for (String l : raw.split("\n")) {
            Map<String, String> f = new LinkedHashMap<>(); f.put("crash_line", l); f.put("crash_native", l);
            lines.append(Feedback.report(Feedback.Kind.CRASH, 0, f)).append('\n');
            String c = Feedback.cleanLine(l, 0, new Feedback.Folders(new String[0], d -> null)); if (c != null) share.append(c).append('\n');
        }
        write(out, "report", lines.toString());
        write(out, "share", share.toString());
        File kept = new File(out, "kept");   // as a version of before kept it
        Unsent.keep(kept, Feedback.Kind.CRASH, "t", "crash_line: " + raw.split("\n")[1], "", raw, 0, 1000, false);
        Unsent.One o = Unsent.list(kept, 2000).get(0);
        write(out, "unsent", o.report + "\n" + o.log);
        Unsent.forget(kept, o.title, o.report, o.what, 2000);
        if (!Unsent.list(kept, 2000).isEmpty()) throw new AssertionError("sent, and still kept");
    }

    private static void write(File d, String n, String s) throws Exception { Files.write(new File(d, n).toPath(), s.getBytes(StandardCharsets.UTF_8)); }
}
