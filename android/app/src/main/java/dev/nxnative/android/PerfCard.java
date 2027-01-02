package dev.nxnative.android;

import android.view.View;
import android.widget.LinearLayout;

import java.util.ArrayList;
import java.util.List;
import java.util.Map;

/**
 * 3DECKER-NX: the game page's Performance card, under "Recommended for your GPU" (RecCard): one place for a player to make a game run better without knowing what
 * each setting does.
 * <ul>
 * <li><b>Battery / Balanced / Performance</b>: one choice that sets the frame rate cap and Dynamic resolution together (only the ones this game has). Balanced removes
 *     the game's own values of both, so the recommendation or the default applies; Battery is a 30 fps cap and Dynamic resolution down to 60 %; Performance keeps the
 *     default cap with Dynamic resolution down to 70 %. Battery also turns on the game's Battery saver while it is chosen (BatteryMode). Game settings still changes each one; the choice shows Custom then.</li>
 * <li><b>Last time</b>: how the last session ran (SessionStats: the average, the 1 % low, the drops, the heat), what most of its stutters came from
 *     when the log says so clearly (LongFrames), and one tip that fits it.</li>
 * <li><b>Compare drivers</b>: about three minutes with each of two drivers (the first minute is not measured), then both results and Use for either.</li>
 * <li><b>How did it run?</b>: the report form (ReportIssue), with the last session in it.</li>
 * </ul>
 */
final class PerfCard {
    private PerfCard() {}

    static final int BATTERY = 0, BALANCED = 1, PERFORMANCE = 2, CUSTOM = -1;
    static final String SAVER = "It also turns on Battery saver for this game: the phone picks the graphics chip's speed, and the game runs in Handheld where it can. Heavy games may run slower. Pick another mode and Battery saver goes back to how you had it. From the next start.";
    static final String SAVER_OFF = "Battery saver is off for this game. With it, the phone picks the graphics chip's speed and the game runs in Handheld where it can. Heavy games may run slower.";
    static final String DRS_BATTERY = "60", DRS_PERFORMANCE = "70";

    /** The page's two cards, recommended settings over performance */
    static View page(MainActivity a, Game g, Runnable again) {
        LinearLayout col = new LinearLayout(a);
        col.setOrientation(LinearLayout.VERTICAL);
        View rec = dev.peanuts.ui.PageGuard.part(a, () -> RecCard.build(a, g, again));
        if (rec != null) col.addView(rec);
        View perf = dev.peanuts.ui.PageGuard.part(a, () -> build(a, g, again));
        if (perf != null) Ui.add(col, perf, rec != null ? 10 : 0);
        return col.getChildCount() == 0 ? null : col;
    }

    static View build(MainActivity a, Game g, Runnable again) {
        String id = g.titleId;
        if (Profile.of(id) == null) return null;
        LinearLayout card = Ui.card(a);
        card.setPadding(Ui.dp(a, 14), Ui.dp(a, 12), Ui.dp(a, 14), Ui.dp(a, 12));
        card.addView(Ui.text(a, "Performance", 15, R.color.bn_text, 700));

        // Battery / Balanced / Performance
        List<Integer> modes = modes(a, id);
        if (modes.size() >= 2) {
            String[] labels = new String[modes.size()];
            for (int i = 0; i < labels.length; i++) labels[i] = label(modes.get(i));
            BatteryMode.tidy(Prefs.of(a), id);
            int cur = mode(a, id), sel = modes.indexOf(cur);   // -1 for Custom: none is picked
            Ui.add(card, new Ui.Segmented(a, labels, sel, k -> { apply(a, id, modes.get(k)); again.run(); }), 10);
            Ui.add(card, Ui.small(a, cur == CUSTOM ? "Custom: you changed the frame rate cap or Dynamic resolution in the game's page › Graphics." : cur == BATTERY && !Prefs.drsGame(id) ? "30 fps: cooler, and the battery lasts longer." : explain(cur)), 6);
            if (cur == BATTERY && BatteryMode.on(Prefs.of(a), id)) Ui.add(card, Ui.small(a, SAVER), 4);
            else if (cur == BATTERY && !BatterySaver.on(a, id)) {   // chosen before Battery did this: only when the player says so
                Ui.add(card, Ui.small(a, SAVER_OFF), 4);
                Ui.add(card, Ui.button(a, "Turn on Battery saver too", Ui.Kind.QUIET, v -> { apply(a, id, BATTERY); again.run(); }), 6);
            }
        }

        // Last time, with a tip
        Map<String, String> last = SessionStats.read(a, id);
        if (last != null) {
            Ui.add(card, Ui.body(a, lastLine(a, last)), 12).setTextSize(14);
            stutters(a, card, last);
            String tip = tip(a, id, last);
            if (tip != null) Ui.add(card, Ui.small(a, tip), 4);
        } else Ui.add(card, Ui.small(a, "Play a few minutes and this card says how the game ran, with a tip."), 12);

        if (AutoAdjust.on(a)) Ui.add(card, Ui.small(a, dev.peanuts.ui.Lang.any(a, AutoAdjust.TITLE) + ": " + AutoAdjust.line(a, id)), 8);   // 3DECKER-NX: what it found in this game

        compare(a, g, card, again);

        Ui.add(card, Ui.button(a, "How did it run? Report it", Ui.Kind.QUIET, v -> ReportIssue.pick(a, g)), 8);
        return card;
    }

    // ---- Battery / Balanced / Performance ----

    static List<Integer> modes(MainActivity a, String id) {
        List<Integer> out = new ArrayList<>();
        boolean drs = Prefs.drsGame(id), c30 = can30(a, id);
        if (c30 || drs) out.add(BATTERY);
        out.add(BALANCED);
        if (drs) out.add(PERFORMANCE);
        return out;
    }
    static String label(int m) { return m == BATTERY ? "Battery" : m == PERFORMANCE ? "Performance" : "Balanced"; }
    static String explain(int m) {
        switch (m) {
            case BATTERY: return "30 fps, and a smaller picture in heavy scenes: cooler, and the battery lasts longer.";
            case PERFORMANCE: return "The full frame rate, with a smaller picture in heavy scenes so it holds: smoother, a little softer.";
            default: return "The settings recommended for this phone, or the defaults.";
        }
    }

    /** Whether this game offers a 30 fps cap (the cap list Game settings shows) */
    static boolean can30(android.content.Context c, String id) {
        return Prefs.limited(id) ? FrameRateCaps.contains(Prefs.paceCaps(c, id), 30) : FrameRateCaps.contains(Prefs.offeredCaps(c, id), 30);
    }

    /** The mode the game's own values match: Balanced with none of them, Battery or Performance with theirs, else Custom */
    static int mode(MainActivity a, String id) {
        boolean ownCap = Prefs.ownFpsCap(a, id), ownDrs = Prefs.drsGame(id) && Prefs.ownDrs(a, id);
        if (!ownCap && !ownDrs) return BALANCED;
        String drs = Prefs.drsGame(id) ? Recommend.DRS_VALUES[Prefs.drs(a, id)] : null;
        int cap = Prefs.limited(id) ? Prefs.paceCap(a, id) : Prefs.fpsCap(a, id);
        boolean c30 = can30(a, id);
        if ((c30 ? ownCap && cap == 30 : !ownCap) && (drs == null || DRS_BATTERY.equals(drs))) return BATTERY;
        if (!ownCap && DRS_PERFORMANCE.equals(drs)) return PERFORMANCE;
        return CUSTOM;
    }

    static void apply(MainActivity a, String id, int m) {
        boolean drs = Prefs.drsGame(id);
        Prefs.fpsCap(a, id, m == BATTERY && can30(a, id) ? Integer.valueOf(30) : null);
        if (drs) Prefs.drs(a, id, m == BATTERY ? Integer.valueOf(Recommend.index(Recommend.DRS_VALUES, DRS_BATTERY)) : m == PERFORMANCE ? Integer.valueOf(Recommend.index(Recommend.DRS_VALUES, DRS_PERFORMANCE)) : null);
        if (m == BATTERY) BatteryMode.choose(Prefs.of(a), id); else BatteryMode.leave(Prefs.of(a), id);   // after its values are stored
    }

    // ---- Last time ----

    static String lastLine(android.content.Context c, Map<String, String> m) {
        String s = "Last time: " + SessionStats.num(m, "avg") + " fps on average, " + SessionStats.num(m, "low1") + " at the slowest moments, " + SessionStats.num(m, "drops") + " drops.";
        s = dev.peanuts.ui.Lang.any(c, s);
        if (SessionStats.num(m, "thermal") >= SessionStats.THERMAL_WARN) s += " " + dev.peanuts.ui.Lang.any(c, "The phone got hot.");
        if (m.get("watts") != null) s += " " + dev.peanuts.ui.Lang.format(c, "Battery: {} W on average ({} Wh every 10 minutes), up to {} °C.", m.get("watts"), m.get("wh10"), m.getOrDefault("batt_c", "?"));   // 3DECKER-NX (SessionStats: unplugged play only)
        return s;
    }

    /** 3DECKER-NX: where most of the last session's stutters came from (LongFrames.Sum.words), when its log says so clearly. The log is read off the main thread */
    private static void stutters(MainActivity a, LinearLayout card, Map<String, String> last) {
        java.io.File log = SessionStats.logOf(a, last);
        if (log == null) return;
        android.widget.TextView why = Ui.small(a, "");
        why.setVisibility(View.GONE);
        Ui.add(card, why, 4);
        new Thread(() -> {
            String w = LongFrames.of(log).words();
            if (w != null) a.runOnUiThread(() -> { why.setText(dev.peanuts.ui.Lang.any(a, w)); why.setVisibility(View.VISIBLE); });
        }, "long-frames").start();
    }

    /** One tip for the last session, null when it ran well */
    static String tip(MainActivity a, String id, Map<String, String> m) {
        int avg = SessionStats.num(m, "avg"), low = SessionStats.num(m, "low1"), drops = SessionStats.num(m, "drops"), heat = SessionStats.num(m, "thermal"), secs = Math.max(1, SessionStats.num(m, "seconds"));
        boolean hot = heat >= SessionStats.THERMAL_WARN, choppy = drops * 2 > secs / 30 || (avg > 0 && low < avg * 0.6);
        if (hot && can30(a, id) && mode(a, id) != BATTERY) return "Tip: Battery keeps the phone cooler, so it does not slow down.";
        if (!choppy) return hot ? null : "It ran smoothly.";
        if (choices(a).size() >= 2) return "Tip: Compare drivers below: another driver may run it smoother.";
        if (Prefs.drsGame(id) && Prefs.drs(a, id) == 0) return "Tip: Performance turns on Dynamic resolution, which keeps the frame rate up in heavy scenes.";
        if (can30(a, id)) return "Tip: a 30 fps cap (Battery) gives steadier frames than an uneven 60.";
        return "Tip: a lower Resolution in the game's page › Graphics gives steadier frames.";
    }

    // ---- Compare drivers ----

    static String driverName(MainActivity a, String choice) {
        if (Recommend.SYSTEM.equals(choice)) return dev.peanuts.ui.Lang.any(a, "System driver");
        for (GpuDriver.Info i : GpuDriver.installed(a)) if (i.dir.getName().equals(choice)) return i.label();
        return choice;
    }

    /** The driver choices this phone has: the system driver and every installed one */
    static List<String> choices(MainActivity a) {
        List<String> out = new ArrayList<>();
        out.add(Recommend.SYSTEM);
        for (GpuDriver.Info i : GpuDriver.installed(a)) out.add(i.dir.getName());
        return out;
    }

    static boolean done(MainActivity a, String id, String choice) {
        Map<String, String> m = SessionStats.read(a, SessionStats.Compare.file(id, choice));
        return m != null && SessionStats.num(m, "seconds") >= (SessionStats.Compare.RUN_MS + 60_000) / 1000 - 5;
    }

    private static void compare(MainActivity a, Game g, LinearLayout card, Runnable again) {
        String id = g.titleId;
        List<String> all = choices(a);
        if (all.size() < 2) return;
        String[] st = SessionStats.Compare.state(a, id);
        if (st == null) {
            Ui.add(card, Ui.button(a, "Compare drivers", Ui.Kind.TONAL, v -> start(a, g, again)), 12);
            return;
        }
        String first = st[0], second = st[1];
        boolean d1 = done(a, id, first), d2 = done(a, id, second);
        Ui.add(card, Ui.text(a, "Compare drivers", 14, R.color.bn_text, 700), 14);
        if (d1 && d2 && "2".equals(st[2])) {
            for (String c : new String[] {first, second}) {
                Map<String, String> m = SessionStats.read(a, SessionStats.Compare.file(id, c));
                Ui.add(card, Ui.body(a, driverName(a, c) + ": " + SessionStats.num(m, "avg") + " fps · " + SessionStats.num(m, "low1") + " min · " + SessionStats.num(m, "drops") + " ⚠"), 6).setTextSize(14);
            }
            String better = better(a, id, first, second);
            Ui.add(card, Ui.small(a, dev.peanuts.ui.Lang.any(a, "Smoother here: {}").replace("{}", driverName(a, better))), 6);
            for (String c : new String[] {better, better.equals(first) ? second : first}) {
                String label = dev.peanuts.ui.Lang.any(a, "Use") + " " + driverName(a, c);   // not a "Use {}" row: the screen walk matched it to whole English sentences ("Usar X instead?…")
                Ui.add(card, Ui.button(a, label, c.equals(better) ? Ui.Kind.PRIMARY : Ui.Kind.TONAL, v -> { GpuDriver.choice(a, id, c); SessionStats.Compare.clear(a, id); again.run(); }), 8);
            }
            return;
        }
        boolean step2 = d1 || "2".equals(st[2]);
        String now = step2 ? second : first;
        Ui.add(card, Ui.small(a, dev.peanuts.ui.Lang.any(a, step2 ? "Step 2 of 2: play about 3 minutes with {}." : "Step 1 of 2: play about 3 minutes with {}.").replace("{}", driverName(a, now))
                + " " + dev.peanuts.ui.Lang.any(a, "Play somewhere busy, the same place both times. A notice says when the run is long enough.")), 6);
        Ui.add(card, Ui.button(a, step2 ? "Play step 2" : "Play step 1", Ui.Kind.PRIMARY, v -> {
            if (step2) SessionStats.Compare.state(a, id, first, second, 2, st[3]);
            GpuDriver.choice(a, id, now);
            a.launch(g);
        }), 8);
        Ui.add(card, Ui.button(a, "Stop comparing", Ui.Kind.QUIET, v -> {
            GpuDriver.choice(a, id, st[3].isEmpty() ? null : st[3]);
            SessionStats.Compare.clear(a, id);
            again.run();
        }), 4);
    }

    /** The smoother of two runs: the higher 1 % low, then the fewer drops, then the higher average */
    static String better(MainActivity a, String id, String x, String y) {
        Map<String, String> mx = SessionStats.read(a, SessionStats.Compare.file(id, x)), my = SessionStats.read(a, SessionStats.Compare.file(id, y));
        int lx = SessionStats.num(mx, "low1"), ly = SessionStats.num(my, "low1");
        if (Math.abs(lx - ly) >= 2) return lx > ly ? x : y;
        int dx = SessionStats.num(mx, "drops"), dy = SessionStats.num(my, "drops");
        if (dx != dy) return dx < dy ? x : y;
        return SessionStats.num(mx, "avg") >= SessionStats.num(my, "avg") ? x : y;
    }

    private static void start(MainActivity a, Game g, Runnable again) {
        String id = g.titleId;
        String first = Prefs.driverChoice(a, id);
        List<String> others = choices(a);
        others.remove(first);
        String[] names = new String[others.size()];
        for (int i = 0; i < names.length; i++) names[i] = driverName(a, others.get(i));
        new dev.peanuts.ui.Sheet(a).setTitle(dev.peanuts.ui.Lang.any(a, "Compare {} with…").replace("{}", driverName(a, first)))
                .setItems(names, (d, w) -> {
                    String second = others.get(w);
                    SessionStats.delete(a, SessionStats.Compare.file(id, first));
                    SessionStats.delete(a, SessionStats.Compare.file(id, second));
                    SessionStats.Compare.state(a, id, first, second, 1, GpuDriver.choice(a, id));
                    again.run();
                }).setNegativeButton("Cancel", null).show();
    }
}
