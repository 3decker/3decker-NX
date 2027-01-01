package dev.nxnative.android;

import java.io.File;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

/** Runs WiiULog on a computer for dm/tools/tests/test_android_wiiu_log.py. lines F: what goes of each line of F ("-" when it stays); excerpt F MAX; report CEMU CACHE PATH|- MAX; keep CEMU; tidy CEMU */
public final class WiiULogJvmTest {
    public static void main(String[] a) throws Exception {
        switch (a[0]) {
            case "lines":
                for (String l : new String(Files.readAllBytes(Path.of(a[1])), StandardCharsets.UTF_8).split("\n")) { String c = WiiULog.line(l); System.out.println(c == null ? "-" : c); }
                break;
            case "excerpt": { File f = new File(a[1]); String s = WiiULog.text(f, WiiULog.run(f)); System.out.print(s == null ? "none" : WiiULog.excerpt(s, Integer.parseInt(a[2]))); } break;
            case "report": {
                File f = WiiULog.forReport(new File(a[1]), new File(a[2]), a[3].equals("-") ? null : a[3], Integer.parseInt(a[4]));
                System.out.print(f == null ? "none" : WiiULog.cleaned(f) + "\n" + WiiULog.read(f));
                break;
            }
            case "keep": System.out.print(WiiULog.keepLast(new File(a[1]), 48000)); break;
            case "tidy": WiiULog.tidy(new File(a[1])); break;
            case "switch": System.out.print(Feedback.logExcerpt(new File(a[1]))); break;
            default: throw new IllegalArgumentException(a[0]);
        }
    }
}
