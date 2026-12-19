package dev.nxnative.android;

import java.util.LinkedHashMap;
import java.util.Map;

/**
 * Feedback on the JVM: each argument is scrubbed and printed on its own line ("scrub <text>"); then a sample report, its link's length and the report read back.
 * Run by dm/tools/tests/test_android_feedback.py.
 */
public final class FeedbackJvmTest {
    public static void main(String[] a) {
        for (String s : a) System.out.println("scrub\t" + Feedback.scrub(s, 300));
        Map<String, String> f = new LinkedHashMap<>();
        f.put("game", "Game (0100000000000001)");
        f.put("gpu", "Adreno 750");
        f.put("empty", "");
        f.put("settings", "Resolution: 1x; Upscaler: SGSR 1");
        String r = Feedback.report(Feedback.Kind.PERFORMANCE, 4, f);
        System.out.println("parsed\t" + Feedback.parse(r));
        System.out.println("title\t" + Feedback.title(Feedback.Kind.PERFORMANCE, "Game", "Adreno 750", null, 4));
        StringBuilder big = new StringBuilder();
        for (int i = 0; i < 400; i++) big.append("k").append(i).append(": ").append("x".repeat(40)).append('\n');
        String u = Feedback.url(Feedback.Kind.CRASH, "t", big.toString().trim());
        System.out.println("long\t" + (u.length() <= Feedback.MAX_URL) + " " + u.startsWith(Feedback.NEW_ISSUE + "?template=1_crash.yml&title=t&report=k0%3A"));
        System.out.println("send\t" + Feedback.sendBody(Feedback.Kind.WORKS, "[Works] \"Q\"", "format: 1\nk: v", "line\tone\\ /storage/emulated/0/x.nsp"));
        System.out.println("ram\t" + Feedback.ramGb(7_600_000_000L) + " " + Feedback.ramGb(11L << 30));
    }
}
