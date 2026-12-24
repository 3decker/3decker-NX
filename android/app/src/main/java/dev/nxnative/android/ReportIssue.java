package dev.nxnative.android;

import android.app.ActivityManager;
import android.content.Context;
import android.os.Build;

import java.util.LinkedHashMap;
import java.util.Map;

/** 3DECKER: the game page's "Report this game": asks what to tell (it works, or a problem) and opens GitHub's issue form in the browser with this phone, the game, its
 *  driver and its settings already filled (ReportForm builds the link). Nothing is sent by the app: the player reads the form, adds what happened and sends it there. */
final class ReportIssue {
    private ReportIssue() {}

    /** 3DECKER-NX: the game page's report goes to the reports repository now (FeedbackFlow); open below stays for the main repository's forms */
    static void pick(MainActivity a, Game g) { FeedbackFlow.pick(a, g); }

    static void open(MainActivity a, Game g, boolean works) {
        String id = g.titleId;
        String game = gameOption(a, g), gpu = gpu(a, id);
        GpuDriver.Info drv = GpuDriver.selected(a, id);
        // The dropdowns' answers, in case GitHub fills dropdowns from the link one day (today it fills text boxes only); the box app_details carries them all
        Map<String, String> f = new LinkedHashMap<>();
        f.put("console", ReportForm.SWITCH1);
        f.put("game", game != null ? game : Profile.of(id) != null ? ReportForm.OTHER_VERSION : ReportForm.ANOTHER_GAME);
        f.put("release", ReportForm.release(BuildConfig.VERSION_NAME, true));
        f.put("apk", ReportForm.apk(BuildConfig.NX_FLAVOR));
        f.put("device", ReportForm.device(Build.MANUFACTURER, Build.MODEL));
        f.put("chip", ReportForm.chip(gpu, Compat.socManufacturer(), Compat.socModel()));
        f.put("ram", ReportForm.ram(totalRam(a)));
        f.put("android", ReportForm.android(Build.VERSION.SDK_INT));
        f.put("driver", ReportForm.driver(drv == null ? null : drv.name));
        Map<String, String> d = new LinkedHashMap<>();
        d.put("Game", game != null ? game : g.name + " (" + id + "), a version not in the app's list");
        d.put("App", "3decker-NX " + BuildConfig.VERSION_NAME + ", " + f.get("apk"));
        d.put("Device", Build.MANUFACTURER + " " + Build.MODEL);
        d.put("Chip", f.get("chip") + (gpu != null ? " — GPU " + gpu : "") + (Compat.socModel().isEmpty() ? "" : " — SoC " + Compat.socModel()));
        d.put("RAM", f.get("ram"));
        d.put("Android", "Android " + Build.VERSION.RELEASE + " (SDK " + Build.VERSION.SDK_INT + ")");
        d.put("Driver", drv == null ? "System driver" : drv.label());
        java.util.Map<String, String> last = SessionStats.readNewest(a, id);   // 3DECKER-NX: how the last session ran (SessionStats), measured on the phone
        if (last != null) d.put("Last session", SessionStats.num(last, "seconds") / 60 + " min, " + last.get("avg") + " fps average, " + last.get("low1") + " fps 1 % low, "
                + last.get("drops") + " drops, thermal status " + last.get("thermal") + ", driver " + last.get("driver")
                + (last.get("watts") != null ? ", battery " + last.get("watts") + " W mean, " + last.get("wh10") + " Wh per 10 min" : "")
                + (last.get("batt_c") != null ? ", battery up to " + last.get("batt_c") + " C" : ""));   // 3DECKER-NX: the battery (SessionStats)
        f.put("app_details", ReportForm.details(d, settings(a, id)));
        String title = works ? g.name + " works on " + Build.MODEL : g.name + ": ";
        a.openLink(ReportForm.url(works ? ReportForm.WORKS : ReportForm.PROBLEM, title, f, "app_details"));
    }

    /** The form's option for the game and the version of its pack, null when the pack's build is not one of the profile's */
    private static String gameOption(Context c, Game g) {
        Profile p = Profile.of(g.titleId);
        String main = GameSettings.mainBuild(g);
        if (p == null || main == null) return null;
        for (Map.Entry<Long, Map<String, String>> b : p.buildMap().entrySet()) {
            String m = b.getValue().get("main");
            if (m != null && (main.toLowerCase(java.util.Locale.ROOT).startsWith(m) || m.startsWith(main.toLowerCase(java.util.Locale.ROOT))))
                return ReportForm.gameOption(p.name, p.titleId, p.display(b.getKey()), b.getKey());
        }
        return null;
    }

    /** 3DECKER-NX: the pack's version as the game's profile shows it ("1.4.0"), "update v<n>" when the profile does not name it, null when unknown (Feedback) */
    static String version(Game g) {
        Profile p = Profile.of(g.titleId);
        String main = GameSettings.mainBuild(g);
        if (p == null || main == null) return null;
        for (Map.Entry<Long, Map<String, String>> b : p.buildMap().entrySet()) {
            String m = b.getValue().get("main");
            if (m != null && (main.toLowerCase(java.util.Locale.ROOT).startsWith(m) || m.startsWith(main.toLowerCase(java.util.Locale.ROOT)))) {
                String d = p.display(b.getKey());
                return d != null ? d : "update v" + b.getKey();
            }
        }
        return null;
    }

    /** The GPU's name as the readiness check read it, with the game's driver, else the system's */
    static String gpu(Context c, String id) {
        String n = Prefs.facts(c, Prefs.driverChoice(c, id)).get("gpu.name");
        return n != null ? n : Prefs.facts(c, Recommend.SYSTEM).get("gpu.name");
    }

    private static long totalRam(Context c) {
        ActivityManager am = (ActivityManager) c.getSystemService(Context.ACTIVITY_SERVICE);
        ActivityManager.MemoryInfo mi = new ActivityManager.MemoryInfo();
        if (am != null) am.getMemoryInfo(mi);
        return mi.totalMem;
    }

    /** The game's settings as Game settings shows them, the ones the player changed marked, then its other own values; no paths or other private text */
    static String settings(Context c, String id) {
        StringBuilder s = new StringBuilder();
        for (Recommend.State st : Prefs.recStates(c, id)) {
            if (st.setting.equals(Recommend.DRIVER)) continue;
            s.append(st.label).append(": ").append(Prefs.recName(c, id, st.setting, st.value)).append(st.own ? " (changed)" : "").append('\n');
        }
        int mem = MemLevelUi.level(c, id);   // 3DECKER-NX: Memory by its name
        if (mem != MemLevel.AUTO) s.append("Memory: ").append(MemLevel.NAMES[mem]).append(" (changed)\n");
        Map<String, ?> all = Prefs.of(c).getAll();
        for (String k : Prefs.GAME_SETTINGS) {
            Object v = all.get(Prefs.gameKey(k, id));
            if (v != null && !k.equals("gpu_driver") && !k.equals(MemLevelUi.KEY)) s.append(k).append(" = ").append(v).append(" (changed)\n");
        }
        String ignored = GpuDriver.ignoredLine(c, GpuDriver.selected(c, id));   // 3DECKER-NX: a driver for another GPU, used in spite of the warning
        if (ignored != null) s.append(ignored).append('\n');
        return s.toString().trim();
    }
}
