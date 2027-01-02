package dev.nxnative.android;
// 3DECKER-NX: new file. "Battery" on a game's Performance card (PerfCard) also turns on that game's Battery saver. It is kept beside the player's own Battery saver choice and never
// writes it: leaving Battery removes only this note, so what the player had (on, off or Settings' value) is there again. The note holds the frame rate cap and the Dynamic resolution
// that Battery stored, and counts only while the game still has both: a change of either anywhere (the panel, Game settings, a shared code, Use recommended) leaves Battery too.
// Who had chosen Battery before this existed has no note: nothing changes for them until they choose it again or tap the card's button.
// Only SharedPreferences here: test_android_battery_mode.py runs it on the JVM.

import android.content.SharedPreferences;

final class BatteryMode {
    private BatteryMode() {}

    static final String KEY = "battery_mode";   // string, per game: the stored fps_cap and drs2

    private static String key(String k, String id) { return k + "@" + id; }   // Prefs.gameKey
    private static String now(SharedPreferences p, String id) {
        java.util.Map<String, ?> m = p.getAll();
        return m.get(key("fps_cap", id)) + "|" + m.get(key("drs2", id));
    }

    /** Battery saver is on for this game because Battery is chosen */
    static boolean on(SharedPreferences p, String id) {
        String s = id == null ? null : p.getString(key(KEY, id), null);
        return s != null && s.equals(now(p, id));
    }
    /** Battery was just chosen and its values are stored */
    static void choose(SharedPreferences p, String id) { p.edit().putString(key(KEY, id), now(p, id)).commit(); }
    static void leave(SharedPreferences p, String id) { if (p.contains(key(KEY, id))) p.edit().remove(key(KEY, id)).commit(); }
    /** Drops the note of a Battery that was left somewhere else, so that the same values set again by hand turn nothing on */
    static void tidy(SharedPreferences p, String id) { if (!on(p, id)) leave(p, id); }
}
