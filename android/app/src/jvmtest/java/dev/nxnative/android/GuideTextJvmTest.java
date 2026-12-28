package dev.nxnative.android;

import java.nio.charset.Charset;
import java.nio.charset.StandardCharsets;
import java.util.List;

/** GuideText on the JVM (dm/tools/tests/test_android_second_window.py). Prints "ok" or throws */
public final class GuideTextJvmTest {
    private static void check(boolean ok, String what) { if (!ok) throw new AssertionError(what); }

    private static void whole(String s) {
        List<String> p = GuideText.pages(s);
        check(!p.isEmpty() && String.join("", p).equals(s), "nothing lost");
        for (String x : p) check(x.length() <= GuideText.CHARS && x.codePoints().noneMatch(c -> c >= 0xD800 && c < 0xE000), "a page in bounds, no letter cut in two");
    }

    public static void main(String[] args) {
        String acc = "Gu\u00eda\r\nni\u00f1o\rfin\n";
        for (Charset c : new Charset[] {StandardCharsets.UTF_8, Charset.forName("windows-1252"), StandardCharsets.UTF_16}) check(GuideText.decode(acc.getBytes(c)).equals("Gu\u00eda\nni\u00f1o\nfin\n"), c.name());
        check(GuideText.decode("\uFEFFhi".getBytes(StandardCharsets.UTF_8)).equals("hi") && GuideText.decode(new byte[0]).isEmpty(), "a mark, and nothing");
        StringBuilder b = new StringBuilder();
        for (int i = 0; i < 1000; i++) b.append("line ").append(i).append('\n');
        List<String> p = GuideText.pages(b.toString());
        check(p.size() == 9 && p.get(0).endsWith("line 119\n") && p.get(1).startsWith("line 120\n"), "120 lines a page: " + p.size());
        whole(b.toString()); whole(""); whole("\n"); whole("one line");
        StringBuilder one = new StringBuilder("x");
        for (int i = 0; i < 20000; i++) one.append("\uD83D\uDE00");
        whole(one.toString());
        StringBuilder wide = new StringBuilder();
        for (int i = 0; i < 300; i++) wide.append("word ".repeat(40)).append('\n');
        whole(wide.toString());
        check(GuideText.pages(wide.toString()).get(0).endsWith("\n"), "cut at a line's end");
        System.out.println("ok");
    }
}
