package dev.nxnative.android;

import android.app.Activity;
import android.content.Intent;
import android.content.res.Configuration;
import android.graphics.Bitmap;
import android.os.Bundle;
import android.text.TextUtils;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.text.Editable;
import android.text.TextWatcher;
import android.view.inputmethod.EditorInfo;
import android.widget.EditText;
import android.widget.FrameLayout;
import android.widget.HorizontalScrollView;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.TextView;

import dev.peanuts.ui.Lang;
import dev.peanuts.ui.SwitchGamesPort;

import java.util.ArrayList;
import java.text.Normalizer;
import java.util.Collections;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;

/**
 * Consoles › All consoles: every game the app knows on one page, with its cover, as Home lists the Switch games. Switch games come from Home's library
 * (SwitchGamesPort); Switch 2 games from Asterwake's own list (s2Games); GameCube, Wii, Wii U and 3DS games from each emulator's own folders (OtherGames.scan), with their box from GameTDB or their own icon
 * (GameArt). A tap starts a game (a Switch game that is not built yet opens its page); a long press offers Favorite and, for a Switch game, its page. Above
 * the grid: a search by name, the order (last played first, or A–Z) and chips that show the favorites or one console. Under each game: its play time
 * (Switch: PlayTime; Switch 2: Asterwake's; the others: AllGamesPlay, for games started from here).
 */
public final class AllGamesActivity extends Activity {
    static final String SWITCH = "switch", SWITCH2 = "switch2", FAVORITES = "favorites";
    private static final String SORT = "sort", RECENT = "recent", AZ = "az", OPEN_HERE = "open_here";

    private static android.content.SharedPreferences prefs(android.content.Context c) { return c.getSharedPreferences(GameArt.PREF, MODE_PRIVATE); }

    /** Settings › App › Open on All consoles: the app's icon opens this page over Home (MainActivity) */
    static boolean openHere(android.content.Context c) { return prefs(c).getBoolean(OPEN_HERE, false); }
    static void openHere(android.content.Context c, boolean on) { prefs(c).edit().putBoolean(OPEN_HERE, on).apply(); }

    /** A name for the search: lower case, without accents */
    static String fold(String s) { return Normalizer.normalize(s == null ? "" : s, Normalizer.Form.NFD).replaceAll("\\p{M}+", "").toLowerCase(Locale.ROOT); }

    /** A Switch 2 game as Asterwake's Home keeps it (its prefs "s2_games", "list": title_id, name, game, pack) */
    static final class S2Game {
        final String titleId, rawId, name, game, pack;
        final long used;
        S2Game(String rawId, String name, String game, String pack, long used) {
            this.rawId = rawId; this.titleId = rawId.toUpperCase(Locale.ROOT); this.name = name; this.game = game; this.pack = pack; this.used = used;
        }
    }

    /** Asterwake's list of Switch 2 games, read from its own preferences (pure but for the read) */
    static List<S2Game> s2Games(android.content.Context c) {
        List<S2Game> out = new ArrayList<>();
        if (!S2.present()) return out;
        @SuppressWarnings("deprecation") String list = c.getSharedPreferences("s2_games", android.content.Context.MODE_MULTI_PROCESS).getString("list", "[]");
        try {
            org.json.JSONArray a = new org.json.JSONArray(list);
            for (int i = 0; i < a.length(); i++) {
                org.json.JSONObject o = a.getJSONObject(i);
                String id = o.optString("title_id"), name = o.optString("name");
                if (id.isEmpty()) continue;
                out.add(new S2Game(id, name.isEmpty() ? id : name, o.optString("game"), o.optString("pack"), o.optLong("used", 0)));
            }
        } catch (org.json.JSONException e) { /* another format: none listed */ }
        return out;
    }

    /** Asterwake's file name for a game's own cover (s2 Covers.key of GameOrder.id: title ID and pack) */
    static String s2CoverName(String titleId, String pack) {
        String id = titleId.toUpperCase(Locale.ROOT) + "|" + pack;
        String clean = id.replaceAll("[^A-Za-z0-9]", "_");
        if (clean.length() > 40) clean = clean.substring(0, 40);
        return clean + "-" + Integer.toHexString(id.hashCode()) + ".jpg";
    }

    /** A Switch 2 game's picture: the cover the player gave it there, else the icon Asterwake kept, else the Switch 1 game's (a Switch 2 Edition's base) */
    private Bitmap s2Picture(S2Game g) {
        java.io.File s2 = new java.io.File(getFilesDir(), "s2");
        for (java.io.File f : new java.io.File[] {new java.io.File(new java.io.File(s2, "covers"), s2CoverName(g.titleId, g.pack)), new java.io.File(new java.io.File(s2, "net-icons"), g.titleId + ".jpg")}) {
            if (!f.isFile()) continue;
            android.graphics.BitmapFactory.Options o = new android.graphics.BitmapFactory.Options();
            o.inSampleSize = f.length() > 400_000 ? 2 : 1;
            Bitmap b = android.graphics.BitmapFactory.decodeFile(f.getPath(), o);
            if (b != null) return b;
        }
        Bitmap own = SwitchGamesPort.cover(g.titleId);
        if (own == null && g.titleId.matches("04[0-9A-F]{11}001")) own = SwitchGamesPort.cover("01" + g.titleId.substring(2, 13) + "000");   // an Edition: program 1 of the Switch game
        if (own == null) own = GameArt.switchIcon(getApplicationContext(), g.titleId);   // its icon is inside the game (Asterwake reads it with the keys): the icon service's
        return own;
    }

    /** One tile: a Switch or Switch 2 title or another console's game */
    private static final class Item {
        final String console, key;
        String name;
        final SwitchGamesPort.Entry sw;
        final S2Game s2;
        final OtherGames.Game other;
        Bitmap picture;
        String kind;   // the badge: Switch, GameCube, Wii, Wii U, 3DS
        long ms, last;   // play time and when last played (0: not known)
        Item(SwitchGamesPort.Entry e) { console = SWITCH; key = "s:" + e.titleId; name = e.name; sw = e; s2 = null; other = null; kind = "Switch"; }
        Item(S2Game g) { console = SWITCH2; key = "s2:" + g.titleId + "|" + g.pack; name = g.name; sw = null; s2 = g; other = null; kind = "Switch 2"; }
        Item(OtherGames.Game g) {
            console = g.console; key = g.console + ":" + g.path; name = g.name; sw = null; s2 = null; other = g;
            kind = OtherGames.WIIU.equals(g.console) ? "Wii U" : OtherGames.N3DS.equals(g.console) ? "3DS" : "GC / Wii";
        }
    }

    private final List<Item> items = new ArrayList<>();
    private final Map<String, Tile> tiles = new HashMap<>();
    private String filter = null;   // null: every console; FAVORITES; or one console
    private String query = "";
    private final Set<String> favorites = new HashSet<>();
    private LinearLayout grid, chips;
    private TextView sortButton;
    private TextView summary;
    private volatile boolean gone;

    @Override protected void onCreate(Bundle saved) {
        super.onCreate(saved);
        FrameLayout frame = new FrameLayout(this);
        frame.setBackgroundColor(Ui.col(this, R.color.bn_bg));
        setContentView(frame);
        LinearLayout content = Ui.page(this, frame, 1400);
        content.addView(Ui.header(this, Ui.back(this, v -> finish()), es() ? "Todas las consolas" : "All consoles", null));
        summary = Ui.add(content, Ui.small(this, es() ? "Buscando juegos…" : "Looking for games…"), 4);
        favorites.addAll(prefs(this).getStringSet(FAVORITES, new HashSet<>()));
        // the search and the order
        LinearLayout bar = Ui.add(content, new LinearLayout(this), 12);
        bar.setOrientation(LinearLayout.HORIZONTAL);
        bar.setGravity(Gravity.CENTER_VERTICAL);
        EditText find = new EditText(this);
        find.setHint(es() ? "Buscar un juego" : "Search for a game");
        find.setSingleLine(true);
        find.setImeOptions(EditorInfo.IME_ACTION_SEARCH);
        find.setTextColor(Ui.col(this, R.color.bn_text));
        find.setHintTextColor(Ui.col(this, R.color.bn_text_2));
        find.setTextSize(15);
        find.setPadding(Ui.dp(this, 16), Ui.dp(this, 10), Ui.dp(this, 16), Ui.dp(this, 10));
        find.setBackground(Ui.round(Ui.col(this, R.color.bn_card), Ui.dp(this, 999), Ui.col(this, R.color.bn_card_stroke), 1));
        find.addTextChangedListener(new TextWatcher() {
            @Override public void beforeTextChanged(CharSequence t, int a, int b, int c) { }
            @Override public void onTextChanged(CharSequence t, int a, int b, int c) { }
            @Override public void afterTextChanged(Editable e) { String q = fold(e.toString().trim()); if (!q.equals(query)) { query = q; render(); } }
        });
        bar.addView(find, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1));
        sortButton = Ui.text(this, "", 14, R.color.bn_text, 600);
        sortButton.setPadding(Ui.dp(this, 14), Ui.dp(this, 10), Ui.dp(this, 14), Ui.dp(this, 10));
        sortButton.setBackground(Ui.round(Ui.col(this, R.color.bn_tint), Ui.dp(this, 999), 0, 0));
        sortButton.setOnClickListener(v -> { prefs(this).edit().putString(SORT, recent() ? AZ : RECENT).apply(); sortItems(); render(); });
        LinearLayout.LayoutParams sl = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        sl.leftMargin = Ui.dp(this, 10);
        bar.addView(sortButton, sl);
        HorizontalScrollView hs = new HorizontalScrollView(this);
        hs.setHorizontalScrollBarEnabled(false);
        chips = new LinearLayout(this);
        chips.setOrientation(LinearLayout.HORIZONTAL);
        hs.addView(chips);
        Ui.add(content, hs, 12);
        grid = Ui.add(content, new LinearLayout(this), 14);
        grid.setOrientation(LinearLayout.VERTICAL);
        LinearLayout card = Ui.add(content, Ui.card(this), 24);
        Ui.Setting dl = new Ui.Setting(this, "🖼️", es() ? "Descargar portadas" : "Download covers", null)
                .toggle(this, GameArt.downloads(this), (b, on) -> { GameArt.downloads(this, on); if (on) load(); })
                .note(es() ? "De GameTDB, la misma base de datos que usa Dolphin (y los íconos de Switch 2 que falten, del mismo servicio que usa Asterwake). Solo se envía el código de cada juego. Apagado: el ícono del propio juego, o su inicial."
                        : "From GameTDB, the database Dolphin itself uses (and a missing Switch 2 icon from the service Asterwake uses). Only each game's code is sent. Off: the game's own icon, or its first letter.");
        card.addView(dl.view);
        Ui.Setting here = new Ui.Setting(this, "🏠", es() ? "Abrir la app aquí" : "Open the app here", null)
                .toggle(this, openHere(this), (b, on) -> openHere(this, on))
                .note(es() ? "El ícono de la app abre esta página en vez de Home. Atrás lleva a Home. También en Ajustes › App."
                        : "The app's icon opens this page instead of Home. Back goes to Home. Also in Settings › App.");
        card.addView(here.view);
        scan();
    }

    private boolean scanned;
    private volatile boolean switchListed, waiting;

    /**
     * The app opened straight on this page (Open the app here): Home lists the Switch games a moment after. Waits for that list (up to a minute), then scans
     * again; the covers Home loads after its list are asked for again for a little while
     */
    private void waitForSwitch() {
        if (waiting) return;
        waiting = true;
        new Thread(() -> {
            try {
                for (int i = 0; i < 240 && !gone && !SwitchGamesPort.listed(); i++) Thread.sleep(250);
                if (gone || !SwitchGamesPort.listed()) return;
                runOnUiThread(() -> { if (!gone) scan(); });
                for (int i = 0; i < 20 && !gone; i++) {   // Home's covers come after its list
                    Thread.sleep(1000);
                    runOnUiThread(() -> {
                        if (gone) return;
                        for (Item it : items) {
                            if (it.sw == null || it.picture != null) continue;
                            it.picture = SwitchGamesPort.cover(it.sw.titleId);
                            Tile t = tiles.get(it.key);
                            if (t != null && it.picture != null) t.show(it);
                        }
                    });
                }
            } catch (InterruptedException ignored) {
            } finally {
                waiting = false;
            }
        }, "all-games-switch").start();
    }

    @Override protected void onRestart() { super.onRestart(); if (scanned) scan(); }   // back from a game: its time and place in the order

    private boolean recent() { return !AZ.equals(prefs(this).getString(SORT, RECENT)); }

    /** Last played first (then A–Z), or A–Z */
    private void sortItems() {
        Comparator<Item> az = (a, b) -> a.name.compareToIgnoreCase(b.name);
        Collections.sort(items, recent() ? Comparator.<Item>comparingLong(it -> it.last).reversed().thenComparing(az) : az);
    }

    @Override protected void onDestroy() { gone = true; super.onDestroy(); }

    @Override public void onConfigurationChanged(Configuration c) { super.onConfigurationChanged(c); render(); }   // folded or unfolded: as many columns as fit

    private boolean es() { return Lang.spanish(this); }

    /** The games, read on a thread: Home's Switch titles, then each emulator's */
    private void scan() {
        new Thread(() -> {
            android.content.Context c = getApplicationContext();
            switchListed = SwitchGamesPort.listed();
            List<Item> found = new ArrayList<>();
            Map<String, dev.peanuts.launch.PlayLedger.Entry> sw = dev.peanuts.launch.PlayTime.all(c);
            for (SwitchGamesPort.Entry e : SwitchGamesPort.list()) {
                Item it = new Item(e);
                dev.peanuts.launch.PlayLedger.Entry p = sw.get(e.titleId.toUpperCase(Locale.ROOT));
                if (p != null) { it.ms = p.ms; it.last = p.last; }
                found.add(it);
            }
            @SuppressWarnings("deprecation") android.content.SharedPreferences s2time = c.getSharedPreferences("s2_play_time", MODE_MULTI_PROCESS);
            for (S2Game g : s2Games(c)) {
                Item it = new Item(g);
                it.ms = Math.max(s2time.getLong(g.rawId, 0), s2time.getLong(g.titleId, 0));
                it.last = g.used;
                found.add(it);
            }
            Map<String, AllGamesPlay.Entry> other = AllGamesPlay.all(c);
            for (OtherGames.Game g : OtherGames.scan(c)) {
                Item it = new Item(g);
                AllGamesPlay.Entry p = other.get(it.key);
                if (p != null) { it.ms = p.ms; it.last = p.last; }
                found.add(it);
            }
            runOnUiThread(() -> {
                if (gone) return;
                Map<String, Item> before = new HashMap<>();
                for (Item it : items) before.put(it.key, it);
                for (Item it : found) {   // scanned again: the pictures and names already found stay
                    Item old = before.get(it.key);
                    if (old != null && old.picture != null) { it.picture = old.picture; it.name = old.name; it.kind = old.kind; }
                }
                items.clear();
                items.addAll(found);
                sortItems();
                render();
                if (!scanned || found.size() != before.size()) load();
                scanned = true;
                if (!switchListed) waitForSwitch();
            });
        }, "all-games-scan").start();
    }

    /** The pictures, one game after another on one thread (GameTDB is asked for each at most once a week) */
    private void load() {
        List<Item> todo = new ArrayList<>(items);
        new Thread(() -> {
            for (Item it : todo) {
                if (gone) return;
                if (it.sw != null) it.picture = SwitchGamesPort.cover(it.sw.titleId);
                else if (it.s2 != null) it.picture = s2Picture(it.s2);
                else {
                    GameArt.Facts f = GameArt.facts(getApplicationContext(), it.other);
                    String lower = it.other.path.toLowerCase(Locale.ROOT);
                    if (f.title != null && (lower.endsWith(".3dsx") || lower.endsWith(".wuhb"))) it.name = f.title;   // a homebrew's own name, not its file's
                    String disc = OtherGames.GC.equals(it.console) ? GameArt.discKind(f.id) : null;
                    if (disc != null) it.kind = disc;
                    it.picture = GameArt.picture(getApplicationContext(), it.other, f);
                }
                runOnUiThread(() -> { Tile t = tiles.get(it.key); if (t != null) t.show(it); });
            }
        }, "all-games-art").start();
    }

    private static final String[][] CONSOLES = {{SWITCH, "Switch", "Switch"}, {SWITCH2, "Switch 2", "Switch 2"}, {OtherGames.GC, "GC / Wii", "GC / Wii"}, {OtherGames.WIIU, "Wii U", "Wii U"}, {OtherGames.N3DS, "3DS", "3DS"}};

    private void render() {
        // the chips: All, then each console that has a game
        chips.removeAllViews();
        chip(es() ? "Todos" : "All", null, items.size());
        int favs = 0;
        for (Item it : items) if (favorites.contains(it.key)) favs++;
        if (favs > 0) chip(es() ? "★ Favoritos" : "★ Favorites", FAVORITES, favs);
        for (String[] k : CONSOLES) {
            int n = 0;
            for (Item it : items) if (it.console.equals(k[0])) n++;
            if (n > 0) chip(k[1], k[0], n);
        }
        if (filter != null) { boolean any = false; for (Item it : items) if (in(it)) any = true; if (!any) filter = null; }
        List<Item> shown = new ArrayList<>();
        for (Item it : items) if (in(it) && (query.isEmpty() || fold(it.name).contains(query))) shown.add(it);
        sortButton.setText(recent() ? (es() ? "↓ Recientes" : "↓ Recent") : "A–Z");
        sortButton.setContentDescription(es() ? (recent() ? "Orden: jugados hace poco primero. Toca para A–Z" : "Orden: A–Z. Toca para recientes primero")
                : (recent() ? "Order: played last first. Tap for A–Z" : "Order: A–Z. Tap for recent first"));
        summary.setText(items.isEmpty()
                ? (es() ? "Todavía no hay juegos. Los de Switch aparecen después de abrir Home; los de GameCube, Wii, Wii U y 3DS, después de agregar su carpeta en cada consola."
                        : "No games yet. Switch games show once Home has listed them; GameCube, Wii, Wii U and 3DS games once their folder is added in each console.")
                : shown.isEmpty() ? (es() ? "Ningún juego con ese nombre" : "No game by that name")
                : shown.size() + (es() ? (shown.size() == 1 ? " juego" : " juegos") : (shown.size() == 1 ? " game" : " games")));
        // the grid: as many columns as fit, about 150 dp each
        grid.removeAllViews();
        tiles.clear();
        int widthDp = getResources().getConfiguration().screenWidthDp - 40;
        int cols = Math.max(2, Math.min(8, widthDp / 150));
        int gap = Ui.dp(this, 12);
        LinearLayout row = null;
        for (int i = 0; i < shown.size(); i++) {
            if (i % cols == 0) {
                row = new LinearLayout(this);
                row.setOrientation(LinearLayout.HORIZONTAL);
                LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
                if (i > 0) lp.topMargin = gap;
                grid.addView(row, lp);
            }
            Item it = shown.get(i);
            Tile t = new Tile(it);
            tiles.put(it.key, t);
            LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1);
            if (i % cols > 0) lp.leftMargin = gap;
            row.addView(t.view, lp);
        }
        if (row != null) for (int k = shown.size() % cols; k > 0 && k < cols; k++) {   // empty cells keep the last row's tiles as wide as the others
            LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(0, 1, 1);
            lp.leftMargin = gap;
            row.addView(new View(this), lp);
        }
    }

    private boolean in(Item it) { return filter == null || (FAVORITES.equals(filter) ? favorites.contains(it.key) : it.console.equals(filter)); }

    private void favorite(Item it, boolean on) {
        if (on) favorites.add(it.key); else favorites.remove(it.key);
        prefs(this).edit().putStringSet(FAVORITES, new HashSet<>(favorites)).apply();
        render();
    }

    /** A long press: Favorite, and a Switch game's page */
    private void menu(Item it) {
        boolean fav = favorites.contains(it.key);
        List<String> labels = new ArrayList<>();
        labels.add(fav ? (es() ? "Quitar de favoritos" : "Remove from favorites") : (es() ? "★ Agregar a favoritos" : "★ Add to favorites"));
        if (it.sw != null) labels.add(es() ? "Página del juego" : "Game page");
        new dev.peanuts.ui.Sheet(this).setTitle(it.name).setItems(labels.toArray(new String[0]), (d, w) -> {
            if (w == 0) favorite(it, !fav);
            else SwitchGamesPort.open(this, it.sw.titleId);
        }).setNegativeButton(es() ? "Cerrar" : "Close", null).show();
    }

    private void chip(String label, String key, int count) {
        boolean on = filter == null ? key == null : filter.equals(key);
        TextView c = Ui.text(this, label + "  " + count, 14, on ? R.color.bn_on_banana : R.color.bn_text, on ? 700 : 500);
        c.setPadding(Ui.dp(this, 14), Ui.dp(this, 8), Ui.dp(this, 14), Ui.dp(this, 8));
        c.setBackground(Ui.round(Ui.col(this, on ? R.color.bn_banana : R.color.bn_tint), Ui.dp(this, 999), 0, 0));
        c.setOnClickListener(v -> { filter = key; render(); });
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        if (chips.getChildCount() > 0) lp.leftMargin = Ui.dp(this, 8);
        chips.addView(c, lp);
    }

    /** A cover (the box over a dim fill of itself), a badge with the console, the name under it */
    private final class Tile {
        final LinearLayout view;
        final FrameLayout box;
        final ImageView back, front;
        final TextView letter, name;

        Tile(Item it) {
            view = new LinearLayout(AllGamesActivity.this);
            view.setOrientation(LinearLayout.VERTICAL);
            box = new FrameLayout(AllGamesActivity.this) {
                @Override protected void onMeasure(int w, int h) { super.onMeasure(w, w); }   // square
            };
            box.setBackground(Ui.round(Ui.col(AllGamesActivity.this, R.color.bn_card), Ui.dp(AllGamesActivity.this, 16), Ui.col(AllGamesActivity.this, R.color.bn_card_stroke), 1));
            box.setClipToOutline(true);
            back = new ImageView(AllGamesActivity.this);
            back.setScaleType(ImageView.ScaleType.CENTER_CROP);
            back.setAlpha(0.3f);
            front = new ImageView(AllGamesActivity.this);
            front.setScaleType(ImageView.ScaleType.FIT_CENTER);
            int pad = Ui.dp(AllGamesActivity.this, 6);
            front.setPadding(pad, pad, pad, pad);
            letter = Ui.text(AllGamesActivity.this, it.name.isEmpty() ? "?" : it.name.substring(0, 1).toUpperCase(Locale.ROOT), 44, R.color.bn_text_2, 800);
            letter.setGravity(Gravity.CENTER);
            box.addView(back, new FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
            box.addView(letter, new FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
            box.addView(front, new FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
            TextView badge = Ui.text(AllGamesActivity.this, it.kind, 11, R.color.bn_text, 700);
            badge.setPadding(Ui.dp(AllGamesActivity.this, 8), Ui.dp(AllGamesActivity.this, 3), Ui.dp(AllGamesActivity.this, 8), Ui.dp(AllGamesActivity.this, 3));
            badge.setBackground(Ui.round((Ui.col(AllGamesActivity.this, R.color.bn_bg) & 0x00FFFFFF) | 0xDD000000, Ui.dp(AllGamesActivity.this, 999), 0, 0));
            FrameLayout.LayoutParams bl = new FrameLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT, Gravity.TOP | Gravity.START);
            bl.setMargins(Ui.dp(AllGamesActivity.this, 8), Ui.dp(AllGamesActivity.this, 8), 0, 0);
            box.addView(badge, bl);
            badge.setTag("badge");
            if (favorites.contains(it.key)) {
                TextView star = Ui.text(AllGamesActivity.this, "★", 16, R.color.bn_banana, 800);
                star.setPadding(Ui.dp(AllGamesActivity.this, 8), Ui.dp(AllGamesActivity.this, 1), Ui.dp(AllGamesActivity.this, 8), Ui.dp(AllGamesActivity.this, 1));
                star.setBackground(Ui.round((Ui.col(AllGamesActivity.this, R.color.bn_bg) & 0x00FFFFFF) | 0xDD000000, Ui.dp(AllGamesActivity.this, 999), 0, 0));
                FrameLayout.LayoutParams fl = new FrameLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT, Gravity.TOP | Gravity.END);
                fl.setMargins(0, Ui.dp(AllGamesActivity.this, 8), Ui.dp(AllGamesActivity.this, 8), 0);
                box.addView(star, fl);
            }
            view.addView(box, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));
            name = Ui.text(AllGamesActivity.this, it.name, 14, R.color.bn_text, 600);
            name.setMaxLines(2);
            name.setEllipsize(TextUtils.TruncateAt.END);
            LinearLayout.LayoutParams nl = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
            nl.topMargin = Ui.dp(AllGamesActivity.this, 6);
            view.addView(name, nl);
            String line = it.sw != null && !it.sw.ready ? (es() ? "Sin compilar" : "Not built")
                    : it.ms > 0 ? Lang.any(AllGamesActivity.this, dev.peanuts.launch.PlayLedger.text(it.ms)) : null;
            if (line != null) view.addView(Ui.small(AllGamesActivity.this, line));
            view.setContentDescription(it.name + ", " + it.kind);
            view.setOnClickListener(v -> open(it));
            view.setOnLongClickListener(v -> { menu(it); return true; });
            show(it);
        }

        void show(Item it) {
            if (it.picture != null) {
                back.setImageBitmap(it.picture);
                front.setImageBitmap(it.picture);
                letter.setVisibility(View.GONE);
            }
            name.setText(it.name);
            View b = box.findViewWithTag("badge");
            if (b instanceof TextView) ((TextView) b).setText(it.kind);
            view.setContentDescription(it.name + ", " + it.kind);
        }
    }

    /** A Switch game as a home-screen shortcut starts it (FrontendLaunch); one not built yet opens its page; any other in its emulator */
    private void open(Item it) {
        if (it.sw != null) {
            if (!it.sw.ready) { SwitchGamesPort.open(this, it.sw.titleId); return; }
            startActivity(new Intent(Intent.ACTION_MAIN).setClassName(getPackageName(), "dev.nxnative.android.FrontendLaunch").putExtra("title_id", it.sw.titleId));
            return;
        }
        if (it.s2 != null) {   // as Asterwake's own shortcuts: its FrontendLaunch finds the game on its Home by title ID
            startActivity(new Intent(Intent.ACTION_MAIN).setClassName(getPackageName(), "dev.nxnative.android.s2.FrontendLaunch")
                    .putExtra("title_id", it.s2.titleId).putExtra("name", it.s2.name).putExtra("game", it.s2.game).putExtra("pack", it.s2.pack));
            return;
        }
        OtherGames.start(this, it.other);
    }

    static void open(Activity a) { a.startActivity(new Intent(a, AllGamesActivity.class)); }
}
