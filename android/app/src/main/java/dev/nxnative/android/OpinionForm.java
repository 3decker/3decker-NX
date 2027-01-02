package dev.nxnative.android;

import android.app.AlertDialog;
import android.content.DialogInterface;
import android.os.Build;
import android.view.ViewGroup;
import android.widget.Button;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.TextView;
import android.widget.Toast;

/**
 * 3DECKER-NX: "How is 3decker-NX going for you?" on Home, at most once a week, updates or not (Opinion.due), and always from Settings › Help › Give us your opinion. It
 * gives way to a window about the player's reports (FollowUp, WorksNow): one a start. It waits a moment and shows only over a Home with nothing else on it: never over a game or beside another window; when Home is not free then, it tries again as
 * soon as it is (again). The survey (what the player likes most and least of the app) takes one week's turn, once, or a second time after Not now; it is the same window, sent the same way, and
 * also in Settings › Help › Survey about the app. What was typed stays when a fold makes the screen anew and when it could not be sent. The log ("opinion window not shown: ...") says why it waits.
 */
final class OpinionForm {
    private OpinionForm() {}

    static final String URL = Feedback.SEND_URL.isEmpty() ? "" : Feedback.SEND_URL.replaceAll("/report$", "/opinion");
    private static final String OFF = "opinion_off", AT = "opinion_at", KEPT = "opinion_kept", ID = TeamReplies.OPINION_ID;
    private static final String SURVEY_KEPT = "survey1_kept", SURVEY_SENT = "survey1_sent", SURVEY_OFFERED = "survey1_offered";
    private static final long WAIT_MS = 1500;

    /** The form that shows, and what it holds; failed: "Could not send it" shows in its place, with that code */
    private static final class Form { MainActivity a; boolean asked; boolean lost; int stars, failed; String text = "", recommend = "", why = "";
        boolean survey, offered; String change = ""; final java.util.Set<String> likes = new java.util.HashSet<>(), dislikes = new java.util.HashSet<>(); }   // the survey: text is why they like it
    private static Form form;
    private static final android.os.Handler MAIN = new android.os.Handler(android.os.Looper.getMainLooper());
    private static Runnable waiting;
    private static boolean pending;   // it is time and Home was not free yet
    private static java.lang.ref.WeakReference<MainActivity> home = new java.lang.ref.WeakReference<>(null);

    private static String t(android.content.Context c, String en) { return dev.peanuts.ui.Lang.any(c, en); }

    /** Home shows and nothing else was offered: asks in a moment, if it is time and Home still has the screen to itself */
    static void later(MainActivity a) {
        stop();
        if (form != null) return;
        String no = URL.isEmpty() ? "this build has no address to send it to" : !dev.peanuts.PeanutsPrefs.setupDone(a) ? "the setup is not done" : notDue(a);
        if (no != null) { say(no); return; }
        pending = true;
        MAIN.postDelayed(waiting = () -> {
            waiting = null;
            if (form != null) return;
            if (FollowUp.windowShown()) { pending = false; say("another window was shown in this start"); return; }
            if (FollowUp.owed()) { say("a window about a report comes first"); return; }   // again() comes back once it closed or is let go
            String busy = busy(a);
            if (busy != null) { say(busy + "; it waits for Home"); return; }
            Form f = next(a);
            if (f.survey && working()) { say("something is being prepared or updated; the survey waits for the next time Home is free"); return; }
            pending = false;
            String late = notDue(a);   // answered from Settings meanwhile
            if (late != null) { say(late); return; }
            f = f.survey ? kept(a, true) : kept(a);
            f.lost = Opinion.lost(Prefs.of(a).getLong(AT, 0));
            show(a, f, true);
        }, WAIT_MS);
    }

    /** Which window has this week's turn: one that could not be sent, the survey, or the opinion */
    private static Form next(MainActivity a) {
        android.content.SharedPreferences p = Prefs.of(a);
        Form f = new Form();
        f.survey = !p.contains(KEPT) && (p.contains(SURVEY_KEPT) || Opinion.survey(p.getBoolean(SURVEY_SENT, false), p.getInt(SURVEY_OFFERED, 0)));
        return f;
    }

    /** A game is being prepared, or an update downloaded or installed, also with Home in front */
    private static boolean working() {
        dev.peanuts.update.Updates.Phase u = dev.peanuts.update.Updates.phase();
        return dev.peanuts.build.BuildPipeline.busy() || dev.peanuts.build.ModBuildPipeline.running() != 0 || u == dev.peanuts.update.Updates.Phase.RUNNING || u == dev.peanuts.update.Updates.Phase.INSTALLING;
    }

    /** Home may be free now (its window got the focus, Settings, a game's page or the tour closed): the wait starts again if the window is still owed */
    static void again(MainActivity a) {
        FollowUp.again(a);   // a window about a report that waits for Home too
        UnsentOffer.again(a);   // a report that could not be sent
        TeamReplies.again(a);   // the team's answer to a comment of the player
        Wishes.again(a);   // the team's thank-you and the season's good wishes, once
        TutorialTip.again(a);   // that there is a tutorial, once
        DonateAsk.again(a);   // that the project can be supported, once
        LanguageAsk.again(a);   // which language should come next, once
        PcTip.again(a);   // that a game can be prepared on a PC, once (off until the program is announced: PcGuide)
        if (pending && a.resumed) later(a);
    }

    /** The form (or its Could not send it) shows */
    static boolean showing() { return form != null; }

    /** Home offered something else this time: the next time it shows */
    static void notNow() { DonateAsk.covered(); stop(); say("Home offered another window this time"); }

    private static void stop() {
        pending = false;
        if (waiting != null) MAIN.removeCallbacks(waiting);
        waiting = null;
    }

    /** What keeps Home from showing it, for the log; null: nothing */
    static String busy(MainActivity a) {
        if (!a.resumed || a.isFinishing() || a.isDestroyed()) return "Home is not in front";
        if (!a.onHome() || a.advancedOpen) return "another page is open";
        if (HomeTour.shows(a)) return "the Home tour is open";
        if (ReleasePage.shows(a)) return "the update's page is open";
        if (!a.hasWindowFocus()) return "another window has the focus";
        return dev.peanuts.Installer.gameRunning(a) ? "a game runs" : null;
    }

    private static void say(String why) {
        android.util.Log.i("nxnative", "opinion window not shown: " + why);
    }

    /** Why it is not time (Opinion.notDue); null: it is */
    private static String notDue(MainActivity a) {
        android.content.SharedPreferences p = Prefs.of(a);
        long installed = 0, updated = 0;
        try {
            android.content.pm.PackageInfo i = a.getPackageManager().getPackageInfo(a.getPackageName(), 0);
            installed = i.firstInstallTime; updated = i.lastUpdateTime;
        } catch (android.content.pm.PackageManager.NameNotFoundException e) { return "the installation's dates cannot be read"; }
        return Opinion.notDue(p.getBoolean(OFF, false), p.contains(KEPT) || p.contains(SURVEY_KEPT), p.getLong(AT, 0), installed, updated, System.currentTimeMillis());
    }

    /** One that could not be sent stays on the phone until the form opens again: offered as it was written, once */
    private static void keep(android.content.Context c, Form f) {
        if (f.survey) {
            org.json.JSONArray k = new org.json.JSONArray().put(f.stars).put(String.join(",", f.likes)).put(String.join(",", f.dislikes)).put(f.text).put(f.change);
            Prefs.of(c).edit().putString(SURVEY_KEPT, k.toString()).apply();
            return;
        }
        Prefs.of(c).edit().putString(KEPT, f.stars + "\n" + f.recommend + "," + f.why + "\n" + f.text).apply();
    }

    /** The form with what keep left in it, or an empty one */
    private static Form kept(MainActivity a) {
        Form f = new Form();
        String[] k = Prefs.of(a).getString(KEPT, "").split("\n", 3);
        if (k.length == 3 && k[0].matches("[1-5]")) { f.stars = k[0].charAt(0) - '0'; String[] r = k[1].split(",", 2); f.recommend = r[0]; f.why = r.length > 1 ? r[1] : ""; f.text = k[2]; }
        Prefs.of(a).edit().remove(KEPT).apply();
        return f;
    }

    /** As kept, the survey's when survey */
    private static Form kept(MainActivity a, boolean survey) {
        if (!survey) return kept(a);
        Form f = new Form();
        f.survey = true;
        try {
            org.json.JSONArray k = new org.json.JSONArray(Prefs.of(a).getString(SURVEY_KEPT, "[]"));
            if (k.length() == 5) {
                f.stars = Math.max(0, Math.min(5, k.getInt(0)));
                for (String s : k.getString(1).split(",")) if (!s.isEmpty()) Opinion.pick(f.likes, s, true);
                for (String s : k.getString(2).split(",")) if (!s.isEmpty()) Opinion.pick(f.dislikes, s, true);
                f.text = k.getString(3); f.change = k.getString(4);
            }
        } catch (org.json.JSONException e) { /* an empty one */ }
        Prefs.of(a).edit().remove(SURVEY_KEPT).apply();
        return f;
    }

    /** The random number of this installation's opinions: made the first time one is sent, used for nothing else, gone with the app or its data */
    private static String id(android.content.Context c) {
        String s = Prefs.of(c).getString(ID, "");
        if (s.matches("[0-9a-f]{32}")) return s;
        byte[] r = new byte[16];
        new java.security.SecureRandom().nextBytes(r);
        StringBuilder b = new StringBuilder();
        for (byte x : r) b.append(String.format(java.util.Locale.ROOT, "%02x", x & 255));
        Prefs.of(c).edit().putString(ID, b.toString()).putString(TeamReplies.OPINION_SAID, "").apply();   // no comment sent with it yet
        return b.toString();
    }

    /** From Settings, whenever the player wants */
    static void open(MainActivity a) {
        if (URL.isEmpty()) { a.openLink(dev.peanuts.ui.AboutData.REQUEST_GAME); return; }
        show(a, kept(a), false);
    }

    /** The survey from Settings, whenever the player wants */
    static void survey(MainActivity a) {
        if (URL.isEmpty()) { a.openLink(dev.peanuts.ui.AboutData.REQUEST_GAME); return; }
        show(a, kept(a, true), false);
    }

    /** Home shows (again): a form whose screen a fold closed comes back on this one; any other one left is let go */
    static void resume(MainActivity a) {
        home = new java.lang.ref.WeakReference<>(a);
        DonateAsk.opened();
        FollowUp.resume(a);
        WorksNow.resume(a);
        Wishes.resume(a);
        ShareApp.resume(a);   // the thank-you with the link to share, as this form
        Form f = form;
        if (f == null || f.a == a) return;
        form = null;
        if (!f.a.isChangingConfigurations()) return;
        if (f.failed != 0) notSent(a, f, f.failed); else show(a, f, f.asked);
    }

    /** The window shows now (or WorksNow's, which counts for this week too) */
    static void asked(MainActivity a) {
        Prefs.of(a).edit().putLong(AT, System.currentTimeMillis()).apply();
    }

    private static String app() { return "3decker-NX " + BuildConfig.VERSION_NAME + " " + BuildConfig.NX_FLAVOR; }
    private static String device() { return Build.MANUFACTURER + " " + Build.MODEL; }
    private static String gpu(MainActivity a) {
        String g = GpuGl.name() != null ? GpuGl.name() : Prefs.of(a).getString(LightMode.GPU_KEY, "");
        return g.replace("Qualcomm ", "").replace("(TM) ", "");
    }
    private static String android() { return Build.VERSION.RELEASE + " (SDK " + Build.VERSION.SDK_INT + ")"; }
    private static String lang(MainActivity a) { String l = dev.peanuts.ui.Lang.web(a); return l.isEmpty() ? "en" : l; }

    /** asked: Home asks (Not now, Don't ask again); else the player opened it */
    private static void show(MainActivity a, Form f, boolean asked) {
        f.a = a;
        f.asked = asked;
        f.failed = 0;
        form = f;
        if (f.survey) { showSurvey(a, f); return; }
        dev.peanuts.ui.Sheet.Body box = new dev.peanuts.ui.Sheet.Body(a);
        if (f.lost) box.text(t(a, "On December 25 our page was full and your opinion may not have reached us. Would you tell us again? Thank you!"));
        box.text(t(a, "Tap the stars. It helps us know what to improve."));
        TextView lines = Ui.small(a, "");
        Button[] send = {null};
        lines.setTypeface(android.graphics.Typeface.MONOSPACE);
        EditText text = new EditText(a);
        text.setText(f.text);
        text.setMinLines(2);
        text.setMaxLines(5);
        text.setInputType(android.text.InputType.TYPE_CLASS_TEXT | android.text.InputType.TYPE_TEXT_FLAG_MULTI_LINE | android.text.InputType.TYPE_TEXT_FLAG_CAP_SENTENCES);
        text.setFilters(new android.text.InputFilter[] {new android.text.InputFilter.LengthFilter(Opinion.TEXT_MAX)});
        text.addTextChangedListener(new android.text.TextWatcher() {
            @Override public void beforeTextChanged(CharSequence s, int st, int c, int af) {}
            @Override public void onTextChanged(CharSequence s, int st, int b, int c) {}
            @Override public void afterTextChanged(android.text.Editable e) { f.text = e.toString(); if (send[0] != null) send[0].setEnabled(Opinion.ready(f.stars, f.why, f.text)); }
        });
        LinearLayout row = new LinearLayout(a);
        Button[] stars = new Button[5];
        LinearLayout friend = new LinearLayout(a);
        Button[] would = new Button[3];
        LinearLayout problem = new LinearLayout(a);   // with 1 to 3 stars only
        Button[] whys = new Button[Opinion.WHY.length];
        Runnable paint = () -> {
            paint(a, f, stars);
            boolean ask = Opinion.asksWhy(f.stars);
            problem.setVisibility(ask ? android.view.View.VISIBLE : android.view.View.GONE);
            for (int i = 0; i < whys.length; i++) {
                boolean on = Opinion.WHY[i].equals(f.why);
                String word = t(a, Opinion.WHY_WORDS[i]);
                whys[i].setText(on ? "✓ " + word : word);
                whys[i].setContentDescription(word);
                whys[i].setSelected(on);
                whys[i].setTextColor(a.getColor(on ? R.color.bn_accent : R.color.bn_text_2));
            }
            text.setHint(t(a, ask && f.why.equals("other") ? "Tell us what happened" : ask ? "What went wrong? (optional)" : "Your comment (optional)"));
            for (int i = 0; i < 3; i++) {
                boolean on = Opinion.RECOMMEND[i].equals(f.recommend);
                String word = t(a, Opinion.RECOMMEND_WORDS[i]);
                would[i].setText(on ? "✓ " + word : word);
                would[i].setContentDescription(word);
                would[i].setSelected(on);
                would[i].setTextColor(a.getColor(on ? R.color.bn_accent : R.color.bn_text_2));
            }
            lines.setText(Opinion.lines(f.stars, f.recommend, f.why, app(), device(), gpu(a), android(), lang(a)));
            if (send[0] != null) send[0].setEnabled(Opinion.ready(f.stars, f.why, f.text));
        };
        stars(a, f, row, stars, paint);
        box.group(row);
        problem.setOrientation(LinearLayout.VERTICAL);
        problem.addView(dev.peanuts.ui.Sheet.heading(a, t(a, "What is the main problem? Pick one to send your opinion")));
        for (int i = 0; i < whys.length; i++) {
            String is = Opinion.WHY[i];
            whys[i] = Ui.button(a, "", Ui.Kind.QUIET, v -> { f.why = is; paint.run(); if (is.equals("other")) text.post(text::requestFocus); });   // "other" waits for words: the window scrolls down to where they go
            problem.addView(whys[i], new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));
        }
        box.group(problem);
        boolean large = a.getResources().getConfiguration().fontScale > 1.3f;   // the three answers one under the other
        friend.setOrientation(large ? LinearLayout.VERTICAL : LinearLayout.HORIZONTAL);
        for (int i = 0; i < 3; i++) {
            String is = Opinion.RECOMMEND[i];
            would[i] = Ui.button(a, "", Ui.Kind.QUIET, v -> { f.recommend = is.equals(f.recommend) ? "" : is; paint.run(); });   // the same one again: no answer
            would[i].setPadding(Ui.dp(a, 4), 0, Ui.dp(a, 4), 0);   // room for "✓ Tal vez" on a narrow phone
            friend.addView(would[i], large ? new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT)
                    : new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1));
        }
        box.group(dev.peanuts.ui.Sheet.heading(a, t(a, "Would you recommend it to a friend? (optional)")));
        box.under(friend);
        box.group(text);
        box.note(t(a, TeamReplies.MAY_ANSWER));
        box.note(t(a, "Opinions are public on GitHub: don't write personal data (email, phone). This goes with your comment:"));
        box.under(lines);
        box.note(t(a, "A random number of this installation goes too, so that only your last opinion counts. It says nothing about you."));
        Button privacy = Ui.button(a, t(a, "Privacy"), Ui.Kind.QUIET, v -> dev.peanuts.ui.LegalText.privacy(a));
        privacy.setLayoutParams(new LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT));
        box.add(privacy, dev.peanuts.ui.Sheet.NOTE);
        send[0] = open(a, f, t(a, "How is 3decker-NX going for you?"), box).getButton(DialogInterface.BUTTON_POSITIVE);
        paint.run();
    }

    private static void stars(MainActivity a, Form f, LinearLayout row, Button[] stars, Runnable paint) {
        for (int i = 0; i < 5; i++) {
            int n = i + 1;
            stars[i] = Ui.button(a, "☆", Ui.Kind.QUIET, v -> { f.stars = n; paint.run(); });
            stars[i].setTextSize(android.util.TypedValue.COMPLEX_UNIT_DIP, 30);   // a picture, not text: at a large font size a star was wider than its fifth of the row and showed as "…"
            stars[i].setPadding(0, 0, 0, 0);
            stars[i].setMinWidth(0);
            stars[i].setMinimumWidth(0);
            stars[i].setContentDescription(t(a, n == 1 ? "1 star" : "{} stars").replace("{}", String.valueOf(n)));
            row.addView(stars[i], new LinearLayout.LayoutParams(0, Ui.dp(a, 56), 1));
        }
    }

    private static void paint(MainActivity a, Form f, Button[] stars) {
        for (int i = 0; i < 5; i++) {
            stars[i].setText(i < f.stars ? "★" : "☆");
            stars[i].setTextColor(a.getColor(i < f.stars ? R.color.bn_accent : R.color.bn_text_2));
            stars[i].setSelected(i == f.stars - 1);
        }
    }

    /** The window over Home, with its buttons; showing it counts for this week */
    private static AlertDialog open(MainActivity a, Form f, String title, android.view.View box) {
        boolean asked = f.asked;
        dev.peanuts.ui.Sheet sh = new dev.peanuts.ui.Sheet(a);
        sh.setTitle(title).setView(box);
        sh.setPositiveButton("Send", (d, w) -> send(a, f));
        sh.setNegativeButton(asked ? "Not now" : "Cancel", null);
        if (asked) sh.setNeutralButton("Don't ask again", (d, w) -> Prefs.of(a).edit().putBoolean(OFF, true).apply());
        sh.setOnDismissListener(d -> {
            if (form != f || f.a != a || a.isChangingConfigurations()) return;   // a fold: resume shows it again
            form = null;
        });
        AlertDialog dialog = sh.show();
        dialog.setCanceledOnTouchOutside(false);   // a tap meant for Home as it opened closed it unseen, for a week; Back, B and its buttons close it
        asked(a);
        if (asked) FollowUp.windowIsShown();
        return dialog;
    }

    private static String surveyText(MainActivity a, Form f) { return Opinion.surveyText(f.likes, f.dislikes, dev.peanuts.ui.Lang.lang(a), f.text, f.change); }

    /** What the player likes most and least of the app */
    private static void showSurvey(MainActivity a, Form f) {
        if (f.asked && !f.offered) {   // once for each time Home offers it, not again for a fold
            f.offered = true;
            Prefs.of(a).edit().putInt(SURVEY_OFFERED, Prefs.of(a).getInt(SURVEY_OFFERED, 0) + 1).apply();
        }
        dev.peanuts.ui.Sheet.Body box = new dev.peanuts.ui.Sheet.Body(a);
        AlertDialog[] d = {null};
        box.text(t(a, "This is about the app, not about whether one game runs: that depends on each phone. If a game gives you trouble, report it apart."));
        Button report = Ui.button(a, t(a, "A game fails or runs slow"), Ui.Kind.QUIET, v -> { d[0].dismiss(); a.startActivityForResult(AllGamesActivity.reportPick(a), AllGamesActivity.REPORT_PICK); });
        report.setLayoutParams(new LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT));
        box.add(report, dev.peanuts.ui.Sheet.NOTE);
        TextView lines = Ui.small(a, ""), missing = Ui.small(a, t(a, "To send it, pick at least one answer and tap the stars."));
        lines.setTypeface(android.graphics.Typeface.MONOSPACE);
        Button[] stars = new Button[5];
        java.util.List<Runnable> lists = new java.util.ArrayList<>();
        Runnable paint = () -> {
            for (Runnable r : lists) r.run();
            paint(a, f, stars);
            lines.setText(Opinion.lines(f.stars, "", "", app(), device(), gpu(a), android(), lang(a)) + "\ntext: " + surveyText(a, f));
            boolean ready = Opinion.surveyReady(f.stars, f.likes, f.dislikes);
            missing.setVisibility(ready ? android.view.View.GONE : android.view.View.VISIBLE);
            if (d[0] != null) d[0].getButton(DialogInterface.BUTTON_POSITIVE).setEnabled(ready);
        };
        box.group(dev.peanuts.ui.Sheet.heading(a, t(a, "What do you like most? (up to 3)")));
        under(box, checks(a, f.likes, false, lists, paint));
        box.group(dev.peanuts.ui.Sheet.heading(a, t(a, "What do you like least, or should we improve? (up to 3)")));
        under(box, checks(a, f.dislikes, true, lists, paint));
        box.group(words(a, "Why do you like it? (optional)", f.text, s -> { f.text = s; paint.run(); }));
        box.group(words(a, "What would you change? (optional)", f.change, s -> { f.change = s; paint.run(); }));
        box.group(dev.peanuts.ui.Sheet.heading(a, t(a, "How many stars for the whole app?")));
        LinearLayout row = new LinearLayout(a);
        stars(a, f, row, stars, paint);
        box.under(row);
        box.add(missing, dev.peanuts.ui.Sheet.NOTE);
        box.note(t(a, TeamReplies.MAY_ANSWER));
        box.note(t(a, "Answering is optional. Answers are public on GitHub: don't write personal data (email, phone). This is all that goes:"));
        box.under(lines);
        box.note(t(a, "A random number of this installation goes too, so that only your last opinion counts. It says nothing about you."));
        Button privacy = Ui.button(a, t(a, "Privacy"), Ui.Kind.QUIET, v -> dev.peanuts.ui.LegalText.privacy(a));
        privacy.setLayoutParams(new LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT));
        box.add(privacy, dev.peanuts.ui.Sheet.NOTE);
        d[0] = open(a, f, t(a, "What do you think of the app?"), box);
        paint.run();
    }

    /** The boxes' own room reaches into the panel's side room, so a box is on the edge of the text. Only at the start: past the end the words would be cut */
    private static void under(dev.peanuts.ui.Sheet.Body box, LinearLayout list) {
        box.under(list);
        LinearLayout.LayoutParams lp = (LinearLayout.LayoutParams) list.getLayoutParams();
        lp.setMarginStart(-Ui.dp(box.getContext(), 7));
    }

    /** One question's check boxes, two beside each other where the words fit; with PICKS of them checked the others wait */
    private static LinearLayout checks(MainActivity a, java.util.Set<String> picked, boolean none, java.util.List<Runnable> lists, Runnable paint) {
        LinearLayout box = new LinearLayout(a);
        box.setOrientation(LinearLayout.VERTICAL);
        android.content.res.Configuration c = a.getResources().getConfiguration();
        boolean two = c.screenWidthDp >= 350 && c.fontScale <= 1.1f;
        int n = Opinion.PARTS.length + (none ? 1 : 0);
        LinearLayout row = null;
        for (int i = 0; i < n; i++) {
            String key = i < Opinion.PARTS.length ? Opinion.PARTS[i] : Opinion.NONE;
            android.widget.CheckBox b = new android.widget.CheckBox(a);
            b.setText(t(a, i < Opinion.PARTS.length ? Opinion.PARTS_WORDS[i] : Opinion.NONE_WORDS));
            b.setTextSize(13);
            b.setTextColor(a.getColor(R.color.bn_text));
            b.setPaddingRelative(0, 0, Ui.dp(a, 2), 0);
            b.setMinHeight(Ui.dp(a, 48));
            b.setOnClickListener(v -> { Opinion.pick(picked, key, b.isChecked()); paint.run(); });
            lists.add(() -> { boolean on = picked.contains(key); b.setChecked(on); boolean free = on || key.equals(Opinion.NONE) || !Opinion.full(picked); b.setEnabled(free); b.setAlpha(free ? 1 : .5f); });
            if (!two) { box.addView(b, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT)); continue; }
            if (i % 2 == 0) { row = new LinearLayout(a); row.setBaselineAligned(false); box.addView(row, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT)); }
            row.addView(b, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1));
            if (i == n - 1 && i % 2 == 0) row.addView(new android.view.View(a), new LinearLayout.LayoutParams(0, 1, 1));
        }
        return box;
    }

    private static EditText words(MainActivity a, String hint, String was, java.util.function.Consumer<String> typed) {
        EditText e = new EditText(a);
        e.setHint(t(a, hint));
        e.setText(was);
        e.setMaxLines(4);
        e.setInputType(android.text.InputType.TYPE_CLASS_TEXT | android.text.InputType.TYPE_TEXT_FLAG_MULTI_LINE | android.text.InputType.TYPE_TEXT_FLAG_CAP_SENTENCES);
        e.setFilters(new android.text.InputFilter[] {new android.text.InputFilter.LengthFilter(Opinion.SAYS_MAX)});
        e.addTextChangedListener(new android.text.TextWatcher() {
            @Override public void beforeTextChanged(CharSequence s, int st, int c, int af) {}
            @Override public void onTextChanged(CharSequence s, int st, int b, int c) {}
            @Override public void afterTextChanged(android.text.Editable s) { typed.accept(s.toString()); }
        });
        return e;
    }

    private static void send(MainActivity a, Form f) {
        String json = Opinion.sendBody(f.stars, f.recommend, f.why, f.survey ? surveyText(a, f) : f.text, id(a), app(), device(), gpu(a), android(), lang(a));
        String once = SendOnce.key("opinion", json);
        if (!SendOnce.begin(once)) return;   // on its way already
        dev.peanuts.ui.Toasts.makeText(a, t(a, "Sending…"), Toast.LENGTH_SHORT).show();
        new Thread(() -> {
            int got = post(URL, json);
            SendOnce.end(once);
            a.runOnUiThread(() -> done(a, f, got));
        }, "opinion-send").start();
    }

    /** The POST's HTTP code (-1: none) */
    static int post(String url, String json) {
        try {
            java.net.HttpURLConnection c = (java.net.HttpURLConnection) new java.net.URL(url).openConnection();
            c.setConnectTimeout(15_000); c.setReadTimeout(30_000);
            c.setRequestMethod("POST"); c.setDoOutput(true);
            byte[] bytes = json.getBytes(java.nio.charset.StandardCharsets.UTF_8);
            c.setFixedLengthStreamingMode(bytes.length);   // never sent again on its own (FeedbackFlow.post)
            c.setRequestProperty("Content-Type", "application/json; charset=utf-8");
            c.setRequestProperty("X-3decker-NX", "1");
            c.setRequestProperty("User-Agent", "3decker-NX/" + BuildConfig.VERSION_NAME);
            try (java.io.OutputStream o = c.getOutputStream()) { o.write(bytes); }
            int code = c.getResponseCode();
            c.disconnect();
            return code;
        } catch (java.io.IOException | RuntimeException e) { return -1; }
    }

    private static void done(MainActivity from, Form f, int got) {
        if (got == 200) {
            if (f.survey) Prefs.of(from).edit().remove(SURVEY_KEPT).putBoolean(SURVEY_SENT, true).apply(); else Prefs.of(from).edit().remove(KEPT).apply();
            TeamReplies.said(from, TeamReplies.OPINION_SAID, f.survey ? (f.text.trim() + " " + f.change.trim()).trim() : f.text);
        } else keep(from, f);
        MainActivity now = home.get(), a = (from.isFinishing() || from.isDestroyed()) && now != null && now.resumed ? now : from;   // a fold while it was sent: on the new screen
        if (a.isFinishing() || a.isDestroyed()) {   // the screen was made anew meanwhile: said in a line, on whichever shows
            if (got != 200 && form == null) { f.a = from; f.failed = got; form = f; }   // what was typed, back when Home shows (resume)
            dev.peanuts.ui.Toasts.makeText(a.getApplicationContext(), t(a, got == 200 ? "Your opinion was sent. Thank you!" : "Could not send it"), Toast.LENGTH_LONG).show();
            return;
        }
        if (got == 200) {
            ShareApp.thanks(a, f.stars);
            return;
        }
        notSent(a, f, got);
    }

    private static void notSent(MainActivity a, Form f, int got) {
        f.a = a;
        f.failed = got;
        form = f;
        new dev.peanuts.ui.Sheet(a).setTitle(t(a, "Could not send it"))
                .setMessage(t(a, got == 429 ? "Too many opinions today. Yours stays on this phone, and the app will offer to send it tomorrow." : "Check the internet connection and try again."))
                .setPositiveButton(t(a, "Back to my opinion"), (d, w) -> show(a, f, false))
                .setNegativeButton("Close", null)
                .setOnDismissListener(d -> { if (form == f && f.a == a && f.failed != 0 && !a.isChangingConfigurations()) form = null; })   // a fold: resume shows it again
                .show().setCanceledOnTouchOutside(false);
    }
}
