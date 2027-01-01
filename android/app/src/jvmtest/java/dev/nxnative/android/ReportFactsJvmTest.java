package dev.nxnative.android;

import java.io.File;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.Map;

/** 3DECKER-NX: a[0]: a run's log. Prints the lines that a crash report takes from it (Feedback.fromLog, then report), the same without the log, and the log's excerpt. Run by dm/tools/tests/test_report_facts.py */
public final class ReportFactsJvmTest {
    public static void main(String[] a) throws Exception {
        Map<String, String> f = Feedback.fromLog(new File(a[0]));
        for (int i = 1; i + 1 < a.length; i += 2) f.put(a[i], a[i + 1]);   // as if something else had made the line
        String r = Feedback.report(Feedback.Kind.CRASH, 0, f);
        String all = r + "\n--\n" + Feedback.withoutLog(r) + "\n--\n" + Feedback.logExcerpt(new File(a[0]));
        System.out.write(all.getBytes(StandardCharsets.UTF_8)); System.out.flush();
    }
}
