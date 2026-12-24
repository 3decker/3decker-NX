package dev.nxnative.android;

import java.io.File;

/** CacheTidy on a folder of made-up cache files: prints what stays, one name a line (dm/tools/tests/test_android_cache_tidy.py) */
public final class CacheTidyJvmTest {
    public static void main(String[] a) throws Exception {
        File d = new File(a[0]);
        long now = 100L * 24 * 3600 * 1000, day = 24L * 3600 * 1000;
        String[][] files = {
            {"vk_pipelines-turnip.bin", "90"},             // old generation: goes
            {"vk_pipelines.bin.lib", "1"},                 // old generation: goes
            {"vk_pipelines-turnip-fp0.bin", "1"},          // a driver not used for 99 days, another written since: goes
            {"vk_pipelines-fp0.bin", "99"},                // the newest of its kind: stays
            {"vk_pipelines-qcom-fp0.bin", "80"},           // 20 days old: stays
            {"vk_pipelines-turnip-fp0.bin.d001", "1"},     // a part of the cache that goes: goes
            {"vk_pipelines-oq-fp0.bin", "20"},             // 80 days old, but its last part was written yesterday: stays
            {"vk_pipelines-oq-fp0.bin.d001", "21"},        // stays with it
            {"vk_pipelines-oq-fp0.bin.d002", "99"},
            {"guest_vk_pipelines-turnip.bin", "2"},        // the only guest cache: stays
            {"vk_pipelines.keys", "1"},                    // a list, not a cache: stays
            {"save.dat", "1"},
        };
        for (String[] f : files) {
            File x = new File(d, f[0]);
            java.nio.file.Files.write(x.toPath(), new byte[1024]);
            x.setLastModified(Long.parseLong(f[1]) * day);
        }
        System.out.println("freed\t" + CacheTidy.tidy(d, now));
        String[] left = d.list();
        java.util.Arrays.sort(left);
        for (String n : left) System.out.println("left\t" + n);
    }
}
