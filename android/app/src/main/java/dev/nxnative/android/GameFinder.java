package dev.nxnative.android;

import android.app.Activity;
import android.graphics.drawable.Drawable;
import android.text.Editable;
import android.text.TextWatcher;
import android.view.View;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;
import java.text.Normalizer;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;

/**
 * 3DECKER-NX: Does my game work? (Settings › Help, and Consoles): a search over the games this APK has a profile of, Switch 1 (Profile.all, with its
 * readiness status: playable, bring-up) and Switch 2 (the Switch 2 side's own table, read by reflection so this side compiles without it), by name or title
 * ID, before the player downloads anything. A game it does not find says so, with Request a game filled in with what was typed. Each game shows how many
 * changes its history has and opens it (HistoryCard), and the search finds words of its history too.
 */
final class GameFinder {
    private GameFinder() {}

    private static final class Entry {
        final String id, name, console, status;
        String key;
        Entry(String id, String name, String console, String status) {
            this.id = id; this.name = name; this.console = console; this.status = status;
            key = fold(name + " " + id);
        }
    }

    static void open(MainActivity a) {
        List<Entry> all = new ArrayList<>();
        for (Profile p : Profile.all()) all.add(new Entry(p.titleId, p.name, "Switch 1", p.status == null ? "" : p.status));
        for (String[] r : switch2()) all.add(new Entry(r[0], r[1], "Switch 2", ""));
        all.sort((x, y) -> x.name.compareToIgnoreCase(y.name));
        for (Entry e : all) e.key += HistoryCard.searchable(a, e.id);   // 3DECKER-NX: the history's words find a game too ("agua": Super Mario Galaxy)
        boolean es = dev.peanuts.ui.Lang.spanish(a);
        LinearLayout box = new LinearLayout(a);
        box.setOrientation(LinearLayout.VERTICAL);
        int pad = Ui.dp(a, 4);
        box.setPadding(pad * 5, pad, pad * 5, 0);
        EditText find = new EditText(a);
        find.setHint(es ? "Nombre del juego o código (0100…)" : "Game name or title ID (0100…)");
        find.setSingleLine(true);
        find.setTextColor(Ui.col(a, R.color.bn_text));
        find.setHintTextColor(Ui.col(a, R.color.bn_text_2));
        box.addView(find);
        TextView count = Ui.small(a, "");
        box.addView(count);
        ScrollView sv = new ScrollView(a);
        LinearLayout list = new LinearLayout(a);
        list.setOrientation(LinearLayout.VERTICAL);
        sv.addView(list);
        box.addView(sv, new LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, Ui.dp(a, 360)));
        Runnable[] show = new Runnable[1];
        show[0] = () -> {
            String q = fold(find.getText().toString().trim());
            list.removeAllViews();
            int n = 0;
            for (Entry e : all) {
                if (!q.isEmpty() && !e.key.contains(q)) continue;
                if (++n > 300) continue;
                list.addView(row(a, e, es));
            }
            if (n == 0) {
                String typed = find.getText().toString().trim();
                list.addView(Ui.small(a, es ? "No está en la lista: ese juego todavía no tiene perfil en 3decker-NX. GameCube, Wii, Wii U y 3DS no están en esta lista: la mayoría de sus juegos funciona."
                        : "Not in the list: that game has no profile in 3decker-NX yet. GameCube, Wii, Wii U and 3DS games are not listed here: most of them work."));
                list.addView(Ui.button(a, es ? "Pedir un juego" : "Request a game", Ui.Kind.TONAL,
                        v -> a.openLink(dev.peanuts.ui.AboutData.requestGame(typed.matches("(?i)0[14]00[0-9a-f]{12}") ? null : typed,
                                typed.matches("(?i)0[14]00[0-9a-f]{12}") ? typed.toUpperCase(Locale.ROOT) : null, dev.peanuts.ui.GameSearch.fileVersion(typed), null))));
            }
            count.setText(n + dev.peanuts.ui.Lang.pick(a, n == 1 ? " game" : " games", n == 1 ? " juego" : " juegos", n == 1 ? " jogo" : " jogos"));
        };
        find.addTextChangedListener(new TextWatcher() {
            @Override public void beforeTextChanged(CharSequence s, int a1, int b, int c) { }
            @Override public void onTextChanged(CharSequence s, int a1, int b, int c) { }
            @Override public void afterTextChanged(Editable s) { show[0].run(); }
        });
        show[0].run();
        dev.peanuts.ui.Sheet sh = new dev.peanuts.ui.Sheet(a).setTitle(es ? "¿Funciona mi juego?" : "Does my game work?").setView(box);
        sh.setPositiveButton(es ? "Cerrar" : "Close", null);
        // 3DECKER-NX: a game tried in another app goes to the developer with its logs (OtherEmuReport), the name typed here filled in
        if (!OtherEmuReport.URL.isEmpty()) sh.setNeutralButton(dev.peanuts.ui.Lang.any(a, "Report from another emulator"), (d, w) -> OtherEmuReport.open(a, find.getText().toString()));
        sh.show();
    }

    private static View row(Activity a, Entry e, boolean es) {
        LinearLayout r = new LinearLayout(a);
        r.setOrientation(LinearLayout.VERTICAL);
        r.setPadding(0, Ui.dp(a, 8), 0, Ui.dp(a, 8));
        r.addView(Ui.text(a, e.name, 15, R.color.bn_text, 600));
        String st = "playable".equals(e.status) ? (es ? "probado: jugable" : "tested: playable")
                : "bring-up".equals(e.status) ? (es ? "perfil nuevo, sin probar a fondo" : "new profile, not fully tested") : (es ? "tiene perfil" : "has a profile");
        r.addView(Ui.small(a, e.console + " · " + st + " · " + e.id));
        String worked = HistoryCard.summary(a, e.id);   // 3DECKER-NX: the game's history, before the player has it
        if (worked != null) {
            TextView w = Ui.text(a, worked, 13, R.color.bn_accent, 600);
            Drawable h = HistoryCard.icon(a, "history", Ui.col(a, R.color.bn_accent));
            if (h != null) {
                h.setBounds(0, 0, Ui.dp(a, 16), Ui.dp(a, 16));
                w.setCompoundDrawablesRelative(h, null, null, null);
                w.setCompoundDrawablePadding(Ui.dp(a, 6));
            }
            Ui.add(r, w, 4);
            r.setMinimumHeight(Ui.dp(a, 48));
            r.setClickable(true);
            r.setFocusable(true);
            r.setBackground(dev.peanuts.ui.ThemeParts.pressable(a, dev.peanuts.ui.ThemeParts.Part.ROW, android.graphics.Color.TRANSPARENT, Ui.dp(a, 10), 0, 0));
            r.setContentDescription(e.name + ", " + e.console + ". " + worked + ". " + dev.peanuts.ui.Lang.any(a, "Opens what has been worked on in this game"));
            r.setOnClickListener(dev.peanuts.ui.Feel.button(v -> HistoryCard.open(a, e.id, e.name, e.console, null)));
        }
        return r;
    }

    /** The Switch 2 side's games {title ID, name}: its BuildConfig.NX_PROFILES (tab separated, ID then name), empty without that side */
    static List<String[]> switch2() {
        List<String[]> out = new ArrayList<>();
        for (String line : S2.profiles().split("\n")) {   // "" without a Switch 2 side
            String[] c = line.split("\t");
            if (c.length >= 2 && c[0].matches("[0-9A-Fa-f]{16}")) out.add(new String[] {c[0].toUpperCase(Locale.ROOT), c[1]});
        }
        return out;
    }

    private static String fold(String s) {
        return Normalizer.normalize(s, Normalizer.Form.NFD).replaceAll("\\p{M}", "").toLowerCase(Locale.ROOT);
    }
}
