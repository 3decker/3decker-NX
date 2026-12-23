package dev.nxnative.android;

import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * 3DECKER-NX: whether the standard APK is the one for a phone that runs the Legacy or the Mali one (reports #377 a Galaxy S25 Ultra and #398 an AYN Odin2 Portal on
 * Legacy: no Switch 2 there, and updates keep the APK's kind). Only the clear case: an Adreno 710 or later on Android 13 or later. An Adreno 6xx may have
 * only Vulkan 1.1 or 1.2, which is what Legacy is for. No Android classes (JVM test).
 */
final class ApkFit {
    private ApkFit() {}

    private static final Pattern ADRENO = Pattern.compile("(?i)adreno\\D{0,8}([678]\\d\\d)(?!\\d)");

    static boolean standardFits(String flavor, String gpu, int sdk) {
        if (!"legacy".equals(flavor) && !"mali".equals(flavor) || gpu == null || sdk < 33) return false;
        Matcher m = ADRENO.matcher(gpu);
        return m.find() && Integer.parseInt(m.group(1)) >= 710;
    }
}
