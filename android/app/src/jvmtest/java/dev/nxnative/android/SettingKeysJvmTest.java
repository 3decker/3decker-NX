package dev.nxnative.android;

/** SettingKeys, the per-game settings registry: the lists its consumers read, one line each (test_android_setting_keys.py compares them with the lists they replaced) */
public final class SettingKeysJvmTest {
    public static void main(String[] a) {
        System.out.println("report\t" + String.join(",", SettingKeys.keys(SettingKeys.S1 | SettingKeys.REPORT)));
        System.out.println("reset_also\t" + String.join(",", SettingKeys.keys(SettingKeys.S1 | SettingKeys.RESET, SettingKeys.REPORT)));
        System.out.println("s2\t" + String.join(",", SettingKeys.keys(SettingKeys.S2)));
        StringBuilder b = new StringBuilder();
        for (java.util.Map.Entry<String, Character> e : SettingsCode.KEYS.entrySet()) b.append(b.length() > 0 ? "," : "").append(e.getKey()).append(':').append(e.getValue());
        System.out.println("share\t" + b);
        System.out.println("ctl\t" + String.join(",", dev.peanuts.ctl.Settings.KEYS));
        for (String s : new String[] {"res_preset", "driver", "upscaler", "hold60", "fps_cap", "drs", "vegetation", "skip_layers", "pso_async", "option.DM_FAST", "nothing"})
            for (boolean dlss : new boolean[] {false, true})
                System.out.println("rec " + s + " " + dlss + "\t" + String.join(",", new java.util.TreeSet<>(Recommend.prefKeys(s, dlss))));
    }
}
