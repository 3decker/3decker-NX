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
        System.out.println("ok");
    }
}
