package dev.peanuts.ui;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.Context;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

/**
 * 3DECKER-NX: Settings › Help › Help chat, on the phone itself: the player types or taps how to do something, gets one of HelpList's short answers, and a
 * button opens the row that sets it: in Settings, or on a game's page (the open one's, else "Which game?"). The sheet is the app's search (SearchSheet);
 * Settings' search and a game page's show the same answers. Nothing is sent and nothing typed is kept; with no answer it says so, shows the closest topics as such, and offers
 * the report, the question to the developer and the help page on the web.
 */
public final class HelpAsk {
    private HelpAsk() {}

    /** The ways out when no answer helps; the last two are null in an APK without the reports service */
    public static final class Ways {
        final Runnable report, ask, web;
        public Ways(Runnable report, Runnable ask, Runnable web) { this.report = report; this.ask = ask; this.web = web; }
    }

    private static final String WORDS = "3decker-nx/help_words.tsv", TITLE = "Help chat", HINT = "Ask how to do something";

    private static HelpList.Index index;
    private static Object indexOf;   // the language the index was made in

    private static synchronized HelpList.Index index(Context c) {
        String l = Lang.any(c, HelpList.ALL.get(0).question);
        if (index == null || !l.equals(indexOf)) {
            Map<String, String> words = new HashMap<>();
            try (InputStream in = c.getAssets().open(WORDS)) {
                ByteArrayOutputStream b = new ByteArrayOutputStream();
                byte[] buf = new byte[8192];
                for (int n; (n = in.read(buf)) > 0; ) b.write(buf, 0, n);
                words = HelpList.words(new String(b.toByteArray(), StandardCharsets.UTF_8));
            } catch (IOException e) { android.util.Log.w(dev.peanuts.LogTags.APP, "help words not read: " + e); }   // the questions themselves are still searched
            index = new HelpList.Index(words, s -> Lang.any(c, s));
            indexOf = l;
        }
        return index;
    }

    public static void open(Activity a, Ways ways) {
        SearchSheet.open(a, TITLE, HINT, null, (out, query) -> {
            boolean asked = SettingsSearch.words(query).length > 0;
            List<SearchSheet.Hit> hits = asked ? answers(a, query, ways) : hits(a, HelpList.first(), ways);
            if (!asked) out.note("It works without internet. What you type is not sent or kept.");
            out.group(asked ? "Answers" : "What players ask most", hits);
            if (hits.isEmpty()) {
                out.note("I don't know the answer to that. Try other words, or ask the developer.");
                List<HelpList.Entry> near = HelpList.near(index(a), query);
                if (near.isEmpty()) out.group("What players ask most", hits(a, HelpList.first(), ways)); else out.group("Closest topics", hits(a, near, ways));
            }
            List<SearchSheet.Hit> more = new ArrayList<>();
            more.add(new SearchSheet.Hit("A game fails or runs slow", null, "warning", ways.report));
            if (ways.ask != null) more.add(new SearchSheet.Hit("Ask the developer", null, "question", ways.ask));
            if (ways.web != null) more.add(new SearchSheet.Hit("Help page on the web", null, "question", ways.web));
            out.group("Still need help?", more);
        });
    }

    /** The answers for what was typed, as rows of a search sheet; ways null: a search of its own shows them (no "Another question") */
    static List<SearchSheet.Hit> answers(Activity a, String query, Ways ways) { return hits(a, HelpList.find(index(a), query), ways); }

    private static List<SearchSheet.Hit> hits(Activity a, List<HelpList.Entry> es, Ways ways) {
        List<SearchSheet.Hit> out = new ArrayList<>();
        for (HelpList.Entry e : es) out.add(new SearchSheet.Hit(e.question, null, "question", () -> answer(a, e, ways)));
        return out;
    }

    /** Where the answer is set, in the app's language, part by part: "Settings, Console, Keys" or "Graphics, GPU driver" */
    private static String place(Context c, HelpList.Entry e) {
        if (e.area == null) return Lang.any(c, "Settings") + ", " + Lang.any(c, SettingsSections.place(e.row, null).section.label) + ", " + Lang.any(c, e.row);
        String area = Lang.any(c, GameAreas.area(e.area).label);
        return e.row == null ? area : area + ", " + Lang.any(c, e.row);
    }

    private static void answer(Activity a, HelpList.Entry e, Ways ways) {
        if (a.isFinishing() || a.isDestroyed()) return;
        String[] game = e.area == null ? null : GamePage.showing(a);   // {title ID, name}
        String text = Lang.any(a, e.answer);
        if (e.opens()) text += "\n\n" + (game == null ? Lang.format(a, "Opens: {}", place(a, e)) : Lang.format(a, "Opens: {}, for {}", place(a, e), game[1]));
        Sheet s = new Sheet(a).setTitle(e.question).setMessage(text).setNegativeButton("Close", null);
        if (ways != null) s.setNeutralButton("Another question", (d, w) -> open(a, ways));
        if (e.opens()) s.setPositiveButton("Open it", (d, w) -> go(a, e));
        s.show();
    }

    private static void go(Activity a, HelpList.Entry e) {
        if (e.area == null) {
            dev.nxnative.android.GamePagePort.showSettings(a, null);
            a.getWindow().getDecorView().post(() -> { if (!SettingsPage.openRow(a, e.row)) none(a); });
            return;
        }
        if (GamePage.showing(a) != null) { if (!GamePage.showRow(e.area, e.row)) none(a); return; }
        List<String[]> games = dev.nxnative.android.GamePagePort.games(a);
        if (games.isEmpty()) { new Sheet(a).setMessage("This is set on a Switch 1 game's page, and there is no Switch 1 game on Home yet.").setPositiveButton("OK", null).show(); return; }
        if (games.size() == 1) { game(a, games.get(0)[0], e); return; }
        String[] names = new String[games.size()];
        for (int i = 0; i < names.length; i++) names[i] = games.get(i)[1];
        AlertDialog d = new Sheet(a).setTitle("Which game?").setItems(names, (x, w) -> game(a, games.get(w)[0], e)).setNegativeButton("Cancel", null).create();
        d.show();
    }

    private static void game(Activity a, String titleId, HelpList.Entry e) {
        GamePage.openAt(e.area, e.row);
        dev.nxnative.android.GamePagePort.open(a, titleId, e.area);
    }

    private static void none(Activity a) { android.widget.Toast.makeText(a, Lang.any(a, "This phone does not show that setting."), android.widget.Toast.LENGTH_LONG).show(); }
}
