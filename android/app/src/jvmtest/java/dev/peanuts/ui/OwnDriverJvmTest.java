package dev.peanuts.ui;

import java.nio.file.Files;
import java.nio.file.Paths;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;

/** 3DECKER-NX: OwnDriver on the JVM (peanuts/tests/test_driver_page.py): args[0] = GitHub's recorded releases of 3decker/3decker-NX; prints "ok <n>" or throws */
public final class OwnDriverJvmTest {
    private static int n;

    private static void eq(Object want, Object got) {
        n++;
        if (!String.valueOf(want).equals(String.valueOf(got))) throw new AssertionError("\nwant: " + want + "\n got: " + got);
    }

    private static String refs(String... tags) {
        StringBuilder b = new StringBuilder("[");
        for (String t : tags) b.append(b.length() > 1 ? "," : "").append("{\"ref\":\"refs/tags/").append(t).append("\",\"object\":{\"type\":\"commit\"}}");
        return b.append(']').toString();
    }

    public static void main(String[] args) throws Exception {
        // who sees it
        for (String g : new String[] {"Adreno 750", "Adreno (TM) 650"}) eq(true, OwnDriver.offered(g));
        for (String g : new String[] {null, "", "Mali-G715", "Immortalis-G925", "Xclipse 940", "PowerVR D-Series DXT-48-1536"}) eq(false, OwnDriver.offered(g));
        // the published notes' table
        eq("0", OwnDriver.advice("Adreno 750").kind);
        eq(true, OwnDriver.advice("Adreno 650").text.contains("Turnip R2"));
        for (int m : new int[] {825, 830, 840}) eq(true, OwnDriver.advice("Adreno " + m).text.contains("Turnip R4"));
        for (int m : new int[] {620, 810, 845, 850}) eq("We do not recommend it for your GPU yet.", OwnDriver.advice("Adreno (TM) " + m).text);
        for (String g : new String[] {"Adreno 740", "Adreno 642L", "Adreno 619", null}) eq(OwnDriver.UNTESTED, OwnDriver.advice(g).kind);
        java.util.Set<Integer> seen = new java.util.HashSet<>();
        for (OwnDriver.Advice a : OwnDriver.ADVICE) for (int m : a.adreno) eq(true, seen.add(m));   // a model in one row only

        // the tags: this driver's only, newest first, five at most
        eq("[2026.12.28]", OwnDriver.dates(refs("turnip-2026.12.28")));
        eq("[2027.02.01, 2027.01.15.2, 2027.01.15, 2026.12.28]", OwnDriver.dates(refs("turnip-2026.12.28", "turnip-2027.01.15", "turnip-2027.01.15.2", "turnip-2027.02.01", "turnip-test", "turnip-2027.03.01-rc", "v2.0.3")));
        eq("[2027.01.07, 2027.01.06, 2027.01.05, 2027.01.04, 2027.01.03]", OwnDriver.dates(refs("turnip-2027.01.01", "turnip-2027.01.02", "turnip-2027.01.03", "turnip-2027.01.04", "turnip-2027.01.05", "turnip-2027.01.06", "turnip-2027.01.07")));
        eq("[]", OwnDriver.dates("[]"));
        try { OwnDriver.dates("{\"message\":\"Not Found\"}"); throw new AssertionError("not a list"); } catch (IllegalArgumentException e) { n++; }

        // the recorded releases: only the driver's own, only its zip, with GitHub's digest
        List<?> rel = (List<?>) dev.peanuts.ctl.Json.read(new String(Files.readAllBytes(Paths.get(args[0])), "UTF-8"));
        int found = 0;
        String own = null;
        for (Object r : rel) {
            String json = dev.peanuts.ctl.Json.write(r);
            OwnDriver.Found f = OwnDriver.found(json);
            if (f == null) continue;
            found++; own = json;
            eq("2026.12.28", f.date); eq(true, f.prerelease); eq(2755468L, f.size);
            eq("3decker-NX-Turnip-2026.12.28.zip", f.file);
            eq("https://github.com/3decker/3decker-NX/releases/download/turnip-2026.12.28/3decker-NX-Turnip-2026.12.28.zip", f.url);
            eq("0ae6b6390d36d4da4c5faeafc7f0fc8a295dfbe258fe766418178790ef98e2e1", f.sha256);
        }
        eq(1, found);
        eq(null, OwnDriver.found(own.replace("sha256:0ae6", "sha256:zzz6")));   // no usable digest: not offered
        eq(null, OwnDriver.found(own.replace("download/turnip-2026.12.28/3decker-NX-Turnip-2026.12.28.zip", "download/v2.0.3/3decker-NX-Turnip-2026.12.28.zip")));   // another release's file
        eq(null, OwnDriver.found(own.replace("github.com/3decker/3decker-NX/", "example.org/3decker/3decker-NX/")));
        eq(null, OwnDriver.found(own.replace("2026.12.28.zip", "2026.12.28.apk")));
        eq(null, OwnDriver.found(own.replaceAll("\"draft\": ?false", "\"draft\":true")));

        // what is installed, and a newer date
        eq("2026.12.28", OwnDriver.installedDate("3decker-NX Turnip 2026.12.28")); eq(null, OwnDriver.installedDate("Turnip v27.0.0-R2"));
        List<String> have = Arrays.asList("Turnip v27.0.0-R2", "3decker-NX Turnip 2026.12.28", "3decker-NX Turnip 2027.01.15");
        eq("2027.01.15", OwnDriver.newest(have)); eq("2027.02.01", OwnDriver.newest(Arrays.asList("v2.0.4", "turnip-2027.02.01", "turnip-2026.12.28")));
        eq(null, OwnDriver.newest(Collections.singletonList("v2.0.4")));
        eq("2027.02.01", OwnDriver.newer("2027.02.01", have)); eq(null, OwnDriver.newer("2027.01.15", have)); eq(null, OwnDriver.newer("2026.12.28", have));
        eq(null, OwnDriver.newer("2027.02.01", Collections.singletonList("Turnip v27.0.0-R2"))); eq(null, OwnDriver.newer(null, have));
        System.out.println("ok " + n);
    }
}
