package dev.nxnative.android;

import android.app.Activity;
import android.content.Context;
import android.content.Intent;
import android.graphics.drawable.Drawable;
import android.net.Uri;
import android.text.Editable;
import android.text.TextWatcher;
import android.view.View;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;
import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;

/**
 * 3DECKER-NX: Does my game work? (Settings › Help, and the No profile yet sheet of Add game): the list of compatible games, searched by name, title ID or a
 * word of a game's history, before the player gets anything. Grouped by console: Switch 1 and Switch 2 (every game with a profile: games.tsv, made from the
 * shipped profiles at release, CompatList), then "Players say it works" (games players reported running that have no profile), and a line on the other
 * consoles, which have no per-game list. Each row: the name, the history's "New in" / "Improved in" pill (HistoryCard.badge, from history.tsv), our status and
 * the versions the profile is made for, and apart from it what players report (community.tsv). A game it does not find offers Request a game.
 *
 * The players' part is the snapshot the APK carries; once a day at most, while "Update players' reports" is on, it asks the reports Worker for a newer one
 * (GET /community.tsv: tools/reports/worker/community.js) and keeps it in the app's files. The request carries nothing about the player or the phone (the
 * app's version in User-Agent only). Offline, or when the Worker has no such page, the snapshot stays.
 */
final class GameFinder {
    private GameFinder() {}

    static final String PREF_REFRESH = "compat_refresh", PREF_FETCHED = "compat_fetched";
    static final long DAY = 24L * 3600 * 1000;
    static final String COMMUNITY_URL = Feedback.SEND_URL.isEmpty() ? "" : Feedback.SEND_URL.replaceAll("/report$", "/community.tsv");

    static void open(Activity a) {
        String lang = dev.peanuts.ui.Lang.lang(a);
        boolean hasS2 = !S2.profiles().isEmpty();
        List<CompatList.Game> all = load(a);
        for (CompatList.Game g : all) if (!g.id.isEmpty()) g.key += HistoryCard.searchable(a, g.id);   // the history's words find a game too ("agua": Super Mario Galaxy)

        LinearLayout box = new LinearLayout(a);
        box.setOrientation(LinearLayout.VERTICAL);
        int pad = Ui.dp(a, 4);
        box.setPadding(pad * 5, pad, pad * 5, 0);
        EditText find = new EditText(a);
        find.setHint(CompatList.pick(lang, "Game name or title ID (0100…)", "Nombre del juego o código (0100…)", "Nome do jogo ou código (0100…)"));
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
        box.addView(sv, new LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, Ui.dp(a, 380)));
        Runnable[] show = new Runnable[1];
        show[0] = () -> {
            String typed = find.getText().toString().trim();
            String q = CompatList.fold(typed);
            list.removeAllViews();
            int n = 0;
            String[][] groups = {{"Switch 1", "1"}, {"Switch 2", "1"}, {"", ""}};
            for (String[] grp : groups) {
                boolean ours = !grp[1].isEmpty();
                List<CompatList.Game> part = new ArrayList<>();
                for (CompatList.Game g : all) {
                    if (g.ours() != ours || (ours && !grp[0].equals(g.console))) continue;
                    if (!q.isEmpty() && !g.key.contains(q)) continue;
                    part.add(g);
                }
                if (part.isEmpty()) continue;
                String head = ours ? grp[0] + " (" + part.size() + ")"
                        : CompatList.pick(lang, "Players say it works, no profile of ours", "Funciona según los jugadores, sin perfil nuestro", "Funciona segundo os jogadores, sem perfil nosso") + " (" + part.size() + ")";
                Ui.add(list, Ui.section(a, head), 12);
                if (ours && "Switch 2".equals(grp[0]) && !hasS2)
                    list.addView(Ui.small(a, CompatList.pick(lang, "This app has no Switch 2 side: the standard APK has it.", "Esta app no trae Switch 2: la trae el APK estándar.", "Este app não traz Switch 2: o APK padrão traz.")));
                for (CompatList.Game g : part) if (++n <= 400) list.addView(row(a, g, lang));
            }
            if (n == 0) {
                list.addView(Ui.small(a, CompatList.pick(lang, "Not in the list: that game has no profile in 3decker-NX yet, and no player has reported it working.",
                        "No está en la lista: ese juego todavía no tiene perfil en 3decker-NX y ningún jugador lo reportó funcionando.",
                        "Não está na lista: esse jogo ainda não tem perfil no 3decker-NX e nenhum jogador relatou que funciona.")));
                list.addView(Ui.button(a, CompatList.pick(lang, "Request this game", "Pedir este juego", "Pedir este jogo"), Ui.Kind.TONAL,
                        v -> open(a, dev.peanuts.ui.AboutData.requestGame(typed.matches("(?i)0[14]00[0-9a-f]{12}") ? null : typed,
                                typed.matches("(?i)0[14]00[0-9a-f]{12}") ? typed.toUpperCase(Locale.ROOT) : null, dev.peanuts.ui.GameSearch.fileVersion(typed), null))));
            }
            Ui.add(list, Ui.small(a, CompatList.pick(lang,
                    "GameCube, Wii, Wii U, 3DS, Game Boy, Nintendo DS and Nintendo 64 have no list by game: most of their games work. Each console's emulator lists what it runs.",
                    "GameCube, Wii, Wii U, 3DS, Game Boy, Nintendo DS y Nintendo 64 no tienen lista por juego: la mayoría de sus juegos funciona. El emulador de cada consola dice qué corre.",
                    "GameCube, Wii, Wii U, 3DS, Game Boy, Nintendo DS e Nintendo 64 não têm lista por jogo: a maioria dos jogos funciona. O emulador de cada console diz o que roda.")), 16);
            count.setText(n + (n == 1 ? CompatList.pick(lang, " game", " juego", " jogo") : CompatList.pick(lang, " games", " juegos", " jogos")));
        };
        find.addTextChangedListener(new TextWatcher() {
            @Override public void beforeTextChanged(CharSequence s, int a1, int b, int c) { }
            @Override public void onTextChanged(CharSequence s, int a1, int b, int c) { }
            @Override public void afterTextChanged(Editable s) { show[0].run(); }
        });
        show[0].run();

        if (!COMMUNITY_URL.isEmpty()) {   // the players' reports, newer than the APK's snapshot: once a day at most, nothing about the player sent
            Ui.Setting up = new Ui.Setting(a, "🔄", CompatList.pick(lang, "Update players' reports", "Actualizar reportes de jugadores", "Atualizar relatórios dos jogadores"), null)
                    .toggle(a, refreshOn(a), (b, on) -> Prefs.of(a).edit().putBoolean(PREF_REFRESH, on).apply())
                    .note(CompatList.pick(lang, "Once a day, from the app's report server. Nothing about you or your phone is sent. Off: the list that came with this version.",
                            "Una vez al día, del servidor de reportes de la app. No se envía nada tuyo ni de tu teléfono. Apagado: la lista que trajo esta versión.",
                            "Uma vez por dia, do servidor de relatórios do app. Nada seu nem do seu celular é enviado. Desligado: a lista que veio com esta versão."));
            Ui.add(box, up.view, 8);
            refresh(a, () -> {
                List<CompatList.Game> fresh = load(a);
                for (CompatList.Game g : fresh) if (!g.id.isEmpty()) g.key += HistoryCard.searchable(a, g.id);
                all.clear();
                all.addAll(fresh);
                show[0].run();
            });
        }
        if (!SuggestIdea.ASK_URL.isEmpty())
            Ui.add(box, Ui.button(a, CompatList.pick(lang, "See it on the web", "Ver en la web", "Ver na web"), Ui.Kind.TONAL, v -> open(a, SuggestIdea.compatUrl(a))), 4, Ui.wrap());

        dev.peanuts.ui.Sheet sh = new dev.peanuts.ui.Sheet(a).setTitle(CompatList.pick(lang, "Does my game work?", "¿Funciona mi juego?", "Meu jogo funciona?")).setView(box);
        sh.setPositiveButton(CompatList.pick(lang, "Close", "Cerrar", "Fechar"), null);
        // a game tried in another app goes to the developer with its logs (OtherEmuReport), the name typed here filled in
        if (!OtherEmuReport.URL.isEmpty() && a instanceof MainActivity) sh.setNeutralButton(dev.peanuts.ui.Lang.any(a, "Report from another emulator"), (d, w) -> OtherEmuReport.open((MainActivity) a, find.getText().toString()));
        sh.show();
    }

    private static void open(Activity a, String url) {
        if (a instanceof MainActivity) { ((MainActivity) a).openLink(url); return; }
        try { a.startActivity(new Intent(Intent.ACTION_VIEW, Uri.parse(url))); } catch (android.content.ActivityNotFoundException e) { /* no browser */ }
    }

    private static View row(Activity a, CompatList.Game g, String lang) {
        LinearLayout r = new LinearLayout(a);
        r.setOrientation(LinearLayout.VERTICAL);
        r.setPadding(0, Ui.dp(a, 8), 0, Ui.dp(a, 8));
        r.addView(Ui.text(a, g.name, 15, R.color.bn_text, 600));
        if (g.ours()) {
            View pill = HistoryCard.badge(a, g.id, g.name, g.console, null);   // "New in 1.7.0" / "Improved in 1.7.0", from the history
            if (pill != null) r.addView(pill);
            String v = CompatList.versions(g.versions, lang);
            r.addView(Ui.small(a, CompatList.pick(lang, "Ours: ", "Nuestro: ", "Nosso: ") + CompatList.statusLabel(g.status, lang)
                    + (v.isEmpty() ? "" : CompatList.pick(lang, " · version ", " · versión ", " · versão ") + v)));
        } else if (!g.console.isEmpty()) {
            r.addView(Ui.small(a, g.console + CompatList.pick(lang, " · no profile in 3decker-NX yet", " · aún sin perfil en 3decker-NX", " · ainda sem perfil no 3decker-NX")));
        }
        String players = CompatList.communityLine(g.community, lang);
        r.addView(Ui.text(a, CompatList.pick(lang, "Players: ", "Jugadores: ", "Jogadores: ")
                + (players != null ? players : CompatList.pick(lang, "no reports yet", "aún sin reportes", "ainda sem relatórios")), 13, R.color.bn_text_2, 400));
        String worked = g.ours() ? HistoryCard.summary(a, g.id) : null;   // the game's history, before the player has it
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
            r.setContentDescription(g.name + ", " + g.console + ". " + worked + ". " + dev.peanuts.ui.Lang.any(a, "Opens what has been worked on in this game"));
            r.setOnClickListener(dev.peanuts.ui.Feel.button(v -> HistoryCard.open(a, g.id, g.name, g.console, null)));
        }
        return r;
    }

    // ---- the tables ----

    /** games.tsv and the newest community.tsv (the fetched one when it is there and readable, else the APK's), merged */
    static List<CompatList.Game> load(Context c) {
        String games = asset(c, CompatList.GAMES_ASSET);
        String fetched = read(cached(c));
        String community = CompatList.validCommunity(fetched) ? fetched : asset(c, CompatList.COMMUNITY_ASSET);
        List<String[]> extra = new ArrayList<>();   // a build of the work tree with a profile games.tsv does not list yet
        for (Profile p : Profile.all()) extra.add(new String[] {p.titleId, "Switch 1", p.name, p.status == null ? "" : p.status});
        for (String[] s : switch2()) extra.add(new String[] {s[0], "Switch 2", s[1], ""});
        return CompatList.merge(games, community, extra);
    }

    private static File cached(Context c) { return new File(c.getFilesDir(), "community.tsv"); }

    private static String asset(Context c, String name) {
        try (InputStream in = c.getAssets().open(name)) { return readAll(in); } catch (IOException e) { return ""; }
    }

    private static String read(File f) {
        if (!f.isFile()) return "";
        try (InputStream in = new java.io.FileInputStream(f)) { return readAll(in); } catch (IOException e) { return ""; }
    }

    private static String readAll(InputStream in) throws IOException {
        ByteArrayOutputStream out = new ByteArrayOutputStream();
        byte[] buf = new byte[8192];
        for (int r; (r = in.read(buf)) > 0 && out.size() < 2_000_000; ) out.write(buf, 0, r);
        return new String(out.toByteArray(), StandardCharsets.UTF_8);
    }

    static boolean refreshOn(Context c) { return Prefs.of(c).getBoolean(PREF_REFRESH, true); }

    /** A newer community.tsv from the Worker, at most once a day and only while the switch is on; done: on the UI thread, after a good one */
    private static void refresh(Activity a, Runnable done) {
        if (COMMUNITY_URL.isEmpty() || !refreshOn(a)) return;
        long last = Prefs.of(a).getLong(PREF_FETCHED, 0), now = System.currentTimeMillis();
        if (now - last < DAY && now >= last) return;
        Prefs.of(a).edit().putLong(PREF_FETCHED, now).apply();   // a try a day, whatever it answers
        Context app = a.getApplicationContext();
        new Thread(() -> {
            String text = null;
            try {
                java.net.HttpURLConnection h = (java.net.HttpURLConnection) new java.net.URL(COMMUNITY_URL).openConnection();
                h.setConnectTimeout(8_000);
                h.setReadTimeout(10_000);
                h.setRequestProperty("User-Agent", "3decker-NX/" + BuildConfig.VERSION_NAME);
                if (h.getResponseCode() == 200) try (InputStream in = h.getInputStream()) { text = readAll(in); }
                h.disconnect();
            } catch (IOException | RuntimeException e) { return; }
            if (!CompatList.validCommunity(text)) return;
            File f = cached(app), tmp = new File(f.getPath() + ".tmp");
            try (java.io.FileOutputStream o = new java.io.FileOutputStream(tmp)) { o.write(text.getBytes(StandardCharsets.UTF_8)); } catch (IOException e) { return; }
            if (!tmp.renameTo(f)) { tmp.delete(); return; }
            a.runOnUiThread(() -> { if (!a.isFinishing() && !a.isDestroyed()) done.run(); });
        }, "compat-refresh").start();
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
}
