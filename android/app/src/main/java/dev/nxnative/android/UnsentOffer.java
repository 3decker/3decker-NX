package dev.nxnative.android;

import android.content.Context;
import android.os.Handler;
import android.os.Looper;

import java.io.File;
import java.io.IOException;

/**
 * 3DECKER-NX (report #1179): a report that could not be sent (Unsent) is offered when the app opens again, over a free Home and one window a start, as the others
 * (FollowUp.windowShown; a window about a report comes before it). The window shows what the report's own did, as it will go: Send, Delete, or Later (the next start). It is
 * sent only with Send, through FeedbackFlow, the same request as the first time. None is offered without a connection
 */
final class UnsentOffer {
    private UnsentOffer() {}

    private static final long WAIT_MS = 800;   // after a window about a report (600), before the team's answers (1000)
    private static final Handler MAIN = new Handler(Looper.getMainLooper());
    private static final long STARTED = System.currentTimeMillis() - (android.os.SystemClock.elapsedRealtime() - android.os.Process.getStartElapsedRealtime());
    private static Runnable waiting;

    private static String t(Context c, String en) { return dev.peanuts.ui.Lang.any(c, en); }

    static File dir(Context c) { return new File(c.getNoBackupFilesDir(), "unsent-reports"); }

    /** Kept before its Send, and again when that did not work; whether it is on the phone */
    static boolean keep(Context c, Feedback.Kind k, String title, String report, String what, String log, int cont, boolean sending) {
        try {
            Unsent.keep(dir(c), k, title, report, what, log, cont, System.currentTimeMillis(), sending);
            return true;
        } catch (IOException | RuntimeException e) {
            android.util.Log.w("nxnative", "a report could not be kept on the phone: " + e);
            return false;
        }
    }

    static void forget(Context c, String title, String report, String what) { Unsent.forget(dir(c), title, report, what, System.currentTimeMillis()); }

    private static boolean online(Context c) {
        android.net.ConnectivityManager m = (android.net.ConnectivityManager) c.getSystemService(Context.CONNECTIVITY_SERVICE);
        return m == null || m.getActiveNetwork() != null;
    }

    /** Home may be free now (OpinionForm.again's places) */
    static void again(MainActivity a) {
        if (waiting != null) MAIN.removeCallbacks(waiting);
        waiting = null;
        if (Feedback.SEND_URL.isEmpty() || FollowUp.windowShown() || dir(a).list() == null) return;
        MAIN.postDelayed(waiting = () -> {
            waiting = null;
            if (FollowUp.windowShown() || FollowUp.owed() || OpinionForm.showing() || OpinionForm.busy(a) != null || !online(a)) return;   // again() comes back
            Unsent.One o = Unsent.due(dir(a), System.currentTimeMillis(), STARTED);
            if (o != null) show(a, o);
        }, WAIT_MS);
    }

    /** The report as sendKept sends it */
    private static String shown(Unsent.One o, boolean withLog) { return Feedback.shown(o.title, withLog ? o.report : Feedback.withoutLog(o.report), o.what, o.cont); }

    private static void show(MainActivity a, Unsent.One o) {
        FollowUp.windowIsShown();
        android.util.Log.i("nxnative", "unsent report offered");
        dev.peanuts.ui.Sheet.Body box = new dev.peanuts.ui.Sheet.Body(a);
        String when = dev.peanuts.ui.Lang.translated(a) ? dev.peanuts.ui.Lang.date(a, o.at) + ", " + dev.peanuts.ui.Lang.time(a, o.at)   // 3DECKER-NX: the app's language, not the phone's
                : android.text.format.DateUtils.formatDateTime(a, o.at, android.text.format.DateUtils.FORMAT_SHOW_DATE | android.text.format.DateUtils.FORMAT_SHOW_TIME);
        box.text(dev.peanuts.ui.Lang.format(a, "Your report of {} could not be sent. It is only on this phone, and nothing is sent until you press Send.", when));
        box.under(Ui.small(a, dev.peanuts.ui.Lang.exact(o.title)));
        if (!o.what.isEmpty()) {
            box.note(t(a, "You wrote:"));
            box.under(Ui.small(a, dev.peanuts.ui.Lang.exact(o.what))).setTextIsSelectable(true);
        }
        android.widget.CheckBox attach = new android.widget.CheckBox(a);
        attach.setText(t(a, Feedback.Kind.BUILD.name().equals(o.kind) ? "Attach the preparation log (its first and last lines and some from between, without file names, folders or keys): it shows where it stopped"
                : "Attach the game's log (its first and last lines and some from between, without file names, folders or keys): it shows what went wrong"));
        attach.setChecked(true);
        if (o.log != null) box.group(attach);
        android.widget.TextView lines = Ui.small(a, dev.peanuts.ui.Lang.exact(shown(o, o.log != null)));
        lines.setTypeface(android.graphics.Typeface.MONOSPACE);
        lines.setTextIsSelectable(true);
        SentLog log = SentLog.kept(o.log);
        SentLogUi logPart = new SentLogUi(a, log);
        if (o.log != null) attach.setOnCheckedChangeListener((b, on) -> { lines.setText(dev.peanuts.ui.Lang.exact(shown(o, on))); logPart.show(on ? log : null); });   // 3DECKER-NX: what came from the log goes only with it
        FeedbackFlow.fold(a, box, "See everything that is sent", lines, logPart);
        box.note(t(a, "Reports are public. This one is deleted from the phone when it is sent, or after 14 days."));
        dev.peanuts.ui.Sheet sh = new dev.peanuts.ui.Sheet(a);
        sh.setTitle(t(a, "A report was not sent")).setView(box);
        sh.setPositiveButton("Send", (d, w) -> FeedbackFlow.sendKept(a, o, attach.isChecked()));
        sh.setNeutralButton("Delete", (d, w) -> {
            forget(a, o.title, o.report, o.what);
            dev.peanuts.ui.Toasts.makeText(a, t(a, "Deleted from this phone. It was not sent."), android.widget.Toast.LENGTH_LONG).show();
        });
        sh.setNegativeButton("Later", null);   // the next start
        sh.setOnDismissListener(d -> { if (a.isChangingConfigurations()) FollowUp.windowGone(); });   // a fold makes the screen anew: shown again there
        sh.show().setCanceledOnTouchOutside(false);   // a tap meant for Home as it opened does not close it unread
    }
}
