package dev.nxnative.android;

import java.util.Locale;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * 3DECKER-NX: which phones are alike and what a driver is called, for "It works for others" (WorksFor). The same rules as tools/compat/works_for.py, which writes
 * the file: a change here goes there too (dm/tools/tests/test_works_for.py runs both on the same names). No Android classes (JVM test).
 */
final class WorksMatch {
    private WorksMatch() {}

    private static final Pattern ADRENO = Pattern.compile("Adreno\\D*(\\d{3})"), MALI = Pattern.compile("(?:Mali-|Immortalis-)G(\\d+)");

    /** The GPUs that share drivers and behave alike; "" when not known */
    static String family(String gpu) {
        if (gpu == null) return "";
        Matcher m = ADRENO.matcher(gpu);
        if (m.find()) {
            int n = Integer.parseInt(m.group(1));
            if (n < 700) return n < 600 ? "" : n < 640 ? "Adreno 610-630" : "Adreno 640-690";
            if (n < 800) return n <= 720 ? "Adreno 710-720" : "Adreno 725-750";
            return n < 830 ? "Adreno 810-829" : "Adreno 830-850";
        }
        m = MALI.matcher(gpu);
        if (m.find()) {
            String d = m.group(1);
            int n = d.length() > 4 ? 9999 : Integer.parseInt(d);
            return n < 100 ? "Mali-G57-G78" : n < 720 ? "Mali-G310-G715" : "Mali-G720-G925";
        }
        return gpu.contains("Xclipse") ? "Xclipse" : "";
    }

    /** "Turnip T31v2 (@name) (27.0.0)" is "Turnip T31v2" */
    static String driverName(String s) {
        if (s == null) return "";
        s = s.replaceAll("\\([^()]*\\)", " ").replaceAll("\\([^()]*\\)", " ").replaceAll("[()].*$", "").replaceAll("\\s+", " ").trim();
        return s.length() > 60 ? s.substring(0, 60) : s;
    }

    static boolean sameDriver(String a, String b) { return driverName(a).toLowerCase(Locale.ROOT).equals(driverName(b).toLowerCase(Locale.ROOT)); }
}
