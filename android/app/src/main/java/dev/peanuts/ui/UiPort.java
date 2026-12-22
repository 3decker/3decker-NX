package dev.peanuts.ui;

import android.content.Context;
import android.util.Log;
import android.view.View;
import android.widget.LinearLayout;

import dev.nxnative.android.Ui;

import java.util.function.IntConsumer;

/**
 * Upstream's choice controls for Peanuts' own pages: Ui.Segmented (a few
 * choices side by side, the picked one on banana yellow: the profile picture's Miis or firmware pictures) and Ui.tabs (a page's tabs, the current one in the
 * accent over a bar: the Mii editor's parts). If one fails to build, a plain row of buttons stands in.
 */
public final class UiPort {
    private UiPort() {}

    /** A Segmented of labels with sel picked; pick gets the index the player picks */
    public static View segmented(Context c, String[] labels, int sel, IntConsumer pick) {
        try {
            return new Ui.Segmented(c, labels, sel, pick);
        } catch (RuntimeException e) {
            Log.w("peanuts", "Ui.Segmented", e);
            return fallback(c, labels, pick);
        }
    }

    /** Ui.tabs of labels with sel current; pick gets the index of another */
    public static View tabs(Context c, String[] labels, int sel, IntConsumer pick) {
        try {
            return Ui.tabs(c, labels, sel, pick);
        } catch (RuntimeException e) {
            Log.w("peanuts", "Ui.tabs", e);
            return fallback(c, labels, pick);
        }
    }

    private static View fallback(Context c, String[] labels, IntConsumer pick) {
        LinearLayout row = PUi.row(c);
        for (int i = 0; i < labels.length; i++) {
            int k = i;
            row.addView(PUi.button(c, labels[i], PUi.Kind.TONAL, v -> pick.accept(k)), PUi.weight());
        }
        return row;
    }
}
