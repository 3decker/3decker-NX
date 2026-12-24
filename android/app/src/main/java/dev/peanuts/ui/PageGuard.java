package dev.peanuts.ui;

import android.content.Context;
import android.view.View;
import android.widget.TextView;

import java.util.function.Supplier;

import dev.nxnative.android.R;

/**
 * 3DECKER-NX: one part of a game's page made by itself (issue #25): a part that throws shows a line in its place that says where, and the rest of the page opens,
 * in place of the whole app closing at each tap on that game. The exception goes to the log whole. Only for making views: an action still fails where it fails
 */
public final class PageGuard {
    private PageGuard() {}

    /** The part's view (null when it has none), or the line */
    public static View part(Context c, Supplier<View> make) {
        try { return make.get(); } catch (RuntimeException e) { return line(c, e); }
    }

    /** Logs e and gives the line that stands for the part */
    public static View line(Context c, RuntimeException e) {
        android.util.Log.e(dev.peanuts.LogTags.APP, "game page: a part could not be shown", e);
        TextView t = PUi.small(c, Lang.format(c, "This part could not be shown ({}). Send us a picture of this line.", PageFault.where(e)));
        t.setTextColor(PUi.col(c, R.color.bn_danger));
        return t;
    }
}
