package dev.peanuts.ui;

import android.app.Activity;
import android.content.Context;
import android.view.View;
import android.view.ViewGroup;
import android.widget.EditText;

import dev.nxnative.android.AdvancedSettings;
import dev.nxnative.android.AdvancedTable;
import dev.nxnative.android.MainActivity;

import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

/**
 * Upstream's Advanced page for the search of Settings and of a game's page (SettingsSearch, SettingsPage, GamePage): its rows that match a query, by its own search
 * (AdvancedTable.visible: every word in a row's name, label, "try this if" line or fix words; the player's rows, no developer ones), and the page opened
 * with that query typed into its search field (MainActivity.openAdvanced).
 */
final class AdvancedPort {
    private AdvancedPort() {}

    /** One of Advanced's rows: its title and its "try this if" line */
    static final class Hit {
        final String title, tryIf;
        Hit(String title, String tryIf) { this.title = title; this.tryIf = tryIf; }
    }

    /** Advanced's rows for this game (titleId; null: for every game) that match the query, as its own search finds them (at most its SEARCH_MAX); none when the query is blank */
    static List<Hit> find(Context c, String query, String titleId) {
        if (SettingsSearch.words(query).length == 0) return Collections.emptyList();
        try {
            List<AdvancedTable.Row> hits = AdvancedTable.visible(AdvancedSettings.table(c), titleId, false, query);
            List<Hit> out = new ArrayList<>();
            for (AdvancedTable.Row r : hits) out.add(new Hit(String.valueOf(r.title()), String.valueOf(r.tryIf)));
            return out;
        } catch (RuntimeException | LinkageError e) {
            android.util.Log.w("peanuts", "settings search: Advanced's rows are not reachable: " + e);
            return Collections.emptyList();
        }
    }

    /** The same as results of the search sheet: the first five, then one for all of them; each opens Advanced with the words typed */
    static List<SearchSheet.Hit> hits(Activity a, String query, String titleId, String name) {
        List<Hit> adv = find(a, query, titleId);
        List<SearchSheet.Hit> out = new ArrayList<>();
        for (Hit h : adv.subList(0, Math.min(adv.size(), 5)))
            out.add(new SearchSheet.Hit(h.title, h.tryIf.isEmpty() ? null : "Try this if " + h.tryIf + ".", "settings", () -> open(a, query, titleId, name)));
        if (adv.size() > 5) out.add(new SearchSheet.Hit("All " + adv.size() + " in Advanced", null, "search", () -> open(a, query, titleId, name)));
        return out;
    }

    /** Settings' Advanced page (titleId null) or this game's, with the query in its search field; false when it could not be opened */
    static boolean open(Activity a, String query, String titleId, String name) {
        try {
            ((MainActivity) a).openAdvanced(titleId, name);
        } catch (RuntimeException e) {
            android.util.Log.w("peanuts", "settings search: Advanced did not open: " + e);
            return false;
        }
        EditText q = firstEdit(a.findViewById(android.R.id.content));
        if (q != null && query != null) { q.setText(query.trim()); q.setSelection(q.getText().length()); }
        return true;
    }

    private static EditText firstEdit(View v) {
        if (v instanceof EditText) return (EditText) v;
        if (v instanceof ViewGroup) for (int i = 0; i < ((ViewGroup) v).getChildCount(); i++) {
            EditText e = firstEdit(((ViewGroup) v).getChildAt(i));
            if (e != null) return e;
        }
        return null;
    }
}
