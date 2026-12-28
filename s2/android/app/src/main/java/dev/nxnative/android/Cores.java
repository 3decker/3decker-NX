package dev.nxnative.android;

import android.content.Context;
import android.content.SharedPreferences;

/**
 * 3DECKER-NX: Processor cores (Settings and each game's): Auto, Saver or Performance, as the Switch 1 side's Cores. Performance is the old "Use fast cores" switch under its own
 * key (pin_threads), so what a player had stays; Auto is that switch off; Saver (cores_saver) goes with pin_threads off. The words come from the app's own table (S2Hooks.t)
 */
final class Cores {
    private Cores() {}

    static final int AUTO = 0, SAVER = 1, PERFORMANCE = 2;
    static final String PIN = "pin_threads", SAVE = "cores_saver";
    static final String[] NAMES = {"Auto", "Saver", "Performance"};
    static final String[] NOTES = {"Android places the threads", "The fastest cores rest: can use less battery", "Busy threads off the small cores"};

    /** The choice two stored values make. pin wins */
    static int of(boolean pin, boolean saver) { return pin ? PERFORMANCE : saver ? SAVER : AUTO; }

    static int mode(Context c) { SharedPreferences p = Prefs.of(c); return of(p.getBoolean(PIN, false), p.getBoolean(SAVE, false)); }
    static int mode(Context c, String id) {
        SharedPreferences p = Prefs.of(c);
        if (!p.contains(Prefs.gameKey(PIN, id))) return mode(c);
        return of(p.getBoolean(Prefs.gameKey(PIN, id), false), p.getBoolean(Prefs.gameKey(SAVE, id), false));
    }
    static void setDefault(Context c, int mode) { Prefs.of(c).edit().putBoolean(PIN, mode == PERFORMANCE).putBoolean(SAVE, mode == SAVER).commit(); }
    static void set(Context c, String id, int mode) {
        Prefs.of(c).edit().putBoolean(Prefs.gameKey(PIN, id), mode == PERFORMANCE).putBoolean(Prefs.gameKey(SAVE, id), mode == SAVER).commit();
    }

    static Ui.Setting row(MainActivity a, Game g, Runnable done) {
        int m = mode(a, g.titleId);
        String title = S2Hooks.t(a, "Processor cores");
        return new Ui.Setting(a, "\u26a1", title, v -> pick(a, title + " \u00b7 " + g.name, mode(a, g.titleId), w -> { set(a, g.titleId, w); done.run(); }))
                .value(S2Hooks.t(a, NAMES[m])).note(S2Hooks.t(a, NOTES[m])).chevron(a);
    }

    static Ui.Setting defaultRow(MainActivity a) {
        int m = mode(a);
        String title = S2Hooks.t(a, "Processor cores");
        Ui.Setting[] row = new Ui.Setting[1];
        row[0] = new Ui.Setting(a, "\ud83d\ude80", title, v -> pick(a, title, mode(a), w -> { setDefault(a, w); row[0].value(S2Hooks.t(a, NAMES[w])).note(S2Hooks.t(a, NOTES[w])); }))
                .value(S2Hooks.t(a, NAMES[m])).note(S2Hooks.t(a, NOTES[m])).chevron(a);
        return row[0];
    }

    private static void pick(MainActivity a, String title, int now, java.util.function.IntConsumer set) {
        String[] labels = new String[NAMES.length];
        for (int i = 0; i < labels.length; i++) labels[i] = S2Hooks.t(a, NAMES[i]) + "\n" + S2Hooks.t(a, NOTES[i]);
        new PadFocus.Builder(a).setTitle(title).setSingleChoiceItems(labels, now, (d, w) -> { set.accept(w); d.dismiss(); })
                .setNegativeButton(Tx.s(R.string.common_cancel), null).show();
    }
}
