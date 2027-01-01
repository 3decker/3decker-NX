package dev.nxnative.android;

import android.app.AlertDialog;
import android.content.DialogInterface;
import android.view.View;
import android.widget.Button;
import android.widget.CheckBox;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.TextView;

import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Set;

/**
 * 3DECKER-NX: "Does it work now?". A player who reported a problem seldom comes back to say that a later version fixed it. When a game they reported with an older version of
 * the app ran about ten minutes and they left it themselves (ReportList.worksNow; SessionStats and ExitWatch's record), Home asks once, in place of "How did it run?":
 * Yes / Better, but not completely / Still the same, new stars and a comment if they like. Nothing leaves the phone unless they press Send: then it is a new report that
 * continues the first one (the Worker's continues.js), with the line follow_up; the first one and its stars stay as they were. Not now, Back or an answer: that report is
 * not asked about again. One window a start (FollowUp.windowShown), and it counts for the opinion window's week. Switch 1 games only: the others keep no session figures here.
 */
final class WorksNow {
    private WorksNow() {}

    private static final String ASKED = "works_now_asked";

    /** The question that shows, and what it holds, so a fold brings it back */
    private static final class Form { MainActivity a; Game g; ReportList.Entry e; int answer = -1, stars; String text = ""; boolean log = true; }
    private static Form form;

    private static String t(android.content.Context c, String en) { return dev.peanuts.ui.Lang.any(c, en); }

    /** Back on Home after a session (AfterPlay; m: its figures). True when it asked */
    static boolean ask(MainActivity a, Game g, Map<String, String> m) {
        if (Feedback.SEND_URL.isEmpty() || FollowUp.windowShown() || form != null) return false;
        Map<String, String> run = ExitWatch.read(a);
        boolean left = g.titleId.equalsIgnoreCase(run.get("title")) && "stopped".equals(run.get("state"));   // not a crash, nor closed by Android
        ReportList.Entry e = ReportList.worksNow(FollowUp.kept(a), g.titleId, BuildConfig.VERSION_NAME, SessionStats.num(m, "seconds"), left,
                Prefs.of(a).getStringSet(ASKED, java.util.Collections.emptySet()));
        if (e == null) return false;
        Form f = new Form();
        f.g = g; f.e = e;
        show(a, f);
        return true;
    }

    /** Home shows (again): the question of a screen that a fold closed, on this one */
    static void resume(MainActivity a) {
        Form f = form;
        if (f == null || f.a == a) return;
        form = null;
        if (f.a.isChangingConfigurations()) show(a, f);
    }

    /** That report, and this phone's others of the same problem, are not asked about again */
    private static void done(MainActivity a, Form f) {
        Set<String> s = new HashSet<>(Prefs.of(a).getStringSet(ASKED, java.util.Collections.emptySet()));
        s.add(f.e.n);
        s.addAll(ReportList.same(FollowUp.kept(a), f.e, BuildConfig.VERSION_NAME));
        Prefs.of(a).edit().putStringSet(ASKED, s).apply();
    }

    private static Feedback.Kind kind(Form f) { return ReportList.kind(f.e, f.answer < 0 ? "same" : ReportList.ANSWERS[f.answer]); }

    private static String title(Form f, Map<String, String> facts) { return Feedback.title(kind(f), f.g.name, facts.get("gpu"), facts.get("driver"), f.stars); }

    /** The report's lines: follow_up and continues (the number of the first), then what every report says */
    private static String report(Form f, Map<String, String> facts) {
        Map<String, String> m = new LinkedHashMap<>();
        m.put("follow_up", f.answer < 0 ? "-" : ReportList.ANSWERS[f.answer]);
        m.put("continues", "#" + f.e.n);
        m.putAll(facts);
        return Feedback.report(kind(f), f.stars, m);
    }

    private static void show(MainActivity a, Form f) {
        f.a = a;
        form = f;
        FollowUp.windowIsShown();
        OpinionForm.asked(a);
        Map<String, String> facts = FeedbackFlow.facts(a, f.g);
        SentLog log = SentLog.of(FeedbackFlow.lastLog(a, f.g.titleId));
        SentLogUi logPart = new SentLogUi(a, null);
        dev.peanuts.ui.Sheet.Body box = new dev.peanuts.ui.Sheet.Body(a);
        box.text(t(a, ReportList.told(f.e)).replace("{}", f.g.name));
        Button[] answers = new Button[ReportList.ANSWERS.length], stars = new Button[5], send = {null};
        EditText text = new EditText(a);
        CheckBox attach = new CheckBox(a);
        TextView lines = Ui.small(a, "");
        lines.setTypeface(android.graphics.Typeface.MONOSPACE);
        lines.setTextIsSelectable(true);
        Runnable paint = () -> {
            for (int i = 0; i < answers.length; i++) {
                String word = t(a, ReportList.ANSWER_WORDS[i]);
                answers[i].setText(i == f.answer ? "✓ " + word : word);
                answers[i].setContentDescription(word);
                answers[i].setSelected(i == f.answer);
            }
            for (int i = 0; i < 5; i++) {
                stars[i].setText(i < f.stars ? "★" : "☆");
                stars[i].setTextColor(a.getColor(i < f.stars ? R.color.bn_accent : R.color.bn_text_2));
                stars[i].setSelected(i == f.stars - 1);
            }
            attach.setVisibility(log != null && f.answer == 2 ? View.VISIBLE : View.GONE);   // still the same: the log of this run
            lines.setText(dev.peanuts.ui.Lang.exact(Feedback.shown(title(f, facts), report(f, facts), f.text, Integer.parseInt(f.e.n))));
            logPart.show(f.answer == 2 && f.log ? log : null);
            if (send[0] != null) send[0].setEnabled(f.answer >= 0 && f.stars > 0);
        };
        for (int i = 0; i < answers.length; i++) {
            int n = i;
            answers[i] = Ui.button(a, "", Ui.Kind.TONAL, v -> { f.answer = n; paint.run(); });
            answers[i].setSingleLine(false);
            if (i == 0) box.group(answers[i]); else box.under(answers[i]);
        }
        LinearLayout row = new LinearLayout(a);
        for (int i = 0; i < 5; i++) {
            int n = i + 1;
            stars[i] = Ui.button(a, "☆", Ui.Kind.QUIET, v -> { f.stars = n; paint.run(); });
            stars[i].setTextSize(android.util.TypedValue.COMPLEX_UNIT_DIP, 30);   // as OpinionForm's: a picture, not text
            stars[i].setPadding(0, 0, 0, 0);
            stars[i].setMinWidth(0);
            stars[i].setMinimumWidth(0);
            stars[i].setContentDescription(t(a, n == 1 ? "1 star" : "{} stars").replace("{}", String.valueOf(n)));
            row.addView(stars[i], new LinearLayout.LayoutParams(0, Ui.dp(a, 56), 1));
        }
        box.group(dev.peanuts.ui.Sheet.heading(a, t(a, "How does it run now?")));
        box.under(row);
        text.setText(f.text);
        text.setHint(t(a, "Your comment (optional)"));
        text.setMinLines(2);
        text.setMaxLines(5);
        text.setInputType(android.text.InputType.TYPE_CLASS_TEXT | android.text.InputType.TYPE_TEXT_FLAG_MULTI_LINE | android.text.InputType.TYPE_TEXT_FLAG_CAP_SENTENCES);
        text.addTextChangedListener(new android.text.TextWatcher() {
            @Override public void beforeTextChanged(CharSequence s, int st, int c, int af) {}
            @Override public void onTextChanged(CharSequence s, int st, int b, int c) {}
            @Override public void afterTextChanged(android.text.Editable e) { f.text = e.toString(); paint.run(); }
        });
        box.group(text);
        attach.setText(t(a, "Attach the game's log (its first and last lines and some from between, without file names, folders or keys): it shows what went wrong"));
        attach.setChecked(f.log);
        attach.setOnCheckedChangeListener((b, on) -> { f.log = on; paint.run(); });
        box.group(attach);
        box.note(t(a, "It is sent as a public report on GitHub, next to your report #{}. Don't write personal data (email, phone).").replace("{}", f.e.n));
        FeedbackFlow.fold(a, box, "See everything that is sent", lines, logPart);
        dev.peanuts.ui.Sheet sh = new dev.peanuts.ui.Sheet(a);
        sh.setTitle(t(a, "Does it work now?")).setView(box);
        sh.setPositiveButton("Send", (d, w) -> {
            FeedbackFlow.send(a, kind(f), title(f, facts), report(f, facts), f.text, f.answer == 2 && f.log ? log : null, Integer.parseInt(f.e.n));
            done(a, f);   // what could not be sent offers GitHub and Save to Downloads, as every report
        });
        sh.setNegativeButton("Not now", (d, w) -> done(a, f));
        sh.setOnCancelListener(d -> done(a, f));   // Back, as Not now
        sh.setOnDismissListener(d -> { if (form == f && f.a == a && !a.isChangingConfigurations()) form = null; });
        AlertDialog dialog = sh.show();
        dialog.setCanceledOnTouchOutside(false);
        send[0] = dialog.getButton(DialogInterface.BUTTON_POSITIVE);
        paint.run();
    }
}
