package dev.nxnative.android;

import java.io.File;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;

/** test_sent_log.py: args: a log, where to write a report's part of it, where a question's */
public final class GpuStopJvmTest {
    public static void main(String[] a) throws Exception {
        File log = new File(a[0]);
        Files.write(new File(a[1]).toPath(), Feedback.reportLog(log).getBytes(StandardCharsets.UTF_8));
        Files.write(new File(a[2]).toPath(), Feedback.logExcerpt(log, 48_000).getBytes(StandardCharsets.UTF_8));
    }
}
