package dev.nxnative.android;

/**
 * 3DECKER-NX: in an APK other than Mali, on a phone whose GPU is Mali, Immortalis or PowerVR (Google Pixel: Tensor's Mali in the Pixel 6 to 9, Imagination's
 * PowerVR in the Pixel 10 and 11), after setup, once in each version of the app until the player says not to: the Mali APK is the one made for this phone
 * (DriverAdvice.maliApkFits by the GPU's name, else Readiness.maliApkFits by the vendor ID of the last check). It downloads and installs that APK itself
 * (Updater.switchFlavor), or opens the release page when it cannot; the APKs are one app, so the other installs over this one
 */
final class MaliApkTip {
    private MaliApkTip() {}

    private static final String VERSION = "mali_apk_tip_version", NEVER = "mali_apk_tip_never";

    /** Whether this APK and this GPU call for the tip (no Android classes: the flavor and the GPU are handed in) */
    static boolean wanted(String flavor, String gpuName, java.util.Map<String, String> facts) {
        if ("mali".equals(flavor) || "no-start".equals(ApkFit.driverNeed("mali", facts, gpuName))) return false;   // that APK does not start there either
        return dev.peanuts.ui.DriverAdvice.maliApkFits(gpuName) || Readiness.maliApkFits(facts);
    }

    /** True when it showed (Home shows nothing else on this resume) */
    static boolean offer(MainActivity a) {
        if (Prefs.of(a).getBoolean(NEVER, false) || Prefs.of(a).getInt(VERSION, 0) == BuildConfig.VERSION_CODE || !dev.peanuts.PeanutsPrefs.setupDone(a)) return false;
        String gpu = GpuGl.name();
        if (!wanted(BuildConfig.NX_FLAVOR, gpu, Prefs.factsHere(a, Recommend.SYSTEM))) return false;
        Prefs.of(a).edit().putInt(VERSION, BuildConfig.VERSION_CODE).apply();
        String page = UpdateCheck.SOURCES.get(0).page;
        new dev.peanuts.ui.Sheet(a)
                .setTitle(dev.peanuts.ui.Lang.any(a, "The Mali APK is made for this phone"))
                .setMessage(dev.peanuts.ui.Lang.format(a, "This phone's GPU is {}. The app you have is made for Snapdragon (Adreno) GPUs. The Mali version is made for Mali and PowerVR GPUs, Google Pixel phones included, and runs Switch 1 games on them.", gpu == null ? "Mali or PowerVR" : gpu)
                        + "\n\n" + dev.peanuts.ui.Lang.any(a, "It installs over this app: your games and saves stay. The download is about 350 MB. Switch 2 games need a Snapdragon phone."))
                .setNeutralButton(dev.peanuts.ui.Lang.any(a, "Don't show again"), (d, w) -> Prefs.of(a).edit().putBoolean(NEVER, true).apply())
                .setNegativeButton(dev.peanuts.ui.Lang.any(a, "Later"), null)
                .setPositiveButton(dev.peanuts.ui.Lang.any(a, "Get the Mali version"), (d, w) -> Updater.switchFlavor(a, "mali", () -> a.openLink(page)))
                .show();
        return true;
    }
}
