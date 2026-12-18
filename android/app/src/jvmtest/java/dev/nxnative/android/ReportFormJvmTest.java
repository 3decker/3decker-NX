package dev.nxnative.android;

import java.net.URLDecoder;
import java.nio.charset.StandardCharsets;
import java.util.LinkedHashMap;
import java.util.Map;

/** 3DECKER: ReportForm on the JVM (dm/tools/tests/test_report_form.py): the mapping from the phone to the forms' options and the link. With "options" as its argument it
 *  prints every option ReportForm can put in a dropdown, one a line, for the test to find in the forms. */
public final class ReportFormJvmTest {
    private static void eq(Object want, Object got, String what) {
        if (!want.equals(got)) throw new AssertionError(what + ": want <" + want + "> got <" + got + ">");
    }

    public static void main(String[] args) {
        if (args.length > 0 && args[0].equals("options")) { options(); return; }
        eq("Snapdragon 8 Gen 3 (Adreno 750)", ReportForm.chip("Adreno (TM) 750", "QTI"), "chip 750");
        eq("Snapdragon 8 Elite (Adreno 830)", ReportForm.chip("Adreno (TM) 830", "QTI"), "chip 830");
        eq(ReportForm.OTHER_CHIP, ReportForm.chip("Adreno (TM) 610", "QTI"), "chip 610");
        eq(ReportForm.MEDIATEK, ReportForm.chip("Mali-G715", "Mediatek"), "chip mali");
        eq(ReportForm.EXYNOS, ReportForm.chip("Samsung Xclipse 940", "Samsung"), "chip xclipse");
        eq(ReportForm.TENSOR, ReportForm.chip("Mali-G715", "Google"), "chip tensor");
        eq(ReportForm.OTHER_CHIP, ReportForm.chip(null, ""), "chip unknown");
        eq("Snapdragon 8 Gen 3 (Adreno 750)", ReportForm.chip(null, "QTI", "SM8650"), "chip by soc");
        eq("Snapdragon 8 Elite (Adreno 830)", ReportForm.chip("", "QTI", "SM8750-AB"), "chip by soc variant");
        eq(ReportForm.OTHER_CHIP, ReportForm.chip(null, "QTI", "SM6375"), "chip unknown soc");
        eq("Samsung Galaxy Z Fold or Z Flip", ReportForm.device("samsung", "SM-F956U"), "fold");
        eq("Phone", ReportForm.device("samsung", "SM-S928U"), "s24");
        eq("AYN Thor or Odin", ReportForm.device("AYN", "Odin2"), "ayn");
        eq("12 GB", ReportForm.ram(11L * 1024 * 1024 * 1024), "ram 11");
        eq("8 GB (Android may show 7.x GB)", ReportForm.ram((long) (7.4 * 1024 * 1024 * 1024)), "ram 7.4");
        eq("Android 12 or 12L", ReportForm.android(32), "sdk 32");
        eq("Android 16", ReportForm.android(36), "sdk 36");
        eq("Android 10", ReportForm.android(29), "sdk 29");
        eq("Newer than Android 17", ReportForm.android(38), "sdk 38");
        eq("System driver", ReportForm.driver(null), "driver none");
        eq("Turnip Gen8 by StevenMXZ (V-numbers, for example V39)", ReportForm.driver("Turnip Gen8 V39"), "driver v39");
        eq("Turnip by Mr. Purple (T-numbers, for example T30)", ReportForm.driver("Turnip T30"), "driver t30");
        eq("Another Turnip (mainline Mesa, TurnipZ, Turnip Duo, ...)", ReportForm.driver("TurnipZ 25.3"), "driver turnipz");
        eq("Another custom driver", ReportForm.driver("Qualcomm 819"), "driver other");
        eq("3decker-nx-mali (Mali GPU)", ReportForm.apk("mali"), "apk mali");
        eq("3decker-nx (standard)", ReportForm.apk("standard"), "apk std");
        eq("Mario Kart 8 Deluxe 3.0.3 (0100152000022000)", ReportForm.gameOption("Mario Kart 8 Deluxe", "0100152000022000", "3.0.3", 1), "game shown");
        eq("Some Game update v65536 (0100000000000000)", ReportForm.gameOption("Some Game", "0100000000000000", null, 65536), "game number");
        eq("1.3.3 (the newest)", ReportForm.release("1.3.3", true), "release");

        Map<String, String> f = new LinkedHashMap<>();
        f.put("game", "A & B 1.0 (0100000000000000)");
        f.put("empty", "");
        f.put("values", "line one\nline two");
        String u = ReportForm.url(ReportForm.WORKS, "A works", f, "values");
        eq(true, u.startsWith("https://github.com/3decker/3decker-NX/issues/new?template=8_works_report.yml&title=A%20works&game=A%20%26%20B"), "url start " + u);
        eq(false, u.contains("empty="), "url empty left out");
        eq("line one\nline two", URLDecoder.decode(u.substring(u.indexOf("&values=") + 8), StandardCharsets.UTF_8), "url values");
        StringBuilder big = new StringBuilder();
        for (int i = 0; i < 2000; i++) big.append("setting ").append(i).append(" = on\n");
        f.put("values", big.toString());
        String cut = ReportForm.url(ReportForm.WORKS, "A works", f, "values");
        eq(true, cut.length() <= ReportForm.MAX_URL, "url cut " + cut.length());
        eq(true, cut.contains("&values=setting%200%20%3D%20on"), "url cut keeps the first lines");
        Map<String, String> d = new LinkedHashMap<>();
        d.put("Device", "samsung SM-F956U"); d.put("Driver", "System driver");
        eq("Device: samsung SM-F956U\nDriver: System driver\nSettings:\nFrame rate cap: 30 fps (changed)", ReportForm.details(d, "Frame rate cap: 30 fps (changed)"), "details");
        eq(true, ReportForm.details(d, "").endsWith("Settings:\nall as they came"), "details no settings");
        System.out.println("ReportForm: OK");
    }

    private static void options() {
        java.util.List<String> all = new java.util.ArrayList<>();
        all.add(ReportForm.SWITCH1); all.add(ReportForm.ANOTHER_GAME); all.add(ReportForm.OTHER_VERSION); all.add(ReportForm.OTHER_CHIP);
        all.add(ReportForm.MEDIATEK); all.add(ReportForm.EXYNOS); all.add(ReportForm.TENSOR);
        all.addAll(java.util.Arrays.asList(ReportForm.APKS)); all.addAll(java.util.Arrays.asList(ReportForm.DEVICES));
        all.addAll(java.util.Arrays.asList(ReportForm.DRIVERS)); all.addAll(java.util.Arrays.asList(ReportForm.RAMS));
        all.addAll(ReportForm.ADRENO.values());
        for (int sdk = 28; sdk <= 38; sdk++) all.add(ReportForm.android(sdk));
        for (String s : all) System.out.println(s);
    }
}
