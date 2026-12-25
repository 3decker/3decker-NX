package dev.nxnative.android;

import java.io.File;
import java.util.LinkedHashMap;
import java.util.Map;

/** LongFrames on the JVM: each argument is a log; prints the report's lines it gives (Feedback.report's, read back), then its sentence and the ms it took. Run by dm/tools/tests/test_android_long_frames.py. */
public final class LongFramesJvmTest {
    public static void main(String[] a) {
        for (String p : a) {
            long t = System.nanoTime();
            LongFrames.Sum s = LongFrames.of(new File(p));
            long ms = (System.nanoTime() - t) / 1_000_000;
            Map<String, String> got = Feedback.parse(Feedback.report(Feedback.Kind.PERFORMANCE, 3, new LinkedHashMap<>(s.facts())));
            got.keySet().removeIf(k -> !k.startsWith("stutter_"));
            System.out.println(got + "\t" + s.words() + "\t" + ms);
        }
    }
}
