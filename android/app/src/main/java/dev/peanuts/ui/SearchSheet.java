package dev.peanuts.ui;

import android.app.Activity;
import android.app.AlertDialog;
import android.graphics.Rect;
import android.text.Editable;
import android.text.InputType;
import android.text.TextWatcher;
import android.view.KeyEvent;
import android.view.View;
import android.view.Window;
import android.view.WindowManager;
import android.view.inputmethod.EditorInfo;
import android.view.inputmethod.InputMethodManager;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;

import java.util.List;

/**
 * The search as a sheet of the app (Back and B close it): a field, and under it what matches the words typed so far. Settings (SettingsPage) and a game's
 * page (GamePage) each give what it finds; the field, the results' rows, the keyboard and the way a row found is shown are the same for both.
 */
final class SearchSheet {
    private SearchSheet() {}

    /** One result: its title, where it is (null: nothing under the title), its Peanuts icon, and what a tap or A does once the sheet is gone */
    static final class Hit {
        final String title, icon;
        final CharSequence where;
        final Runnable go;
        Hit(String title, CharSequence where, String icon, Runnable go) { this.title = title; this.where = where; this.icon = icon; this.go = go; }
    }

    /** What is found for the words typed so far, written into out (empty when it is called) */
    interface Finder { void find(Out out, String query); }

    /** The results' place in the sheet */
    static final class Out {
        private final Activity a;
        private final AlertDialog d;
        private final Sheet.Body body;
        Out(Activity a, AlertDialog d, Sheet.Body body) { this.a = a; this.d = d; this.body = body; }

        void note(String s) { body.note(s); }

        /** A heading over a card of results; nothing when there are none */
        void group(String label, List<Hit> hits) {
            if (hits.isEmpty()) return;
            body.group(PUi.section(a, label));
            LinearLayout card = body.under(PUi.listCard(a));
            for (Hit h : hits) {
                PUi.Setting r = new PUi.Setting(a, "", h.title, v -> { d.dismiss(); h.go.run(); }).value(h.where).chevron(a);
                SettingsPage.likeUpstream(r.view);
                TextView title = (TextView) ((LinearLayout) r.view.getChildAt(1)).getChildAt(0);   // 3DECKER-NX: whole, on as many lines as it takes: a question of Help chat is a sentence
                title.setSingleLine(false);
                title.setMaxLines(4);
                SettingsPage.tileIcon(r.view, h.icon);
                card.addView(r.view);
            }
        }
    }

    private static AlertDialog open;
    private static Activity owner;

    /** Opens it; typed: the words already in the field (null: none). Nothing while one shows */
    static void open(Activity a, String title, String hint, String typed, Finder finder) {
        if (open != null && open.isShowing() && !owner.isDestroyed()) return;
        Sheet.Body box = new Sheet.Body(a);
        EditText q = new EditText(a);
        q.setHint(hint);
        q.setTextSize(15);
        q.setSingleLine(true);
        q.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS);
        q.setImeOptions(EditorInfo.IME_ACTION_SEARCH | EditorInfo.IME_FLAG_NO_EXTRACT_UI);   // landscape (the Thor): the keyboard beside the results, not over them
        q.setOnEditorActionListener((v, id, ev) -> {   // the keyboard's search key: the keyboard goes, the results show (a landscape screen has room for one of them)
            boolean enter = ev != null && ev.getKeyCode() == KeyEvent.KEYCODE_ENTER && ev.getAction() == KeyEvent.ACTION_DOWN;   // a hardware keyboard
            if (id != EditorInfo.IME_ACTION_SEARCH && !enter) return false;
            InputMethodManager im = a.getSystemService(InputMethodManager.class);
            if (im != null) im.hideSoftInputFromWindow(v.getWindowToken(), 0);
            return true;
        });
        box.group(q);
        Sheet.Body results = box.group(new Sheet.Body(a));
        AlertDialog d = PUi.sheet(a, title, box).setNegativeButton("Close", null).create();
        Out out = new Out(a, d, results);
        if (typed != null) { q.setText(typed.trim()); q.setSelection(q.getText().length()); }
        q.addTextChangedListener(new TextWatcher() {
            @Override public void beforeTextChanged(CharSequence x, int st, int c, int af) {}
            @Override public void onTextChanged(CharSequence x, int st, int b, int c) {}
            @Override public void afterTextChanged(Editable x) { results.removeAllViews(); finder.find(out, x.toString()); }
        });
        finder.find(out, q.getText().toString());
        d.setOnKeyListener((x, k, e) -> {   // B closes it, as a dialog of the app
            if (k != KeyEvent.KEYCODE_BUTTON_B) return false;
            if (e.getAction() == KeyEvent.ACTION_UP) x.cancel();
            return true;
        });
        d.setOnDismissListener(x -> { if (open == d) { open = null; owner = null; } });
        Window w = d.getWindow();
        if (w != null) {
            w.setSoftInputMode(WindowManager.LayoutParams.SOFT_INPUT_STATE_VISIBLE | WindowManager.LayoutParams.SOFT_INPUT_ADJUST_RESIZE);
            Motion.sheet(d);
        }
        open = d;
        owner = a;
        d.show();
        if (w != null) {
            SettingsPage.watchFocus(w);
            w.getDecorView().addOnAttachStateChangeListener(new View.OnAttachStateChangeListener() {   // its window went with the activity: nothing of it stays here
                @Override public void onViewAttachedToWindow(View v) {}
                @Override public void onViewDetachedFromWindow(View v) { if (open == d) { open = null; owner = null; } }
            });
        }
        q.requestFocus();
    }

    /** The activity went: its sheet with it */
    static void close(Activity a) {
        if (open == null || owner != a) return;
        AlertDialog d = open;
        open = null;
        owner = null;
        try { d.dismiss(); } catch (RuntimeException ignored) { /* its window went with the activity */ }
    }

    /** A row found: the page scrolled to it, the focus on it (a controller) or a calm highlight (touch, and a row that takes no focus) */
    static void show(ScrollView sv, View row) {
        Rect r = new Rect(0, 0, row.getWidth(), row.getHeight());
        sv.offsetDescendantRectToMyCoords(row, r);
        sv.smoothScrollTo(0, Math.max(0, r.top - PUi.dp(row.getContext(), 48)));
        if (row.isInTouchMode() || !row.requestFocus()) SettingsPage.flash(row);
    }
}
