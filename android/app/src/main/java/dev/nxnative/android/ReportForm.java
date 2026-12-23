package dev.nxnative.android;

import java.net.URLEncoder;
import java.util.LinkedHashMap;
import java.util.Locale;
import java.util.Map;

/** 3DECKER: "Report this game" (ReportIssue): the GitHub issue form's link with its fields filled from this phone, the game and its settings. GitHub fills an issue form's
 *  field from the link's query parameter of the field's id; a dropdown takes only one of its own options, word for word, so every option here is one of the forms'
 *  (.github/ISSUE_TEMPLATE, written by peanuts/scripts/issue_forms.py; dm/tools/tests/test_report_form.py checks them against the forms). Pure Java, no Android. */
final class ReportForm {
    private ReportForm() {}

    static final String NEW_ISSUE = "https://github.com/3decker/3decker-NX/issues/new";
    static final String WORKS = "8_works_report.yml", PROBLEM = "1_game_problem.yml";
    static final int MAX_URL = 7500;   // GitHub refuses longer links; the settings text is cut first

    static final String SWITCH1 = "Switch 1";
    static final String OTHER_VERSION = "One of these games, but another update or the base game (say which below)";   // issue_forms.OTHER_VERSION
    static final String ANOTHER_GAME = "Another game the app supports, or a Switch 2 game (say which below; not for requests)";   // issue_forms.ANOTHER_GAME
    static final String[] APKS = {"3decker-nx (standard)", "3decker-nx-legacy (Android 10–12)", "3decker-nx-mali (Mali GPU)"};
    static final String[] DEVICES = {"Phone", "Samsung Galaxy Z Fold or Z Flip", "AYN Thor or Odin", "Retroid Pocket (any model, with or without a second screen)",
            "AYANEO Pocket"};
    static final String[] DRIVERS = {"System driver", "Turnip by Mr. Purple (T-numbers, for example T30)", "Turnip Gen8 by StevenMXZ (V-numbers, for example V39)",
            "Another Turnip (mainline Mesa, TurnipZ, Turnip Duo, ...)", "PanVK (Mali)", "RADV (Xclipse)", "Another custom driver"};
    static final String[] RAMS = {"Less than 8 GB", "8 GB (Android may show 7.x GB)", "12 GB", "16 GB", "24 GB or more"};
    static final String OTHER_CHIP = "Another chip, or I don't know";
    /** Adreno number → the form's chip */
    static final Map<String, String> ADRENO = new LinkedHashMap<>();
    static {
        ADRENO.put("840", "Snapdragon 8 Elite Gen 5 (Adreno 840)");
        ADRENO.put("830", "Snapdragon 8 Elite (Adreno 830)");
        ADRENO.put("825", "Snapdragon 8s Gen 4 (Adreno 825)");
        ADRENO.put("750", "Snapdragon 8 Gen 3 (Adreno 750)");
        ADRENO.put("735", "Snapdragon 8s Gen 3 (Adreno 735)");
        ADRENO.put("740", "Snapdragon 8 Gen 2 (Adreno 740)");
        ADRENO.put("730", "Snapdragon 8 Gen 1 or 8+ Gen 1 (Adreno 730)");
        ADRENO.put("660", "Snapdragon 888, 870 or 865 (Adreno 660 or 650)");
        ADRENO.put("650", "Snapdragon 888, 870 or 865 (Adreno 660 or 650)");
    }
    /** Qualcomm SoC model (Build.SOC_MODEL) → the Adreno it has, for a phone whose GPU name the readiness check has not read yet */
    static final Map<String, String> SOC_ADRENO = new LinkedHashMap<>();
    static {
        SOC_ADRENO.put("SM8850", "840"); SOC_ADRENO.put("SM8750", "830"); SOC_ADRENO.put("SM8735", "825"); SOC_ADRENO.put("SM8650", "750");
        SOC_ADRENO.put("SM8635", "735"); SOC_ADRENO.put("SM8550", "740"); SOC_ADRENO.put("SM8475", "730"); SOC_ADRENO.put("SM8450", "730");
        SOC_ADRENO.put("SM8350", "660"); SOC_ADRENO.put("SM8250", "650");
    }
    static final String MEDIATEK = "MediaTek Dimensity or Helio (Mali GPU)", EXYNOS = "Samsung Exynos (Xclipse or Mali GPU)", TENSOR = "Google Tensor";

    /** The form's game option: "<name> <shown version> (<title ID>)", the shown version the profile's display one or "update v<number>" (issue_forms.game_versions) */
    static String gameOption(String name, String titleId, String display, long version) {
        return name + " " + (display != null ? display : "update v" + version) + " (" + titleId + ")";
    }

    /** The form's app version: the newest names itself "(the newest)" (issue_forms.versions) */
    static String release(String version, boolean newest) { return version + (newest ? " (the newest)" : ""); }

    static String apk(String flavor) { return "legacy".equals(flavor) ? APKS[1] : "mali".equals(flavor) ? APKS[2] : APKS[0]; }

    static String device(String manufacturer, String model) {
        String m = (manufacturer + " " + model).toLowerCase(Locale.ROOT);
        if (m.contains("samsung") && (model.toUpperCase(Locale.ROOT).startsWith("SM-F"))) return DEVICES[1];
        if (m.contains("ayn")) return DEVICES[2];
        if (m.contains("retroid")) return DEVICES[3];
        if (m.contains("ayaneo")) return DEVICES[4];
        return DEVICES[0];
    }

    /** The chip from the GPU's name ("Adreno (TM) 750", "Mali-G715", "Samsung Xclipse 940") and the SoC's maker */
    static String chip(String gpu, String socMaker) { return chip(gpu, socMaker, ""); }
    static String chip(String gpu, String socMaker, String socModel) {
        String g = gpu == null ? "" : gpu, s = socMaker == null ? "" : socMaker.toLowerCase(Locale.ROOT);
        if (!g.contains("Adreno") && socModel != null) {
            String a = SOC_ADRENO.get(socModel.toUpperCase(Locale.ROOT).replaceAll("[^A-Z0-9].*", ""));
            if (a != null) g = "Adreno " + a;
        }
        java.util.regex.Matcher m = java.util.regex.Pattern.compile("Adreno\\D*(\\d{3})").matcher(g);
        if (m.find()) { String c = ADRENO.get(m.group(1)); return c != null ? c : OTHER_CHIP; }
        if (g.contains("Xclipse") || s.contains("samsung")) return EXYNOS;
        if (s.contains("google")) return TENSOR;
        if (g.contains("Mali") || g.contains("Immortalis") || s.contains("mediatek")) return MEDIATEK;
        return OTHER_CHIP;
    }

    static String ram(long bytes) {
        double gb = bytes / (1024.0 * 1024 * 1024);
        return gb < 7 ? RAMS[0] : gb < 10 ? RAMS[1] : gb < 14 ? RAMS[2] : gb < 20 ? RAMS[3] : RAMS[4];
    }

    static String android(int sdk) {
        if (sdk < 29) return "Older than Android 10";
        if (sdk > 37) return "Newer than Android 17";
        switch (sdk) {
            case 29: return "Android 10";
            case 30: return "Android 11";
            case 31: case 32: return "Android 12 or 12L";
            default: return "Android " + (sdk - 20);   // 33 → 13 … 37 → 17
        }
    }

    /** The driver's kind from its name as Settings › GPU driver lists it (null or "System": the system driver) */
    static String driver(String name) {
        if (name == null || name.isEmpty() || name.equalsIgnoreCase("system")) return DRIVERS[0];
        String n = name.toLowerCase(Locale.ROOT);
        if (n.contains("panvk")) return DRIVERS[4];
        if (n.contains("radv")) return DRIVERS[5];
        if (n.contains("purple") || name.matches("(?i).*\\bT\\d{1,3}\\b.*")) return DRIVERS[1];
        if (n.contains("gen8") || n.contains("stevenmxz") || name.matches("(?i).*\\bV\\d{1,3}\\b.*")) return DRIVERS[2];
        if (n.contains("turnip") || n.contains("mesa")) return DRIVERS[3];
        return DRIVERS[6];
    }

    /** The box app_details: "<key>: <value>" a line, then "Settings:" and the settings a line (tools/compat/compat_table.py reads it back) */
    static String details(Map<String, String> lines, String settings) {
        StringBuilder s = new StringBuilder();
        for (Map.Entry<String, String> e : lines.entrySet()) s.append(e.getKey()).append(": ").append(e.getValue()).append('\n');
        s.append("Settings:\n").append(settings == null || settings.isEmpty() ? "all as they came" : settings);
        return s.toString();
    }

    /** The issue link: the form, the title and each field (empty values left out), the settings text (key "values" or "extra") cut so the link stays under MAX_URL */
    static String url(String form, String title, Map<String, String> fields, String longKey) {
        Map<String, String> f = new LinkedHashMap<>(fields);
        String longText = f.remove(longKey);
        StringBuilder u = new StringBuilder(NEW_ISSUE).append("?template=").append(enc(form)).append("&title=").append(enc(title));
        for (Map.Entry<String, String> e : f.entrySet())
            if (e.getValue() != null && !e.getValue().isEmpty()) u.append('&').append(e.getKey()).append('=').append(enc(e.getValue()));
        if (longText != null && !longText.isEmpty()) {
            String t = longText;
            while (!t.isEmpty() && u.length() + longKey.length() + 2 + enc(t).length() > MAX_URL) t = t.substring(0, Math.max(0, t.lastIndexOf('\n')));
            if (!t.isEmpty()) u.append('&').append(longKey).append('=').append(enc(t));
        }
        return u.toString();
    }

    /** The charset by name: the overload that takes a Charset is Android 13's, and this runs from Android 10 (Open GitHub) */
    static String enc(String s) {
        try { return URLEncoder.encode(s, "UTF-8").replace("+", "%20"); } catch (java.io.UnsupportedEncodingException e) { throw new IllegalStateException(e); }
    }
}
