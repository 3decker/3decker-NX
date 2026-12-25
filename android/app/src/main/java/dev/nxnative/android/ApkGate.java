package dev.nxnative.android;

import android.app.Activity;
import android.content.Context;
import android.os.Build;

/**
 * 3DECKER-NX: before the player starts a Prepare (a game's Build, Build all, Quick update, Prepare again, Resume, Build with mods; the Switch 2 side's through
 * S2Hooks.prepare): the message that this phone cannot run the game with this APK (ApkFit.prepareNeed), so the wait is not for nothing. Once a day; Prepare anyway
 * goes on. Automatic updates, the control interface and adb never ask. A phone that can run the game goes straight on
 */
public final class ApkGate {
    private ApkGate() {}

    private static final String DAY = "apk_prepare_day", DAY2 = "apk_prepare_day_s2";

    /** go at once, or after the message's Prepare anyway. titleId: the game, null for more than one */
    public static void ask(Activity a, String titleId, Runnable go) {
        ask(a, (titleId == null ? GpuDriver.selected(a) : GpuDriver.selected(a, titleId)) != null, false, go);
    }

    /** ownDriver: the game would load a driver the player picked, not the phone's */
    static void ask(Activity a, boolean ownDriver, boolean switch2, Runnable go) {
        String need = ApkFit.prepareNeed(BuildConfig.NX_FLAVOR, Build.VERSION.SDK_INT, mali(a), ownDriver || placed(a, switch2), switch2);
        String key = switch2 ? DAY2 : DAY;
        long today = java.time.LocalDate.now().toEpochDay();
        if (need == null || a.isFinishing() || a.isDestroyed() || !ApkFit.prepareDue(Prefs.of(a).getLong(key, -1), today)) { go.run(); return; }
        Prefs.of(a).edit().putLong(key, today).apply();
        StringBuilder m = new StringBuilder();
        for (String t : ApkFit.prepareText(need)) m.append(m.length() > 0 ? "\n\n" : "").append(dev.peanuts.ui.Lang.any(a, t));
        android.app.AlertDialog.Builder b = new dev.peanuts.ui.Sheet(a).setTitle(dev.peanuts.ui.Lang.any(a, ApkFit.prepareTitle(need))).setMessage(m.toString());
        String anyway = dev.peanuts.ui.Lang.any(a, "Prepare anyway"), back = dev.peanuts.ui.Lang.any(a, "Back");
        if (ApkFit.otherApk(need)) b.setPositiveButton(dev.peanuts.ui.Lang.any(a, "Open the release page"), (d, w) -> page(a))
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
