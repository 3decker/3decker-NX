package dev.nxnative.android;

import android.content.Context;
import android.content.SharedPreferences;

/**
 * 3DECKER-NX: Processor cores (Settings and each game's): Auto, Saver or Performance. Performance is the old "Use fast cores" switch under its own key (pin_threads), so what a
 * player had stays and an older app installed later reads it too; Auto is that switch off; Saver (cores_saver, beside pin_threads off) reads as off there.
 * A game's own choice is the pair of its keys: pin_threads is always written with one, so its being there says the game has its own
 */
public final class Cores {
    private Cores() {}

    public static final int AUTO = 0, SAVER = 1, PERFORMANCE = 2;
    static final String PIN = "pin_threads", SAVE = "cores_saver";
    static final String[] NAMES = {"Auto", "Saver", "Performance"};
    static final String[] NOTES = {"Android places the threads", "The fastest cores rest: can use less battery", "Busy threads off the small cores"};

    /** The choice two stored values make. pin wins: an older app writes only that one */
    static int of(boolean pin, boolean saver) { return pin ? PERFORMANCE : saver ? SAVER : AUTO; }

    public static int mode(Context c) { SharedPreferences p = Prefs.of(c); return of(p.getBoolean(PIN, false), p.getBoolean(SAVE, false)); }
    public static int mode(Context c, String id) {
        SharedPreferences p = Prefs.of(c);
        if (!p.contains(Prefs.gameKey(PIN, id))) return mode(c);
        return of(p.getBoolean(Prefs.gameKey(PIN, id), false), p.getBoolean(Prefs.gameKey(SAVE, id), false));
    }

    public static void setDefault(Context c, int mode) { Prefs.of(c).edit().putBoolean(PIN, mode == PERFORMANCE).putBoolean(SAVE, mode == SAVER).commit(); }
    public static void set(Context c, String id, int mode) {
        Prefs.of(c).edit().putBoolean(Prefs.gameKey(PIN, id), mode == PERFORMANCE).putBoolean(Prefs.gameKey(SAVE, id), mode == SAVER).commit();   // the game runs in a process of its own, which reads the file
    }
    /** The game follows Settings' choice again */
    public static void forget(Context c, String id) { Prefs.of(c).edit().remove(Prefs.gameKey(PIN, id)).remove(Prefs.gameKey(SAVE, id)).commit(); }

    static Ui.Setting row(MainActivity a, Game g, Runnable done) {
        int m = mode(a, g.titleId);
        return new Ui.Setting(a, "\u26a1", "Processor cores", v -> pick(a, "Processor cores \u00b7 " + g.name, mode(a, g.titleId), w -> { set(a, g.titleId, w); done.run(); })).value(NAMES[m]).note(NOTES[m]).chevron(a);
    }

    static Ui.Setting defaultRow(MainActivity a) {
        int m = mode(a);
        Ui.Setting[] row = new Ui.Setting[1];
        row[0] = new Ui.Setting(a, "\ud83d\ude80", "Processor cores", v -> pick(a, "Processor cores", mode(a), w -> { setDefault(a, w); row[0].value(NAMES[w]).note(dev.peanuts.ui.Lang.any(a, NOTES[w])); })).value(NAMES[m]).note(NOTES[m]).chevron(a);
        return row[0];
    }

    private static void pick(MainActivity a, String title, int now, java.util.function.IntConsumer set) {
        String[] labels = new String[NAMES.length];
        for (int i = 0; i < labels.length; i++) labels[i] = dev.peanuts.ui.Lang.any(a, NAMES[i]) + "\n" + dev.peanuts.ui.Lang.any(a, NOTES[i]);
        new dev.peanuts.ui.Sheet(a).setTitle(title).setSingleChoiceItems(labels, now, (x, w) -> { set.accept(w); x.dismiss(); }).setNegativeButton("Cancel", null).show();
    }
}
