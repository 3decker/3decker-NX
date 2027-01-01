package dev.nxnative.android;

import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * 3DECKER-NX: which APK a phone needs. Whether the standard APK is the one for a phone that runs the Legacy or the Mali one (reports #377 a Galaxy S25 Ultra and #398 an AYN Odin2 Portal on
 * Legacy: no Switch 2 there, and updates keep the APK's kind). Only the clear case: an Adreno 710 or later on Android 13 or later. An Adreno 6xx may have
 * only Vulkan 1.1 or 1.2, which is what Legacy is for. No Android classes (JVM test).
 */
final class ApkFit {
    private ApkFit() {}

    private static final Pattern ADRENO = Pattern.compile("(?i)adreno\\D{0,8}([678]\\d\\d)(?!\\d)");

    /**
     * The APK that runs Switch games on this phone when the installed one cannot for the phone's Android: the standard APK on Android 12 (reports #756, #769, #771),
     * whose Vulkan loader is 1.1. "legacy", or "mali" for a Mali or PowerVR GPU; null when the installed one is right
     */
    static String forOldAndroid(String flavor, int sdk, boolean maliGpu) { return "standard".equals(flavor) && sdk < 33 ? maliGpu ? "mali" : "legacy" : null; }

    /** The same from the crash notice's error (dm/tools/errors.tsv); null for another one */
    static String ofError(String id) { return "needs-legacy-apk".equals(id) ? "legacy" : "needs-mali-apk".equals(id) ? "mali" : null; }

    // The start-up notice on such a phone (GameActivity.apkDialog)
    static String title(String apk) { return "mali".equals(apk) ? "This phone needs the Mali APK" : "This phone needs the Legacy APK"; }
    static String[] text(String apk) {
        boolean mali = "mali".equals(apk);
        return new String[] {
                mali ? "This phone has Android 12. In the APK you have, Switch games need Android 13; the Mali APK runs them on Android 12."
                     : "This phone has Android 12. In the APK you have, Switch games need Android 13; the Legacy APK runs them on Android 12.",
                mali ? "On the release page, get the APK with \"mali\" in its name and install it over this app: your games and saves stay."
                     : "On the release page, get the APK with \"legacy\" in its name and install it over this app: your games and saves stay.",
                "If you try anyway, the game will most likely close at the start."};
    }

    /**
     * What stops a Switch game on this phone, told before a Prepare (ApkGate): "legacy" / "mali" (forOldAndroid), "mali-gpu" (the Legacy or the standard APK on a Mali or
     * PowerVR GPU), or for a Switch 2 game "android13" / "snapdragon" (no other APK runs it there). null: the game can run, or nothing says that it cannot.
     * placedMaps: a driver the player picked, or what a readiness check read, may give that GPU the placed memory maps this APK's engine needs (PanVK)
     */
    static String prepareNeed(String flavor, int sdk, boolean maliGpu, boolean placedMaps, boolean switch2) {
        String apk = forOldAndroid(flavor, sdk, maliGpu);
        if (apk != null) return switch2 ? "android13" : apk;
        if (!maliGpu || placedMaps || "mali".equals(flavor)) return null;
        return switch2 ? "snapdragon" : "mali-gpu";
    }

    /** Whether a driver's readiness facts (Prefs.facts) say that it has usable placed memory maps */
    static boolean placedMaps(java.util.Map<String, String> f) {
        return "1".equals(f.get("ext.VK_EXT_map_memory_placed")) && "1".equals(f.get("feature.memoryMapPlaced")) && !"0".equals(f.get("memory.placedUsable"));
    }

    /**
     * What stops a Switch 1 game with one GPU driver, from that driver's own readiness facts (Prefs.facts): six reports came from one phone whose driver has Vulkan 1.1 and
     * whose player tried again and again. "mali-gpu": the Mali APK runs it (its engine takes Vulkan 1.1 and no placed maps); "driver": an Adreno, where another driver can
     * bring what lacks; "no-driver": no driver of the app and no other APK is known to draw there. null: it can draw, or no check has read this driver yet.
     * For a driver without a function its engine cannot start without (lacks): "panvk-57" / "panvk": an Arm GPU in the Mali APK, and the driver of the app's list that is
     * made for it; "no-start": no driver of the list is for this GPU and the Mali APK's engine does not start either; "mali-try": the same, but that engine starts. gpu: its name, only to choose between drivers, null when not known
     */
    static String driverNeed(String flavor, java.util.Map<String, String> f, String gpu) {
        String api = f == null ? null : f.get("vk.api");
        if (api == null || f.containsKey("error") || f.containsKey("unchecked")) return null;
        long vendor = vendor(f);
        if (!"mali".equals(flavor) && Readiness.maliApkFits(f) && (lacks(flavor, f) || lacks("mali", f)))
            return "no-start".equals(driverNeed("mali", f, gpu)) ? "no-start" : "mali-gpu";   // the APK made for it, unless that one does not start there either (reports 7686, 7688), as MaliApkTip
        if (lacks(flavor, f)) {
            if (vendor == Readiness.VENDOR_ARM) return gpu != null && NO_PANVK.matcher(gpu).find() ? "no-start" : gpu != null && FRISTONERR.matcher(gpu).find() ? "panvk-57" : "panvk";
            if (vendor == Readiness.VENDOR_QUALCOMM && !(gpu != null && NO_TURNIP.matcher(gpu).find())) return "driver";
            return lacks("mali", f) || oldVulkan("mali", api) ? "no-start" : "mali-try";   // that engine asks for less: it starts there, and nobody knows how it draws
        }
        boolean mali = "mali".equals(flavor), oldVulkan = oldVulkan(flavor, api);
        if (!oldVulkan && (mali || placedMaps(f) || "1".equals(f.get("memory.fdAlias")) || !f.containsKey("memory.placedUsable"))) return null;   // placedUsable: not in facts kept before 1.9.3
        if (!mali && Readiness.maliApkFits(f)) return Readiness.compare(api, "1.1") < 0 ? "no-driver" : "mali-gpu";
        return Readiness.customDriversFit(f) ? "driver" : "no-driver";
    }

    static String driverNeed(String flavor, java.util.Map<String, String> f) { return driverNeed(flavor, f, f == null ? null : f.get("gpu.name")); }

    /**
     * driverNeed's answer as this phone can follow it, for every place that names or opens a driver. "panvk-10": Android 10 refuses the libraries of the two named PanVK builds
     * (DriverAbi: JimVulkan's r11 and FristOneRR's v4.0.1 need Android 11), not zenithblue's. "driver-none": the app advises no driver but the phone's own for this GPU there, so none is named
     */
    static String forPhone(String need, String gpu, int sdk, String flavor) {
        if (sdk < 30 && ("panvk".equals(need) || "panvk-57".equals(need))) return "panvk-10";
        if (!"driver".equals(need) || gpu == null) return need;
        dev.peanuts.ui.DriverAdvice.Advice page = dev.peanuts.ui.DriverAdvice.advise(gpu, sdk, flavor);
        return page != null && page.system && dev.peanuts.ui.DriverAdvice.needed(need, gpu, sdk, flavor) == null ? "driver-none" : need;
    }

    /** FristOneRR's PanVK names these GPUs (DriverFetch.PANVK); Mesa's universal build is for Mali v6 to v14, so not for the older Mali-T and Mali-4xx; Turnip is for Adreno 6xx and later */
    private static final Pattern FRISTONERR = Pattern.compile("(?i)\\bg(57|68|77|78)\\b"), NO_PANVK = Pattern.compile("(?i)mali\\W*(t\\d|4\\d\\d)"),
            NO_TURNIP = Pattern.compile("(?i)adreno\\D{0,8}[1-5]\\d\\d(?!\\d)");

    private static long vendor(java.util.Map<String, String> f) {
        try { return Long.decode(f.getOrDefault("gpu.vendor", "").trim()); } catch (NumberFormatException e) { return 0; }
    }

    /** Whether a check has asked this driver for the functions an engine cannot start without (facts kept before 2.1.6 do not have them) */
    static boolean startRead(java.util.Map<String, String> f) { return f != null && f.containsKey("start.timelineSemaphore"); }

    /**
     * Whether the driver lacks a function whose lack ends that APK's engine at its start, the same test on the same answers (vka_dev.c, vka_readiness.c start.*). Each is 0 only
     * when the driver was asked and has it neither in its version nor as an extension; one that is missing from the facts was not asked. The other rows of Readiness.HOST are
     * not among them: without them a game still opens in the Mali APK
     */
    static boolean lacks(String flavor, java.util.Map<String, String> f) {
        if (f == null || f.containsKey("error") || f.containsKey("unchecked")) return false;
        boolean timeline = "0".equals(f.get("start.timelineSemaphore")), rendering = "0".equals(f.get("start.dynamicRendering")), state = "0".equals(f.get("start.extendedDynamicState"));
        return timeline || !"mali".equals(flavor) && rendering || !"standard".equals(flavor) && state;   // the standard engine asks for Vulkan 1.3, which has the third
    }

    /** Below what the installed APK's engine starts on: 1.3, or 1.1 in Legacy and Mali (vka_dev.c) */
    static boolean oldVulkan(String flavor, String api) { return Readiness.compare(api, "standard".equals(flavor) ? "1.3" : "1.1") < 0; }

    /** Why, for driverNeed's answer: {} is the driver's Vulkan version (vulkan) */
    static String driverWhy(String flavor, java.util.Map<String, String> f) {
        if (lacks(flavor, f)) return "This phone's graphics driver lacks functions that the app needs to draw: the game would close at the start.";
        if (!oldVulkan(flavor, f.get("vk.api"))) return "The GPU driver in use lacks a memory feature that this APK draws with (placed memory maps): the screen would stay black.";
        return "standard".equals(flavor) ? "This APK needs Vulkan 1.3, and the GPU driver in use has Vulkan {}: the game would close at the start."
                : "This APK needs Vulkan 1.1, and the GPU driver in use has Vulkan {}: the game would close at the start.";
    }

    /** "1.1" of 1.1.177 */
    static String vulkan(java.util.Map<String, String> f) {
        String[] p = f.getOrDefault("vk.api", "?").split("\\.");
        return p.length > 1 ? p[0] + "." + p[1] : p[0];
    }

    /** What to do about it, after driverWhy */
    static String driverDo(String need) {
        return "mali-gpu".equals(need) ? "The Mali APK is the one made for this phone's GPU. It installs over this app: your games and saves stay."
                : "driver".equals(need) ? "Pick another driver (for example Turnip on an Adreno GPU, or PanVK on a Mali one) in Settings › GPU driver, or in the game's page › Graphics."
                : "panvk-57".equals(need) ? "FristOneRR's PanVK driver can bring them. Get it in Settings › GPU driver › Add a driver and pick it before you prepare the game. Not every game works with it."
                : "panvk".equals(need) ? "The PanVK for Mali driver (JimVulkan) can bring them. Get it in Settings › GPU driver › Add a driver and pick it before you prepare the game. Not every game works with it."
                : "panvk-10".equals(need) ? "On Android 10, zenithblue's Mesa PanVK driver may bring them. Get it in Settings › GPU driver › Add a driver and pick it before you prepare the game. Not every game works with it."
                : "driver-none".equals(need) ? "No driver is known to help this phone with this app."
                : "mali-try".equals(need) ? "The Mali APK asks less of the graphics driver, so games may open with it on this phone. They may also draw wrongly or not at all. It installs over this app: your games and saves stay."
                : "no-start".equals(need) ? "No driver that the app can install is for this GPU, and no other APK changes that."
                : "The drivers the app can install are not for this GPU, and no other APK is known to draw Switch games on it.";
    }

    /** Whether another APK runs the game, so its page is offered */
    static boolean otherApk(String need) { return !"android13".equals(need) && !"snapdragon".equals(need) && !"driver".equals(need) && !"driver-none".equals(need) && !"no-driver".equals(need) && !before(need); }

    /** The answers of lacks that say the game will not open with what the phone has now: the notice comes again until Prepare anyway */
    static boolean before(String need) { return "no-start".equals(need) || panvk(need); }

    private static boolean panvk(String need) { return "panvk".equals(need) || "panvk-57".equals(need) || "panvk-10".equals(need); }

    /** The answers that another driver helps with: the notice's first button opens that driver's page (DriverActivity.openNeeded) */
    static boolean getDriver(String need) { return "driver".equals(need) || panvk(need); }

    static String prepareTitle(String need) {
        return "mali-try".equals(need) ? "Switch games will not open with this APK" : "no-start".equals(need) ? "Switch games will not open on this phone" : before(need) ? "This phone needs another GPU driver for Switch games"
                : "driver".equals(need) || "driver-none".equals(need) ? "This GPU driver cannot draw Switch games" : "no-driver".equals(need) ? "This phone cannot draw Switch games yet"
                : otherApk(need) ? title("mali-gpu".equals(need) ? "mali" : need) : "This phone cannot run Switch 2 games";
    }

    /** In place of prepareText for getDriver's answers, when a driver that fits is installed and not picked */
    static final String INSTALLED = "A driver that can help is already on this phone. Pick it before you prepare the game: preparing takes a long time. Not every game works with it.";

    static String[] prepareText(String need) {
        String go = "You can still prepare it, for another phone for example, but on this phone the game may not start.";
        // after driverWhy, one paragraph: with three buttons under it a longer text is cut on a small phone
        if (getDriver(need)) return new String[] {"panvk-57".equals(need) ? "FristOneRR's PanVK driver can bring them. Get it and pick it before you prepare the game: preparing takes a long time. Not every game works with it."
                : "panvk".equals(need) ? "The PanVK for Mali driver (JimVulkan) can bring them. Get it and pick it before you prepare the game: preparing takes a long time. Not every game works with it."
                : "panvk-10".equals(need) ? "On Android 10, zenithblue's Mesa PanVK driver may bring them. Get it and pick it before you prepare the game: preparing takes a long time. Not every game works with it."
                : "A driver made for this GPU, for example Turnip, can draw Switch games. Get it and pick it before you prepare the game: preparing takes a long time. Not every game works with it."};
        if (before(need)) return new String[] {driverDo(need), "Preparing takes a long time. You can go back, or prepare it anyway, for another phone for example."};   // after driverWhy
        if ("no-driver".equals(need) || "driver-none".equals(need) || "mali-try".equals(need)) return new String[] {driverDo(need), go};   // after driverWhy
        if ("android13".equals(need)) return new String[] {"This phone has Android 12. Switch 2 games need Android 13 or later, and no other APK changes that.", go};
        if ("snapdragon".equals(need)) return new String[] {"Switch 2 games need a Snapdragon (Adreno) GPU, and this phone has another one. No other APK changes that.", go};
        if ("mali-gpu".equals(need)) return new String[] {"The APK you have is made for Snapdragon (Adreno) GPUs. The Mali APK is the one made for this phone's GPU.", text("mali")[1], go};
        return new String[] {text(need)[0], text(need)[1], go};
    }

    /** Once a day, whatever the game: last and today are days since 1970, last -1 when it was never shown */
    static boolean prepareDue(long last, long today) { return last != today; }

    static boolean standardFits(String flavor, String gpu, int sdk) {
        if (!"legacy".equals(flavor) && !"mali".equals(flavor) || gpu == null || sdk < 33) return false;
        Matcher m = ADRENO.matcher(gpu);
        return m.find() && Integer.parseInt(m.group(1)) >= 710;
    }
}
