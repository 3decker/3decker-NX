package dev.nxnative.android;

import java.io.File;
import java.io.FileInputStream;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * 3DECKER-NX: AppStop, run by dm/tools/tests/test_report_app_stop.py. kind &lt;reason&gt; &lt;background&gt; &lt;description&gt;: the kind; recent &lt;at&gt; &lt;now&gt; &lt;updated&gt;;
 * line &lt;trace file&gt; &lt;classes the app has, with commas&gt;: a report with that line, and the same without the log; put &lt;value&gt;: a report with the line made elsewhere; android &lt;value&gt;: a report with that crash_android
 */
public final class AppStopJvmTest {
    public static void main(String[] a) throws Exception {
        String out;
        if (a[0].equals("kind")) out = String.valueOf(AppStop.kind(Integer.parseInt(a[1]), a[3], a[2].equals("1")));
        else if (a[0].equals("recent")) out = String.valueOf(AppStop.recent(Long.parseLong(a[1]), Long.parseLong(a[2]), Long.parseLong(a[3])));
        else {
            Map<String, String> f = new LinkedHashMap<>();
            if (a[0].equals("put")) f.put(Feedback.APP_STOPPED, a[1]);
            else if (a[0].equals("android")) f.put("crash_android", a[1]);
            else {
                List<String> has = Arrays.asList(a[2].split(","));
                try (InputStream in = new File(a[1]).isFile() ? new FileInputStream(a[1]) : null) { f.put(Feedback.APP_STOPPED, AppStop.line("not responding", in, has::contains)); }
            }
            String r = Feedback.report(Feedback.Kind.CRASH, 0, f);
            out = r + "\n--\n" + Feedback.withoutLog(r);
        }
        System.out.write(out.getBytes(StandardCharsets.UTF_8)); System.out.flush();
    }
}
