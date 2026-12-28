package dev.nxnative.android;

import android.app.Activity;
import android.content.Context;

/**
 * 3DECKER-NX: Tilt with buttons: a controller's L2 and R2, or its right stick, tilt the console for a game that asks for it, for controllers without motion. Per game, off by
 * default (DM_MOTION_TILT, live through Native.motionTilt; dm/host/motion_tilt.h). While it is on the game does not get the control chosen. As the Switch 1 side's TiltButtons:
 * the same key and words, translated by the app (S2Hooks.t)
 */
final class TiltButtons {
    private TiltButtons() {}

    static final String KEY = "tilt_buttons", TITLE = "Tilt with buttons";
    static final int OFF = 0, TRIGGERS = 1, STICK = 2;
    static final String[] NAMES = {"Off", "L2 and R2", "Right stick"};
    static final String[] NOTES = {"The controller's own motion, or this device's", "L2 tilts left, R2 tilts right", "Push it left or right"};
    static final String NOTE = "For games that ask you to tilt the console. While it is on, the game does not get those buttons.";

    static int of(Context c, String id) { int v = Prefs.of(c).getInt(Prefs.gameKey("tilt_buttons", id), OFF); return v == TRIGGERS || v == STICK ? v : OFF; }
    static void set(Context c, String id, int v) {
        if (v == OFF) Prefs.of(c).edit().remove(Prefs.gameKey(KEY, id)).commit(); else Prefs.of(c).edit().putInt(Prefs.gameKey(KEY, id), v).commit();
    }

    /** Off adds no line */
    static void env(Context c, String id, java.util.List<String> env) { int v = of(c, id); if (v != OFF) env.add("DM_MOTION_TILT=" + v); }

    static Ui.Setting row(MainActivity a, Game g, Runnable done) {
        return new Ui.Setting(a, "\u2696\ufe0f", S2Hooks.t(a, TITLE), v -> show(a, g.titleId, w -> done.run())).value(label(a, g.titleId)).note(S2Hooks.t(a, NOTE)).chevron(a);
    }
    static String label(Context c, String id) { return S2Hooks.t(c, NAMES[of(c, id)]); }

    static void show(Activity a, String id, java.util.function.IntConsumer picked) {
        String[] labels = new String[NAMES.length];
        for (int i = 0; i < labels.length; i++) labels[i] = S2Hooks.t(a, NAMES[i]) + "\n" + S2Hooks.t(a, NOTES[i]);
        new PadFocus.Builder(a).setTitle(S2Hooks.t(a, TITLE)).setSingleChoiceItems(labels, of(a, id), (d, w) -> { set(a, id, w); d.dismiss(); picked.accept(w); })
                .setNegativeButton(Tx.s(R.string.common_cancel), null).show();
    }
}
