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
 * 3DECKER-NX: Does my game work? (Settings › Help, and the No profile yet sheet of Add game): the list of compatible games on a page of its own, searched by name or
 * title ID only, before the player gets anything. Grouped by console: Switch 1 and Switch 2 (every game with a profile: games.tsv, made from the
 * shipped profiles at release, CompatList), then "Players say it works" (games players reported running that have no profile), and a line on the other
 * consoles, which have no per-game list. Each row: the name, the history's "New in" / "Improved in" pill (HistoryCard.badge, from history.tsv), a line when its newest change is still being tested, our status and
 * the versions the profile is made for, and apart from it what players report (community.tsv). A game it does not find offers Request a game.
 *
 * The players' part is the snapshot the APK carries; once a day at most, while "Update players' reports" (under the search box) is on, it asks the reports Worker for a newer one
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
        android.content.Context app = a.getApplicationContext();
        CompatList.fromTable = s -> dev.peanuts.ui.Lang.any(app, s);   // 3DECKER-NX: this page's texts are pairs in code; Indonesian, Korean, Thai, French, Arabic, Vietnamese and Russian come from the tables
        boolean hasS2 = !S2.profiles().isEmpty();
        List<CompatList.Game> all = load(a);

        // a page of its own over the app (as the history's full list): the whole screen on a phone, unfolded or a tablet
        android.app.Dialog d = new android.app.Dialog(a, android.R.style.Theme_DeviceDefault_NoActionBar);
        android.view.Window win = d.getWindow();
        android.widget.FrameLayout frame = new android.widget.FrameLayout(a);
        frame.setBackgroundColor(Ui.col(a, R.color.bn_bg));
        frame.setOnApplyWindowInsetsListener((v, in) -> {   // clear of the status bar, the navigation bar (Samsung's taskbar too) and a cutout; the keyboard resizes the window (ADJUST_RESIZE)
            if (android.os.Build.VERSION.SDK_INT >= 30) {
                android.graphics.Insets i = in.getInsets(android.view.WindowInsets.Type.systemBars() | android.view.WindowInsets.Type.displayCutout());
                v.setPadding(i.left, i.top, i.right, i.bottom);
            } else v.setPadding(in.getSystemWindowInsetLeft(), in.getSystemWindowInsetTop(), in.getSystemWindowInsetRight(), in.getSystemWindowInsetBottom());
            return in;
        });
        HistoryCard.Capped centre = new HistoryCard.Capped(a, 960);
        LinearLayout page = new Filled(a);   // the list takes the height between the search and the bar, the bar at the bottom
        page.setOrientation(LinearLayout.VERTICAL);
        int gutter = Ui.dp(a, a.getResources().getConfiguration().screenWidthDp < 360 ? 12 : 16);
        page.setPadding(gutter, Ui.dp(a, 4), gutter, Ui.dp(a, 8));
        centre.addView(page, new android.widget.FrameLayout.LayoutParams(android.view.ViewGroup.LayoutParams.MATCH_PARENT, android.view.ViewGroup.LayoutParams.MATCH_PARENT));
        frame.addView(centre, new android.widget.FrameLayout.LayoutParams(android.view.ViewGroup.LayoutParams.MATCH_PARENT, android.view.ViewGroup.LayoutParams.MATCH_PARENT));

        LinearLayout top = Ui.row(a);
        top.setMinimumHeight(Ui.dp(a, 56));
        top.addView(Ui.back(a, v -> d.dismiss()));
        LinearLayout heads = new LinearLayout(a);
        heads.setOrientation(LinearLayout.VERTICAL);
        TextView title = Ui.text(a, CompatList.pick(lang, "Does my game work?", "¿Funciona mi juego?", "Meu jogo funciona?"), 20, R.color.bn_text, 700);
        title.setAccessibilityHeading(true);
        heads.addView(title);
        TextView count = Ui.text(a, "", 13, R.color.bn_text_2, 400);
        heads.addView(count);
        LinearLayout.LayoutParams hl = Ui.weight();
        hl.setMarginStart(Ui.dp(a, 12));
        top.addView(heads, hl);
        page.addView(top);

        EditText find = new EditText(a);
        find.setHint(CompatList.pick(lang, "Game, title ID or version (2.0.4)", "Juego, código o versión (2.0.4)", "Jogo, código ou versão (2.0.4)"));
        find.setSingleLine(true);
        find.setTextSize(15);
        find.setTextColor(Ui.col(a, R.color.bn_text));
        find.setHintTextColor(Ui.col(a, R.color.bn_text_2));
        find.setMinHeight(Ui.dp(a, 48));
        find.setBackground(Ui.round(Ui.col(a, R.color.bn_card), Ui.dp(a, 14), Ui.col(a, R.color.bn_card_stroke), Ui.dp(a, 1)));
        find.setPadding(Ui.dp(a, 14), 0, Ui.dp(a, 14), 0);
        Ui.add(page, find, 4);

        Runnable[] show = new Runnable[1];
        if (!COMMUNITY_URL.isEmpty()) {   // the players' reports, newer than the APK's snapshot: once a day at most, nothing about the player sent
            android.widget.CheckBox up = new android.widget.CheckBox(a);
            up.setText(CompatList.pick(lang, "Update players' reports once a day (nothing about you is sent)",
                    "Actualizar reportes de jugadores una vez al día (no se envía nada tuyo)", "Atualizar relatórios dos jogadores uma vez por dia (nada seu é enviado)"));
            up.setTextSize(13);
            up.setTextColor(Ui.col(a, R.color.bn_text_2));
            up.setChecked(refreshOn(a));
            up.setMinHeight(Ui.dp(a, 48));
            up.setOnCheckedChangeListener((b, on) -> {
                Prefs.of(a).edit().putBoolean(PREF_REFRESH, on).apply();
                if (on) refresh(a, () -> reload(a, all, show));
            });
            Ui.add(page, up, 2);
        }

        ScrollView sv = new ScrollView(a);
        LinearLayout list = new LinearLayout(a);
        list.setOrientation(LinearLayout.VERTICAL);
        sv.addView(list);
        page.addView(sv, new LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, 0, 1));

        // the page's buttons, always in view below the list. Narrow (the Fold closed, ~370 dp): Report from another emulator on a line of its own
        boolean narrow = a.getResources().getConfiguration().screenWidthDp < 600;
        LinearLayout bar = Ui.row(a);
        bar.setPadding(0, Ui.dp(a, 8), 0, 0);
        if (!OtherEmuReport.URL.isEmpty() && a instanceof MainActivity) {   // a game tried in another app goes to the developer with its logs, the name typed here filled in
            View other = Ui.button(a, dev.peanuts.ui.Lang.any(a, "Report from another emulator"), Ui.Kind.TONAL,
                    v -> { d.dismiss(); OtherEmuReport.open((MainActivity) a, find.getText().toString()); });
            if (narrow) Ui.add(page, other, 8); else bar.addView(other, Ui.wrap());
        }
        if (!SuggestIdea.ASK_URL.isEmpty()) {
            LinearLayout.LayoutParams wl = Ui.wrap();
            if (bar.getChildCount() > 0) wl.setMarginStart(Ui.dp(a, 8));
            bar.addView(Ui.button(a, CompatList.pick(lang, "See it on the web", "Ver en la web", "Ver na web"), Ui.Kind.QUIET, v -> open(a, SuggestIdea.compatUrl(a))), wl);
        }
        bar.addView(new View(a), new LinearLayout.LayoutParams(0, 0, 1));   // a plain View measured wrap_content AT_MOST takes the whole height: 0 high, or the bar ate the list (phone test)
        bar.addView(Ui.button(a, CompatList.pick(lang, "Close", "Cerrar", "Fechar"), Ui.Kind.PRIMARY, v -> d.dismiss()), Ui.wrap());
        page.addView(bar);

        show[0] = () -> {
            String typed = find.getText().toString().trim();
            list.removeAllViews();
            int n = 0;
            String[][] groups = {{"Switch 1", "1"}, {"Switch 2", "1"}, {"", ""}};
            for (String[] grp : groups) {
                boolean ours = !grp[1].isEmpty();
                List<CompatList.Game> part = new ArrayList<>();
                for (CompatList.Game g : all) {
                    if (g.ours() != ours || (ours && !grp[0].equals(g.console))) continue;
                    if (!CompatList.matches(g, typed)) continue;   // the name and the title ID, or the version that added it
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
            if (n == 0 && CompatList.isVersion(typed)) {
                list.addView(Ui.small(a, CompatList.pick(lang, "No game was added in that version.", "En esa versión no se añadió ningún juego.", "Nenhum jogo foi adicionado nessa versão.")));
            } else if (n == 0) {
                list.addView(Ui.small(a, CompatList.pick(lang, "Not in the list: that game has no profile in 3decker-NX yet, and no player has reported it working.",
                        "No está en la lista: ese juego todavía no tiene perfil en 3decker-NX y ningún jugador lo reportó funcionando.",
                        "Não está na lista: esse jogo ainda não tem perfil no 3decker-NX e nenhum jogador relatou que funciona.")));
                Ui.add(list, Ui.button(a, CompatList.pick(lang, "Request this game", "Pedir este juego", "Pedir este jogo"), Ui.Kind.TONAL,
                        v -> open(a, dev.peanuts.ui.AboutData.requestGame(typed.matches("(?i)0[14]00[0-9a-f]{12}") ? null : typed,
                                typed.matches("(?i)0[14]00[0-9a-f]{12}") ? typed.toUpperCase(Locale.ROOT) : null, dev.peanuts.ui.GameSearch.fileVersion(typed), null))), 8, Ui.wrap());
            }
            Ui.add(list, Ui.small(a, CompatList.pick(lang,
                    "The other consoles have no list by game: most of their games work. Each console's emulator lists what it runs.",
                    "Las otras consolas no tienen lista por juego: la mayoría de sus juegos funciona. El emulador de cada consola dice qué corre.",
                    "Os outros consoles não têm lista por jogo: a maioria dos jogos funciona. O emulador de cada console diz o que roda.")), 16);
            count.setText(n + (n == 1 ? CompatList.pick(lang, " game", " juego", " jogo") : CompatList.pick(lang, " games", " juegos", " jogos")));
        };
        find.addTextChangedListener(new TextWatcher() {
            @Override public void beforeTextChanged(CharSequence s, int a1, int b, int c) { }
            @Override public void onTextChanged(CharSequence s, int a1, int b, int c) { }
            @Override public void afterTextChanged(Editable s) { show[0].run(); }
        });
        show[0].run();
        refresh(a, () -> reload(a, all, show));

        d.setContentView(frame);
        dev.peanuts.ui.Rtl.window(win);
        dev.peanuts.ui.FieldKeyboard.attach(win, frame);
        if (win != null) {
            win.setLayout(android.view.ViewGroup.LayoutParams.MATCH_PARENT, android.view.ViewGroup.LayoutParams.MATCH_PARENT);
            win.setBackgroundDrawable(new android.graphics.drawable.ColorDrawable(Ui.col(a, R.color.bn_bg)));
            win.setStatusBarColor(Ui.col(a, R.color.bn_bg));
            win.setNavigationBarColor(Ui.col(a, R.color.bn_bg));
            win.setSoftInputMode(android.view.WindowManager.LayoutParams.SOFT_INPUT_ADJUST_RESIZE | android.view.WindowManager.LayoutParams.SOFT_INPUT_STATE_HIDDEN);
        }
        d.show();
    }

    /**
     * A column as tall as the space it is given. The dialog's window measures its content AT_MOST, and a LinearLayout measured so is only as tall as
     * its fixed children: the list's weight then got no height at all and the bar sat mid-screen (phone test, Fold6 open). Measured EXACTLY, the
     * weight fills the space and the bar lands at the bottom
     */
    static final class Filled extends LinearLayout {
        Filled(Context c) { super(c); }
        @Override protected void onMeasure(int ws, int hs) {
            if (MeasureSpec.getMode(hs) == MeasureSpec.AT_MOST) hs = MeasureSpec.makeMeasureSpec(MeasureSpec.getSize(hs), MeasureSpec.EXACTLY);
            super.onMeasure(ws, hs);
        }
    }

    /** After a newer community.tsv came: the list again, as typed */
    private static void reload(Activity a, List<CompatList.Game> all, Runnable[] show) {
        List<CompatList.Game> fresh = load(a);
        all.clear();
        all.addAll(fresh);
        if (show[0] != null) show[0].run();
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
            List<HistoryStore.Entry> h = HistoryStore.of(a, g.id);   // the newest change not run on a phone yet: a line of its own, not the game's status
            if (!h.isEmpty() && HistoryStore.TESTING.equals(h.get(0).status)) {
                String line = CompatList.unconfirmed(h.get(0).version, g.community, lang);
                if (line != null) r.addView(Ui.text(a, line, 12, R.color.bn_text_2, 600));
            }
            String v = CompatList.versions(g.versions, lang), since = CompatList.addedLine(g, lang);
            r.addView(Ui.small(a, CompatList.pick(lang, "Ours: ", "Nuestro: ", "Nosso: ") + CompatList.ourLabel(g, lang, BuildConfig.VERSION_NAME)
                    + (v.isEmpty() ? "" : CompatList.pick(lang, " · version ", " · versión ", " · versão ") + v) + (since.isEmpty() ? "" : " · " + since)));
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

    /** A title's name in the tables, also one that nobody said runs yet; "" when none has it */
    static String nameOf(Context c, String id) {
        for (CompatList.Game g : load(c)) if (id.equalsIgnoreCase(g.id) && !id.equalsIgnoreCase(g.name)) return g.name;
        for (CompatList.Community g : CompatList.community(asset(c, CompatList.COMMUNITY_ASSET))) if (id.equalsIgnoreCase(g.id)) return g.name;
        return "";
    }

    /** A title's name in the APK's own tables (games.tsv, else community.tsv), read as text: quick enough for a sheet that opens; "" when neither has it */
    static String listedName(Context c, String id) {
        for (String file : new String[] {CompatList.GAMES_ASSET, CompatList.COMMUNITY_ASSET}) {
            String s = asset(c, file);
            int at = id == null || id.isEmpty() ? -1 : s.indexOf("\n" + id.toUpperCase(java.util.Locale.ROOT) + "\t");
            if (at < 0) continue;
            int end = s.indexOf('\n', at + 1);
            String[] f = s.substring(at + 1, end < 0 ? s.length() : end).split("\t");
            if (f.length > 2 && !f[2].trim().isEmpty()) return f[2].trim();
        }
        return "";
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
