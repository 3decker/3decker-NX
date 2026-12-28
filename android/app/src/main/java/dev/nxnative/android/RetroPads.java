package dev.nxnative.android;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.Context;
import android.content.SharedPreferences;
import android.content.res.Configuration;
import android.view.Gravity;
import android.view.View;
import android.view.Window;
import android.view.WindowManager;
import android.widget.FrameLayout;
import android.widget.TextView;

import dev.peanuts.ui.Lang;


/**
 * 3DECKER-NX: the size, opacity and place of the on-screen buttons over a Game Boy, Nintendo DS or Nintendo 64 game (RetroPadLook), each console its own: the pause
 * menu's Button size and place, applied as the sliders move. One preferences file a console, written only by the process that shows it (the launcher's own file is
 * another process's).
 */
final class RetroPads {
    private RetroPads() {}

    private static SharedPreferences prefs(Context c, String console) { return c.getSharedPreferences("retro_pad_" + console, Context.MODE_PRIVATE); }

    static RetroPadLook look(Context c, String console) {
        SharedPreferences p = prefs(c, console);
        return new RetroPadLook(p.getInt("size", 100), p.getInt("opacity", 100), p.getInt("up", 0), p.getInt("in", 0));
    }

    private static void keep(Context c, String console, RetroPadLook l) {
        prefs(c, console).edit().putInt("size", l.size).putInt("opacity", l.opacity).putInt("up", l.up).putInt("in", l.in).apply();
    }

    /** A half of the gamepad: in the bottom corners unless the player moved it */
    static FrameLayout.LayoutParams place(Activity a, RetroPadLook l, boolean left) {
        Configuration c = a.getResources().getConfiguration();
        float d = a.getResources().getDisplayMetrics().density;
        int w = c.screenWidthDp, h = c.screenHeightDp, px = (int) (l.side(w, h) * d);
        FrameLayout.LayoutParams p = new FrameLayout.LayoutParams(px, px, Gravity.BOTTOM | (left ? Gravity.LEFT : Gravity.RIGHT));
        p.bottomMargin = (int) (l.bottom(w, h) * d);
        if (left) p.setMarginStart((int) (l.edge(w, h) * d)); else p.setMarginEnd((int) (l.edge(w, h) * d));
        return p;
    }

    /** Both halves as the player set them */
    static void apply(Activity a, String console, View left, View right) {
        RetroPadLook l = look(a, console);
        left.setLayoutParams(place(a, l, true));
        right.setLayoutParams(place(a, l, false));
        left.setAlpha(l.opacity / 100f);
        right.setAlpha(l.opacity / 100f);
    }

    /** The pause menu's Button size and place: four sliders over the game, each step seen at once; Reset goes back to the usual ones. closed: the game goes on */
    static void sheet(Activity a, String console, Runnable changed, Runnable closed) {
        dev.peanuts.ui.Sheet.Body box = new dev.peanuts.ui.Sheet.Body(a);
        int[] v = values(look(a, console));
        String[] words = {"Size {} %", "Opacity {} %", "Height {} %", "Toward the middle {} %"};
        int[][] steps = {RetroPadLook.SIZES, RetroPadLook.OPACITIES, RetroPadLook.PLACES, RetroPadLook.PLACES};
        for (int k = 0; k < 4; k++) {
            int i = k;
            TextView head = box.group(dev.peanuts.ui.Sheet.heading(a, Lang.format(a, words[i], v[i])));
            String[] names = new String[steps[i].length];
            for (int n = 0; n < names.length; n++) names[n] = steps[i][n] + " %";
            box.under(dev.peanuts.ui.Sheet.slider(a, null, names, RetroPadLook.step(steps[i], v[i]), null, null, at -> {
                v[i] = steps[i][at];
                head.setText(Lang.format(a, words[i], v[i]));
                keep(a, console, new RetroPadLook(v[0], v[1], v[2], v[3]));
                changed.run();
            }));
        }
        box.note(Lang.any(a, "For every game of this console."));
        AlertDialog d = new dev.peanuts.ui.Sheet(a).setTitle(Lang.any(a, "Button size and place")).setView(box)
                .setPositiveButton(Lang.any(a, "Done"), null)
                .setNeutralButton(Lang.any(a, "Reset"), (x, w) -> { keep(a, console, RetroPadLook.usual()); changed.run(); })
                .setOnDismissListener(x -> closed.run()).show();
        Window w = d.getWindow();
        if (w != null) w.clearFlags(WindowManager.LayoutParams.FLAG_DIM_BEHIND);   // the buttons are seen as they change
    }

    private static int[] values(RetroPadLook l) { return new int[] {l.size, l.opacity, l.up, l.in}; }
}
