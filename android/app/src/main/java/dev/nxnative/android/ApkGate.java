package dev.nxnative.android;

import android.app.Activity;
import android.content.Context;
import android.os.Build;

/**
 * 3DECKER-NX: before the player starts a Prepare (a game's Build, Build all, Quick update, Prepare again, Resume, Build with mods; the Switch 2 side's through
 * S2Hooks.prepare): the message that this phone cannot run the game with this APK (ApkFit.prepareNeed), so the wait is not for nothing. Once a day; Prepare anyway
 * goes on. A phone whose driver lacks a function no game starts without hears it here too, before the first Prepare: until 2.1.5 only the game's own start asked the driver,
 * hours later (GpuCheck asks it now; ApkFit.lacks). Automatic updates, the control interface and adb never ask. A phone that can run the game goes straight on
 */
public final class ApkGate {
    private ApkGate() {}

    private static final String DAY = "apk_prepare_day", DAY2 = "apk_prepare_day_s2";

    /** go at once, or after the message's Prepare anyway. titleId: the game, null for more than one */
    public static void ask(Activity a, String titleId, Runnable go) {
        GpuDriver.Info own = titleId == null ? GpuDriver.selected(a) : GpuDriver.selected(a, titleId);
        java.util.Map<String, String> phone = Prefs.facts(a, Recommend.SYSTEM);
        if (phones(own, phone)) own = null;
        final GpuDriver.Info driver = own;
        Runnable ask = () -> ask(a, driver != null, false, driverFacts(a, driver, titleId == null), go);
        boolean known = ApkFit.startRead(phone) && ApkFit.driverNeed(BuildConfig.NX_FLAVOR, phone, GpuDriver.gpu(a)) == null;   // a system update can bring what lacked: a no is asked again
        if (driver != null || known || !ApkFit.prepareDue(Prefs.of(a).getLong(DAY, -1), today())) ask.run();
        else GpuCheck.run(a, ask);
    }

    /** A PowerVR GPU: a driver picked there is for another GPU and cannot load, so the phone's own runs */
    private static boolean phones(GpuDriver.Info own, java.util.Map<String, String> phone) { return own != null && Readiness.maliApkFits(phone) && !dev.peanuts.ui.MaliDriver.arm(phone); }

    private static long today() { return java.time.LocalDate.now().toEpochDay(); }

    /** The facts a check read on the driver the game starts with. For no game in particular, none while an installed driver may draw: some game may have it picked */
    private static java.util.Map<String, String> driverFacts(Context c, GpuDriver.Info own, boolean any) {
        if (any) for (GpuDriver.Info i : GpuDriver.installed(c)) {
            if (GpuDriver.madeForOther(c, i) != null) continue;
            java.util.Map<String, String> f = Prefs.facts(c, i.dir.getName());
            if (!f.containsKey("vk.api") || ApkFit.driverNeed(BuildConfig.NX_FLAVOR, f) == null) return null;
        }
        return Prefs.facts(c, own == null ? Recommend.SYSTEM : own.dir.getName());
    }

    /** ownDriver: the game would load a driver the player picked, not the phone's */
    static void ask(Activity a, boolean ownDriver, boolean switch2, Runnable go) { ask(a, ownDriver, switch2, null, go); }

    /** facts: what a check read on the game's driver (a Switch 1 game's), null when there is nothing to go by */
    private static void ask(Activity a, boolean ownDriver, boolean switch2, java.util.Map<String, String> facts, Runnable go) {
        String need = ApkFit.prepareNeed(BuildConfig.NX_FLAVOR, Build.VERSION.SDK_INT, mali(a), ownDriver || placed(a, switch2), switch2);
        String low = ApkFit.driverNeed(BuildConfig.NX_FLAVOR, facts, GpuDriver.gpu(a));   // the APK fits the phone, but the driver read there cannot draw
        if (need != null && !"no-start".equals(low)) low = null;   // another APK first, unless the game does not open with that one either
        if (low != null) need = low;
        String key = switch2 ? DAY2 : DAY;
        long today = today();
        if (need == null || a.isFinishing() || a.isDestroyed() || !ApkFit.prepareDue(Prefs.of(a).getLong(key, -1), today)) { go.run(); return; }
        boolean before = ApkFit.before(need);
        String driver = need;   // final, for the button
        Runnable seen = () -> Prefs.of(a).edit().putLong(key, today).apply();
        if (!before) seen.run();   // the ones below come again until the player says Prepare anyway
        StringBuilder m = new StringBuilder(low == null ? "" : dev.peanuts.ui.Lang.format(a, ApkFit.driverWhy(BuildConfig.NX_FLAVOR, facts), ApkFit.vulkan(facts)));
        for (String t : ApkFit.prepareText(need)) m.append(m.length() > 0 ? "\n\n" : "").append(dev.peanuts.ui.Lang.any(a, t));
        android.app.AlertDialog.Builder b = new dev.peanuts.ui.Sheet(a).setTitle(dev.peanuts.ui.Lang.any(a, ApkFit.prepareTitle(need))).setMessage(m.toString());
        String anyway = dev.peanuts.ui.Lang.any(a, "Prepare anyway"), back = dev.peanuts.ui.Lang.any(a, "Back");
        if (ApkFit.getDriver(need)) b.setPositiveButton(dev.peanuts.ui.Lang.any(a, "Get the driver"), (d, w) -> dev.peanuts.ui.DriverActivity.openNeeded(a, driver))
                .setNegativeButton(anyway, (d, w) -> { seen.run(); go.run(); }).setNeutralButton(back, null);
        else if (before) b.setPositiveButton(back, null).setNegativeButton(anyway, (d, w) -> { seen.run(); go.run(); });
        else if (ApkFit.otherApk(need)) b.setPositiveButton(dev.peanuts.ui.Lang.any(a, "Open the release page"), (d, w) -> page(a))
                .setNegativeButton(anyway, (d, w) -> go.run()).setNeutralButton(back, null);
        else b.setPositiveButton(anyway, (d, w) -> go.run()).setNegativeButton(back, null);
        b.show();
    }

    private static boolean mali(Context c) {
        String gpu = GpuGl.name() != null ? GpuGl.name() : Prefs.of(c).getString(LightMode.GPU_KEY, null);
        return gpu != null ? dev.peanuts.ui.DriverAdvice.maliApkFits(gpu) : Readiness.maliApkFits(Prefs.facts(c, Recommend.SYSTEM));
    }

    /**
     * The phone's own driver has usable placed memory maps, as a readiness check read it; for a Switch 1 game an installed driver's check counts too: with a driver picked
     * for some games only, Build all and a Prepare whose game is not known yet have no driver to ask about, and those games run
     */
    private static boolean placed(Context c, boolean switch2) {
        if (ApkFit.placedMaps(Prefs.facts(c, Recommend.SYSTEM))) return true;
        if (!switch2) for (GpuDriver.Info i : GpuDriver.installed(c)) if (ApkFit.placedMaps(Prefs.facts(c, i.dir.getName()))) return true;
        return false;
    }

    private static void page(Activity a) {
        String page = UpdateCheck.latestPage();
        try { a.startActivity(new android.content.Intent(android.content.Intent.ACTION_VIEW, android.net.Uri.parse(page))); }
        catch (android.content.ActivityNotFoundException e) { dev.peanuts.ui.Toasts.makeText(a, "No app can open " + page, android.widget.Toast.LENGTH_LONG).show(); }
    }
}
