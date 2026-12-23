package dev.nxnative.android;

/** 3DECKER-NX: in the Legacy or Mali APK on a phone the standard one is made for (ApkFit), once, after setup: which APK to get and that games and saves stay */
final class ApkTip {
    private ApkTip() {}

    private static final String SHOWN = "standard_apk_tip_shown";

    /** True when it showed (Home shows nothing else on this resume) */
    static boolean offer(MainActivity a) {
        if (Prefs.of(a).getBoolean(SHOWN, false) || !dev.peanuts.PeanutsPrefs.setupDone(a)) return false;
        String gpu = GpuGl.name();
        if (!ApkFit.standardFits(BuildConfig.NX_FLAVOR, gpu, android.os.Build.VERSION.SDK_INT)) return false;
        Prefs.of(a).edit().putBoolean(SHOWN, true).apply();
        String page = UpdateCheck.SOURCES.get(0).page;
        new dev.peanuts.ui.Sheet(a)
                .setTitle(dev.peanuts.ui.Lang.any(a, "The standard APK is made for this phone"))
                .setMessage(dev.peanuts.ui.Lang.format(a, "You have the {} APK, but this phone ({}, Android {}) can run the standard one, which also has Switch 2 games. On the release page, get the APK without \"legacy\" or \"mali\" in its name and install it over this app: your games and saves stay. Updates keep the kind of APK you have.",
                        "mali".equals(BuildConfig.NX_FLAVOR) ? "Mali" : "Legacy", gpu, android.os.Build.VERSION.RELEASE))
                .setNegativeButton("OK", null)
                .setPositiveButton(dev.peanuts.ui.Lang.any(a, "Open the release page"), (d, w) -> a.openLink(page))
                .show();
        return true;
    }
}
