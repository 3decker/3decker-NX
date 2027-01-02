package dev.nxnative.android;

import android.content.Context;

import java.util.Map;

/** 3DECKER: the game page's "Report this game" (FeedbackFlow has the form), and what a report says of a game: its version, the GPU's name and its settings */
final class ReportIssue {
    private ReportIssue() {}

    /** The game page's report: FeedbackFlow's form, to the reports repository */
    static void pick(MainActivity a, Game g) { FeedbackFlow.pick(a, g); }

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
            if (k.equals(BatterySaver.KEY) && BatteryMode.on(Prefs.of(c), id)) v = true;   // what the game runs with: Battery on the Performance card turned it on
            if (v != null && !k.equals("gpu_driver") && !k.equals(MemLevelUi.KEY)) s.append(k).append(" = ").append(v).append(" (changed)\n");
        }
        String ignored = GpuDriver.ignoredLine(c, GpuDriver.selected(c, id));   // 3DECKER-NX: a driver for another GPU, used in spite of the warning
        if (ignored != null) s.append(ignored).append('\n');
        return s.toString().trim();
    }
}
