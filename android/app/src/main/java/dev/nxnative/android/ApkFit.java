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

    /** Whether another APK runs the game, so its page is offered */
    static boolean otherApk(String need) { return !"android13".equals(need) && !"snapdragon".equals(need); }

    static String prepareTitle(String need) { return otherApk(need) ? title("mali-gpu".equals(need) ? "mali" : need) : "This phone cannot run Switch 2 games"; }

    static String[] prepareText(String need) {
        String go = "You can still prepare it, for another phone for example, but on this phone the game will most likely not start.";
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
