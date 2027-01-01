package dev.nxnative.android;

import android.app.Activity;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.TextView;

import java.util.Map;

/** 3DECKER-NX: the two controls of a report's sheet (FeedbackFlow): a question with its answers to tap, two in a row, and the stars of a game that works */
final class ReportForm {
    private ReportForm() {}

    private static String t(Activity a, String en) { return dev.peanuts.ui.Lang.any(a, en); }

    /** The question's answers, none picked at first: a tap picks one, a tap on the picked one leaves it out. answers gets the report's own English words; then changed */
    static View answers(Activity a, ReportHints.Question q, Map<String, String> answers, Runnable changed) {
        LinearLayout box = new LinearLayout(a);
        box.setOrientation(LinearLayout.VERTICAL);
        Button[] all = new Button[q.answers.length];
        Runnable show = () -> { for (int i = 0; i < all.length; i++) picked(all[i], t(a, q.chips[i]), q.answers[i].equals(answers.get(q.key))); };
        for (int i = 0; i < all.length; i += 2) {
            LinearLayout row = new LinearLayout(a);
            row.setBaselineAligned(false);   // a one-line answer beside a two-line one was moved down and cut
            for (int j = i; j < i + 2; j++) {
                View v = j < all.length ? all[j] = Ui.button(a, "", Ui.Kind.TONAL, null) : new View(a);
                LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.MATCH_PARENT, 1);
                if (j > i) lp.setMarginStart(Ui.dp(a, 8));
                row.addView(v, lp);
            }
            LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
            if (i > 0) lp.topMargin = Ui.dp(a, 8);
            box.addView(row, lp);
        }
        for (int i = 0; i < all.length; i++) {
            String said = q.answers[i];
            all[i].setSingleLine(false);
            all[i].setTextSize(14);
            int h = Ui.dp(a, 8);
            all[i].setPadding(h, h, h, h);
            all[i].setOnClickListener(dev.peanuts.ui.Feel.button(v -> {
                if (said.equals(answers.get(q.key))) answers.remove(q.key); else answers.put(q.key, said);
                show.run(); changed.run();
            }));
        }
        show.run();
        return box;
    }

    /** How an answer looks, picked or not */
    static void picked(Button b, String word, boolean on) {
        b.setText(on ? "✓ " + word : word);
        b.setContentDescription(word);
        b.setSelected(on);
        Ui.kind(b, on ? Ui.Kind.PRIMARY : Ui.Kind.TONAL);
    }

    /** Five stars to tap and the word of the one picked; rating[0] is 0 until then */
    static View stars(Activity a, int[] rating, Runnable changed) {
        LinearLayout box = new LinearLayout(a), row = new LinearLayout(a);
        box.setOrientation(LinearLayout.VERTICAL);
        row.setGravity(Gravity.CENTER);
        Button[] all = new Button[Feedback.STARS.length];
        TextView word = Ui.small(a, "");
        word.setGravity(Gravity.CENTER);
        Runnable show = () -> {
            for (int i = 0; i < all.length; i++) { all[i].setText(i < rating[0] ? "★" : "☆"); all[i].setSelected(i + 1 == rating[0]); }
            word.setText(rating[0] > 0 ? t(a, Feedback.STARS[rating[0] - 1]) : t(a, "How did it run overall?"));
        };
        for (int i = 0; i < all.length; i++) {
            int n = i + 1;
            all[i] = Ui.button(a, "", Ui.Kind.QUIET, v -> { rating[0] = n; show.run(); changed.run(); });
            all[i].setTextSize(30);
            all[i].setMinWidth(0); all[i].setMinimumWidth(0);
            all[i].setPadding(0, 0, 0, 0);
            all[i].setContentDescription(n + " ★, " + t(a, Feedback.STARS[i]));
            row.addView(all[i], new LinearLayout.LayoutParams(Ui.dp(a, 48), Ui.dp(a, 52)));
        }
        show.run();
        box.addView(row);
        box.addView(word, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));
        return box;
    }
}
