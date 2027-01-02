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
import android.app.Dialog;
import android.widget.Button;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.TextView;
import android.view.MotionEvent;
import android.view.ViewConfiguration;
import android.view.accessibility.AccessibilityNodeInfo;

import dev.peanuts.ui.Lang;
import dev.peanuts.ui.SwitchGamesPort;

import java.util.ArrayList;
import java.text.Normalizer;
import java.util.Collections;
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
 * (Switch: PlayTime; Switch 2: Asterwake's; the others: AllGamesPlay, for games started from here). 3DECKER-NX: a sideways swipe on the page moves to the
 * chip before or after (All, Favorites, then each console in the player's order: Console order, consoleOrder); TalkBack says the console, and offers the same
 * as the page's Next console and Previous console actions. Game Boy games come from the folders picked here (Gba).
 */
public final class AllGamesActivity extends Activity {
    static final String SWITCH = "switch", SWITCH2 = "switch2", FAVORITES = "favorites";
    private static final String SORT = "sort", RECENT = "recent", AZ = "az", OPEN_HERE = "open_here", ORDER = "console_order";
    static final String CONSOLE = "tdx_console";   // 3DECKER-NX: also ShortcutLaunch's, for a shortcut whose game is gone

    /** Settings › Console order: the consoles in the player's order (ConsoleSwipe) */
    static List<String> consoleOrder(android.content.Context c) { return ConsoleSwipe.order(prefs(c).getString(ORDER, null)); }
    static void consoleOrder(android.content.Context c, List<String> keys) { prefs(c).edit().putString(ORDER, TextUtils.join(",", keys)).apply(); }

    private static android.content.SharedPreferences prefs(android.content.Context c) { return dev.peanuts.SafePrefs.open(c, GameArt.PREF); }

    /** Settings › App › Open on All consoles: the app's icon opens this page over Home (MainActivity) */
    static boolean openHere(android.content.Context c) { return prefs(c).getBoolean(OPEN_HERE, false); }
    static void openHere(android.content.Context c, boolean on) { prefs(c).edit().putBoolean(OPEN_HERE, on).apply(); }

    /** A name for the search: lower case, without accents, Arabic letters in one form */
    static String fold(String s) { return dev.peanuts.ui.ArabicText.fold(Normalizer.normalize(s == null ? "" : s, Normalizer.Form.NFD).replaceAll("\\p{M}+", "").toLowerCase(Locale.ROOT)); }

    /** A Switch 2 game as Asterwake's Home keeps it (its prefs "s2_games", "list": title_id, name, game, pack) */
    static final class S2Game {
        final String titleId, rawId, name, game, pack;
        final long used;
        S2Game(String rawId, String name, String game, String pack, long used) {
            this.rawId = rawId; this.titleId = rawId.toUpperCase(Locale.ROOT); this.name = name; this.game = game; this.pack = pack; this.used = used;
        }
        /** 3DECKER-NX (public issue 28): it has a prepared game (its pack was not cleared), or plays its Switch 2 Edition, whose pack is another; for Continue */
        boolean canPlay(android.content.Context c) {
            if (new java.io.File(pack, "pack.tsv").isFile()) return true;
            @SuppressWarnings("deprecation") android.content.SharedPreferences p = dev.peanuts.SafePrefs.open(c, "s2_launcher");
            return p.getBoolean("edition_program1@" + rawId, false);
        }
        /** 3DECKER-NX: starts it; Asterwake's own list notes the time too (its FrontendLaunch), but not under the pack a Switch 2 Edition plays, so it is noted here: Continue and the order by last played */
        Intent start(android.content.Context c) {
            long now = System.currentTimeMillis();
            Prefs.of(c).edit().putLong(STARTED + titleId + "|" + pack, now).apply();
            LastGame.keep(c, noted(now));
            return new Intent(Intent.ACTION_MAIN).setClassName(c.getPackageName(), "dev.nxnative.android.s2.FrontendLaunch")
                    .putExtra("title_id", titleId).putExtra("name", name).putExtra("game", game).putExtra("pack", pack);
        }
        static final String STARTED = "s2_started.";
        LastGame noted(long at) { return new LastGame(at, "s2:" + titleId + "|" + pack, SWITCH2, "Switch 2", name); }
    }

    /** Asterwake's list of Switch 2 games, read from its own preferences (pure but for the read) */
    static List<S2Game> s2Games(android.content.Context c) {
        List<S2Game> out = new ArrayList<>();
        if (!S2.present()) return out;
        @SuppressWarnings("deprecation") String list = dev.peanuts.SafePrefs.open(c, "s2_games").getString("list", "[]");
        try {
            org.json.JSONArray a = new org.json.JSONArray(list);
            for (int i = 0; i < a.length(); i++) {
                org.json.JSONObject o = a.getJSONObject(i);
                String id = o.optString("title_id"), name = o.optString("name");
                if (id.isEmpty()) continue;
                if (name.isEmpty() || name.equalsIgnoreCase(id)) name = GameFinder.nameOf(c, id);   // 3DECKER-NX: listed with no name of its own: the compatibility list's
                out.add(new S2Game(id, name.isEmpty() ? id : name, o.optString("game"), o.optString("pack"),
                        Math.max(o.optLong("used", 0), Prefs.of(c).getLong(S2Game.STARTED + id.toUpperCase(Locale.ROOT) + "|" + o.optString("pack"), 0))));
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

    /**
     * A Switch 2 game's picture: the cover the player gave it there, else the icon Asterwake kept, else the one in the game itself (its .nup or folder: Asterwake shows
     * that one on its own page and keeps no copy, so here it was the letter), else the Switch 1 game's (a Switch 2 Edition's base). Reads files: off the main thread
     */
    static Bitmap s2Picture(android.content.Context c, S2Game g, int px) {
        java.io.File s2 = new java.io.File(c.getFilesDir(), "s2");
        for (java.io.File f : new java.io.File[] {new java.io.File(new java.io.File(s2, "covers"), s2CoverName(g.titleId, g.pack)), new java.io.File(new java.io.File(s2, "net-icons"), g.titleId + ".jpg")}) {
            if (!f.isFile()) continue;
            Bitmap b = GameArt.sampled(f, null, px);   // 3DECKER-NX: decoded at the tile's size (was halved only past 400 KB)
            if (b != null) return b;
        }
        Bitmap own = g.game.isEmpty() ? null : GameMeta.iconNow(new java.io.File(g.game));
        if (own == null) own = SwitchGamesPort.cover(g.titleId);
        if (own == null && g.titleId.matches("04[0-9A-F]{11}001")) own = SwitchGamesPort.cover("01" + g.titleId.substring(2, 13) + "000");   // an Edition: program 1 of the Switch game
        if (own == null) own = GameArt.switchIcon(c, g.titleId, px);   // its icon is inside the game (read with the keys): one an earlier version kept
        return own;
    }

    /** One tile: a Switch or Switch 2 title or another console's game */
    private static final class Item {
        final String console, key;
        String name;
        final SwitchGamesPort.Entry sw;
        final S2Game s2;
        final OtherGames.Game other;
        final GameRequest.Entry wanted;   // 3DECKER-NX: a game added with no profile: a greyed Not supported yet card (GameRequestUi)
        boolean supportedNow;             // its profile came in an update: Add it now
        Bitmap picture;
        String kind;   // the badge: Switch 1, Switch 2, GameCube / Wii (then GameCube or Wii once the disc is read), Wii U, 3DS
        long ms, last;   // play time and when last played (0: not known)
        Item(SwitchGamesPort.Entry e) { console = SWITCH; key = "s:" + e.titleId; name = e.name; sw = e; s2 = null; other = null; wanted = null; kind = "Switch 1"; }
        Item(S2Game g) { console = SWITCH2; key = "s2:" + g.titleId + "|" + g.pack; name = g.name; sw = null; s2 = g; other = null; wanted = null; kind = "Switch 2"; }
        Item(GameRequest.Entry w) {
            console = GameRequest.SWITCH2.equals(w.console) ? SWITCH2 : SWITCH; key = "w:" + w.titleId; name = w.shown(); sw = null; s2 = null; other = null; wanted = w;
            kind = w.console;
        }
        Item(OtherGames.Game g) {
            console = g.console; key = g.console + ":" + g.path; name = g.name; sw = null; s2 = null; other = g; wanted = null;
            kind = Small.of(g.console) != null ? Small.of(g.console).word : OtherGames.WIIU.equals(g.console) ? "Wii U" : OtherGames.N3DS.equals(g.console) ? "3DS" : OtherGames.GBA.equals(g.console) ? (g.sub != null ? g.sub : "Game Boy")
                    : OtherGames.NDS.equals(g.console) ? "Nintendo DS" : OtherGames.N64K.equals(g.console) ? "Nintendo 64" : OtherGames.NES.equals(g.console) ? "NES"
                    : OtherGames.SNES.equals(g.console) ? "Super Nintendo" : OtherGames.SEGA.equals(g.console) ? "Sega" : OtherGames.PS1.equals(g.console) ? "PlayStation" : OtherGames.PSP.equals(g.console) ? "PSP" : OtherGames.DC.equals(g.console) ? "Dreamcast" : "GameCube / Wii";
        }
    }

    /**
     * 3DECKER-NX: the most a tile's picture shows, in px: a tile is at most about 225 dp wide (columns of about 150 dp, at least 2); a picture is decoded
     * no larger (GameArt.sampled), not at its full size. Set in onCreate, read on the picture thread
     */
    private volatile int tilePx = 600;
    private final List<Item> items = new ArrayList<>();
    private final Map<String, Tile> tiles = new HashMap<>();
    private String filter = null;   // null: every console; FAVORITES; or one console
    private String query = "";
    private final Set<String> favorites = new HashSet<>();
    private LinearLayout grid, chips;
    private TextView sortButton;
    private TextView summary;
    private volatile boolean gone;

    /** 3DECKER-NX: every startActivity comes through here: the season's icon waits while another app's page is open (Seasonal) */
    @Override public void startActivityForResult(Intent i, int request, android.os.Bundle options) {
        super.startActivityForResult(i, request, options);
        dev.peanuts.ui.Seasonal.started(this, i);
    }

    @Override protected void onCreate(Bundle saved) {
        super.onCreate(saved);
        tilePx = Ui.dp(this, 225);
        open = new java.lang.ref.WeakReference<>(this);
        FrameLayout frame = new FrameLayout(this);
        frame.setBackgroundColor(Ui.col(this, R.color.bn_bg));
        setContentView(frame);
        LinearLayout content = Ui.page(this, frame, 1400);
        content.addView(Ui.header(this, Ui.back(this, v -> finish()), reporting() ? Lang.any(this, "Which game?") : es() ? "Todas las consolas" : "All consoles", null));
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
            @Override public void afterTextChanged(Editable e) {   // 3DECKER-NX: drawn 150 ms after the last key, not at every key (render builds every tile again)
                String q = fold(e.toString().trim());
                if (q.equals(query)) return;
                query = q;
                find.removeCallbacks(searchRender);
                find.postDelayed(searchRender, 150);
            }
        });
        bar.addView(find, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1));
        sortButton = Ui.text(this, Lang.any(this, "Sort"), 14, R.color.bn_text, 600);
        sortButton.setPadding(Ui.dp(this, 14), Ui.dp(this, 10), Ui.dp(this, 14), Ui.dp(this, 10));
        sortButton.setBackground(Ui.round(Ui.col(this, R.color.bn_tint), Ui.dp(this, 999), 0, 0));
        sortButton.setOnClickListener(v -> sortSheet(this, () -> { sortItems(); render(); }));
        LinearLayout.LayoutParams sl = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        sl.setMarginStart(Ui.dp(this, 10));
        bar.addView(sortButton, sl);
        HorizontalScrollView hs = new HorizontalScrollView(this);
        hs.setHorizontalScrollBarEnabled(false);
        chips = new LinearLayout(this);
        chips.setOrientation(LinearLayout.HORIZONTAL);
        hs.addView(chips);
        Ui.add(content, hs, 12);
        folderBar = Ui.add(content, new LinearLayout(this), 0);
        folderBar.setOrientation(LinearLayout.VERTICAL);
        grid = Ui.add(content, new LinearLayout(this), 14);
        grid.setOrientation(LinearLayout.VERTICAL);
        chipsScroll = hs;
        swipeActions();
        String start = getIntent().getStringExtra(CONSOLE);   // Home's Game Boy button: this console's games
        if (saved == null && start != null) filter = start;
        if (saved == null && getIntent().getStringExtra(QUERY) != null) find.setText(getIntent().getStringExtra(QUERY));   // back from a game's page (again)
        LinearLayout card = Ui.add(content, Ui.card(this), 24);
        if (reporting()) card.setVisibility(View.GONE);   // only the games
        Ui.Setting dl = new Ui.Setting(this, "🖼️", es() ? "Descargar portadas" : "Download covers", null)
                .toggle(this, GameArt.downloads(this), (b, on) -> { GameArt.downloads(this, on); if (on) load(); })
                .note(Sega.present() || Ps1.present() ? Lang.any(this, "From GameTDB, a public cover database: only each game's code is sent. Game Boy, Nintendo DS, Nintendo 64, NES, Super Nintendo, Sega and PlayStation boxes come from the libretro-thumbnails collection on GitHub: the app downloads its list of names and asks for the box by the game file's name; nothing else is sent. Off: the game's own icon, or its first letter.")
                        : Nes.present() || Snes.present() ? Lang.any(this, "From GameTDB, a public cover database: only each game's code is sent. Game Boy, Nintendo DS, Nintendo 64, NES and Super Nintendo boxes come from the libretro-thumbnails collection on GitHub: the app downloads its list of names and asks for the box by the game file's name; nothing else is sent. Off: the game's own icon, or its first letter.")
                        : N64.present() ? Lang.any(this, "From GameTDB, a public cover database: only each game's code is sent. Game Boy, Nintendo DS and Nintendo 64 boxes come from the libretro-thumbnails collection on GitHub: the app downloads its list of names and asks for the box by the game file's name; nothing else is sent. Off: the game's own icon, or its first letter.")
                        : Nds.present() ? Lang.any(this, "From GameTDB, a public cover database: only each game's code is sent. Game Boy and Nintendo DS boxes come from the libretro-thumbnails collection on GitHub: only the game file's name is sent. Off: the game's own icon, or its first letter.")
                        : Gba.present() ? Lang.any(this, "From GameTDB, a public cover database: only each game's code is sent. Game Boy boxes come from the libretro-thumbnails collection on GitHub: only the game file's name is sent. Off: the game's own icon, or its first letter.")
                        : es() ? "De GameTDB, una base de datos pública de portadas. Solo se envía el código de cada juego. Apagado: el ícono del propio juego, o su inicial."
                        : "From GameTDB, a public cover database. Only each game's code is sent. Off: the game's own icon, or its first letter.");
        card.addView(dl.view);
        if (Small.present()) card.addView(Ui.small(this, Lang.format(this, "The boxes of these consoles come from libretro-thumbnails too, by the game file's name: {}.", Small.words())));   // 3DECKER-NX: android/smalllib
        Ui.Setting here = new Ui.Setting(this, "🏠", es() ? "Abrir en Todas las consolas" : "Open on All consoles", null)
                .toggle(this, openHere(this), (b, on) -> openHere(this, on))
                .note(es() ? "El ícono de la app abre esta página en vez de Home. Atrás lleva a Home. También en Ajustes › App."
                        : "The app's icon opens this page instead of Home. Back goes to Home. Also in Settings › App.");
        card.addView(here.view);
        Ui.Setting order = new Ui.Setting(this, "↕️", Lang.any(this, "Console order"), v -> orderSheet())
                .note(Lang.any(this, "The order of the consoles here. Swipe sideways on this page to go from one console to the next."));
        card.addView(order.chevron(this).view);
        Ui.Setting show = new Ui.Setting(this, "🎮", Lang.any(this, "Consoles to show"), null);
        show.view.setOnClickListener(v -> HiddenConsoles.sheet(this, () -> { if (gone) return; show.value(HiddenConsoles.words(this)); if (HiddenConsoles.hidden(this, filter)) filter = null; scan(); }));
        card.addView(show.value(HiddenConsoles.words(this)).chevron(this).view);
        if (ownFolders()) {   // 3DECKER-NX: one row for every console that keeps its folders here (was a row each); one console's own row is above its games (render)
            card.addView(new Ui.Setting(this, "📁", Lang.any(this, "Games folders"), v -> allFolders())
                    .note(Lang.any(this, "Where each console's games are. With one console chosen above, its folders are over its games.")).chevron(this).view);
        }
        content.addView(new View(this), new LinearLayout.LayoutParams(1, Ui.dp(this, 88)));   // 3DECKER-NX: room under the last row for Add game
        if (!reporting()) frame.addView(addButton(), addPlace());
        scan();
        if (saved == null && getIntent().getBooleanExtra(ADD, false)) pickAny();   // Home's Consoles sheet: All consoles › Add games
        if (saved == null && OtherGames.GBA.equals(start) && OwnConsoles.none(this, Gba.FOLDERS) && !getIntent().hasExtra(ShortcutLaunch.GONE)) Gba.foldersSheet(this, PICK_GBA, this::scan);   // no folder yet: where the games are
        if (saved == null && OtherGames.NDS.equals(start) && OwnConsoles.none(this, Nds.FOLDERS) && !getIntent().hasExtra(ShortcutLaunch.GONE)) Nds.foldersSheet(this, PICK_NDS, this::scan);
        if (saved == null && (OtherGames.NES.equals(start) || OtherGames.SNES.equals(start) || OtherGames.SEGA.equals(start) || OtherGames.PS1.equals(start) || OtherGames.PSP.equals(start) || OtherGames.DC.equals(start)) && emptyConsole(start) && !getIntent().hasExtra(ShortcutLaunch.GONE)) emulatorSettings(start);
        if (saved == null && Small.of(start) != null && emptyConsole(start) && !getIntent().hasExtra(ShortcutLaunch.GONE)) emulatorSettings(start);
        if (saved == null && getIntent().getBooleanExtra(OPEN_FOLDERS, false) && folders(start) && !emptyConsole(start)) emulatorSettings(start);   // 3DECKER-NX: Home's Consoles sheet, Games folders
        if (saved == null && getIntent().hasExtra(ShortcutLaunch.GONE)) shortcutGone(getIntent().getStringExtra(ShortcutLaunch.GONE), getIntent().getStringExtra(ShortcutLaunch.GONE_WHY));
    }

    /** 3DECKER-NX: a home-screen shortcut whose game is gone (ShortcutLaunch) opened this page: why, and how to make it again */
    private void shortcutGone(String name, String why) {
        String msg = ShortcutLaunch.WHY_NO_CONSOLE.equals(why)
                ? Lang.any(this, "This version of the app cannot play that console's games. Install the version that has it, then add the shortcut again.")
                : Lang.any(this, "The game this shortcut starts is not where it was: it was moved or deleted, or its folder was taken off the list. Find it here, hold it and tap Add to home screen to make the shortcut again.");
        new dev.peanuts.ui.Sheet(this).setTitle(name == null || name.isEmpty() ? Lang.any(this, "Cannot start the game") : name)
                .setMessage(msg).setPositiveButton(Lang.any(this, "OK"), null).show();
    }

    /** 3DECKER-NX: Add to home screen for any console's game (ConsoleShortcuts); the cover as the tile shows it, else found now (off the UI thread), else the console's symbol */
    private void addShortcut(Item it) {
        Bitmap have = it.picture;
        new Thread(() -> {
            Bitmap cover = have;
            try {
                if (cover == null && it.sw != null) cover = SwitchGamesPort.cover(it.sw.titleId);
                else if (cover == null && it.s2 != null) cover = s2Picture(getApplicationContext(), it.s2, tilePx);
                else if (cover == null && it.other != null) cover = GameArt.picture(getApplicationContext(), it.other, GameArt.facts(getApplicationContext(), it.other), tilePx);
            } catch (RuntimeException e) { cover = null; }
            Bitmap c = cover;
            runOnUiThread(() -> {
                if (gone) return;
                if (it.sw != null) ConsoleShortcuts.pinSwitch(this, it.sw.titleId, it.name, c);
                else if (it.s2 != null) ConsoleShortcuts.pinSwitch2(this, it.s2.titleId, it.name, c);
                else ConsoleShortcuts.pinOther(this, it.other, c);
            });
        }, "all-games-shortcut").start();
    }

    // ---- 3DECKER-NX: Add game here: one button for every console; the file says which console it is for ----

    private static final int PICK_ANY = 41, PICK_GBA = 42, PICK_NDS = 43, PICK_N64 = 44, PICK_NES = 45, PICK_SNES = 46, PICK_SEGA = 47, PICK_PS1 = 48, PICK_PSP = 49, PICK_DC = 50, PICK_TEX = 52, PICK_COVER = 53;

    private View addButton() {
        ImageView b = new ImageView(this);
        b.setImageDrawable(Ui.icon(this, R.drawable.ic_add, R.color.bn_on_banana));
        int p = Ui.dp(this, 15);
        b.setPadding(p, p, p, p);
        b.setBackground(Ui.round(Ui.col(this, R.color.bn_banana), Ui.dp(this, 999), 0, 0));
        b.setElevation(Ui.dp(this, 6));
        b.setContentDescription(es() ? "Agregar juego" : "Add game");
        b.setClickable(true);
        b.setFocusable(true);
        b.setOnClickListener(v -> pickAny());
        return b;
    }

    /** Add game's picker: the game's file, for any console */
    private void pickAny() {
        dev.peanuts.ui.Toasts.makeText(this, Lang.pick(this, "Pick the game's file, for any console: the app knows which one it goes to.", "Elige el archivo del juego, de cualquier consola: la app sabe a cuál va."), android.widget.Toast.LENGTH_LONG).show();
        startActivityForResult(new Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("*/*")
                .addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION | Intent.FLAG_GRANT_PERSISTABLE_URI_PERMISSION)
                .putExtra(android.provider.DocumentsContract.EXTRA_INITIAL_URI, android.net.Uri.parse("content://com.android.externalstorage.documents/document/primary%3A")), PICK_ANY);
    }

    private FrameLayout.LayoutParams addPlace() {
        FrameLayout.LayoutParams fl = new FrameLayout.LayoutParams(Ui.dp(this, 60), Ui.dp(this, 60), Gravity.END | Gravity.BOTTOM);
        fl.setMarginEnd(Ui.dp(this, 20));
        fl.bottomMargin = Ui.dp(this, 20);
        return fl;
    }

    @Override protected void onActivityResult(int request, int result, Intent data) {
        super.onActivityResult(request, result, data);
        if (request == PICK_TEX) { TexPackUi.picked(this, result == RESULT_OK && data != null ? data.getData() : null); return; }   // 3DECKER-NX: a game's texture pack
        if (request == PICK_COVER) { coverPicked(result == RESULT_OK && data != null ? data.getData() : null); return; }   // 3DECKER-NX: a game's own cover
        if (request == PICK_N64) {   // 3DECKER-NX: a Nintendo 64 games folder (prototype)
            if (result == RESULT_OK && data != null && data.getData() != null) { N64.addFolder(this, data.getData()); filter = OtherGames.N64K; scan(); }
            return;
        }
        if (request == PICK_GBA) {   // 3DECKER-NX: a Game Boy games folder
            if (result == RESULT_OK && data != null && data.getData() != null) { Gba.addFolder(this, data.getData()); filter = OtherGames.GBA; scan(); }
            return;
        }
        if (request == PICK_NDS) {   // 3DECKER-NX: a Nintendo DS games folder
            if (result == RESULT_OK && data != null && data.getData() != null) { Gba.addFolder(this, data.getData(), Nds.FOLDERS); filter = OtherGames.NDS; scan(); }
            return;
        }
        if (request == PICK_SEGA || request == PICK_PS1) {   // 3DECKER-NX: a Sega or PlayStation games folder
            boolean sega = request == PICK_SEGA;
            if (result == RESULT_OK && data != null && data.getData() != null) { Gba.addFolder(this, data.getData(), sega ? Sega.FOLDERS : Ps1.FOLDERS); filter = sega ? OtherGames.SEGA : OtherGames.PS1; scan(); }
            return;
        }
        if (Small.picked(request) != null) {   // 3DECKER-NX: a small console's games folder
            Small.Console s = Small.picked(request);
            if (result == RESULT_OK && data != null && data.getData() != null) { Gba.addFolder(this, data.getData(), s.folders()); filter = s.key; scan(); }
            return;
        }
        if (request == PICK_PSP) {   // 3DECKER-NX: a PSP games folder
            if (result == RESULT_OK && data != null && data.getData() != null) { Gba.addFolder(this, data.getData(), Psp.FOLDERS); filter = OtherGames.PSP; scan(); }
            return;
        }
        if (request == PICK_DC) {   // 3DECKER-NX: a Dreamcast games folder
            if (result == RESULT_OK && data != null && data.getData() != null) { Gba.addFolder(this, data.getData(), Dc.FOLDERS); filter = OtherGames.DC; scan(); }
            return;
        }
        if (request == PICK_NES || request == PICK_SNES) {   // 3DECKER-NX: a NES or Super Nintendo games folder
            boolean nes = request == PICK_NES;
            if (result == RESULT_OK && data != null && data.getData() != null) { Gba.addFolder(this, data.getData(), nes ? Nes.FOLDERS : Snes.FOLDERS); filter = nes ? OtherGames.NES : OtherGames.SNES; scan(); }
            return;
        }
        if (request != PICK_ANY || result != RESULT_OK || data == null || data.getData() == null) return;
        android.net.Uri u = data.getData();
        try { getContentResolver().takePersistableUriPermission(u, Intent.FLAG_GRANT_READ_URI_PERMISSION); } catch (RuntimeException ignored) { /* a provider without lasting grants */ }
        String path = PathUtil.documentToPath(u);
        String name = path != null ? new java.io.File(path).getName() : TitleProbe.nameOf(this, u);
        String ext = name == null || name.lastIndexOf('.') < 0 ? "" : name.substring(name.lastIndexOf('.') + 1).toLowerCase(java.util.Locale.ROOT);
        // 3DECKER-NX: a file that arrived damaged (a text-mode copy, a wrong header) says so first (FileCheck); Continue anyway goes on as before
        new Thread(() -> {
            int v;
            try { v = path != null ? FileCheck.check(new java.io.File(path)) : FileCheck.check(getContentResolver().openInputStream(u), name); }
            catch (java.io.IOException | RuntimeException e) { v = FileCheck.OK; }
            int verdict = v;
            runOnUiThread(() -> {
                if (isFinishing()) return;
                String words = FileCheck.words(verdict, name, es());
                if (words == null || verdict == FileCheck.UNREADABLE && path == null) { route(u, path, name, ext); return; }
                if (verdict == FileCheck.DS_GAME && Nds.present() && "nds".equals(ext)) { route(u, path, name, ext); return; }   // 3DECKER-NX: the app plays it
                if (verdict == FileCheck.DS_GAME) { new dev.peanuts.ui.Sheet(this).setTitle("Nintendo DS").setMessage(words).setPositiveButton("OK", null).show(); return; }
                new dev.peanuts.ui.Sheet(this).setTitle(verdict == FileCheck.ENCRYPTED_CIA ? (es() ? "Este .cia no se puede instalar" : "This .cia cannot be installed")
                        : es() ? "Este archivo parece dañado" : "This file looks damaged").setMessage(words)
                        .setPositiveButton(es() ? "Continuar de todos modos" : "Continue anyway", (d, w) -> route(u, path, name, ext))
                        .setNegativeButton(es() ? "Cancelar" : "Cancel", null).show();
            });
        }, "nx-filecheck").start();
    }

    private void route(android.net.Uri u, String path, String name, String ext) {
        if (ext.matches("nup|nsp|xci|nsz|xcz")) { switchFile(path, u, name); return; }
        if (ext.matches("gb|gbc|gba") && Gba.present()) {   // 3DECKER-NX: played from its folder: the folder is added here
            new dev.peanuts.ui.Sheet(this).setTitle(Lang.any(this, "A Game Boy game"))
                    .setMessage(Lang.format(this, "{} is a Game Boy game. Game Boy games are played from a folder: pick the folder that holds it, and every game in it shows here.", name))
                    .setPositiveButton(Lang.any(this, "Add games folder"), (d, w) -> Gba.pickFolder(this, PICK_GBA))
                    .setNegativeButton(Lang.any(this, "Cancel"), null).show();
            return;
        }
        if ("nds".equals(ext) && Nds.present()) {   // 3DECKER-NX: as a Game Boy game, played from its folder
            new dev.peanuts.ui.Sheet(this).setTitle(Lang.any(this, "A Nintendo DS game"))
                    .setMessage(Lang.format(this, "{} is a Nintendo DS game. Nintendo DS games are played from a folder: pick the folder that holds it, and every game in it shows here.", name))
                    .setPositiveButton(Lang.any(this, "Add games folder"), (d, w) -> Gba.pickFolder(this, PICK_NDS))
                    .setNegativeButton(Lang.any(this, "Cancel"), null).show();
            return;
        }
        Small.Console small = Small.of(SmallFiles.console(name));
        if (small != null) {   // 3DECKER-NX: the same for a small console's game
            new dev.peanuts.ui.Sheet(this).setTitle(small.word)
                    .setMessage(Lang.format(this, "{} is a {} game. Those games are played from a folder: pick the folder that holds it, and every game in it shows here.", name, small.word))
                    .setPositiveButton(Lang.any(this, "Add games folder"), (d, w) -> Small.pickFolder(this, small))
                    .setNegativeButton(Lang.any(this, "Cancel"), null).show();
            return;
        }
        boolean sega = Sega.present() && DiscFiles.segaCartridge(name) && !DiscFiles.doubtful(name);
        if (sega) {   // 3DECKER-NX: a Sega cartridge (a .md or .bin may be anything, a disc is either console's)
            new dev.peanuts.ui.Sheet(this).setTitle("Sega")
                    .setMessage(Lang.format(this, "{} is a Sega game. Sega games are played from a folder: pick the folder that holds it, and every game in it shows here.", name))
                    .setPositiveButton(Lang.any(this, "Add games folder"), (d, w) -> Gba.pickFolder(this, PICK_SEGA))
                    .setNegativeButton(Lang.any(this, "Cancel"), null).show();
            return;
        }
        boolean nes = Nes.present() && GbaFiles.nesGame(name), snes = Snes.present() && GbaFiles.snesGame(name);
        if (nes || snes) {   // 3DECKER-NX: the same for a NES or Super Nintendo game
            new dev.peanuts.ui.Sheet(this).setTitle(nes ? "NES" : "Super Nintendo")
                    .setMessage(Lang.format(this, nes ? "{} is a NES game. NES games are played from a folder: pick the folder that holds it, and every game in it shows here."
                            : "{} is a Super Nintendo game. Super Nintendo games are played from a folder: pick the folder that holds it, and every game in it shows here.", name))
                    .setPositiveButton(Lang.any(this, "Add games folder"), (d, w) -> Gba.pickFolder(this, nes ? PICK_NES : PICK_SNES))
                    .setNegativeButton(Lang.any(this, "Cancel"), null).show();
            return;
        }
        String console = ext.matches("iso|rvz|gcz|wbfs|ciso|wia|gcm|nkit|dol|elf|tgc|wad") ? "GameCube / Wii" : ext.matches("wua|wud|wux|rpx") ? "Wii U"
                : ext.matches("3ds|cia|cci|cxi|3dsx|z3dsx|app") ? "3DS" : null;
        if (console == null) {
            new dev.peanuts.ui.Sheet(this).setTitle(es() ? "No es un juego conocido" : "Not a known game file")
                    .setMessage(es() ? name + " no es un archivo de juego que esta app conozca. Switch: .nup, .nsp, .xci; GameCube y Wii: .iso, .rvz, .wbfs; Wii U: .wua, .wud, .rpx; 3DS: .3ds, .cia."
                            : name + " is not a game file this app knows. Switch: .nup, .nsp, .xci; GameCube and Wii: .iso, .rvz, .wbfs; Wii U: .wua, .wud, .rpx; 3DS: .3ds, .cia.")
                    .setPositiveButton("OK", null).show();
            return;
        }
        Runnable open = "GameCube / Wii".equals(console) && Gc.present() ? () -> ConsoleIntro.open(this, ConsoleIntro.GC, () -> Gc.open(this))
                : "Wii U".equals(console) && WiiU.present() ? () -> ConsoleIntro.open(this, ConsoleIntro.WIIU, () -> WiiU.open(this))
                : "3DS".equals(console) && N3ds.present() ? () -> ConsoleIntro.open(this, ConsoleIntro.N3DS, () -> N3ds.open(this)) : null;
        dev.peanuts.ui.Sheet sh = new dev.peanuts.ui.Sheet(this).setTitle(es() ? "Un juego de " + console : "A " + console + " game")
                .setMessage(es() ? name + " es un juego de " + console + ". Se agrega en la página de " + console + ": ábrela y agrega ahí la carpeta que lo contiene."
                        : name + " is a " + console + " game. It is added on the " + console + " page: open it and add the folder that holds it there.");
        if (open != null) sh.setPositiveButton(dev.peanuts.ui.Lang.pick(this, "Open " + console, "Abrir " + console, "Abrir " + console), (d, w) -> open.run()).setNegativeButton(es() ? "Cancelar" : "Cancel", null);
        else sh.setPositiveButton("OK", null);
        sh.show();
    }

    /** A Switch file: its title ID (TitleProbe) says Switch 2 (the Switch 2 side adds it) or Switch 1 (Home adds it, as its own Add game would) */
    private void switchFile(String path, android.net.Uri u, String name) {
        new Thread(() -> {
            String id = path != null ? TitleProbe.of(new java.io.File(path)) : TitleProbe.of(this, u);
            runOnUiThread(() -> {
                if (isFinishing()) return;
                android.util.Log.i("nxnative", "All consoles › Add game: " + name + " is " + (id == null ? "an unknown title" : id));
                if (id != null && id.startsWith("04") && S2.present()) {
                    Intent i = new Intent().setClassName(this, "dev.nxnative.android.s2.MainActivity");
                    if (path != null) i.putExtra("tdx_add_switch2_path", path);
                    else i.putExtra("tdx_add_switch2_uri", u.toString()).addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
                    startActivity(i);
                    return;
                }
                MainActivity.fromSwitch2(path, path != null ? null : u.toString());
                startActivity(new Intent(this, MainActivity.class).addFlags(Intent.FLAG_ACTIVITY_CLEAR_TOP | Intent.FLAG_ACTIVITY_SINGLE_TOP));
            });
        }, "nx-all-add").start();
    }

    private boolean scanned;
    private boolean scannedOnce;   // the first scan's games are in items: before that no console has any, and the search box's render can come first
    private boolean switchListed, waiting;   // main thread: items has the Switch games; a wait for them runs
    private Set<String> unread = new HashSet<>();   // the consoles whose folder the last scan could not read
    private int scans, shownScan;   // main thread: the scans started, and the one items came from: two can run at once, and an older one that ends last is not shown

    /**
     * This page shows before this process has listed the Switch games: the app opened straight on it (Open on All consoles), or Android ended the app while a game
     * played and brought back only this page, where no Home lists them. They are listed from here when nobody does; then the page scans again, and the covers that
     * come after the list are asked for for a little while
     */
    private void waitForSwitch() {
        if (waiting || !SwitchGamesPort.listed() && !SwitchGamesPort.unlisted(this)) return;
        waiting = true;
        SwitchGamesPort.listFor(this);
        switchLook.run();
    }

    private final Runnable switchLook = new Runnable() {
        @Override public void run() {
            if (gone) return;
            if (!SwitchGamesPort.listed() && SwitchGamesPort.listing()) { grid.postDelayed(this, 250); return; }   // as long as it takes
            waiting = false;
            if (SwitchGamesPort.listed()) { scan(); lateCovers(20); } else render();   // it failed: the page says so, and asks again when it is opened or comes back
        }
    };

    private void lateCovers(int left) {
        grid.postDelayed(() -> {
            if (gone) return;
            for (Item it : items) {
                if (it.sw == null || it.picture != null) continue;
                it.picture = SwitchGamesPort.cover(it.sw.titleId);
                Tile t = tiles.get(it.key);
                if (t != null && it.picture != null) t.show(it);
            }
            if (left > 1) lateCovers(left - 1);
        }, 1000);
    }

    /** What the games of a chip (null: All) still lack, in words; null when they are whole */
    private String missing(String of) {
        if (!scannedOnce) return null;
        boolean many = of == null || FAVORITES.equals(of);
        List<String> out = new ArrayList<>();
        if ((many || SWITCH.equals(of)) && !switchListed && (SwitchGamesPort.listed() || SwitchGamesPort.unlisted(this)) && HiddenConsoles.shows(this, SWITCH))   // listed: the scan that brings them is on its way
            out.add(Lang.any(this, waiting || SwitchGamesPort.listed() ? "Looking for your Switch 1 games…" : "Your Switch 1 games could not be listed. Open this page again to try once more."));
        List<String> not = new ArrayList<>();
        for (String k : consoleOrder(this)) if (unread.contains(k) && (many || k.equals(of)) && HiddenConsoles.shows(this, k)) not.add(consoleLabel(k));
        if (!not.isEmpty()) out.add(Lang.format(this, "A games folder could not be read: {}.", String.join(", ", not)));
        return out.isEmpty() ? null : String.join(" ", out);
    }

    // ---- 3DECKER-NX: a Switch 2 game whose preparation ends while this page shows (the module's FinishedJobs writes its list in this process) ----

    private volatile int s2Seen = -1;
    private final Runnable s2Look = () -> { if (!gone && scanned && s2Games(this).size() != s2Seen) scan(); };
    private final android.content.SharedPreferences.OnSharedPreferenceChangeListener s2Changed = (p, key) -> {
        if (!"list".equals(key) || grid == null) return;
        grid.removeCallbacks(s2Look);
        grid.postDelayed(s2Look, 300);
    };
    @SuppressWarnings("deprecation") private android.content.SharedPreferences s2List() { return dev.peanuts.SafePrefs.open(this, "s2_games"); }
    @Override protected void onStart() { super.onStart(); s2List().registerOnSharedPreferenceChangeListener(s2Changed); }
    @Override protected void onStop() { s2List().unregisterOnSharedPreferenceChangeListener(s2Changed); super.onStop(); }

    @Override protected void onRestart() { super.onRestart(); if (scanned) scan(); }   // back from a game: its time and place in the order

    /** The order of All consoles, here and as Home's All: last played first (the default), or by name */
    static boolean recent(android.content.Context c) { return !AZ.equals(prefs(c).getString(SORT, RECENT)); }

    /** Asks for the order, keeps it and then runs changed (discussion 56) */
    static void sortSheet(android.app.Activity a, Runnable changed) {
        String[] labels = new String[GameOrder.LABELS.length];
        for (int i = 0; i < labels.length; i++) labels[i] = Lang.any(a, GameOrder.LABELS[i]);
        int now = recent(a) ? 0 : 1;
        new dev.peanuts.ui.Sheet(a).setTitle("Sort").setSingleChoiceItems(labels, now, (x, w) -> {
            x.dismiss();
            if (w == now) return;
            prefs(a).edit().putString(SORT, w == 0 ? RECENT : AZ).apply();
            changed.run();
        }).setNegativeButton("Cancel", null).show();
    }

    /** Last played first (then A–Z), or A–Z (GameOrder) */
    private void sortItems() {
        Collections.sort(items, GameOrder.<Item>order(recent(this), Lang.lang(this), it -> it.name, it -> it.last));
    }

    @Override protected void onDestroy() { gone = true; super.onDestroy(); }

    @Override public void onConfigurationChanged(Configuration c) { super.onConfigurationChanged(c); render(); }   // folded or unfolded: as many columns as fit

    private boolean es() { return Lang.spanish(this); }

    /** The games, read on a thread: Home's Switch titles, then each emulator's */
    private void scan() {
        int mine = ++scans;
        boolean switches = SwitchGamesPort.listed();   // read here, with their list: both are the main thread's
        List<SwitchGamesPort.Entry> home = SwitchGamesPort.list();
        new Thread(() -> {
            android.content.Context c = getApplicationContext();
            List<Item> found = new ArrayList<>();
            Map<String, dev.peanuts.launch.PlayLedger.Entry> sw = dev.peanuts.launch.PlayTime.all(c);
            for (SwitchGamesPort.Entry e : home) {
                Item it = new Item(e);
                dev.peanuts.launch.PlayLedger.Entry p = sw.get(e.titleId.toUpperCase(Locale.ROOT));
                if (p != null) { it.ms = p.ms; it.last = p.last; }
                found.add(it);
            }
            @SuppressWarnings("deprecation") android.content.SharedPreferences s2time = dev.peanuts.SafePrefs.open(c, "s2_play_time");
            S2.finished(c);   // a game prepared while the app was closed
            List<S2Game> s2 = s2Games(c);
            s2Seen = s2.size();
            for (S2Game g : s2) {
                Item it = new Item(g);
                it.ms = Math.max(s2time.getLong(g.rawId, 0), s2time.getLong(g.titleId, 0));
                it.last = g.used;
                found.add(it);
            }
            // 3DECKER-NX: the games added with no profile (GameRequestUi): a card each, until the game itself is on a list (added again once supported)
            Set<String> listed = new HashSet<>(), listed2 = new HashSet<>();
            for (Item it : found) if (it.sw != null) listed.add(it.sw.titleId.toUpperCase(Locale.ROOT)); else listed2.add(it.s2.titleId.toUpperCase(Locale.ROOT));
            for (GameRequest.Entry w : GameRequestUi.cards(c)) {
                boolean supported = GameRequestUi.supported(w);
                GameRequest.Place place = GameRequest.place(w, listed, listed2, supported);   // one tried on the Switch 2 side keeps its card for when its profile comes
                if (place == GameRequest.Place.REMOVE) GameRequestUi.remove(c, w.titleId);
                if (place != GameRequest.Place.SHOW) continue;
                Item it = new Item(w);
                it.supportedNow = supported;
                it.last = w.added;
                found.add(it);
            }
            Map<String, AllGamesPlay.Entry> other = AllGamesPlay.all(c);
            Set<String> not = new HashSet<>();
            List<OtherGames.Game> others = OtherGames.scan(c, not);
            HiddenConsoles.read(c, s2, others, not);
            for (OtherGames.Game g : others) {
                Item it = new Item(g);
                AllGamesPlay.Entry p = other.get(it.key);
                if (p != null) { it.ms = p.ms; it.last = p.last; }
                found.add(it);
            }
            Set<String> hidden = reporting() ? new HashSet<>() : HiddenConsoles.of(c);   // Consoles to show; every game can still be reported
            runOnUiThread(() -> {
                if (gone || mine < shownScan) return;
                shownScan = mine;
                switchListed = switches;
                unread = not;
                if (!switches) waitForSwitch();   // before the drawing, which says what is still looked for
                found.removeIf(it -> hidden.contains(it.console) && !it.console.equals(filter));   // a page opened on a hidden console (a shortcut, its folders) shows it
                Map<String, Item> before = new HashMap<>();
                for (Item it : items) before.put(it.key, it);
                for (Item it : found) {   // scanned again: the pictures and names already found stay
                    Item old = before.get(it.key);
                    if (old != null && old.picture != null) { it.picture = old.picture; it.name = old.name; it.kind = old.kind; }
                }
                items.clear();
                items.addAll(found);
                sortItems();
                scannedOnce = true;
                render();
                boolean letters = false;   // a Switch or Switch 2 game still without its cover: it may have come since
                for (Item it : items) if ((it.sw != null || it.s2 != null) && it.picture == null) letters = true;
                if (!scanned || found.size() != before.size()) load();
                else if (letters) load(true);
                String held = scanned ? null : getIntent().getStringExtra(MENU);   // Home's front: a long press there
                if (held != null) for (Item it : items) if (it.key.equals(held)) { menu(it); break; }
                String tapped = scanned ? null : getIntent().getStringExtra(PAGE);   // and a tap there
                if (tapped != null) for (Item it : items) if (it.key.equals(tapped)) { tapPage(it); break; }
                scanned = true;
            });
        }, "all-games-scan").start();
    }

    /** The pictures, one game after another on one thread (GameTDB is asked for each at most once a week) */
    private void load() { load(false); }

    /** missing: only the Switch and Switch 2 games that still show their letter */
    private void load(boolean missing) {
        List<Item> todo = new ArrayList<>(items);
        if (missing) todo.removeIf(it -> it.picture != null || it.sw == null && it.s2 == null);
        new Thread(() -> {
            for (Item it : todo) {
                if (gone) return;
                if (it.sw != null) it.picture = SwitchGamesPort.cover(it.sw.titleId);
                else if (it.s2 != null) it.picture = s2Picture(getApplicationContext(), it.s2, tilePx);
                else if (it.wanted != null) it.picture = SwitchGamesPort.cover(it.wanted.titleId);   // a catalog game's cover, when the app has one; else its letter
                else {
                    GameArt.Facts f = GameArt.facts(getApplicationContext(), it.other);
                    String lower = it.other.path.toLowerCase(Locale.ROOT);
                    if (f.title != null && (lower.endsWith(".3dsx") || lower.endsWith(".wuhb") || OtherGames.PSP.equals(it.console))) it.name = f.title;   // a homebrew's own name, not its file's; a PSP game's title is in it too
                    String disc = OtherGames.GC.equals(it.console) ? GameArt.discKind(f.id) : null;
                    if (disc != null) it.kind = disc;
                    it.picture = GameArt.picture(getApplicationContext(), it.other, f, tilePx);
                }
                runOnUiThread(() -> { Tile t = tiles.get(it.key); if (t != null) t.show(it); });
            }
        }, "all-games-art").start();
    }

    /** A console's word on its chip and in the swipe's announcement */
    static String consoleLabel(String k) {
        switch (k) {
            case SWITCH: return "Switch 1";
            case SWITCH2: return "Switch 2";
            case OtherGames.GC: return "GameCube / Wii";
            case OtherGames.WIIU: return "Wii U";
            case OtherGames.N3DS: return "3DS";
            case OtherGames.GBA: return "Game Boy";
            case OtherGames.NDS: return "Nintendo DS";
            case OtherGames.N64K: return "Nintendo 64";
            case OtherGames.NES: return "NES";
            case OtherGames.SNES: return "Super Nintendo";
            case OtherGames.SEGA: return "Sega";
            case OtherGames.PS1: return "PlayStation";
            case OtherGames.PSP: return "PSP";
            case OtherGames.DC: return "Dreamcast";
            default: Small.Console s = Small.row(k); return s != null ? s.word : k;   // 3DECKER-NX: also of a console this app does not have now: its saves are still named (UpdateSavesUi)
        }
    }

    /** Whether this APK has the console at all (Console order lists only those) */
    static boolean has(String k) {
        switch (k) {
            case SWITCH: return Pieces.switch1();
            case SWITCH2: return S2.present();
            case OtherGames.GC: return Gc.present();
            case OtherGames.WIIU: return WiiU.present();
            case OtherGames.N3DS: return N3ds.present();
            case OtherGames.GBA: return Gba.present();
            case OtherGames.NDS: return Nds.present();
            case OtherGames.N64K: return N64.present();
            case OtherGames.NES: return Nes.present();
            case OtherGames.SNES: return Snes.present();
            case OtherGames.SEGA: return Sega.present();
            case OtherGames.PS1: return Ps1.present();
            case OtherGames.PSP: return Psp.present();
            case OtherGames.DC: return Dc.present();
            case SmallFiles.WS: case SmallFiles.NGP: case SmallFiles.LYNX: case SmallFiles.PCE: return Small.present();   // 3DECKER-NX: android/smalllib
            case SmallFiles.PS2: return Ps2.present();
            case SmallFiles.X360: return X360.present();
            case SmallFiles.SATURN: return Saturn.present();
            default: return true;
        }
    }

    private static java.lang.ref.WeakReference<AllGamesActivity> open = new java.lang.ref.WeakReference<>(null);

    /** 3DECKER-NX: a Switch 1 game's cover came after this page read them (HomeFront.coverLanded). Main thread */
    static void coverLanded(String titleId, Bitmap b) {
        AllGamesActivity a = open.get();
        if (a == null || a.gone) return;
        for (Item it : a.items) if (it.sw != null && it.sw.titleId.equalsIgnoreCase(titleId)) {
            it.picture = b;
            Tile t = a.tiles.get(it.key);
            if (t != null) t.show(it);
        }
    }

    private final Runnable searchRender = () -> render();   // the search box's render, 150 ms after its last change
    private void render() {
        // the chips: All, then each console that has a game
        chips.removeAllViews();
        chip(Lang.pick(this, "All", "Todos", "Todos"), null, items.size());   // a list that is not whole says so below (missing)
        int favs = 0;
        for (Item it : items) if (favorites.contains(it.key)) favs++;
        if (favs > 0) chip(Lang.pick(this, "★ Favorites", "★ Favoritos", "★ Favoritos"), FAVORITES, favs);
        for (String k : consoleOrder(this)) {
            int n = 0;
            for (Item it : items) if (it.console.equals(k)) n++;
            if (n > 0) chip(consoleLabel(k), k, n);
        }
        if (scannedOnce && filter != null) { boolean any = false; for (Item it : items) if (in(it)) any = true; if (!any && missing(filter) == null) filter = null; }   // 3DECKER-NX: not while its games are still looked for or its folder cannot be read
        folderBar();
        List<Item> shown = new ArrayList<>();
        for (Item it : items) if (in(it) && (query.isEmpty() || fold(it.name).contains(query))) shown.add(it);
        sortButton.setContentDescription(Lang.any(this, "Sort") + ": " + Lang.any(this, GameOrder.LABELS[recent(this) ? 0 : 1]));
        String lack = missing(filter);
        String words = lack != null && shown.isEmpty() && query.isEmpty() ? lack : items.isEmpty()
                ? !HiddenConsoles.of(this).isEmpty() ? Lang.any(this, "No games on the consoles you show. Turn others on in Consoles to show, below.")
                : (Sega.present() || Ps1.present() || Psp.present() || Dc.present() ? Lang.any(this, "No games yet. Switch games show once Home has listed them; GameCube, Wii, Wii U and 3DS games once their folder is added in each console; Game Boy, Nintendo DS, Nintendo 64, NES, Super Nintendo, Sega, PlayStation, PSP and Dreamcast games once their folder is added below.")
                        : Nes.present() || Snes.present() ? Lang.any(this, "No games yet. Switch games show once Home has listed them; GameCube, Wii, Wii U and 3DS games once their folder is added in each console; Game Boy, Nintendo DS, Nintendo 64, NES and Super Nintendo games once their folder is added below.")
                        : Nds.present() ? Lang.any(this, "No games yet. Switch games show once Home has listed them; GameCube, Wii, Wii U and 3DS games once their folder is added in each console; Game Boy and Nintendo DS games once their folder is added below.")
                        : Gba.present() ? Lang.any(this, "No games yet. Switch games show once Home has listed them; GameCube, Wii, Wii U and 3DS games once their folder is added in each console; Game Boy games once their folder is added below.")
                        : es() ? "Todavía no hay juegos. Los de Switch aparecen después de abrir Home; los de GameCube, Wii, Wii U y 3DS, después de agregar su carpeta en cada consola."
                        : "No games yet. Switch games show once Home has listed them; GameCube, Wii, Wii U and 3DS games once their folder is added in each console.")
                        + (Small.present() ? "\n" + Lang.format(this, "Also played here once their folder is added below: {}.", Small.words()) : "")
                : shown.isEmpty() ? (es() ? "Ningún juego con ese nombre" : "No game by that name")
                : shown.size() + Lang.pick(this, shown.size() == 1 ? " game" : " games", shown.size() == 1 ? " juego" : " juegos", shown.size() == 1 ? " jogo" : " jogos");
        summary.setText(lack == null || words.equals(lack) ? words : words + " · " + lack);
        // the grid: as many columns as fit, about 150 dp each
        grid.removeAllViews();
        tiles.clear();
        int widthDp = getResources().getConfiguration().screenWidthDp - 40;
        int cols = Math.max(2, Math.min(8, widthDp / 150));
        int gap = Ui.dp(this, 12);
        // 3DECKER-NX: the rows that fill the screen now, the others a few at a frame after (were all built in this call: hundreds of tiles at once)
        int gen = ++gridGen;
        int rows = (shown.size() + cols - 1) / cols;
        int scrolled = 0;   // the page's ScrollView (Ui.page): a render while scrolled down (a favorite, a chip) builds down to there, so the place stays
        for (android.view.ViewParent p = grid.getParent(); p != null; p = p.getParent()) if (p instanceof android.widget.ScrollView) { scrolled = ((View) p).getScrollY(); break; }
        int now = AllGamesGrid.firstRows(rows, getResources().getDisplayMetrics().heightPixels, scrolled, Ui.dp(this, Math.max(60, widthDp / cols)));
        for (int r = 0; r < now; r++) row(shown, r, cols, gap);
        if (now < rows) grid.postOnAnimation(new Runnable() {
            int next = now;
            @Override public void run() {
                if (gone || gen != gridGen) return;   // drawn again meanwhile (a key in the search, a chip): that render builds its own rows
                for (int end = Math.min(rows, next + AllGamesGrid.ROWS_PER_FRAME); next < end; next++) row(shown, next, cols, gap);
                if (next < rows) grid.postOnAnimation(this);
            }
        });
    }

    private int gridGen;   // render's count: a row still to build belongs to the last render only

    /** Row r of the grid: its tiles, and empty cells that keep the last row's tiles as wide as the others */
    private void row(List<Item> shown, int r, int cols, int gap) {
        LinearLayout row = new LinearLayout(this);
        row.setOrientation(LinearLayout.HORIZONTAL);
        LinearLayout.LayoutParams rl = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        if (r > 0) rl.topMargin = gap;
        grid.addView(row, rl);
        int from = r * cols, to = Math.min(shown.size(), from + cols);
        for (int i = from; i < to; i++) {
            Item it = shown.get(i);
            Tile t = new Tile(it);
            tiles.put(it.key, t);
            LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1);
            if (i > from) lp.setMarginStart(gap);
            row.addView(t.view, lp);
        }
        for (int k = to - from; k < cols; k++) {
            LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(0, 1, 1);
            lp.setMarginStart(gap);
            row.addView(new View(this), lp);
        }
    }

    private boolean in(Item it) { return filter == null || (FAVORITES.equals(filter) ? favorites.contains(it.key) : it.console.equals(filter)); }

    private void favorite(Item it, boolean on) {
        if (on) favorites.add(it.key); else favorites.remove(it.key);
        prefs(this).edit().putStringSet(FAVORITES, new HashSet<>(favorites)).apply();
        render();
    }

    /** A Switch 1 game's page, on Home's own screen (GamePageLink): a ready game's tiles, as from Home; else its Build area, which says what is missing */
    private void switchPage(Item it) { GamePagePort.open(this, it.sw.titleId, it.sw.ready ? null : dev.peanuts.ui.GameAreas.BUILD); }

    /** The page whatever Tap a game to play it says (the hold's Game page when the tap plays) */
    private void tapPage(Item it) {
        if (it.s2 != null) s2Page(this, it.s2);
        else page(it);
    }

    /** A Switch 2 game's page: Asterwake's Home shows the page of the game with this title ID and pack (its MainActivity.fromIntent, tdx_game_page) */
    static void s2Page(Activity a, S2Game g) {
        a.startActivity(new Intent(Intent.ACTION_MAIN).setClassName(a.getPackageName(), "dev.nxnative.android.s2.MainActivity").addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
                .putExtra("tdx_game_page", g.titleId).putExtra("tdx_game_page_dir", g.game));
    }

    /** A long press: Favorite, and the game's page or Play (whichever the tap does not) */
    private void menu(Item it) {
        if (it.wanted != null) { wanted(it); return; }   // 3DECKER-NX: a Not supported yet card has its own sheet (Request this game, Remove)
        boolean fav = favorites.contains(it.key);
        List<String> labels = new ArrayList<>();
        labels.add(fav ? (es() ? "Quitar de favoritos" : "Remove from favorites") : (es() ? "★ Agregar a favoritos" : "★ Add to favorites"));
        boolean plays = dev.peanuts.PeanutsPrefs.tapPlays(this);   // 3DECKER-NX: the hold offers what the tap does not (tap())
        if (plays) labels.add(es() ? "Página del juego" : "Game page");
        else labels.add(Lang.any(this, "Play"));
        boolean pin = ConsoleShortcuts.supported(this);   // 3DECKER-NX: a home-screen shortcut for any console's game (report #284)
        if (pin) labels.add("🏠 " + Lang.any(this, "Add to home screen"));
        new dev.peanuts.ui.Sheet(this).setTitle(it.name).setItems(labels.toArray(new String[0]), (d, w) -> {
            if (w == 0) favorite(it, !fav);
            else if (w == 2) addShortcut(it);
            else if (!plays) open(it);
            else if (it.sw != null) switchPage(it);
            else tapPage(it);
        }).setNegativeButton(es() ? "Cerrar" : "Close", null).show();
    }

    // ---- 3DECKER-NX: Settings › Help › A game fails or runs slow: this page picks the game ----

    static final int REPORT_PICK = 7311;   // after OtherEmuReport.PICK in MainActivity.onActivityResult
    static final String REPORT_TITLE = "tdx_report_title", REPORT_NAME = "tdx_report_name";
    private static final String REPORT = "tdx_report";

    static Intent reportPick(Activity a) { return new Intent(a, AllGamesActivity.class).putExtra(REPORT, true); }
    private boolean reporting() { return getIntent().getBooleanExtra(REPORT, false); }

    /** The report the game's own page has: a Switch game's by MainActivity (its build, driver and log), a Switch 2 game's on its page, another console's here */
    private void report(Item it) {
        if (it.sw != null) {
            setResult(RESULT_OK, new Intent().putExtra(REPORT_TITLE, it.sw.titleId).putExtra(REPORT_NAME, it.name));
            finish();
        } else if (it.s2 != null) {
            dev.peanuts.ui.Toasts.makeText(this, Lang.any(this, "Tap Report this game at the end of this page."), android.widget.Toast.LENGTH_LONG).show();
            tapPage(it);
        } else FeedbackFlow.otherConsole(this, OtherGames.consoleWord(it.console), it.name, OtherGames.core(it.console), it.other == null ? "" : it.other.path);
    }

    // ---- 3DECKER-NX: the games folders of the consoles the app itself plays ----

    private LinearLayout folderBar;   // over the grid: the chosen console's folders

    private static boolean ownFolders() { return Gba.present() || Nds.present() || N64.present() || Nes.present() || Snes.present() || Sega.present() || Ps1.present() || Psp.present() || Dc.present(); }

    /** The preferences key of a console's folders (OwnConsoles, Gba.folders); null for one whose emulator keeps them */
    private static String foldersKey(String console) {
        if (Small.of(console) != null) return Small.of(console).folders();
        return OtherGames.GBA.equals(console) ? Gba.FOLDERS : OtherGames.NDS.equals(console) ? Nds.FOLDERS : OtherGames.N64K.equals(console) ? N64.FOLDERS
                : OtherGames.NES.equals(console) ? Nes.FOLDERS : OtherGames.SNES.equals(console) ? Snes.FOLDERS : OtherGames.SEGA.equals(console) ? Sega.FOLDERS
                : OtherGames.PS1.equals(console) ? Ps1.FOLDERS : OtherGames.PSP.equals(console) ? Psp.FOLDERS : OtherGames.DC.equals(console) ? Dc.FOLDERS : null;
    }

    /** With one such console chosen: its folders and games in a row over the grid, a tap away (report #468); nothing under All */
    private void folderBar() {
        boolean focused = folderBar.getFocusedChild() != null;   // drawn again after a folder change: the controller stays on it
        folderBar.removeAllViews();
        String k = filter;
        if (!folders(k) || reporting()) return;
        int f = Gba.folders(this, foldersKey(k)).size(), g = 0;
        for (Item it : items) if (it.console.equals(k)) g++;
        String line = Lang.pick(this, f + (f == 1 ? " folder, " : " folders, ") + g + (g == 1 ? " game" : " games") + ". Add or remove",
                f + (f == 1 ? " carpeta, " : " carpetas, ") + g + (g == 1 ? " juego" : " juegos") + ". Agregar o quitar",
                f + (f == 1 ? " pasta, " : " pastas, ") + g + (g == 1 ? " jogo" : " jogos") + ". Adicionar ou remover");
        LinearLayout card = Ui.add(folderBar, Ui.card(this), 12);
        View row = new Ui.Setting(this, "📁", Lang.format(this, "Folders of {}", consoleLabel(k)), v -> emulatorSettings(k)).note(line).chevron(this).view;
        card.addView(row);
        if (focused) row.requestFocus();
    }

    /** Every console's folders in one window: a tap opens that console's own sheet */
    private void allFolders() {
        LinearLayout box = new LinearLayout(this);
        box.setOrientation(LinearLayout.VERTICAL);
        android.app.Dialog[] shown = new android.app.Dialog[1];
        folderRow(box, Gba.present(), OtherGames.GBA, "Game Boy games folders", "Game Boy, Game Boy Color and Game Boy Advance games (.gb, .gbc, .gba, or one in a .zip) in these folders show here.", shown);
        folderRow(box, Nds.present(), OtherGames.NDS, "Nintendo DS games folders", "Nintendo DS games (.nds, or one in a .zip) in these folders show here.", shown);
        folderRow(box, N64.present(), OtherGames.N64K, "Nintendo 64 games folders", "Nintendo 64 games (.z64, .n64, .v64) in these folders show here. A test version: it needs Vulkan 1.1.", shown);
        folderRow(box, Nes.present(), OtherGames.NES, "NES games folders", "NES games (.nes, .unf, .unif, or one in a .zip) in these folders show here.", shown);
        folderRow(box, Snes.present(), OtherGames.SNES, "Super Nintendo games folders", "Super Nintendo games (.sfc, .smc, .swc, .fig, or one in a .zip) in these folders show here.", shown);
        folderRow(box, Sega.present(), OtherGames.SEGA, "Sega games folders", "Genesis / Mega Drive (.md, .gen, .smd, .bin), Master System (.sms), Game Gear (.gg), Sega CD (.cue, .chd, .iso, .m3u) and 32X (.32x) games in these folders show here.", shown);
        folderRow(box, Ps1.present(), OtherGames.PS1, "PlayStation games folders", "PlayStation games (.cue with its .bin, .chd, .pbp, .iso, .m3u) in these folders show here.", shown);
        folderRow(box, Psp.present(), OtherGames.PSP, "PSP games folders", "PSP games (.iso, .cso, .chd, .pbp) in these folders show here.", shown);
        folderRow(box, Dc.present(), OtherGames.DC, "Dreamcast games folders", "Dreamcast games (.gdi or .cue with their tracks, .chd, .cdi, .m3u) in these folders show here.", shown);
        for (Small.Console s : Small.all()) box.addView(new Ui.Setting(this, "🎮", Lang.format(this, "{} games folders", s.word), v -> {
            if (shown[0] != null) shown[0].dismiss();
            emulatorSettings(s.key);
        }).note(s.note(this)).chevron(this).view);
        android.widget.ScrollView sv = new android.widget.ScrollView(this);
        sv.addView(box);
        shown[0] = new dev.peanuts.ui.Sheet(this).setTitle(Lang.any(this, "Games folders")).setView(sv).setNegativeButton(Lang.any(this, "Close"), null).show();
    }

    private void folderRow(LinearLayout box, boolean present, String console, String title, String note, android.app.Dialog[] shown) {
        if (!present) return;
        box.addView(new Ui.Setting(this, "🎮", Lang.any(this, title), v -> {
            if (shown[0] != null) shown[0].dismiss();
            emulatorSettings(console);
        }).note(Lang.any(this, note)).chevron(this).view);
    }

    /** Whether the app itself keeps this console's folders (the others' are in their emulators' settings) */
    static boolean folders(String console) { return OtherGames.GBA.equals(console) || OtherGames.NDS.equals(console) || OtherGames.N64K.equals(console)
            || OtherGames.NES.equals(console) || OtherGames.SNES.equals(console) || OtherGames.SEGA.equals(console) || OtherGames.PS1.equals(console) || OtherGames.PSP.equals(console) || OtherGames.DC.equals(console) || Small.of(console) != null; }

    /** count: its games */
    private void chip(String label, String key, int count) {
        boolean on = filter == null ? key == null : filter.equals(key);
        TextView c = Ui.text(this, label + "  " + count, 14, on ? R.color.bn_on_banana : R.color.bn_text, on ? 700 : 500);
        c.setPadding(Ui.dp(this, 14), Ui.dp(this, 8), Ui.dp(this, 14), Ui.dp(this, 8));
        c.setBackground(Ui.round(Ui.col(this, on ? R.color.bn_banana : R.color.bn_tint), Ui.dp(this, 999), 0, 0));
        c.setOnClickListener(v -> { filter = key; render(); });
        if (folders(key)) c.setOnLongClickListener(v -> { emulatorSettings(key); return true; });
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        if (chips.getChildCount() > 0) lp.setMarginStart(Ui.dp(this, 8));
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
            dev.peanuts.ui.Rtl.margins(bl, Ui.dp(AllGamesActivity.this, 8), Ui.dp(AllGamesActivity.this, 8), 0, 0);
            box.addView(badge, bl);
            badge.setTag("badge");
            if (favorites.contains(it.key)) {
                TextView star = Ui.text(AllGamesActivity.this, "★", 16, R.color.bn_banana, 800);
                star.setPadding(Ui.dp(AllGamesActivity.this, 8), Ui.dp(AllGamesActivity.this, 1), Ui.dp(AllGamesActivity.this, 8), Ui.dp(AllGamesActivity.this, 1));
                star.setBackground(Ui.round((Ui.col(AllGamesActivity.this, R.color.bn_bg) & 0x00FFFFFF) | 0xDD000000, Ui.dp(AllGamesActivity.this, 999), 0, 0));
                FrameLayout.LayoutParams fl = new FrameLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT, Gravity.TOP | Gravity.END);
                dev.peanuts.ui.Rtl.margins(fl, 0, Ui.dp(AllGamesActivity.this, 8), Ui.dp(AllGamesActivity.this, 8), 0);
                box.addView(star, fl);
            }
            view.addView(box, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));
            name = Ui.text(AllGamesActivity.this, it.name, 14, R.color.bn_text, 600);
            name.setMaxLines(2);
            name.setEllipsize(TextUtils.TruncateAt.END);
            LinearLayout.LayoutParams nl = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
            nl.topMargin = Ui.dp(AllGamesActivity.this, 6);
            view.addView(name, nl);
            if (it.wanted != null && !it.supportedNow) box.setAlpha(0.45f);   // 3DECKER-NX: greyed: not supported yet
            String line = it.wanted != null ? Lang.any(AllGamesActivity.this, it.supportedNow ? "Supported now: add it" : "Not supported yet")
                    : it.sw != null && !it.sw.ready ? Lang.any(AllGamesActivity.this, "Not prepared yet")
                    : it.ms > 0 ? Lang.any(AllGamesActivity.this, dev.peanuts.launch.PlayLedger.text(it.ms)) : null;
            if (line != null) view.addView(Ui.small(AllGamesActivity.this, line));
            view.setContentDescription(it.name + ", " + it.kind);
            view.setOnClickListener(v -> tap(it));
            if (!reporting()) view.setOnLongClickListener(v -> { menu(it); return true; });
            if (consoleActions != null) view.setAccessibilityDelegate(consoleActions);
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

    /** 3DECKER-NX: a tap opens the game's page (Switch 1: GamePage; Switch 2: its own page; the other consoles: page(it)); with Tap a game to play it on
     *  (PeanutsPrefs.tapPlays) it plays, as before */
    private void tap(Item it) {
        if (it.wanted != null) { wanted(it); return; }
        if (reporting()) { report(it); return; }
        if (dev.peanuts.PeanutsPrefs.tapPlays(this)) { open(it); return; }
        if (it.sw != null) { switchPage(it); return; }
        tapPage(it);
    }

    /** 3DECKER-NX: a GameCube, Wii, Wii U or 3DS game's page (they have none of their own outside their emulator's list): its cover, console, play time, Play,
     *  Favorite, the emulator's settings and Report this game */
    private void page(Item it) {
        LinearLayout box = new LinearLayout(this);
        box.setOrientation(LinearLayout.VERTICAL);
        int pad = Ui.dp(this, 4);
        box.setPadding(pad, pad, pad, pad);
        if (it.picture != null) {
            ImageView cover = new ImageView(this);
            cover.setImageBitmap(it.picture);
            cover.setAdjustViewBounds(true);
            cover.setScaleType(ImageView.ScaleType.FIT_CENTER);
            LinearLayout.LayoutParams cl = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, Ui.dp(this, 180));
            box.addView(cover, cl);
        }
        TextView kind = Ui.text(this, OtherGames.consoleWord(it.console), 14, R.color.bn_text_2, 600);
        LinearLayout.LayoutParams kl = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        kl.topMargin = Ui.dp(this, 10);
        box.addView(kind, kl);
        String played = it.ms > 0 ? Lang.any(this, dev.peanuts.launch.PlayLedger.text(it.ms)) + (it.last > 0 ? " · " + Lang.any(this, "last played") + " " + Lang.date(this, it.last) : "")
                : Lang.any(this, "Not played yet");
        box.addView(Ui.small(this, played));
        Dialog[] shown = new Dialog[1];
        Button play = Ui.button(this, Lang.any(this, "Play"), Ui.Kind.PRIMARY, v -> { if (shown[0] != null) shown[0].dismiss(); open(it); });
        LinearLayout.LayoutParams pl = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        pl.topMargin = Ui.dp(this, 14);
        box.addView(play, pl);
        boolean fav = favorites.contains(it.key);
        Button star = Ui.button(this, Lang.any(this, fav ? "Remove from favorites" : "★ Add to favorites"), Ui.Kind.TONAL, v -> { if (shown[0] != null) shown[0].dismiss(); favorite(it, !fav); });
        LinearLayout.LayoutParams sl = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        sl.topMargin = Ui.dp(this, 8);
        box.addView(star, sl);
        if (ConsoleShortcuts.supported(this)) {   // 3DECKER-NX: report #284
            Button home = Ui.button(this, Lang.any(this, "Add to home screen"), Ui.Kind.TONAL, v -> { if (shown[0] != null) shown[0].dismiss(); addShortcut(it); });
            LinearLayout.LayoutParams hl = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
            hl.topMargin = Ui.dp(this, 8);
            box.addView(home, hl);
        }
        if (ShortcutKeys.otherKey(it.console, it.other.path) != null) {   // 3DECKER-NX: issue #123
            Button cover = Ui.button(this, Lang.any(this, "Choose a cover"), Ui.Kind.TONAL, v -> { if (shown[0] != null) shown[0].dismiss(); chooseCover(it); });
            LinearLayout.LayoutParams vl = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
            vl.topMargin = Ui.dp(this, 8);
            box.addView(cover, vl);
        }
        if (RetroRestore.has(this, it.other)) {   // 3DECKER-NX: Game Boy, Nintendo DS and Nintendo 64: the copies their screens keep (RetroSave)
            Button back = Ui.button(this, Lang.any(this, "Restore an earlier save"), Ui.Kind.TONAL, v -> { if (shown[0] != null) shown[0].dismiss(); RetroRestore.open(this, it.other); });
            LinearLayout.LayoutParams bl = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
            bl.topMargin = Ui.dp(this, 8);
            box.addView(back, bl);
        }
        View tex = TexPackUi.part(this, it.other, PICK_TEX, () -> { if (shown[0] != null) shown[0].dismiss(); });   // 3DECKER-NX: PSP, Dreamcast, GameCube and Wii
        if (tex != null) {
            LinearLayout.LayoutParams tl = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
            tl.topMargin = Ui.dp(this, 8);
            box.addView(tex, tl);
        }
        Button set = Ui.button(this, Lang.any(this, "Emulator settings"), Ui.Kind.TONAL, v -> { if (shown[0] != null) shown[0].dismiss(); emulatorSettings(it.console); });
        LinearLayout.LayoutParams el = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        el.topMargin = Ui.dp(this, 8);
        box.addView(set, el);
        // 3DECKER-NX: Report this game, as a Switch game's page has it (FeedbackFlow.otherConsole: the console and its emulator, this phone, no file names)
        Button report = Ui.button(this, Lang.any(this, "Report this game"), Ui.Kind.TONAL, v -> { if (shown[0] != null) shown[0].dismiss();
            FeedbackFlow.otherConsole(this, OtherGames.consoleWord(it.console), it.name, OtherGames.core(it.console), it.other == null ? "" : it.other.path); });
        LinearLayout.LayoutParams rl = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        rl.topMargin = Ui.dp(this, 8);
        box.addView(report, rl);
        android.widget.ScrollView sv = new android.widget.ScrollView(this);
        sv.addView(box);
        shown[0] = new dev.peanuts.ui.Sheet(this).setTitle(it.name).setView(sv).setNegativeButton(Lang.any(this, "Close"), null).show();
    }

    // ---- 3DECKER-NX: the player's own cover for another console's game (OwnCover, issue #123) ----

    private static final String COVER_FOR = "cover_for";   // prefs: whose cover the picker is open for (Android may make the app anew meanwhile)

    /** A picture from the phone; with one chosen before, also the way back to the usual cover */
    private void chooseCover(Item it) {
        java.io.File own = OwnCover.file(getFilesDir(), ShortcutKeys.otherKey(it.console, it.other.path));
        if (own == null) return;
        if (!own.isFile()) { pickCover(it); return; }
        new dev.peanuts.ui.Sheet(this).setTitle(it.name).setItems(new String[] {Lang.any(this, "Choose a picture…"), Lang.any(this, "Use the usual cover")}, (d, w) -> {
            if (w == 0) { pickCover(it); return; }
            new Thread(() -> {
                boolean gone = own.delete();
                if (!gone) android.util.Log.w("nxnative", "own cover of a " + it.console + " game not deleted");
                coverNow(it.other);
            }, "all-games-cover").start();
        }).setNegativeButton(Lang.any(this, "Close"), null).show();
    }

    private void pickCover(Item it) {
        prefs(this).edit().putString(COVER_FOR, ShortcutKeys.encode(new ShortcutKeys.Record(it.console, it.other.path, it.name, it.other.file, it.other.sub, it.other.azahar))).apply();
        try { startActivityForResult(new Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("image/*"), PICK_COVER); }
        catch (android.content.ActivityNotFoundException e) { dev.peanuts.ui.Toasts.makeText(this, Lang.any(this, "No app on this device can pick a picture."), android.widget.Toast.LENGTH_LONG).show(); }
    }

    private void coverPicked(android.net.Uri picture) {
        ShortcutKeys.Record r = ShortcutKeys.decode(prefs(this).getString(COVER_FOR, null));
        prefs(this).edit().remove(COVER_FOR).apply();
        if (picture == null || r == null) return;
        OtherGames.Game g = ConsoleShortcuts.game(r);
        new Thread(() -> {
            try (java.io.InputStream in = getContentResolver().openInputStream(picture)) {
                if (in == null) throw new java.io.IOException("no stream");
                GameArt.keepOwn(getApplicationContext(), ShortcutKeys.otherKey(g.console, g.path), in);
            } catch (java.io.IOException | RuntimeException e) {
                android.util.Log.w("nxnative", "own cover: " + e);
                runOnUiThread(() -> dev.peanuts.ui.Toasts.makeText(this, Lang.any(this, "That file is not a picture this phone can read."), android.widget.Toast.LENGTH_LONG).show());
                return;
            }
            coverNow(g);
        }, "all-games-cover").start();
    }

    /** The game's cover read again and shown wherever it is: here, on Home and on its home-screen icon. Off the main thread */
    private void coverNow(OtherGames.Game g) {
        android.content.Context c = getApplicationContext();
        Bitmap b;
        try { b = GameArt.picture(c, g, GameArt.facts(c, g), tilePx); } catch (RuntimeException e) { b = null; }
        Bitmap now = b;
        ConsoleShortcuts.coverChanged(c, g, now);
        runOnUiThread(() -> {
            HomeFront.coverChanged(g, now);
            String key = g.console + ":" + g.path;
            for (Item it : items) if (it.key.equals(key)) { it.picture = now; Tile t = tiles.get(key); if (now == null) render(); else if (t != null) t.show(it); break; }   // none: its letter again
        });
    }

    /** The emulator's own settings: Dolphin's and Azahar's settings screens; Cemu's list, where its settings are */
    private void emulatorSettings(String console) {
        if (Small.of(console) != null) Small.of(console).foldersSheet(this, this::scan);
        else if (OtherGames.GBA.equals(console)) Gba.foldersSheet(this, PICK_GBA, this::scan);   // 3DECKER-NX: the app's own screen: its folders are its settings
        else if (OtherGames.NDS.equals(console)) Nds.foldersSheet(this, PICK_NDS, this::scan);
        else if (OtherGames.N64K.equals(console)) N64.foldersSheet(this, PICK_N64, this::scan);
        else if (OtherGames.NES.equals(console)) Nes.foldersSheet(this, PICK_NES, this::scan);
        else if (OtherGames.SNES.equals(console)) Snes.foldersSheet(this, PICK_SNES, this::scan);
        else if (OtherGames.SEGA.equals(console)) Sega.foldersSheet(this, PICK_SEGA, this::scan);
        else if (OtherGames.PS1.equals(console)) Ps1.foldersSheet(this, PICK_PS1, this::scan);
        else if (OtherGames.PSP.equals(console)) Psp.foldersSheet(this, PICK_PSP, this::scan);
        else if (OtherGames.DC.equals(console)) Dc.foldersSheet(this, PICK_DC, this::scan);
        else if (OtherGames.GC.equals(console)) { if (!Gc.openSettings(this)) Gc.open(this); }
        else if (OtherGames.N3DS.equals(console)) { if (!N3ds.openSettings(this)) N3ds.open(this); }
        else WiiU.open(this);
    }

    /** A Switch game as a home-screen shortcut starts it (FrontendLaunch); one not built yet opens its page; any other in its emulator */
    private void open(Item it) {
        if (it.sw != null) {
            if (!it.sw.ready) { switchPage(it); return; }
            startActivity(new Intent(Intent.ACTION_MAIN).setClassName(getPackageName(), "dev.nxnative.android.FrontendLaunch").putExtra("title_id", it.sw.titleId).putExtra(GamePageLink.OWN, true));
            return;
        }
        if (it.s2 != null) {   // as Asterwake's own shortcuts: its FrontendLaunch finds the game on its Home by title ID
            if (UpdateRestoreUi.holds(this, ShortcutKeys.SWITCH2, it.s2.titleId) != null) return;   // 3DECKER-NX: its save may be half restored
            startActivity(it.s2.start(this));
            return;
        }
        OtherGames.start(this, it.other);
    }

    /** 3DECKER-NX: a Not supported yet card's sheet (GameRequestUi): Request this game and Remove; once its profile is here, Add it now (its file through Add game) */
    private void wanted(Item it) {
        GameRequest.Entry w = it.wanted;
        Runnable add = w.file.isEmpty() ? null : () -> {
            boolean doc = w.file.startsWith("content:");
            switchFile(doc ? null : w.file, doc ? android.net.Uri.parse(w.file) : null, w.name);
        };
        GameRequestUi.sheet(this, w, true, add, this::scan, null);
    }

    static void open(Activity a) { a.startActivity(new Intent(a, AllGamesActivity.class)); }

    private static final String QUERY = "tdx_query";

    /** 3DECKER-NX: the console and the search it shows, for the way back from a Switch 1 game's page (GamePageLink) */
    String[] place() { return new String[] {filter, query}; }

    /** This page again, where it was (place) */
    static void again(Activity a, String[] place) {
        Intent i = new Intent(a, AllGamesActivity.class);
        if (place.length > 0 && place[0] != null) i.putExtra(CONSOLE, place[0]);
        if (place.length > 1 && place[1] != null && !place[1].isEmpty()) i.putExtra(QUERY, place[1]);
        a.startActivity(i);
    }

    /** 3DECKER-NX: the page showing one console's games (Home's Game Boy button) */
    private static final String OPEN_FOLDERS = "tdx_folders";

    /** 3DECKER-NX: the console's games with its folders sheet open (Home's Consoles sheet, Games folders) */
    static void openFolders(Activity a, String console) { a.startActivity(new Intent(a, AllGamesActivity.class).putExtra(CONSOLE, console).putExtra(OPEN_FOLDERS, true)); }

    /** The consoles whose folders sheet opens by itself while they have no folder (onCreate) */
    private boolean emptyConsole(String k) { return OtherGames.GBA.equals(k) && OwnConsoles.none(this, Gba.FOLDERS) || OtherGames.NDS.equals(k) && OwnConsoles.none(this, Nds.FOLDERS)
            || OtherGames.NES.equals(k) && OwnConsoles.none(this, Nes.FOLDERS) || OtherGames.SNES.equals(k) && OwnConsoles.none(this, Snes.FOLDERS)
            || OtherGames.SEGA.equals(k) && OwnConsoles.none(this, Sega.FOLDERS) || OtherGames.PS1.equals(k) && OwnConsoles.none(this, Ps1.FOLDERS)
            || OtherGames.PSP.equals(k) && OwnConsoles.none(this, Psp.FOLDERS) || OtherGames.DC.equals(k) && OwnConsoles.none(this, Dc.FOLDERS)
            || Small.of(k) != null && OwnConsoles.none(this, Small.of(k).folders()); }

    private static final String MENU = "tdx_menu", PAGE = "tdx_page";

    /** The console's games with one game's long-press menu open (HomeFront) */
    static void openMenu(Activity a, String console, String key) { a.startActivity(new Intent(a, AllGamesActivity.class).putExtra(CONSOLE, console).putExtra(MENU, key)); }

    /** The console's games with one game's page open: a console whose games have no page of their own outside this screen (HomeFront's tap) */
    static void openPage(Activity a, String console, String key) { a.startActivity(new Intent(a, AllGamesActivity.class).putExtra(CONSOLE, console).putExtra(PAGE, key)); }

    static void openConsole(Activity a, String console) { a.startActivity(new Intent(a, AllGamesActivity.class).putExtra(CONSOLE, console)); }

    // ---- 3DECKER-NX: swipe between consoles ----

    private HorizontalScrollView chipsScroll;
    private float downX, downY;
    private boolean swiping, decided, blocked;

    private static final int ACTION_NEXT = R.id.all_games_next_console, ACTION_PREVIOUS = R.id.all_games_previous_console;

    /** The app's Motion is Reduced, or the phone's animations are off: no slide, the page changes at once */
    private boolean still() { return dev.peanuts.PeanutsPrefs.motionReduced(this) || !android.animation.ValueAnimator.areAnimatorsEnabled(); }

    private List<String> stops() {
        Set<String> with = new HashSet<>();
        for (Item it : items) with.add(it.console);
        boolean favs = false;
        for (Item it : items) if (favorites.contains(it.key)) { favs = true; break; }
        return ConsoleSwipe.stops(consoleOrder(this), with, favs);
    }

    private String stopLabel(String k) {
        return k == null ? Lang.pick(this, "All", "Todos", "Todos") : FAVORITES.equals(k) ? Lang.pick(this, "★ Favorites", "★ Favoritos", "★ Favoritos") : consoleLabel(k);
    }

    /** One step to the next console (+1) or the one before (-1); false when there is none that way */
    private boolean step(int dir) {
        List<String> st = stops();
        int j = ConsoleSwipe.next(st, filter, dir);
        if (j < 0) return false;
        filter = st.get(j);
        int w = Math.max(1, grid.getWidth()) * dev.peanuts.ui.Rtl.sign(this);   // from the right the next console comes in at the left
        if (still()) {
            grid.setTranslationX(0);
            grid.setAlpha(1);
            render();
        } else {
            grid.animate().cancel();
            grid.animate().translationX(-dir * w * 0.25f).alpha(0f).setDuration(110).withEndAction(() -> {
                render();
                grid.setTranslationX(dir * w * 0.25f);
                grid.animate().translationX(0).alpha(1f).setDuration(160).start();
            }).start();
        }
        scrollChipIntoView(filter);
        grid.announceForAccessibility(stopLabel(filter));
        return true;
    }

    private void scrollChipIntoView(String key) {
        if (chipsScroll == null) return;
        int i = stops().indexOf(key);
        if (i >= 0 && i < chips.getChildCount()) {
            View c = chips.getChildAt(i);
            chipsScroll.post(() -> chipsScroll.smoothScrollTo(dev.peanuts.ui.Rtl.scrollTo(chipsScroll, c, Ui.dp(this, 24)), 0));
        }
    }

    private View.AccessibilityDelegate consoleActions;

    /** TalkBack's own swipes move between items, so the grid and each game in it also offer Next console and Previous console in TalkBack's actions menu */
    private void swipeActions() {
        consoleActions = new View.AccessibilityDelegate() {
            @Override public void onInitializeAccessibilityNodeInfo(View host, AccessibilityNodeInfo info) {
                super.onInitializeAccessibilityNodeInfo(host, info);
                info.addAction(new AccessibilityNodeInfo.AccessibilityAction(ACTION_NEXT, Lang.any(AllGamesActivity.this, "Next console")));
                info.addAction(new AccessibilityNodeInfo.AccessibilityAction(ACTION_PREVIOUS, Lang.any(AllGamesActivity.this, "Previous console")));
            }
            @Override public boolean performAccessibilityAction(View host, int action, Bundle args) {
                if (action == ACTION_NEXT) return step(1);
                if (action == ACTION_PREVIOUS) return step(-1);
                return super.performAccessibilityAction(host, action, args);
            }
        };
        grid.setAccessibilityDelegate(consoleActions);
    }

    private static boolean inside(View v, MotionEvent e) {
        if (v == null || !v.isShown()) return false;
        int[] at = new int[2];
        v.getLocationOnScreen(at);
        float x = e.getRawX(), y = e.getRawY();
        return x >= at[0] && x < at[0] + v.getWidth() && y >= at[1] && y < at[1] + v.getHeight();
    }

    /**
     * A sideways swipe anywhere on the page but the chips' row and the search box (they scroll or select sideways themselves): once the finger has moved past
     * the touch slop mostly sideways (twice as far as up or down) the page takes the gesture, cancels the tap or the scroll under it, and the grid follows
     * the finger; let go past 72 dp (or flung) moves one console. A mostly vertical move is left to the page's scroll, as before
     */
    @Override public boolean dispatchTouchEvent(MotionEvent e) {
        int slop = ViewConfiguration.get(this).getScaledTouchSlop();
        switch (e.getActionMasked()) {
            case MotionEvent.ACTION_DOWN:
                downX = e.getRawX(); downY = e.getRawY();
                swiping = false; decided = false;
                blocked = grid == null || inside(chipsScroll, e) || (getCurrentFocus() instanceof EditText && inside(getCurrentFocus(), e));
                break;
            case MotionEvent.ACTION_POINTER_DOWN:
                if (!swiping) blocked = true;
                break;
            case MotionEvent.ACTION_MOVE:
                if (!decided && !blocked) {
                    float dx = e.getRawX() - downX, dy = e.getRawY() - downY;
                    if (Math.abs(dx) > slop * 2 || Math.abs(dy) > slop * 2) {
                        decided = true;
                        if (Math.abs(dx) > 2 * Math.abs(dy)) {
                            swiping = true;
                            MotionEvent cancel = MotionEvent.obtain(e);
                            cancel.setAction(MotionEvent.ACTION_CANCEL);
                            super.dispatchTouchEvent(cancel);
                            cancel.recycle();
                        }
                    }
                }
                if (swiping) {
                    if (!still()) grid.setTranslationX((e.getRawX() - downX) * 0.4f);
                    return true;
                }
                break;
            case MotionEvent.ACTION_UP:
            case MotionEvent.ACTION_CANCEL:
                if (swiping) {
                    swiping = false;
                    float dx = e.getRawX() - downX;
                    boolean moved = e.getActionMasked() == MotionEvent.ACTION_UP && Math.abs(dx) > Ui.dp(this, 72) && step((dx < 0 ? 1 : -1) * dev.peanuts.ui.Rtl.sign(this));
                    if (!moved) grid.animate().translationX(0).alpha(1f).setDuration(still() ? 0 : 150).start();
                    return true;
                }
                break;
            default:
                break;
        }
        return super.dispatchTouchEvent(e);
    }

    /** Console order: the consoles this APK has, each with Up and Down; kept at once */
    private void orderSheet() {
        List<String> all = consoleOrder(this);
        List<String> mine = new ArrayList<>();
        for (String k : all) if (has(k)) mine.add(k);
        LinearLayout box = new LinearLayout(this);
        box.setOrientation(LinearLayout.VERTICAL);
        Runnable[] fill = new Runnable[1];
        fill[0] = () -> {
            box.removeAllViews();
            for (int i = 0; i < mine.size(); i++) {
                int at = i;
                LinearLayout row = new LinearLayout(this);
                row.setOrientation(LinearLayout.HORIZONTAL);
                row.setGravity(Gravity.CENTER_VERTICAL);
                TextView t = Ui.text(this, (i + 1) + ".  " + consoleLabel(mine.get(i)), 16, R.color.bn_text, 600);
                row.addView(t, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1));
                for (int dir : new int[] {-1, 1}) {
                    TextView b = Ui.text(this, dir < 0 ? "▲" : "▼", 18, R.color.bn_text, 700);
                    b.setPadding(Ui.dp(this, 14), Ui.dp(this, 8), Ui.dp(this, 14), Ui.dp(this, 8));
                    boolean can = dir < 0 ? at > 0 : at < mine.size() - 1;
                    b.setAlpha(can ? 1f : 0.25f);
                    b.setEnabled(can);
                    b.setContentDescription(Lang.format(this, dir < 0 ? "Move {} up" : "Move {} down", consoleLabel(mine.get(at))));
                    b.setOnClickListener(v -> {
                        List<String> keep = ConsoleSwipe.moved(mine, all, at, dir);   // consoles this APK lacks keep their place after the others
                        Collections.swap(mine, at, at + dir);
                        consoleOrder(this, keep);
                        fill[0].run();
                        box.announceForAccessibility(Lang.format(this, "{} is number {}", consoleLabel(mine.get(at + dir)), at + dir + 1));
                        render();
                    });
                    row.addView(b);
                }
                box.addView(row);
            }
        };
        fill[0].run();
        new dev.peanuts.ui.Sheet(this).setTitle(Lang.any(this, "Console order")).setView(box)
                .setNeutralButton(Lang.any(this, "Default"), (d, w) -> { consoleOrder(this, java.util.Arrays.asList(ConsoleSwipe.DEFAULT_ORDER)); render(); })
                .setPositiveButton(Lang.any(this, "Done"), null).show();
    }

    private static final String ADD = "tdx_add_game";

    /** 3DECKER-NX: the page with Add game's picker open at once (Home's Consoles sheet, All consoles › Add games) */
    static void openAdd(Activity a) { a.startActivity(new Intent(a, AllGamesActivity.class).putExtra(ADD, true)); }
}
