package dev.nxnative.android;

/**
 * 3DECKER-NX: in an APK other than Mali, on a phone whose GPU is Mali, Immortalis or PowerVR (Google Pixel: Tensor's Mali in the Pixel 6 to 9, Imagination's
 * PowerVR in the Pixel 10 and 11), once, after setup: the Mali APK is the one made for this phone (DriverAdvice.maliApkFits by the GPU's name, else
 * Readiness.maliApkFits by the vendor ID of the last check). The release page opens from it; the APKs are one app, so the other installs over this one
 */
final class MaliApkTip {
    private MaliApkTip() {}

    static final String SHOWN = "mali_apk_tip_shown";

    /** Whether this APK and this GPU call for the tip (no Android classes: the flavor and the GPU are handed in) */
    static boolean wanted(String flavor, String gpuName, java.util.Map<String, String> facts) {
        if ("mali".equals(flavor)) return false;
        return dev.peanuts.ui.DriverAdvice.maliApkFits(gpuName) || Readiness.maliApkFits(facts);
    }

    /** True when it showed (Home shows nothing else on this resume) */
    static boolean offer(MainActivity a) {
        if (Prefs.of(a).getBoolean(SHOWN, false) || !dev.peanuts.PeanutsPrefs.setupDone(a)) return false;
        String gpu = GpuGl.name();
        if (!wanted(BuildConfig.NX_FLAVOR, gpu, Prefs.facts(a, Recommend.SYSTEM))) return false;
        Prefs.of(a).edit().putBoolean(SHOWN, true).apply();
        String page = UpdateCheck.SOURCES.get(0).page;
        new dev.peanuts.ui.Sheet(a)
                .setTitle(dev.peanuts.ui.Lang.any(a, "The Mali APK is made for this phone"))
                .setMessage(dev.peanuts.ui.Lang.format(a, "This phone's GPU is {}. This APK is made for Snapdragon (Adreno) GPUs; the Mali APK (3decker-nx-mali on the release page) is made for Mali and PowerVR GPUs, Google Pixel phones included, and runs Switch 1 games on them.", gpu == null ? "Mali or PowerVR" : gpu)
                        + "\n\n" + dev.peanuts.ui.Lang.any(a, "Install it over this app: your games and saves stay. Switch 2 games need a Snapdragon phone."))
                .setNegativeButton("OK", null)
                .setPositiveButton(dev.peanuts.ui.Lang.any(a, "Open the release page"), (d, w) -> a.openLink(page))
                .show();
        return true;
    }
}
