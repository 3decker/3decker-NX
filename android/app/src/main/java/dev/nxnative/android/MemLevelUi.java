package dev.nxnative.android;

import android.content.Context;
import android.content.SharedPreferences;

/** 3DECKER-NX: Game settings › Memory (MemLevel): where the level is kept and its row. SAVE is RAM saver's own key, so the two rows and a shared code always agree */
final class MemLevelUi {
    private MemLevelUi() {}

    static final String KEY = "mem_level";   // int, per game: MemLevel.ROOM or MOST; absent: Automatic, or Save memory with RAM saver on

    static int level(Context c, String id) {
        SharedPreferences p = Prefs.of(c);
        return MemLevel.level(p.getInt(Prefs.gameKey(KEY, id), 0), p.getBoolean(Prefs.gameKey("ram_saver", id), false));
    }

    static void set(Context c, String id, int level) {
        String mem = Prefs.gameKey(KEY, id), ram = Prefs.gameKey("ram_saver", id);
        SharedPreferences.Editor e = Prefs.of(c).edit();
        if (level == MemLevel.ROOM || level == MemLevel.MOST) e.putInt(mem, level); else e.remove(mem);
        if (level == MemLevel.SAVE || level == MemLevel.MOST) e.putBoolean(ram, true); else if (level == MemLevel.AUTO) e.remove(ram);
        e.commit();   // the game runs in a process of its own, which reads the file at its start
    }

    /** RAM saver's own switch turned off also ends Save the most */
    static void ramSaverOff(Context c, String id) {
        if (level(c, id) == MemLevel.MOST) Prefs.of(c).edit().remove(Prefs.gameKey(KEY, id)).commit();
    }

    static Ui.Setting row(MainActivity a, Game g, Runnable done) {
        int l = level(a, g.titleId);
        return new Ui.Setting(a, "💾", "Memory", v -> pick(a, g, done)).value(MemLevel.NAMES[l]).note(MemLevel.NOTES[l]).chevron(a);
    }

    static void pick(MainActivity a, Game g, Runnable done) {
        int[] levels = MemLevel.offered(g.titleId);
        String[] labels = new String[levels.length];
        int now = level(a, g.titleId), at = 0;
        for (int i = 0; i < levels.length; i++) {
            labels[i] = dev.peanuts.ui.Lang.any(a, MemLevel.NAMES[levels[i]]) + "\n" + dev.peanuts.ui.Lang.any(a, MemLevel.NOTES[levels[i]]);
            if (levels[i] == now) at = i;
        }
        new dev.peanuts.ui.Sheet(a).setTitle("Memory \u00b7 " + g.name).setSingleChoiceItems(labels, at, (x, w) -> {
            set(a, g.titleId, levels[w]);
            x.dismiss();
            done.run();
        }).setNegativeButton("Cancel", null).show();
    }

    /** The game's page at Advanced with the choice open (the notice after a game closed) */
    static void openForGame(MainActivity a, String id) {
        GamePagePort.open(a, id, dev.peanuts.ui.GameAreas.ADVANCED);
        Game g = a.settingsGame;
        if (g != null && g.titleId.equalsIgnoreCase(id)) pick(a, g, () -> a.gameSettingsAgainFor(g.titleId));
    }
}
