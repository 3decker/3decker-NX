package dev.nxnative.android;

import android.widget.EditText;

import java.time.LocalDate;

import dev.peanuts.ui.Season;

/**
 * 3DECKER-NX: the team's thank-you window on Home, in the app's language (asked by the owner, 2026-12-25). Each installation sees it once: with Christmas or New Year
 * wishes from December 20 to January 6 by the phone's date (Season.wishes), a welcome the rest of the year. Its "Thank you!" button counts this
 * installation once: the window says so, and what is sent is a random number made for this only, the app's version and the comment, if one was written (POST /thanks,
 * tools/reports/worker/thanks.js). GitHub's downloads count each update again, so they do not say how many use the app. When it cannot be sent, the window closes all the
 * same and the app tries again at a later start, with the same number, so it still counts once. Who has thanked sees the next seasons' wishes as a plain window:
 * nothing is sent. Close and Back (asked by the owner, 2027-01-02) send nothing, and who closed it so gets no window of these again. It waits until Home is free, as the opinion window does; only the tutorial's window (TutorialTip) follows it in that start.
 */
final class Wishes {
    private Wishes() {}

    private static final String SEEN = "wishes_seen_year";
    /** The number (made at the tap); the body still to be sent, gone once it was */
    private static final String ID = TeamReplies.THANKS_ID, OWED = "thanks_owed";
    private static final String URL = Feedback.SEND_URL.isEmpty() ? "" : Feedback.SEND_URL.replaceAll("/report$", "/thanks");
    private static final long WAIT_MS = 1500;   // after a window about a report (FollowUp.again), which comes first
    private static final int NOT_DUE = -1;      // Season.NONE: due, with the welcome
    private static final android.os.Handler MAIN = new android.os.Handler(android.os.Looper.getMainLooper());
    private static Runnable waiting;
    private static String typed = "";   // a fold makes the window anew
    private static boolean tried;       // sent once a start at most
    private static MainActivity open;   // the screen it shows on

    private static String t(MainActivity a, String en) { return dev.peanuts.ui.Lang.any(a, en); }

    private static boolean thanked(MainActivity a) { return URL.isEmpty() || Prefs.of(a).contains(ID); }

    private static final String CLOSED = "wishes_closed";   // closed with Close or Back: nothing was sent, and it does not come back

    private static int due(MainActivity a) {
        if (!dev.peanuts.PeanutsPrefs.setupDone(a)) return NOT_DUE;
        if (Prefs.of(a).getBoolean(CLOSED, false)) return NOT_DUE;
        LocalDate d = LocalDate.now();
        int w = Season.wishes(d.getMonthValue(), d.getDayOfMonth());
        if (!thanked(a)) return w;
        return w == Season.NONE || Prefs.of(a).getInt(SEEN, 0) == Season.year(d.getYear(), d.getMonthValue()) ? NOT_DUE : w;
    }

    /** Home may be free now (OpinionForm.again's places) */
    static void again(MainActivity a) {
        if (waiting != null) MAIN.removeCallbacks(waiting);
        waiting = null;
        if (BuildConfig.NX_TEST && new java.io.File(a.getExternalFilesDir(null), "thanks-again").delete()) Prefs.of(a).edit().remove(ID).remove(CLOSED).commit();   // the test app only: the window once more
        send(a);
        if (due(a) == NOT_DUE || FollowUp.windowShown()) return;
        MAIN.postDelayed(waiting = () -> {
            waiting = null;
            int w = due(a);
            if (w == NOT_DUE || FollowUp.windowShown() || FollowUp.owed() || OpinionForm.showing() || OpinionForm.busy(a) != null) return;   // again() comes back
            show(a, w);
        }, WAIT_MS);
    }

    /** Home shows (again), as OpinionForm.resume: a window whose screen was made anew (a fold, the phone's theme) comes back on this one. Android takes it down unsaid */
    static void resume(MainActivity a) {
        MainActivity from = open;
        if (from == null || from == a) return;
        open = null;
        int w = due(a);
        if (w == NOT_DUE) return;
        if (from.isChangingConfigurations()) show(a, w); else FollowUp.windowGone();   // else it was left unread: again() shows it when Home is free
    }

    private static void show(MainActivity a, int w) {
        open = a;
        LocalDate d = LocalDate.now();
        int year = Season.year(d.getYear(), d.getMonthValue());
        boolean count = !thanked(a), season = w != Season.NONE;
        String words = t(a, "Thank you for playing with 3decker-NX, for your reports and for your kind words. They help us make the app better every day.")
                + "\n\n" + t(a, season ? "We wish you health, peace and many happy moments with the people you love. May the new year bring you everything good, and plenty of games."
                        : "We hope you enjoy your games. If something goes wrong, tell us with Report this game: we read every report.")
                + "\n\n" + t(a, "With love, the 3decker-NX team") + " ❤️";
        FollowUp.windowIsShown();
        dev.peanuts.ui.Sheet sh = new dev.peanuts.ui.Sheet(a);
        sh.setTitle(t(a, w == Season.CHRISTMAS ? "🎄 Merry Christmas!" : w == Season.NEW_YEAR ? "🎆 Happy New Year!" : "👋 Welcome to 3decker-NX!"));
        if (count) {
            dev.peanuts.ui.Sheet.Body box = new dev.peanuts.ui.Sheet.Body(a);
            box.text(words);
            EditText text = new EditText(a);
            text.setText(typed);
            text.setHint(t(a, "Your comment (optional)"));
            text.setMinLines(2);
            text.setMaxLines(4);
            text.setInputType(android.text.InputType.TYPE_CLASS_TEXT | android.text.InputType.TYPE_TEXT_FLAG_MULTI_LINE | android.text.InputType.TYPE_TEXT_FLAG_CAP_SENTENCES);
            text.setFilters(new android.text.InputFilter[] {new android.text.InputFilter.LengthFilter(Opinion.THANKS_MAX)});
            text.addTextChangedListener(new android.text.TextWatcher() {
                @Override public void beforeTextChanged(CharSequence s, int st, int c, int af) {}
                @Override public void onTextChanged(CharSequence s, int st, int b, int c) {}
                @Override public void afterTextChanged(android.text.Editable e) { typed = e.toString(); }
            });
            box.group(text);
            box.note(t(a, TeamReplies.MAY_ANSWER));
            box.note(t(a, "Your thank-you adds one to our count of installations. Only a random number, the app's version and your comment are sent. It is anonymous, and only the team reads it."));
            sh.setView(box);
            sh.setOnCancelListener(x -> close(a));   // Back, or B
            sh.setNegativeButton("Close", (x, b) -> close(a));
        } else sh.setMessage(words);
        sh.setPositiveButton("Thank you!", (x, b) -> {
            if (!count) return;
            thank(a);
            send(a);
        });
        sh.setOnDismissListener(x -> {
            if (open != a || a.isChangingConfigurations()) return;   // resume shows it again
            open = null;
            if (season) Prefs.of(a).edit().putInt(SEEN, year).apply();
            TutorialTip.afterWishes(a);
        });
        android.app.AlertDialog dialog = sh.show();
        if (count) dialog.setCanceledOnTouchOutside(false);   // a tap beside it would lose a comment half written
        if (count && dialog.getWindow() != null)   // the keyboard makes the window smaller instead of covering its buttons; it comes with a tap on the field
            dialog.getWindow().setSoftInputMode(android.view.WindowManager.LayoutParams.SOFT_INPUT_ADJUST_RESIZE | android.view.WindowManager.LayoutParams.SOFT_INPUT_STATE_HIDDEN);
    }

    /** Close or Back: no thank-you is made or sent, and the window does not come back */
    private static void close(MainActivity a) {
        Prefs.of(a).edit().putBoolean(CLOSED, true).apply();
        typed = "";
        android.util.Log.i("nxnative", "thank-you window closed, nothing sent");
    }

    private static void thank(MainActivity a) {
        byte[] r = new byte[16];
        new java.security.SecureRandom().nextBytes(r);
        StringBuilder id = new StringBuilder();
        for (byte b : r) id.append(String.format(java.util.Locale.ROOT, "%02x", b & 255));
        Prefs.of(a).edit().putString(ID, id.toString()).putString(OWED, Opinion.thanksBody(id.toString(), BuildConfig.VERSION_NAME, BuildConfig.NX_TEST, typed)).apply();
        TeamReplies.said(a, TeamReplies.THANKS_SAID, typed);
        typed = "";
        tried = false;
    }

    /** What is still owed goes now, once a start: 200 or a refusal of the body itself (400) ends it, anything else waits for a later start */
    private static void send(MainActivity a) {
        String json = Prefs.of(a).getString(OWED, "");
        if (json.isEmpty() || URL.isEmpty() || tried) return;
        tried = true;
        android.content.Context c = a.getApplicationContext();
        new Thread(() -> {
            int got = OpinionForm.post(URL, json);
            android.util.Log.i("nxnative", "thank-you sent: " + got);
            if (got == 200 || got == 400) Prefs.of(c).edit().remove(OWED).apply();
        }, "thanks-send").start();
    }
}
