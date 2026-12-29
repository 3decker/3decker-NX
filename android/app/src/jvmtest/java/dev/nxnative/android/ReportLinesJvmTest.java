package dev.nxnative.android;

import java.io.File;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.List;

/**
 * Which lines of a log a report carries, on the JVM: for each line of the file a[0] (a whole log line) its kind and what of it a report would say, a tab between.
 * a[1]: words added to Feedback.logKinds. Run by dm/tools/tests/test_report_lines.py.
 */
public final class ReportLinesJvmTest {
    public static void main(String[] a) throws Exception {
        if (a.length > 1) Feedback.logKinds += " " + a[1];
        List<String> in = Files.readAllLines(new File(a[0]).toPath(), StandardCharsets.UTF_8);
        File log = File.createTempFile("game", ".log");
        for (String l : in) {
            Files.write(log.toPath(), ("[nxlaunch] build x\n" + l + "\n").getBytes(StandardCharsets.UTF_8));
            String x = Feedback.logExcerpt(log);
            System.out.println(Feedback.kind(l) + "\t" + (x + "\n").substring(x.indexOf("build x") + 7).trim().replace('\n', '|'));
        }
        log.delete();
    }
}
