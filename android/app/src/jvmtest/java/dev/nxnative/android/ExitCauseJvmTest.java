package dev.nxnative.android;

import java.io.File;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Paths;
import java.util.Map;

/** ExitCause (test_android_exit_cause.py): "cause rules noise errors log|- state reason status desc|-" prints the category and whether blocks are aligned; "fix" and "tombstone" */
public final class ExitCauseJvmTest {
    private static String file(String p) throws IOException { return new String(Files.readAllBytes(Paths.get(p)), StandardCharsets.UTF_8); }

    public static void main(String[] a) throws IOException {
        switch (a[0]) {
            case "cause": {
                int reason = Integer.parseInt(a[6]), status = Integer.parseInt(a[7]);
                String desc = a[8].equals("-") ? null : a[8];
                if (a[4].equals("-")) { System.out.println(ExitCause.of(null, null, a[5], reason, desc) + " false -"); break; }
                LogDigest d = new LogDigest(LogDigest.rules(file(a[1])), LogDigest.noise(file(a[2])));
                d.errors = Errors.table(file(a[3]));
                d.readTail(new File(a[4]), LogDigest.TAIL_BYTES);
                LogDigest.Verdict v = d.verdict(Map.of("state", a[5]), reason, status, desc, false);
                System.out.println(ExitCause.of(v, d, a[5], reason, desc) + " " + d.alignedBlocks + " " + (v.error == null ? "-" : v.error.id));
                break;
            }
            case "fix":   // category choice otherFamily level roomFits aligned maybeMemory
                System.out.println(ExitCause.valueOf(a[1]).fix(a[2].equals("1"), a[3].equals("1"), Integer.parseInt(a[4]), a[5].equals("1"), a[6].equals("1"), a[7].equals("1")));
                break;
            case "unfit":   // category record background
                System.out.println(ExitCause.valueOf(a[1]).tooLittleMemory(ExitNotice.parse(a[2]), a[3].equals("1")));
                break;
            case "tombstone": System.out.println(ExitCause.tombstone(a[1])); break;
            case "lines": for (ExitCause c : ExitCause.values()) if (!c.line.isEmpty()) System.out.println(c.line); System.out.println(ExitCause.GAME_MEMORY_TEXT); break;
            default: throw new IllegalArgumentException(a[0]);
        }
    }
}
