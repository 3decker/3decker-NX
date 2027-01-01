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

    /** A tap that waits for the driver's answer */
    private record Tap(Activity a, String titleId, String action, Runnable go) {}
    private static final java.util.List<Tap> WAITING = new java.util.ArrayList<>();   // main thread
    private static boolean silent;   // the driver gave no answer in this run of the app: it is not asked again (a Resume that leads to an import asks twice), and nothing is said

    /** go at once, or after the message's Prepare anyway. titleId: the game, null for more than one */
    public static void ask(Activity a, String titleId, Runnable go) { ask(a, titleId, "", go); }

    /** action: which button ("build", "mods", "import" …). During a check the same one of the same game again is one tap; another one goes on too */
    public static void ask(Activity a, String titleId, String action, Runnable go) {
        GpuDriver.Info own = titleId == null ? GpuDriver.selected(a) : GpuDriver.selected(a, titleId);
        java.util.Map<String, String> phone = Prefs.factsHere(a, Recommend.SYSTEM);
        if (phones(own, phone)) own = null;
        String line = GpuDriver.lineDriver(a, titleId);   // the player's own line wins at the start
        if ("system".equals(line)) own = null;
        else if (line != null) { ask(a, titleId, true, false, null, go); return; }   // a driver of which nothing is known
        boolean no = ApkFit.driverNeed(BuildConfig.NX_FLAVOR, phone, GpuDriver.gpu(a)) != null;
        boolean known = ApkFit.startRead(phone) && !no;   // a system update can bring what lacked: a no is asked again
        if (own != null || known || !ApkFit.prepareDue(Prefs.of(a).getLong(DAY, -1), today())) { ask(a, titleId, own != null, false, driverFacts(a, own, titleId == null), go); return; }
        if (silent) { ask(a, titleId, false, false, null, go); return; }
        for (Tap t : WAITING) if (t.a == a && titleId != null && titleId.equals(t.titleId) && action.equals(t.action)) { dev.peanuts.ui.Toasts.makeText(a, "Checking…", android.widget.Toast.LENGTH_SHORT).show(); return; }   // the same button again
        WAITING.add(new Tap(a, titleId, action, go));
        if (WAITING.size() == 1) GpuCheck.run(a, ApkGate::answered);
        else dev.peanuts.ui.Toasts.makeText(a, "Checking…", android.widget.Toast.LENGTH_SHORT).show();
    }

    /** One message for all the taps that waited, and Prepare anyway is for all of them. A page that is gone (Back, a fold, dark mode) neither asks nor prepares */
    private static void answered(boolean ok) {
        silent = !ok;
        java.util.List<Tap> taps = new java.util.ArrayList<>(WAITING);
        WAITING.clear();
        taps.removeIf(t -> gone(t.a));
        if (taps.isEmpty()) return;
        Activity a = taps.get(taps.size() - 1).a;
        boolean any = false;
        for (Tap t : taps) any |= t.titleId == null;
        String game = any ? null : taps.get(taps.size() - 1).titleId;   // whose page the button opens: the last game tapped
        ask(a, game, false, false, ok ? driverFacts(a, null, any) : null, () -> { for (Tap t : taps) if (!gone(t.a)) t.go.run(); });
    }

    private static boolean gone(Activity a) { return a.isFinishing() || a.isDestroyed(); }

    /** A PowerVR GPU: a driver picked there is for another GPU and cannot load, so the phone's own runs */
    private static boolean phones(GpuDriver.Info own, java.util.Map<String, String> phone) { return own != null && Readiness.maliApkFits(phone) && !dev.peanuts.ui.MaliDriver.arm(phone); }

    private static long today() { return java.time.LocalDate.now().toEpochDay(); }

    /** The facts a check read on the driver the game starts with. For no game in particular, none while an installed driver may draw: some game may have it picked */
    private static java.util.Map<String, String> driverFacts(Context c, GpuDriver.Info own, boolean any) {
        if (any) for (GpuDriver.Info i : GpuDriver.installed(c)) {
            if (GpuDriver.madeForOther(c, i) != null) continue;
            java.util.Map<String, String> f = Prefs.factsHere(c, i.dir.getName());
            if (!f.containsKey("vk.api") || ApkFit.driverNeed(BuildConfig.NX_FLAVOR, f) == null) return null;
        }
        return Prefs.factsHere(c, own == null ? Recommend.SYSTEM : own.dir.getName());
    }

    /** ownDriver: the game would load a driver the player picked, not the phone's */
    static void ask(Activity a, boolean ownDriver, boolean switch2, Runnable go) { ask(a, null, ownDriver, switch2, null, go); }

    /** facts: what a check read on the game's driver (a Switch 1 game's), null when there is nothing to go by */
    private static void ask(Activity a, String titleId, boolean ownDriver, boolean switch2, java.util.Map<String, String> facts, Runnable go) {
        String need = ApkFit.prepareNeed(BuildConfig.NX_FLAVOR, Build.VERSION.SDK_INT, mali(a), ownDriver || placed(a, switch2), switch2);
        String gpu = GpuDriver.gpu(a), low = ApkFit.forPhone(ApkFit.driverNeed(BuildConfig.NX_FLAVOR, facts, gpu), gpu, Build.VERSION.SDK_INT, BuildConfig.NX_FLAVOR);   // the APK fits the phone, but the driver read there cannot draw
        if (need != null && !"no-start".equals(low) && !"mali-try".equals(low)) low = null;   // another APK first, unless the game does not open with that one either
        if (low != null) need = low;
        String key = switch2 ? DAY2 : DAY;
        long today = today();
        if (need == null || a.isFinishing() || a.isDestroyed() || !ApkFit.prepareDue(Prefs.of(a).getLong(key, -1), today)) { go.run(); return; }
        boolean before = ApkFit.before(need);
        String driver = need;   // final, for the button
        Runnable seen = () -> Prefs.of(a).edit().putLong(key, today).apply();
        if (!before) seen.run();   // the ones below come again until the player says Prepare anyway
        StringBuilder m = new StringBuilder(low == null ? "" : dev.peanuts.ui.Lang.format(a, ApkFit.driverWhy(BuildConfig.NX_FLAVOR, facts), ApkFit.vulkan(facts)));
        boolean have = (ApkFit.getDriver(need) || "driver-none".equals(need)) && installed(a, need, titleId);
        String game = titleId != null && GpuDriver.choice(a, titleId) != null ? titleId : null;   // it has a pick of its own (System too): the driver of all games changes nothing for it
        for (String t : have ? new String[] {ApkFit.INSTALLED} : ApkFit.prepareText(need)) m.append(m.length() > 0 ? "\n\n" : "").append(dev.peanuts.ui.Lang.any(a, t));
        android.app.AlertDialog.Builder b = new dev.peanuts.ui.Sheet(a).setTitle(dev.peanuts.ui.Lang.any(a, ApkFit.prepareTitle(need))).setMessage(m.toString());
        String anyway = dev.peanuts.ui.Lang.any(a, "Prepare anyway"), back = dev.peanuts.ui.Lang.any(a, "Back");
        if (have || ApkFit.getDriver(need)) b.setPositiveButton(dev.peanuts.ui.Lang.any(a, have ? "Pick a GPU driver" : "Get the driver"), (d, w) -> dev.peanuts.ui.DriverActivity.openNeeded(a, driver, game))
                .setNegativeButton(anyway, (d, w) -> { seen.run(); go.run(); }).setNeutralButton(back, null);
        else if (before) b.setPositiveButton(back, null).setNegativeButton(anyway, (d, w) -> { seen.run(); go.run(); });
        else if (ApkFit.otherApk(need)) b.setPositiveButton(dev.peanuts.ui.Lang.any(a, "Open the release page"), (d, w) -> page(a))
                .setNegativeButton(anyway, (d, w) -> go.run()).setNeutralButton(back, null);
        else b.setPositiveButton(anyway, (d, w) -> go.run()).setNegativeButton(back, null);
        b.show();
    }

    /** Whether a driver that can help is on the phone and only has to be picked: the one the notice names (PanVK), or for an Adreno any that is not for another GPU and not known to lack the same */
    private static boolean installed(Context c, String need, String titleId) {
        dev.peanuts.ui.DriverAdvice.Advice named = dev.peanuts.ui.DriverAdvice.needed(need);
        GpuDriver.Info now = titleId == null ? GpuDriver.selected(c) : GpuDriver.selected(c, titleId);
        for (GpuDriver.Info i : GpuDriver.installed(c)) {
            if (now != null && i.dir.equals(now.dir) || GpuDriver.madeForOther(c, i) != null || GpuDriver.needsAndroid11(i) || ApkFit.driverNeed(BuildConfig.NX_FLAVOR, Prefs.factsHere(c, i.dir.getName()), GpuDriver.gpu(c)) != null) continue;
            if (named == null || dev.peanuts.ui.DriverAdvice.fits(named, i.name)) return true;
        }
        return false;
    }

    private static boolean mali(Context c) {
        String gpu = GpuGl.name() != null ? GpuGl.name() : Prefs.of(c).getString(LightMode.GPU_KEY, null);
        return gpu != null ? dev.peanuts.ui.DriverAdvice.maliApkFits(gpu) : Readiness.maliApkFits(Prefs.factsHere(c, Recommend.SYSTEM));
    }

    /**
     * The phone's own driver has usable placed memory maps, as a readiness check read it; for a Switch 1 game an installed driver's check counts too: with a driver picked
     * for some games only, Build all and a Prepare whose game is not known yet have no driver to ask about, and those games run. Prefs.facts, also after a system update: a yes here only keeps a notice away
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
