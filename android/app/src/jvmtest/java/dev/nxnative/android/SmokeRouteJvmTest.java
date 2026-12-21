package dev.nxnative.android;

import java.io.File;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

/**
 * SmokeRoute on the JVM, driven by dm/tools/tests/test_android_smoke_route.py. Commands, one per run:
 * <pre>
 * line &lt;test 0|1&gt; &lt;files dir&gt; &lt;title id&gt;   → "line &lt;the DM_PAD_ROUTE line, or none&gt;"
 * drop &lt;test 0|1&gt; [&lt;line&gt;...]            → "drop &lt;true|false&gt; &lt;the lines left, separated by |&gt;"
 * </pre>
 */
public final class SmokeRouteJvmTest {
    public static void main(String[] a) {
        switch (a[0]) {
            case "line": {
                String l = SmokeRoute.line(a[1].equals("1"), new File(a[2]), a[3]);
                System.out.println("line " + (l == null ? "none" : l));
                break;
            }
            case "drop": {
                List<String> user = new ArrayList<>(Arrays.asList(a).subList(2, a.length));
                boolean dropped = SmokeRoute.dropOutsideTest(a[1].equals("1"), user);
                System.out.println("drop " + dropped + " " + String.join("|", user));
                break;
            }
            default: throw new IllegalArgumentException(a[0]);
        }
    }
}
