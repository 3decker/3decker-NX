package dev.nxnative.android;

import java.io.File;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.List;

/**
 * Which lines of a log a report carries, on the JVM: for each line of the file a[0] (a whole log line) its kind and what of it a report would say, a tab between.
 * a[1]: words added to Feedback.logKinds, or "step": the lines are in a step's own log. Run by dm/tools/tests/test_report_lines.py.
 */
public final class ReportLinesJvmTest {
    public static void main(String[] a) throws Exception {
        boolean step = a.length > 1 && a[1].equals("step");
        if (a.length > 1 && !step) Feedback.logKinds += " " + a[1];
        List<String> in = Files.readAllLines(new File(a[0]).toPath(), StandardCharsets.UTF_8);
        File dir = Files.createTempDirectory("report").toFile(), logs = new File(dir, "logs");
        logs.mkdir();
        File log = new File(step ? logs : dir, step ? "rewrite.log" : "game.log");
        for (String l : in) {
            Files.write(log.toPath(), ("[nxlaunch] build x\n" + l.replace("<CR>", "\r").replace("<LF>", "\n") + "\n").getBytes(StandardCharsets.UTF_8));
            String x = Feedback.logExcerpt(log);
            System.out.println(Feedback.kind(l) + "\t" + (x + "\n").substring(x.indexOf("build x") + 7).trim().replace('\n', '|'));
        }
        log.delete(); logs.delete(); dir.delete();
    }
}
