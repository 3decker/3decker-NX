package dev.nxnative.android;

import android.app.AlertDialog;
import android.content.Context;
import android.graphics.Rect;
import android.text.Editable;
import android.text.InputType;
import android.text.TextWatcher;
import android.view.KeyEvent;
import android.view.View;
import android.view.ViewGroup;
import android.view.ViewParent;
import android.view.Window;
import android.view.WindowManager;
import android.view.inputmethod.EditorInfo;
import android.view.inputmethod.InputMethodManager;
import android.widget.Button;
import android.widget.CompoundButton;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;

import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import java.util.function.Consumer;

/**
 * 3DECKER-NX: the search over a page's settings (Settings, and a game's page), as the Switch 1 side's: a field, and under it the rows that match the words typed so
 * far; a tap or A on one opens the page at that row; B, Back and Close leave everything as it was. The rows are read from the page's own views (Ui.Setting, and its
 * buttons), so a setting added to a page is found with no list to keep. What matches, and in which order, is the app's (S2Hooks.search: dev.peanuts.ui.SettingsSearch,
 * without accents or case); each row is found by the words the player sees and by their English (Tx.english).
 */
final class SettingsFind {
    private SettingsFind() {}

    /** One row found on a page: its place (a game page's tab, or the number of Settings' section), and whether it is under a closed group */
    static final class Found {
        final String place, section, title, icon, where, text;
        final boolean folded;
        Found(String place, String section, String title, String icon, String where, String text, boolean folded) {
            this.place = place; this.section = section; this.title = title; this.icon = icon; this.where = where; this.text = text; this.folded = folded;
        }
    }

    /** What the walk over a page meets: a row or a button, the section label over it, and whether a closed group hides it */
    private interface Meet { void row(View v, String title, String section, boolean folded); }

    /** root's rows and buttons that show, in the page's order. A row that only tells something (not clickable: Played) is no setting; section[0]: the label over the last one */
    private static void walk(View v, String[] section, boolean folded, Meet out) {
        Object tag = v.getTag();
        boolean shows = v.getVisibility() == View.VISIBLE;
        if (tag instanceof Ui.Setting) {
            if (shows && v.isClickable()) out.row(v, ((Ui.Setting) tag).title.getText().toString(), section[0], folded);
        } else if ("section".equals(tag) && v instanceof TextView) section[0] = ((TextView) v).getText().toString();
        else if (v instanceof Ui.Details || v instanceof CompoundButton) return;
        else if (v instanceof Button) {
            if (shows) out.row(v, ((Button) v).getText().toString(), section[0], folded);
        } else if (v instanceof ViewGroup) {
            ViewGroup g = (ViewGroup) v;
            for (int i = 0; i < g.getChildCount(); i++) walk(g.getChildAt(i), section, folded || !shows, out);
        }
    }

    /** Adds the rows of views (a page's parts, in order) to out; page: the page's name before the section's ("Performance › Speed"), null for none */
    static void rows(Context c, List<View> views, String place, String page, List<Found> out) {
        String[] section = {null};
        for (View part : views) walk(part, section, false, (v, title, in, folded) -> {
            if (title.trim().isEmpty()) return;
            StringBuilder text = new StringBuilder();
            words(c, text, title);
            words(c, text, page);
            words(c, text, in);
            String icon = "🔘";
            if (v.getTag() instanceof Ui.Setting) {
                Ui.Setting s = (Ui.Setting) v.getTag();
                icon = s.tile.getText().toString();
                for (TextView t : new TextView[] {s.value, s.status, s.note}) words(c, text, t.getText().toString());
            }
            String where = page == null ? in : in == null ? page : page + " › " + in;
            out.add(new Found(place, in, title, icon, where, text.toString(), folded));
        });
    }

    /** A text's words: as shown, in English, and as the app's tables say it (a profile's option is English on the page: S2Hooks.t) */
    private static void words(Context c, StringBuilder out, String s) {
        if (s == null || s.isEmpty()) return;
        out.append(s).append(' ').append(Tx.english(s)).append(' ').append(S2Hooks.t(c, s)).append(' ');
    }

    /** The search's sheet. titleId and name: the game whose switches Advanced lists (null: every game's); go: opens the page at the row picked */
    static AlertDialog open(MainActivity a, List<Found> rows, String titleId, String name, Consumer<Found> go) {
        List<String[]> index = new ArrayList<>();
        for (Found f : rows) index.add(new String[] {f.title, f.text});
        List<AdvancedTable.Row> switches = AdvancedSettings.table(a, titleId);
        Set<String> recommended = AdvancedPage.recommended(a, titleId);
        LinearLayout box = new LinearLayout(a);
        box.setOrientation(LinearLayout.VERTICAL);
        EditText q = new EditText(a);
        q.setHint(Tx.s(R.string.settings_search_hint));
        q.setTextSize(15);
        q.setSingleLine(true);
        q.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS);
        q.setImeOptions(EditorInfo.IME_ACTION_SEARCH | EditorInfo.IME_FLAG_NO_EXTRACT_UI);   // sideways: the keyboard under the results, not over the whole screen
        q.setOnEditorActionListener((v, id, e) -> {   // the keyboard's search key: the keyboard goes, the results show
            boolean enter = e != null && e.getKeyCode() == KeyEvent.KEYCODE_ENTER && e.getAction() == KeyEvent.ACTION_DOWN;
            if (id != EditorInfo.IME_ACTION_SEARCH && !enter) return false;
            InputMethodManager im = a.getSystemService(InputMethodManager.class);
            if (im != null) im.hideSoftInputFromWindow(v.getWindowToken(), 0);
            return true;
        });
        Ui.add(box, q, 0);
        LinearLayout list = Ui.add(box, new LinearLayout(a), 8);
        list.setOrientation(LinearLayout.VERTICAL);
        AlertDialog[] d = new AlertDialog[1];
        q.addTextChangedListener(new TextWatcher() {
            @Override public void beforeTextChanged(CharSequence s, int st, int c, int af) {}
            @Override public void onTextChanged(CharSequence s, int st, int b, int c) {}
            @Override public void afterTextChanged(Editable e) {
                list.removeAllViews();
                String query = e.toString().trim();
                if (query.isEmpty()) return;
                List<Integer> hits = S2Hooks.search.apply(index, query);
                if (!hits.isEmpty()) {
                    LinearLayout card = Ui.add(list, Ui.listCard(a), 0);
                    for (int i : hits) {
                        Found f = rows.get(i);
                        card.addView(new Ui.Setting(a, f.icon, f.title, v -> { d[0].dismiss(); go.accept(f); }).value(f.where).chevron(a).view);
                    }
                }
                List<AdvancedTable.Row> adv = AdvancedTable.visible(switches, titleId, false, true, recommended, query);   // the Advanced page's own search
                if (!adv.isEmpty()) {
                    Ui.add(list, Ui.section(a, Tx.s(R.string.game_advanced_switches)), 14);
                    LinearLayout card = Ui.add(list, Ui.listCard(a), 6);
                    for (AdvancedTable.Row r : adv)
                        card.addView(new Ui.Setting(a, "🛠️", r.title(), v -> { d[0].dismiss(); a.openAdvanced(titleId, name, r.title()); })
                                .value(r.tryIf.isEmpty() ? null : "Try this if " + r.tryIf + ".").chevron(a).view);
                }
                if (hits.isEmpty() && adv.isEmpty()) Ui.add(list, Ui.small(a, Tx.s(R.string.settings_search_none)), 0);
            }
        });
        d[0] = Ui.sheet(a, Tx.s(R.string.settings_search), box).setNegativeButton(Tx.s(R.string.common_close), null).show();   // (PadFocus.Builder: B closes it, the focus frame)
        Window w = d[0].getWindow();
        if (w != null) w.setSoftInputMode(WindowManager.LayoutParams.SOFT_INPUT_STATE_VISIBLE | WindowManager.LayoutParams.SOFT_INPUT_ADJUST_RESIZE);
        q.requestFocus();
        return d[0];
    }

    /** The row found, on the page built at its place: scrolled into view, then the focus on it (a controller) or a short highlight (touch) */
    static void reveal(View root, Found f) {
        View[] at = new View[2];   // the row in its section, else the first of its name
        walk(root, new String[] {null}, false, (v, title, section, folded) -> {
            if (folded || !title.equals(f.title)) return;
            if (at[1] == null) at[1] = v;
            if (at[0] == null && java.util.Objects.equals(section, f.section)) at[0] = v;
        });
        View row = at[0] != null ? at[0] : at[1];
        if (row == null) return;
        for (ViewParent p = row.getParent(); p != null; p = p.getParent()) {
            if (!(p instanceof ScrollView)) continue;
            Rect r = new Rect(0, 0, row.getWidth(), row.getHeight());
            ((ScrollView) p).offsetDescendantRectToMyCoords(row, r);
            ((ScrollView) p).scrollTo(0, Math.max(0, r.top - Ui.dp(row.getContext(), 48)));
            break;
        }
        if (!row.isInTouchMode() && row.requestFocus()) return;
        android.graphics.drawable.Drawable was = row.getForeground(), lit = PadFocus.frame(row.getContext());
        row.setForeground(lit);
        row.postDelayed(() -> { if (row.getForeground() == lit) row.setForeground(was); }, 1600);
    }
}
