package dev.nxnative.android;

import java.util.LinkedHashMap;
import java.util.Map;

/** SettingsCode: a game's values to a code and back; codes from elsewhere refused when a key or a value is not one the app reads (test_android_settings_code.py) */
public final class SettingsCodeJvmTest {
    public static void main(String[] a) {
        Map<String, Object> p = new LinkedHashMap<>();
        p.put("fps_cap@0100000000010000", 30);
        p.put("ram_saver@0100000000010000", true);
        p.put("ndsr_sharp@0100000000010000", 0.5f);
        p.put("scene_res@0100000000010000", "720p");
        p.put("opt_DM_FAST@0100000000010000", false);
        p.put("gpu_driver@0100000000010000", "turnip");   // not carried
        p.put("fps_cap@0100000000020000", 60);              // another game
        p.put("fps_cap@0100000000010000x", 1);
        String code = SettingsCode.encode("0100000000010000", p);
        System.out.println("code\t" + code);
        SettingsCode.Parsed back = SettingsCode.decode("look: " + code + " ok");
        System.out.println("back\t" + back.titleId + " " + back.values);
        System.out.println("none\t" + SettingsCode.encode("0100000000030000", p));
        String[] bad = {
            enc("0100000000010000|gpu_driver=turnip"), enc("0100000000010000|fps_cap=abc"), enc("0100000000010000|fps_cap=999999"),
            enc("0100000000010000|ram_saver=1"), enc("0100000000010000|scene_res=a b"), enc("01000000000100|fps_cap=30"), "3DNX1.***", "hello",
        };
        StringBuilder b = new StringBuilder();
        for (String x : bad) b.append(SettingsCode.decode(x) == null ? "null " : "PARSED ");
        System.out.println("bad\t" + b.toString().trim());
    }

    static String enc(String s) { return SettingsCode.PREFIX + java.util.Base64.getUrlEncoder().withoutPadding().encodeToString(s.getBytes(java.nio.charset.StandardCharsets.UTF_8)); }
}
