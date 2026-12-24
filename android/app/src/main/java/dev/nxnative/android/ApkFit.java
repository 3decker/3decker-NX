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

    static boolean standardFits(String flavor, String gpu, int sdk) {
        if (!"legacy".equals(flavor) && !"mali".equals(flavor) || gpu == null || sdk < 33) return false;
        Matcher m = ADRENO.matcher(gpu);
        return m.find() && Integer.parseInt(m.group(1)) >= 710;
    }
}
