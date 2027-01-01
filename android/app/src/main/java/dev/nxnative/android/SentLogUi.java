package dev.nxnative.android;

import android.app.Activity;
import android.widget.LinearLayout;
import android.widget.TextView;

/** 3DECKER-NX: what a report's window says of the log: the very text that goes (here when it is short, behind "See the logs" when it is long), or that none goes */
final class SentLogUi extends LinearLayout {
    static final int SHORT = 1500;   // characters
    private final Activity a;
    private SentLog now;

    SentLogUi(Activity a, SentLog log) { super(a); this.a = a; setOrientation(VERTICAL); show(log); }

    /** log: what goes as the window is now; null: none */
    void show(SentLog log) {
        now = log;
        removeAllViews();
        if (log != null && !log.ready()) {
            addView(Ui.small(a, t("Cleaning the logs…")));
            new Thread(() -> { log.text(); a.runOnUiThread(() -> { if (now == log) show(log); }); }, "report-log-shown").start();
            return;
        }
        String text = log == null ? null : log.text();
        if (text == null) { addView(Ui.small(a, t("No log is sent with it."))); return; }
        addView(Ui.small(a, t("Logs: {} KB of text, without folders, file names or keys").replace("{}", String.valueOf(Math.max(1, text.length() / 1024)))));
        addView(text.length() <= SHORT ? words(a, text) : button(a, text));
    }

    /** "See the logs": all of a text that is going to be sent, as it goes */
    static android.widget.Button button(Activity a, String text) {
        return Ui.button(a, dev.peanuts.ui.Lang.any(a, "See the logs"), Ui.Kind.QUIET, v ->
                new dev.peanuts.ui.Sheet(a).setTitle(dev.peanuts.ui.Lang.any(a, "The logs as they will be sent")).setView(words(a, text)).setPositiveButton("OK", null).show());
    }

    private static TextView words(Activity a, String text) {
        TextView l = Ui.small(a, dev.peanuts.ui.Lang.exact(text));
        l.setTypeface(android.graphics.Typeface.MONOSPACE);
        l.setTextIsSelectable(true);
        return l;
    }

    private String t(String s) { return dev.peanuts.ui.Lang.any(a, s); }
}
