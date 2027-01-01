package dev.nxnative.android;

/** 3DECKER-NX: ApkFit, run by dm/tools/tests/test_android_usability.py */
public final class ApkFitJvmTest {
    private static void is(boolean want, String flavor, String gpu, int sdk) {
        if (ApkFit.standardFits(flavor, gpu, sdk) != want) throw new AssertionError(flavor + ", " + gpu + ", " + sdk);
    }

    /** The start-up notice's APK (reports #756, #769, #771): the standard APK below Android 13 only */
    private static void old(String want, String flavor, int sdk, boolean mali) {
        String have = ApkFit.forOldAndroid(flavor, sdk, mali);
        if (!java.util.Objects.equals(have, want)) throw new AssertionError(flavor + ", " + sdk + ", " + mali + ": " + have);
    }

    /** Every case of ApkFit.prepareNeed: a message only where the game cannot start */
    private static void prepare() {
        for (String flavor : new String[] {"standard", "legacy", "mali"}) for (int sdk = 29; sdk <= 37; sdk++) for (int bits = 0; bits < 8; bits++) {
            boolean mali = (bits & 1) != 0, placed = (bits & 2) != 0, s2 = (bits & 4) != 0;
            boolean oldAndroid = flavor.equals("standard") && sdk < 33, otherGpu = mali && !placed && !flavor.equals("mali");
            String want = oldAndroid ? s2 ? "android13" : mali ? "mali" : "legacy" : otherGpu ? s2 ? "snapdragon" : "mali-gpu" : null;
            String have = ApkFit.prepareNeed(flavor, sdk, mali, placed, s2);
            if (!java.util.Objects.equals(have, want)) throw new AssertionError(flavor + ", " + sdk + ", mali " + mali + ", placed " + placed + ", switch2 " + s2 + ": " + have);
        }
        // phones that run the game, by name: never a message
        String[][] fine = {{"standard", "33"}, {"standard", "36"}, {"legacy", "29"}, {"legacy", "32"}, {"legacy", "35"}};
        for (String[] f : fine) if (ApkFit.prepareNeed(f[0], Integer.parseInt(f[1]), false, false, false) != null) throw new AssertionError(f[0] + " " + f[1]);
        if (ApkFit.prepareNeed("standard", 34, false, false, true) != null || ApkFit.prepareNeed("mali", 31, true, false, false) != null) throw new AssertionError("fine");
        if (ApkFit.prepareNeed("standard", 35, true, true, false) != null) throw new AssertionError("PanVK with placed maps");
        for (String need : new String[] {"legacy", "mali", "mali-gpu", "android13", "snapdragon"}) {
            String all = ApkFit.prepareTitle(need) + " " + String.join(" ", ApkFit.prepareText(need));
            boolean other = need.equals("legacy") || need.startsWith("mali");
            if (ApkFit.otherApk(need) != other || all.contains("release page") != other) throw new AssertionError(need + ": " + all);
            if (other && !all.contains("\"" + (need.equals("legacy") ? "legacy" : "mali") + "\"")) throw new AssertionError(need + ": " + all);
            if (!all.contains("You can still prepare it")) throw new AssertionError(need + ": " + all);
        }
        if (!ApkFit.prepareDue(-1, 20000) || ApkFit.prepareDue(20000, 20000) || !ApkFit.prepareDue(20000, 20001)) throw new AssertionError("once a day");
    }

    private static java.util.Map<String, String> facts(String vendor, String api, int placed, int alias) {
        java.util.Map<String, String> f = new java.util.HashMap<>();
        f.put("gpu.vendor", vendor); f.put("vk.api", api); f.put("memory.fdAlias", String.valueOf(alias));
        f.put("ext.VK_EXT_map_memory_placed", String.valueOf(placed)); f.put("feature.memoryMapPlaced", String.valueOf(placed));
        f.put("memory.placedUsable", String.valueOf(placed));
        return f;
    }

    private static void need(String want, String flavor, String vendor, String api, int placed, int alias) {
        String have = ApkFit.driverNeed(flavor, facts(vendor, api, placed, alias));
        if (!java.util.Objects.equals(have, want)) throw new AssertionError(flavor + " " + vendor + " " + api + " " + placed + alias + ": " + have);
    }

    /** ApkFit.driverNeed: a message only on a driver that a check read and that cannot draw */
    private static void driver() {
        String arm = "0x13b5", qcom = "0x5143", amd = "0x144d", img = "0x1010";
        need("mali-gpu", "standard", arm, "1.1.177", 0, 0);   // reports 2878, 2926, 2928, 2929, 2932, 2933
        need("mali-gpu", "standard", arm, "1.3.219", 0, 0);   // report 2867
        need("mali-gpu", "legacy", img, "1.3.219", 0, 0);
        need("no-driver", "standard", amd, "1.4.304", 0, 0);   // report 2816
        need("no-driver", "standard", arm, "1.0.61", 0, 0);
        need("driver", "standard", qcom, "1.1.128", 0, 0);
        need("driver", "standard", qcom, "1.3.128", 0, 0);
        need("driver", "legacy", qcom, "1.0.66", 1, 1);
        need(null, "legacy", qcom, "1.1.128", 1, 0);   // Legacy starts on Vulkan 1.1
        need(null, "legacy", qcom, "1.1.128", 0, 1);   // and draws through the tested alias
        need(null, "mali", arm, "1.1.177", 0, 0);   // the Mali engine's copy mode
        need(null, "mali", amd, "1.4.304", 0, 0);
        need("no-driver", "mali", img, "1.0.61", 0, 0);
        need(null, "standard", qcom, "1.4.335", 1, 0);   // Turnip
        need(null, "standard", arm, "1.4.335", 1, 0);   // PanVK
        java.util.Map<String, String> f = new java.util.HashMap<>();
        if (ApkFit.driverNeed("standard", null) != null || ApkFit.driverNeed("standard", f) != null) throw new AssertionError("no check yet");
        f.put("gpu.vendor", arm); f.put("driver.id", "9");   // what GLES tells before any check
        if (ApkFit.driverNeed("standard", f) != null) throw new AssertionError("GLES facts alone");
        f.put("vk.api", "1.3.219");
        if (ApkFit.driverNeed("standard", f) != null) throw new AssertionError("placed maps not read");
        f = facts(arm, "1.1.177", 0, 0);
        if (!ApkFit.driverWhy("standard", f).contains("Vulkan {}") || !ApkFit.vulkan(f).equals("1.1") || !ApkFit.driverWhy("standard", facts(amd, "1.4.304", 0, 0)).contains("black")) throw new AssertionError("why");
        for (String need : new String[] {"driver", "no-driver"}) if (ApkFit.otherApk(need) || !String.join(" ", ApkFit.prepareText(need)).contains("driver".equals(need) ? "Turnip" : ApkFit.driverDo(need))) throw new AssertionError(need);
    }

    /** A driver's facts with what vka_readiness.c writes of the functions an engine cannot start without; placed maps and the rest missing, as on all of these */
    private static java.util.Map<String, String> start(String vendor, String api, int timeline, int rendering, int state) {
        java.util.Map<String, String> f = facts(vendor, api, 0, 0);
        f.put("start.timelineSemaphore", String.valueOf(timeline)); f.put("start.dynamicRendering", String.valueOf(rendering)); f.put("start.extendedDynamicState", String.valueOf(state));
        return f;
    }

    private static void opens(String want, String flavor, String gpu, java.util.Map<String, String> f) {
        String have = ApkFit.driverNeed(flavor, f, gpu);
        if (!java.util.Objects.equals(have, want)) throw new AssertionError(flavor + " " + gpu + " " + f + ": " + have);
    }

    /** Before a Prepare: the phone's driver lacks a function no game starts without. The same GPU on a newer driver is never told so: players' reports have games that work on it */
    private static void starts() {
        String arm = "0x13b5", qcom = "0x5143", img = "0x1010";
        // PowerVR GE8320, Vulkan 1.1.131 (reports 7686, 7696, 7705, 7707): no APK and no driver
        java.util.Map<String, String> ge = start(img, "1.1.131", 0, 0, 0);
        for (String flavor : new String[] {"standard", "legacy", "mali"}) opens("no-start", flavor, "PowerVR Rogue GE8320", ge);
        opens("no-start", "mali", null, ge);   // the functions decide, not the name
        // PowerVR BXM-8-256: 1.1.170 without them stopped; the same GPU with Vulkan 1.3 works in the Mali APK (Android 16 and 17)
        opens("no-start", "mali", "PowerVR B-Series BXM-8-256", start(img, "1.1.170", 1, 0, 0));
        opens(null, "mali", "PowerVR B-Series BXM-8-256", start(img, "1.3.277", 1, 1, 1));
        opens("mali-gpu", "standard", "PowerVR D-Series DXT-48-1536", start(img, "1.3.277", 1, 1, 1));
        // Mali-G57 and G52, Vulkan 1.1.177 (reports 7688, 7699): a PanVK driver of the app's list, by name; another APK only when it is not Mali's
        opens("panvk-57", "mali", "Mali-G57 MC2", start(arm, "1.1.177", 1, 0, 0));
        opens("panvk", "mali", "Mali-G52 MC2", start(arm, "1.1.177", 1, 0, 0));
        opens("panvk", "mali", null, start(arm, "1.1.177", 1, 0, 0));
        opens("panvk", "mali", "Mali-G615 MC2", start(arm, "1.1.177", 0, 0, 0));
        opens("no-start", "mali", "Mali-T830", start(arm, "1.1.97", 0, 0, 0));   // no PanVK of the list is for it
        opens("mali-gpu", "standard", "Mali-G57 MC2", start(arm, "1.1.177", 1, 0, 0));
        opens("mali-gpu", "legacy", "Mali-G52", start(arm, "1.1.177", 1, 0, 0));
        // the same GPUs with a driver that has them, by its version or by extensions, without dynamic rendering and the rest: games open in the Mali APK
        for (String gpu : new String[] {"Mali-G57 MC2", "Mali-G52 MC2"}) {
            opens(null, "mali", gpu, start(arm, "1.3.247", 1, 1, 1));
            opens(null, "mali", gpu, start(arm, "1.1.177", 1, 0, 1));
        }
        // Adreno 6xx: the stock driver of Vulkan 1.1 stops Legacy and Mali; Turnip is for it. With what Legacy needs, nothing is said
        for (String gpu : new String[] {"Adreno 610", "Adreno 650"}) {
            opens("driver", "legacy", gpu, start(qcom, "1.1.128", 0, 0, 0));
            opens("driver", "mali", gpu, start(qcom, "1.1.128", 1, 0, 0));
            opens("driver", "standard", gpu, start(qcom, "1.1.128", 0, 0, 0));
        }
        opens("driver", "legacy", "Adreno 618", start(qcom, "1.1.128", 1, 0, 1));   // Legacy needs dynamic rendering, Mali does not
        opens(null, "mali", "Adreno 618", start(qcom, "1.1.128", 1, 0, 1));
        java.util.Map<String, String> f = start(qcom, "1.1.128", 1, 1, 1);
        f.put("memory.fdAlias", "1");
        opens(null, "legacy", "Adreno 650", f);
        opens("no-start", "legacy", "Adreno 512", start(qcom, "1.1.128", 0, 0, 0));   // no Turnip for Adreno 5xx
        opens("driver", "legacy", "Adreno A32", start(qcom, "1.1.128", 0, 0, 0));
        // Adreno 7xx and 8xx: the phone's own with the tested alias, and Turnip
        for (String gpu : new String[] {"Adreno 710", "Adreno 740", "Adreno 842"}) for (String flavor : new String[] {"standard", "legacy", "mali"}) {
            f = start(qcom, "1.3.284", 1, 1, 1);
            f.put("memory.fdAlias", "1");
            opens(null, flavor, gpu, f);
            f = start(qcom, "1.4.335", 1, 1, 1);
            f.putAll(facts(qcom, "1.4.335", 1, 0));
            opens(null, flavor, gpu, f);
        }
        // what was not asked proves nothing: the facts of an older app, a check that failed, one that did not answer
        for (String[] x : new String[][] {{arm, "1.1.177"}, {img, "1.1.131"}}) opens(null, "mali", "PowerVR Rogue GE8320", facts(x[0], x[1], 0, 0));
        for (String k : new String[] {"error", "unchecked"}) {
            f = start(img, "1.1.131", 0, 0, 0);
            f.put(k, "x");
            opens(null, "mali", "PowerVR Rogue GE8320", f);
            if (ApkFit.lacks("mali", f)) throw new AssertionError(k);
        }
        if (ApkFit.startRead(facts(img, "1.1.131", 0, 0)) || !ApkFit.startRead(ge)) throw new AssertionError("startRead");
        // the words: why, what to do, and that preparing is the player's choice
        for (String need : new String[] {"no-start", "panvk", "panvk-57"}) {
            String all = String.join(" ", ApkFit.prepareText(need));
            if (ApkFit.getDriver(need) != need.startsWith("panvk")) throw new AssertionError(need + ": the button");
            if (ApkFit.otherApk(need) || !ApkFit.before(need) || ApkFit.getDriver(need) == all.contains("prepare it anyway") || !all.contains("reparing takes a long time") || all.contains("PanVK") != need.startsWith("panvk")) throw new AssertionError(need + ": " + all);
        }
        if (!ApkFit.prepareTitle("no-start").contains("will not open") || ApkFit.prepareTitle("panvk").contains("will not open")) throw new AssertionError("titles");
        if (!ApkFit.driverWhy("mali", ge).contains("lacks functions") || !ApkFit.driverWhy("standard", ge).contains("lacks functions")) throw new AssertionError("why");
        for (String need : new String[] {"driver", "no-driver", "mali-gpu", "legacy", "mali", "android13", "snapdragon"}) if (ApkFit.before(need)) throw new AssertionError(need);
    }

    public static void main(String[] a) {
        is(true, "legacy", "Adreno 740", 33);    // report #398
        is(true, "legacy", "Adreno (TM) 830", 37);   // report #377
        is(true, "mali", "Adreno 750", 34);
        is(false, "standard", "Adreno 740", 33);
        is(false, "legacy", "Adreno 650", 33);   // Vulkan 1.1 or 1.2 only with some makers' drivers
        is(false, "legacy", "Adreno 702", 34);
        is(false, "legacy", "Adreno 740", 32);   // Android 12: Legacy's
        is(false, "legacy", "Mali-G715", 35);
        is(false, "mali", "Immortalis-G925", 35);
        is(false, "legacy", null, 35);
        old("legacy", "standard", 31, false);
        old("legacy", "standard", 32, false);
        old("mali", "standard", 32, true);
        old(null, "standard", 33, false);
        old(null, "standard", 36, true);
        old(null, "legacy", 29, false);
        old(null, "legacy", 32, false);
        old(null, "mali", 31, true);
        if (!"legacy".equals(ApkFit.ofError("needs-legacy-apk")) || !"mali".equals(ApkFit.ofError("needs-mali-apk")) || ApkFit.ofError("crash-try-anyway") != null) throw new AssertionError("ofError");
        for (String apk : new String[] {"legacy", "mali"}) {
            String all = ApkFit.title(apk) + " " + String.join(" ", ApkFit.text(apk));
            if (!all.contains("\"" + apk + "\"") || all.toLowerCase(java.util.Locale.ROOT).contains("legacy".equals(apk) ? "mali" : "legacy")) throw new AssertionError(all);
        }
        prepare();
        driver();
        starts();
        java.util.Map<String, String> f = new java.util.HashMap<>();
        if (ApkFit.placedMaps(f)) throw new AssertionError("no check yet");
        f.put("ext.VK_EXT_map_memory_placed", "1");
        if (ApkFit.placedMaps(f)) throw new AssertionError("the extension alone");
        f.put("feature.memoryMapPlaced", "1");
        if (!ApkFit.placedMaps(f)) throw new AssertionError("PanVK's facts");
        f.put("memory.placedUsable", "0");
        if (ApkFit.placedMaps(f)) throw new AssertionError("maps that did not work");
        System.out.println("ok");
    }
}
