package dev.nxnative.android;

import android.animation.ValueAnimator;
import android.content.Context;
import android.graphics.Bitmap;
import android.graphics.drawable.Drawable;
import android.graphics.drawable.GradientDrawable;
import android.text.TextUtils;
import android.util.LruCache;
import android.view.Gravity;
import android.view.HapticFeedbackConstants;
import android.view.KeyEvent;
import android.view.View;
import android.view.ViewGroup;
import android.widget.FrameLayout;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;

import dev.peanuts.ui.Lang;
import dev.peanuts.ui.Library;
import dev.peanuts.ui.SwitchGamesPort;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;

/**
 * 3DECKER-NX: Home's front: the game played last on any console with its cover, a carousel of the consoles (a column at the left on a wide screen), and under it
 * the games of the console in the middle. Switch 1's are Home's own library as it always was (Library, in MainActivity's gameBox); the others' are a grid of
 * covers read on a thread, as All consoles reads them (AllGamesActivity). It is part of Home and not a page over it, so Home's windows (updates, answers to
 * reports, First steps, the tour) still have their place. The consoles without games go last. It opens on the console shown last; L and R step through them.
 * Settings › App › All consoles on Home turns it off: Home is then as before, with its Consoles button.
 */
public final class HomeFront {
    private static final String ON = "home_front", LAST = "home_front_console", COUNTS = "home_front_counts";
    static final String ALL = "all";
    private static final int GRID_MAX = 30, INK = 0xFF0E1420;
    private static final int RAIL_DP = 216;

    /** One game of another console */
    private static final class Entry {
        final String console, key, name, kind;
        final AllGamesActivity.S2Game s2;
        final OtherGames.Game other;
        final String switchId;
        final boolean ready;   // a Switch 1 game: built, so its page opens on its tiles
        long last;
        Entry(AllGamesActivity.S2Game g) { console = AllGamesActivity.SWITCH2; key = "s2:" + g.titleId + "|" + g.pack; name = g.name; kind = "Switch 2"; s2 = g; other = null; switchId = null; ready = true; last = g.used; }
        Entry(OtherGames.Game g) { console = g.console; key = g.console + ":" + g.path; name = g.name; kind = AllGamesActivity.consoleLabel(g.console); s2 = null; other = g; switchId = null; ready = true; }
        Entry(SwitchGamesPort.Entry e, long last) { console = AllGamesActivity.SWITCH; key = "s:" + e.titleId; name = e.name; kind = "Switch 1"; s2 = null; other = null; switchId = e.titleId; ready = e.ready; this.last = last; }
    }

    // what was read last, kept while the app lives: Home is built again at every rotation and every return from Settings
    private static List<Entry> games;
    private static Set<String> unread = new HashSet<>();
    private static boolean reading, readAgain;   // 3DECKER-NX: readAgain
    private static boolean failed;   // 3DECKER-NX: the first read did not work: Continue goes by Switch 1's library
    private static String wanted;    // 3DECKER-NX: the game Continue showed before it was read, tapped: it starts once it is
    private static long wantedAt;
    private static final long WANTED_MS = 15_000;
    private static final LruCache<String, Bitmap> PICTURES = new LruCache<String, Bitmap>(40 << 20) {
        @Override protected int sizeOf(String k, Bitmap b) { return b.getByteCount(); }
    };
    private static HomeFront current;

    private final MainActivity a;
    private final FrameLayout frame;
    private final View switchGames;   // Home's library
    private final boolean rail;
    private final LinearLayout hero, grid, words;
    private final HistoryCard.Flow actions;
    private final TextView title, about;
    private final Map<String, View> cards = new HashMap<>();
    private final Map<String, ImageView[]> covers = new HashMap<>();   // the grid's pictures that wait: back, front
    private List<String> order;
    private String chosen;
    private ConsolesSheet.Strip strip;
    private LinearLayout column;
    private GradientDrawable glow;
    private ValueAnimator glowing;
    private int glowColor;
    private View.OnLayoutChangeListener fitted;
    private String heroKey = "";
    private boolean recent;   // the order All was drawn in

    // ---- On or off ----

    /** This app has Switch 1 (Pieces) */
    public static boolean switch1() { return Pieces.switch1(); }
    static boolean on(Context c) { return Prefs.of(c).getBoolean(ON, true); }
    static void on(Context c, boolean yes) { Prefs.of(c).edit().putBoolean(ON, yes).apply(); }

    /** Whether Home has it: turned on, and this app has a console beside Switch 1; always without Switch 1, whose library Home is otherwise (Pieces) */
    public static boolean shows(Context c) {
        List<String> here = HiddenConsoles.present(c);
        return here.contains(AllGamesActivity.SWITCH) ? on(c) && here.size() > 1 : !here.isEmpty();
    }
    static boolean wide(Context c) { return c.getResources().getConfiguration().screenWidthDp >= 600; }
    /** What the consoles' column takes of the screen's width, in dp */
    public static int railDp(Context c) { return shows(c) && wide(c) ? RAIL_DP : 0; }
    /** The page's widest column: with the consoles beside it the games take the rest of the screen */
    static int pageDp(Context c) { return shows(c) && wide(c) ? 900 + 2 * RAIL_DP : 900; }

    /** Home shows another console's games: the library's Find, Sort, View and Build all have nothing to act on */
    public static boolean elsewhere() { return current != null && !AllGamesActivity.SWITCH.equals(current.chosen); }

    /** Home's library was drawn (its scan came in, a game was played): its number of games and the last game may be others */
    public static void libraryDrawn(android.app.Activity a) {
        HomeFront f = current;
        if (f != null && f.a == a) f.frame.post(() -> { if (current == f) { f.switchRead(); f.lastPlayed(); f.count(AllGamesActivity.SWITCH); f.count(ALL); if (ALL.equals(f.chosen)) f.games(); } });
    }

    /** A Switch 1 game's cover came (Library: made a moment after the list on a first start, or chosen again): on its tile in All, on All consoles and in Continue. Main thread */
    public static void coverLanded(String titleId, Bitmap b) {
        AllGamesActivity.coverLanded(titleId, b);
        String key = "s:" + titleId;
        if (PICTURES.get(key) != null) PICTURES.put(key, b);   // the one All read before
        HomeFront f = current;
        if (f == null) return;
        ImageView[] v = f.covers.remove(key);
        if (v != null) { PICTURES.put(key, b); v[0].setImageBitmap(b); v[1].setImageBitmap(b); }
        if (f.heroKey.equals(key + "falsefalse") || f.heroKey.equals(key + "truefalse")) f.lastPlayed();   // drawn with the letter
    }

    /** 3DECKER-NX: another console's game has another cover (the player chose one or took it off, AllGamesActivity); null: none, its letter. Main thread */
    static void coverChanged(OtherGames.Game g, Bitmap b) {
        String key = g.console + ":" + g.path;
        if (b != null) PICTURES.put(key, b); else PICTURES.remove(key);
        HomeFront f = current;
        if (f == null) return;
        f.heroKey = "";   // Continue is drawn again with it
        f.lastPlayed();
        if (!AllGamesActivity.SWITCH.equals(f.chosen)) f.games();
    }

    /** The consoles on Home: those of this APK the player shows (HiddenConsoles) */
    private static List<String> consoles(Context c) {
        List<String> out = HiddenConsoles.present(c);
        out.removeAll(HiddenConsoles.of(c));
        return out;
    }

    /** Home's library was read: a game added to a hidden Switch 1 brings it back */
    private void switchRead() {
        if (!HiddenConsoles.hidden(a, AllGamesActivity.SWITCH)) return;
        HiddenConsoles.read(a, null, null, null);
        if (!HiddenConsoles.hidden(a, AllGamesActivity.SWITCH)) fresh(true);
    }

    /** The console Home opens on when the one kept is not there: Switch 1, else the first with games */
    private String first() { return order.contains(AllGamesActivity.SWITCH) ? AllGamesActivity.SWITCH : order.get(0); }

    // ---- Built with Home ----

    /** Over Home's library (switchGames, already in content): the last game and the consoles; under it the other consoles' grid */
    HomeFront(MainActivity a, FrameLayout frame, LinearLayout content, View switchGames) {
        this.a = a; this.frame = frame; this.switchGames = switchGames;
        rail = wide(a);
        current = this;
        int at = content.indexOfChild(switchGames);
        hero = new LinearLayout(a);
        hero.setOrientation(LinearLayout.VERTICAL);
        content.addView(hero, at++, fill(0));
        order = sorted();
        chosen = Prefs.of(a).getString(LAST, AllGamesActivity.SWITCH);
        if (!order.contains(chosen)) chosen = first();
        title = Ui.text(a, "", 22, R.color.bn_text, 800);   // before the consoles: a card says its number there too
        about = Ui.text(a, "", 14, R.color.bn_text_2, 600);
        content.setClipChildren(false);   // the carousel goes from edge to edge, past the page's margins
        if (content.getParent() instanceof ViewGroup) ((ViewGroup) content.getParent()).setClipChildren(false);
        if (rail) rail(); else content.addView(strip(), at++, wideRow());
        LinearLayout head = new LinearLayout(a);
        head.setOrientation(LinearLayout.VERTICAL);
        LinearLayout words = new LinearLayout(a);
        words.setGravity(Gravity.CENTER_VERTICAL);
        title.setAccessibilityHeading(true);
        words.addView(title, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1));
        words.addView(about);
        head.addView(words);
        actions = new HistoryCard.Flow(a, 8);   // to a second line on a narrow screen or with large text; right to left in Arabic
        head.addView(actions, fill(8));
        this.words = words;
        content.addView(head, at, fill(14));
        grid = new LinearLayout(a);
        grid.setOrientation(LinearLayout.VERTICAL);
        content.addView(grid, content.indexOfChild(switchGames) + 1, fill(12));
        glow();
        frame.addOnAttachStateChangeListener(new View.OnAttachStateChangeListener() {
            @Override public void onViewAttachedToWindow(View v) { }
            @Override public void onViewDetachedFromWindow(View v) { if (current == HomeFront.this) current = null; }
        });
        lastPlayed();
        show(false);
        read(a);
    }

    /** Another page takes Home's place */
    void gone() {
        if (glowing != null) glowing.cancel();
        View back = frame.getChildAt(0);
        if (back != null && glow != null) { back.getOverlay().remove(glow); back.removeOnLayoutChangeListener(fitted); }
        if (current == this) current = null;
    }

    /** The consoles with games first, in the player's order, then the others, then All */
    private List<String> sorted() {
        List<String> with = new ArrayList<>(), without = new ArrayList<>();
        for (String k : consoles(a)) (AllGamesActivity.SWITCH.equals(k) || number(k) > 0 ? with : without).add(k);
        with.addAll(without);
        with.add(ALL);
        return with;
    }

    /** A console's games: as read now, else as read the last time the app ran */
    private int number(String k) {
        if (AllGamesActivity.SWITCH.equals(k)) { int[] n = Library.counts(a); return n == null ? 0 : n[0]; }
        if (ALL.equals(k)) { int n = 0; for (String c : consoles(a)) n += number(c); return n; }
        if (games == null) return kept(a).getOrDefault(k, 0);
        int n = 0;
        for (Entry e : games) if (e.console.equals(k)) n++;
        return n;
    }

    private static Map<String, Integer> kept(Context c) {
        Map<String, Integer> m = new HashMap<>();
        for (String p : Prefs.of(c).getString(COUNTS, "").split(",")) {
            int t = p.indexOf('=');
            if (t > 0) try { m.put(p.substring(0, t), Integer.parseInt(p.substring(t + 1))); } catch (NumberFormatException ignored) { }
        }
        return m;
    }

    // ---- The consoles: a carousel, or a column on a wide screen ----

    private View strip() {
        int view = a.getResources().getDisplayMetrics().widthPixels, wide = Ui.dp(a, 128), gap = Ui.dp(a, 10);
        strip = new ConsolesSheet.Strip(a);
        strip.step = wide + gap;
        strip.first = order.indexOf(chosen);
        strip.stopped = i -> { int k = Math.max(0, Math.min(order.size() - 1, i)); if (order.get(k).equals(chosen)) strip.smoothScrollTo(strip.x(k), 0); else choose(order.get(k), true); };
        strip.setLayoutDirection(View.LAYOUT_DIRECTION_LTR);
        strip.setHorizontalScrollBarEnabled(false);
        strip.setOverScrollMode(View.OVER_SCROLL_NEVER);
        strip.setFocusable(false);
        strip.setClipToPadding(false);
        column = new LinearLayout(a);
        column.setLayoutDirection(dev.peanuts.ui.Rtl.direction(a));   // the scroll stays from the left (Strip.x), the cards follow the language
        column.setPadding((view - wide) / 2, Ui.dp(a, 6), (view - wide) / 2, Ui.dp(a, 6));
        fillStrip(wide, gap);
        strip.addView(column);
        return strip;
    }

    /** From one edge of the screen to the other, past the page's margins */
    private LinearLayout.LayoutParams wideRow() {
        LinearLayout.LayoutParams lp = fill(10);
        int side = Ui.dp(a, a.getResources().getConfiguration().screenWidthDp < 360 ? 16 : 20);
        lp.setMarginStart(-side);
        lp.setMarginEnd(-side);
        return lp;
    }

    private void fillStrip(int wide, int gap) {
        column.removeAllViews();
        cards.clear();
        for (String k : order) {
            LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(wide, ViewGroup.LayoutParams.MATCH_PARENT);
            if (column.getChildCount() > 0) lp.setMarginStart(gap);
            column.addView(card(k, true), lp);
        }
    }

    private void rail() {
        ScrollView s = new ScrollView(a);
        s.setVerticalScrollBarEnabled(false);
        s.setClipToPadding(false);
        s.setFocusable(false);
        s.setBackgroundColor((Ui.col(a, R.color.bn_card) & 0x00FFFFFF) | 0x99000000);
        column = new LinearLayout(a);
        column.setOrientation(LinearLayout.VERTICAL);
        s.addView(column);
        fillRail();
        int p = Ui.dp(a, 12);
        s.setPadding(p, p, p, p);
        s.setOnApplyWindowInsetsListener((v, in) -> {
            android.graphics.Insets i = Compat.barsCutout(in);
            int cut = dev.peanuts.ui.Rtl.start(v, i);
            v.setPaddingRelative(p + cut, p + i.top, p, p + i.bottom);
            ViewGroup.LayoutParams lp = v.getLayoutParams();
            if (lp.width != Ui.dp(a, RAIL_DP) + cut) {
                lp.width = Ui.dp(a, RAIL_DP) + cut;
                v.setLayoutParams(lp);
                beside(cut);
            }
            return in;
        });
        frame.addView(s, new FrameLayout.LayoutParams(Ui.dp(a, RAIL_DP), ViewGroup.LayoutParams.MATCH_PARENT, Gravity.START));
        beside(0);
        if (frame.isAttachedToWindow()) frame.requestApplyInsets();
    }

    /** The page beside the column: its own left margin already clears the cutout, which the column covers */
    private void beside(int cutout) {
        View page = frame.getChildAt(1);
        FrameLayout.LayoutParams lp = (FrameLayout.LayoutParams) page.getLayoutParams();
        lp.setMarginStart(Ui.dp(a, RAIL_DP));
        page.setLayoutParams(lp);
    }

    private void fillRail() {
        column.removeAllViews();
        cards.clear();
        for (String k : order) column.addView(card(k, false), fill(column.getChildCount() > 0 ? 6 : 0));
    }

    private View card(String k, boolean tall) {
        LinearLayout c = new LinearLayout(a);
        c.setOrientation(tall ? LinearLayout.VERTICAL : LinearLayout.HORIZONTAL);
        c.setGravity(tall ? Gravity.CENTER : Gravity.CENTER_VERTICAL);
        int p = Ui.dp(a, 8);
        c.setPadding(p, tall ? Ui.dp(a, 12) : p, p, tall ? Ui.dp(a, 10) : p);
        FrameLayout tile = new FrameLayout(a);
        tile.setBackground(Ui.round(color(k), Ui.dp(a, tall ? 20 : 12), 0, 0));
        ImageView i = new ImageView(a);
        Drawable d = a.getDrawable(icon(k)).mutate();
        d.setTint(INK);
        i.setImageDrawable(d);
        int in = Ui.dp(a, tall ? 38 : 22), out = Ui.dp(a, tall ? 64 : 40);
        tile.addView(i, new FrameLayout.LayoutParams(in, in, Gravity.CENTER));
        c.addView(tile, new LinearLayout.LayoutParams(out, out));
        LinearLayout words = new LinearLayout(a);
        words.setOrientation(LinearLayout.VERTICAL);
        TextView name = Ui.text(a, label(k), 14, R.color.bn_text, 700), count = Ui.text(a, "", 12, R.color.bn_text_2, 500);
        for (TextView t : new TextView[] {name, count}) {
            t.setSingleLine(true);
            t.setEllipsize(TextUtils.TruncateAt.END);
            if (tall) t.setGravity(Gravity.CENTER);
            words.addView(t, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));
        }
        count.setTag("count");
        LinearLayout.LayoutParams wl = tall ? fill(8) : new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1);
        if (!tall) wl.setMarginStart(Ui.dp(a, 10));
        c.addView(words, wl);
        c.setClickable(true);
        c.setOnClickListener(v -> { if (!k.equals(chosen)) choose(k, true); else if (!AllGamesActivity.SWITCH.equals(k)) open(k); });
        int before = tall ? KeyEvent.KEYCODE_DPAD_LEFT : KeyEvent.KEYCODE_DPAD_UP, after = tall ? KeyEvent.KEYCODE_DPAD_RIGHT : KeyEvent.KEYCODE_DPAD_DOWN;
        c.setOnKeyListener((v, code, e) -> {
            int key = tall ? dev.peanuts.ui.Rtl.key(v, code) : code;
            if (key != before && key != after) return false;
            int to = order.indexOf(k) + (key == after ? 1 : -1);
            boolean there = to >= 0 && to < order.size();
            if (e.getAction() == KeyEvent.ACTION_DOWN && there) { choose(order.get(to), true); View n = cards.get(order.get(to)); if (n != null) n.requestFocus(); }
            return tall || there;   // at an end of the carousel the focus stays; the column lets it go on
        });
        cards.put(k, c);
        paint(k);
        count(k);
        return c;
    }

    private void paint(String k) {
        View c = cards.get(k);
        if (c == null) return;
        boolean on = k.equals(chosen);
        c.setFocusable(on);   // only the chosen one: from the games a controller comes back to it, not to the one that happens to be above
        c.setSelected(on);
        int fill = Ui.col(a, R.color.bn_card);
        c.setBackground(Ui.round(on ? mix(fill, color(k), 0.22f) : fill, Ui.dp(a, 20), on ? color(k) : Ui.col(a, R.color.bn_card_stroke), Ui.dp(a, on ? 2 : 1)));
        if (!rail) { c.setAlpha(on ? 1f : 0.7f); c.setScaleX(on ? 1f : 0.92f); c.setScaleY(on ? 1f : 0.92f); }
    }

    private void count(String k) {
        View c = cards.get(k);
        if (c == null) return;
        String n = countWords(k);
        ((TextView) c.findViewWithTag("count")).setText(n);
        c.setContentDescription(Lang.any(a, label(k)) + ", " + n);
        if (k.equals(chosen)) about.setText(n);
    }

    private String countWords(String k) {
        if (ALL.equals(k) && SwitchGamesPort.unlisted(a) && HiddenConsoles.shows(a, AllGamesActivity.SWITCH)) return "";   // 3DECKER-NX: the Switch games are not in yet (libraryDrawn counts again): no number that looks whole
        int n = number(k);
        if (n == 0) return AllGamesActivity.SWITCH.equals(k) || games == null || unread.contains(k) ? "" : Lang.any(a, "No games yet");
        return Lang.pick(a, n == 1 ? "1 game" : n + " games", n == 1 ? "1 juego" : n + " juegos", n == 1 ? "1 jogo" : n + " jogos");
    }

    // ---- The choice ----

    /** L (-1) and R (+1) on Home */
    boolean step(int by) {
        int to = order.indexOf(chosen) + (rail ? by : by * dev.peanuts.ui.Rtl.sign(a));   // R is the card at the right
        if (to < 0 || to >= order.size()) return true;
        View c = cards.get(chosen);
        boolean held = c != null && c.hasFocus() || !AllGamesActivity.SWITCH.equals(chosen) && grid.hasFocus() || AllGamesActivity.SWITCH.equals(chosen) && switchGames.hasFocus();
        choose(order.get(to), true);
        View n = cards.get(order.get(to));
        if (held && n != null) n.requestFocus();
        return true;
    }

    private void choose(String k, boolean feel) {
        String old = chosen;
        chosen = k;
        more = 0;
        Prefs.of(a).edit().putString(LAST, k).apply();
        paint(k);
        paint(old);
        View c = cards.get(k);
        if (feel && c != null) c.performHapticFeedback(HapticFeedbackConstants.CLOCK_TICK);
        show(true);
    }

    private void show(boolean glide) {
        boolean own = AllGamesActivity.SWITCH.equals(chosen);
        View c = cards.get(chosen);
        if (strip != null && strip.first < 0) { int x = strip.x(order.indexOf(chosen)); if (glide && moves()) strip.smoothScrollTo(x, 0); else strip.scrollTo(x, 0); }
        if (rail && c != null) c.post(() -> c.requestRectangleOnScreen(new android.graphics.Rect(0, -Ui.dp(a, 60), c.getWidth(), c.getHeight() + Ui.dp(a, 60)), !glide));   // with the console before and after in sight
        title.setText(label(chosen));
        count(chosen);
        switchGames.setVisibility(own ? View.VISIBLE : View.GONE);
        grid.setVisibility(own ? View.GONE : View.VISIBLE);
        room();
        Library.toolsAgain(a);
        actions.removeAllViews();
        if (!own) actions();
        actions.setVisibility(own ? View.GONE : View.VISIBLE);
        if (!own) games();
        color(color(chosen), glide && moves());
        if (glide && moves()) { View in = own ? switchGames : grid; in.setAlpha(0f); in.animate().alpha(1f).setDuration(180).start(); }
    }

    /** A phone on its side is low: the column already names the console and its games, and Switch 1 as Row or Carousel shows the last game large itself */
    private void room() {
        boolean low = rail && a.getResources().getConfiguration().screenHeightDp < 480;
        words.setVisibility(low ? View.GONE : View.VISIBLE);
        boolean twice = AllGamesActivity.SWITCH.equals(chosen) && Library.onShelf(a) && (low || !rail && heroKey.startsWith("s:"));   // upright: when it is the same game
        int show = twice ? View.GONE : View.VISIBLE;
        if (hero.getVisibility() == show) return;
        hero.setVisibility(show);
        Library.fitAgain(a);
    }

    private boolean moves() { return !dev.peanuts.PeanutsPrefs.motionReduced(a) && ValueAnimator.areAnimatorsEnabled(); }

    /** What the console has beside its games: its own page, its folders, its settings */
    private void actions() {
        String k = chosen;
        if (ALL.equals(k)) { action("Search", () -> AllGamesActivity.open(a)); action("Sort", () -> AllGamesActivity.sortSheet(a, () -> { if (current == this && ALL.equals(chosen)) games(); })); return; }
        boolean folders = AllGamesActivity.folders(k);
        if (folders) action("Add games", () -> AllGamesActivity.openFolders(a, k));
        else action("Full page", () -> open(k));   // its own page: its folders, its tools, its settings
        if (folders) action("Picture", () -> RetroPicture.open(a, k));
        if (OtherGames.N64K.equals(k)) action("Buttons", () -> N64PadUi.open(a, 0, null, null));   // no Consoles sheet beside this front
        if (OtherGames.GC.equals(k)) action("Settings", () -> { if (!Gc.openSettings(a)) Gc.open(a); });
        if (OtherGames.N3DS.equals(k)) action("Settings", () -> { if (!N3ds.openSettings(a)) N3ds.open(a); });
    }

    private void action(String word, Runnable r) {
        actions.addView(Ui.button(a, Lang.any(a, word), Ui.Kind.TONAL, v -> r.run()));
    }

    /** Home's + adds to the console it shows: its games folders, or its own page, which has the button for its files; false: Switch 1's (All: too, it knows a Switch 2 file) */
    boolean add() {
        String k = chosen;
        if (ALL.equals(k) && !Pieces.switch1()) for (String c : HiddenConsoles.present(a)) if (!HiddenConsoles.hidden(a, c)) { k = c; break; }   // without Switch 1, the first console there is
        if (AllGamesActivity.SWITCH.equals(k) || ALL.equals(k)) return false;
        if (AllGamesActivity.folders(k)) AllGamesActivity.openFolders(a, k); else open(k);
        return true;
    }

    /** The console's own page, as the Consoles sheet opens it */
    private void open(String k) {
        switch (k) {
            case ALL: AllGamesActivity.open(a); break;
            case AllGamesActivity.SWITCH2: ConsoleIntro.open(a, ConsoleIntro.SWITCH2, () -> S2.open(a)); break;
            case OtherGames.GC: ConsoleIntro.open(a, ConsoleIntro.GC, () -> Gc.open(a)); break;
            case OtherGames.WIIU: ConsoleIntro.open(a, ConsoleIntro.WIIU, () -> WiiU.open(a)); break;
            case OtherGames.N3DS: ConsoleIntro.open(a, ConsoleIntro.N3DS, () -> N3ds.open(a)); break;
            default: AllGamesActivity.openConsole(a, k);
        }
    }

    // ---- The other consoles' games ----

    private List<Entry> of(String k) {
        List<Entry> out = new ArrayList<>();
        List<String> on = consoles(a);
        if (games != null) for (Entry e : games) if (ALL.equals(k) ? on.contains(e.console) : e.console.equals(k)) out.add(e);
        if (ALL.equals(k) && on.contains(AllGamesActivity.SWITCH)) {
            Map<String, dev.peanuts.launch.PlayLedger.Entry> played = dev.peanuts.launch.PlayTime.all(a);
            for (SwitchGamesPort.Entry e : SwitchGamesPort.list()) {
                dev.peanuts.launch.PlayLedger.Entry p = played.get(e.titleId.toUpperCase(Locale.ROOT));
                out.add(new Entry(e, p == null ? 0 : p.last));
            }
        }
        out.sort(GameOrder.<Entry>order(!ALL.equals(k) || AllGamesActivity.recent(a), Lang.lang(a), e -> e.name, e -> e.last));   // one console's: always last played first
        return out;
    }

    private void games() {
        boolean focus = grid.hasFocus();
        grid.removeAllViews();
        covers.clear();
        recent = AllGamesActivity.recent(a);
        List<Entry> all = of(chosen);
        if (all.isEmpty()) { empty(); return; }
        int room = a.getResources().getConfiguration().screenWidthDp - 40 - (rail ? RAIL_DP : 0), cols = Math.max(rail ? 2 : 3, Math.min(7, room / (rail ? 150 : 125))), gap = Ui.dp(a, 12);
        int shown = Math.min(all.size(), (GRID_MAX + more) / cols * cols);
        LinearLayout row = null;
        for (int i = 0; i < shown; i++) {
            if (i % cols == 0) { row = new LinearLayout(a); grid.addView(row, fill(i > 0 ? 12 : 0)); }
            LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1);
            if (i % cols > 0) lp.setMarginStart(gap);
            row.addView(tile(all.get(i)), lp);
        }
        for (int i = shown % cols; i > 0 && i < cols; i++) {
            LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(0, 1, 1);
            lp.setMarginStart(gap);
            row.addView(new View(a), lp);
        }
        if (shown < all.size()) {
            int left = all.size() - shown;
            grid.addView(Ui.button(a, Lang.pick(a, "Show more (" + left + ")", "Mostrar más (" + left + ")", "Mostrar mais (" + left + ")"), Ui.Kind.TONAL, v -> {
                boolean pad = v.hasFocus();
                more += MORE;   // here, under the ones that show (asked by the owner, 2026-12-27); AllGamesActivity, with its search, stays behind Search
                games();
                View r = pad ? grid.getChildAt(shown / cols) : null;
                if (r instanceof ViewGroup) ((ViewGroup) r).getChildAt(0).requestFocus();   // a controller goes on at the first new one
            }), fill(14));
        }
        if (focus && grid.getChildAt(0) instanceof ViewGroup) ((ViewGroup) grid.getChildAt(0)).getChildAt(0).requestFocus();
        pictures(new ArrayList<>(all.subList(0, shown)));
    }

    private void empty() {
        LinearLayout c = Ui.card(a);
        int p = Ui.dp(a, 16);
        c.setPadding(p, p, p, p);
        String k = chosen;
        boolean folders = AllGamesActivity.folders(k);
        c.addView(Ui.body(a, Lang.any(a, games == null ? "Looking for games…" : "Your games of this console will show here.")));
        if (games != null) {
            LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT);
            lp.topMargin = Ui.dp(a, 12);
            c.addView(Ui.button(a, Lang.any(a, "Add games"), Ui.Kind.PRIMARY, v -> { if (folders) AllGamesActivity.openFolders(a, k); else open(k); }), lp);
        }
        grid.addView(c, fill(0));
    }

    private View tile(Entry e) {
        LinearLayout v = new LinearLayout(a);
        v.setOrientation(LinearLayout.VERTICAL);
        FrameLayout box = new FrameLayout(a) { @Override protected void onMeasure(int w, int h) { super.onMeasure(w, w); } };   // square
        box.setBackground(Ui.round(Ui.col(a, R.color.bn_card), Ui.dp(a, 16), Ui.col(a, R.color.bn_card_stroke), 1));
        box.setClipToOutline(true);
        TextView letter = Ui.text(a, e.name.isEmpty() ? "?" : e.name.substring(0, 1).toUpperCase(Locale.ROOT), 36, R.color.bn_text_2, 800);
        letter.setGravity(Gravity.CENTER);
        ImageView back = new ImageView(a), front = new ImageView(a);
        back.setScaleType(ImageView.ScaleType.CENTER_CROP);
        back.setAlpha(0.3f);
        front.setScaleType(ImageView.ScaleType.FIT_CENTER);
        int p = Ui.dp(a, 5);
        front.setPadding(p, p, p, p);
        for (View x : new View[] {letter, back, front}) box.addView(x, new FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
        if (ALL.equals(chosen)) {
            TextView badge = Ui.text(a, e.kind, 10, R.color.bn_text, 700);
            badge.setSingleLine(true);
            badge.setPadding(Ui.dp(a, 7), Ui.dp(a, 2), Ui.dp(a, 7), Ui.dp(a, 2));
            badge.setBackground(Ui.round((Ui.col(a, R.color.bn_bg) & 0x00FFFFFF) | 0xDD000000, Ui.dp(a, 999), 0, 0));
            FrameLayout.LayoutParams bl = new FrameLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT, Gravity.TOP | Gravity.START);
            dev.peanuts.ui.Rtl.margins(bl, Ui.dp(a, 6), Ui.dp(a, 6), 0, 0);
            box.addView(badge, bl);
        }
        v.addView(box, fill(0));
        TextView name = Ui.text(a, e.name, 13, R.color.bn_text, 600);
        name.setMaxLines(2);
        name.setEllipsize(TextUtils.TruncateAt.END);
        v.addView(name, fill(5));
        v.setFocusable(true);
        v.setClickable(true);
        v.setContentDescription(e.name + ", " + e.kind);
        v.setOnClickListener(x -> tap(e));
        v.setOnLongClickListener(x -> { AllGamesActivity.openMenu(a, e.console, e.key); return true; });   // Favorite, Play or the game's page (whichever the tap does not), a shortcut
        Bitmap b = PICTURES.get(e.key);
        if (b != null) { back.setImageBitmap(b); front.setImageBitmap(b); } else covers.put(e.key, new ImageView[] {back, front});
        return v;
    }

    /** 3DECKER-NX: a tap opens the game's page; with Tap a game to play it on (PeanutsPrefs.tapPlays) it plays. As All consoles' tap */
    private void tap(Entry e) { if (dev.peanuts.PeanutsPrefs.tapPlays(a)) play(e); else page(e); }

    private void page(Entry e) {
        if (e.switchId != null) GamePagePort.open(a, e.switchId, e.ready ? null : dev.peanuts.ui.GameAreas.BUILD);
        else if (e.s2 != null) AllGamesActivity.s2Page(a, e.s2);
        else AllGamesActivity.openPage(a, e.console, e.key);
    }

    /** Plays (the game played last's card, and a tap with Tap a game to play it on); a Switch game not ready yet opens its page, which says what is missing */
    private void play(Entry e) {
        if (e.switchId != null) { if (!Library.playGame(a, e.switchId)) SwitchGamesPort.open(a, e.switchId); return; }
        if (e.s2 == null) { OtherGames.start(a, e.other); return; }
        if (!e.s2.canPlay(a)) page(e); else if (UpdateRestoreUi.holds(a, ShortcutKeys.SWITCH2, e.s2.titleId) == null) a.startActivity(e.s2.start(a));
    }

    private static final int MORE = 60;
    private int more;   // the games Show more added to the first GRID_MAX of the console it shows

    private int drawing;   // the grid's count: pictures for one that is gone are not looked for any longer

    private void pictures(List<Entry> list) {
        int gen = ++drawing, px = Ui.dp(a, rail ? 170 : 130);
        list.removeIf(e -> PICTURES.get(e.key) != null);
        if (list.isEmpty()) return;
        Context c = a.getApplicationContext();
        new Thread(() -> {
            for (Entry e : list) {
                if (gen != drawing || current != this) return;
                Bitmap b = picture(c, e, px);
                if (b == null) continue;
                PICTURES.put(e.key, b);
                a.runOnUiThread(() -> {
                    ImageView[] v = gen == drawing ? covers.remove(e.key) : null;
                    if (v != null) { v[0].setImageBitmap(b); v[1].setImageBitmap(b); }
                });
            }
        }, "home-front-art").start();
    }

    private static Bitmap picture(Context c, Entry e, int px) {
        try {
            return e.switchId != null ? SwitchGamesPort.cover(e.switchId) : e.s2 != null ? AllGamesActivity.s2Picture(c, e.s2, px) : GameArt.picture(c, e.other, GameArt.facts(c, e.other), px);
        } catch (RuntimeException x) { return null; }   // a file that is no picture: the letter stays
    }

    // ---- Read on a thread ----

    /** 3DECKER-NX: the library's scan gave the Switch 2 list a game: the lists of this Home are read again. Main thread */
    public static void gamesFound(android.app.Activity a) {
        if (!(a instanceof MainActivity)) return;
        if (reading) readAgain = true; else read((MainActivity) a);
    }

    /** The other consoles' games again: Home was built or shows again (back from a game, a folder added) */
    static void read(MainActivity a) {
        if (reading || !shows(a)) return;
        reading = true;
        Context c = a.getApplicationContext();
        new Thread(() -> {
            List<Entry> found = new ArrayList<>();
            Set<String> not = new HashSet<>();
            try {
                S2.finished(c);
                List<AllGamesActivity.S2Game> s2 = AllGamesActivity.s2Games(c);
                for (AllGamesActivity.S2Game g : s2) found.add(new Entry(g));
                Map<String, AllGamesPlay.Entry> played = AllGamesPlay.all(c);
                List<OtherGames.Game> others = OtherGames.scan(c, not);
                HiddenConsoles.read(c, s2, others, not);
                for (OtherGames.Game g : others) {
                    Entry e = new Entry(g);
                    AllGamesPlay.Entry p = played.get(e.key);
                    if (p != null) e.last = p.last;
                    found.add(e);
                }
            } catch (RuntimeException x) { android.util.Log.w("nxnative", "home front: " + x); found = null; }
            List<Entry> list = found;
            new android.os.Handler(android.os.Looper.getMainLooper()).post(() -> {
                reading = false;
                if (readAgain) { readAgain = false; read(a); }
                if (list == null) { failed = true; wanted = null; if (current != null) current.lastPlayed(); return; }
                boolean same = games != null && keys(games).equals(keys(list));
                games = list;
                unread = not;
                HomeFront f = current;
                if (f == null) return;
                f.keep();
                f.fresh(same);
                f.wanted();
            });
        }, "home-front").start();
    }

    /** What a list shows: its games in their order of play */
    private static List<String> keys(List<Entry> l) {
        List<String> k = new ArrayList<>();
        for (Entry e : l) k.add(e.key + "|" + e.last);
        return k;
    }

    private void keep() {
        StringBuilder s = new StringBuilder();
        for (String k : HiddenConsoles.present(a)) if (!AllGamesActivity.SWITCH.equals(k)) s.append(s.length() > 0 ? "," : "").append(k).append('=').append(number(k));
        Prefs.of(a).edit().putString(COUNTS, s.toString()).apply();
    }

    private void fresh(boolean same) {
        List<String> now = sorted();
        boolean others = !new HashSet<>(now).equals(new HashSet<>(order)), left = !now.contains(chosen);   // a console was hidden or shows again
        if (!now.equals(order)) {
            boolean focus = cards.get(chosen) != null && cards.get(chosen).hasFocus();
            order = now;
            if (left) { chosen = first(); more = 0; Prefs.of(a).edit().putString(LAST, chosen).apply(); }
            if (rail) fillRail();
            else { fillStrip(Ui.dp(a, 128), Ui.dp(a, 10)); if (strip.first < 0) strip.scrollTo(strip.x(order.indexOf(chosen)), 0); else strip.first = order.indexOf(chosen); }
            if (focus) cards.get(chosen).requestFocus();
        } else for (String k : order) count(k);
        if (left) show(false);   // draws its games too
        else if ((!same || (others || recent != AllGamesActivity.recent(a)) && ALL.equals(chosen)) && !AllGamesActivity.SWITCH.equals(chosen)) games();   // sorted in another way on All consoles' page too
        else if (!covers.isEmpty()) {   // back on Home with the same games: the covers that were not there yet (a Switch 2 game's comes with its own page) are looked for again
            List<Entry> wait = of(chosen);
            wait.removeIf(e -> !covers.containsKey(e.key));
            pictures(wait);
        }
        lastPlayed();
    }

    // ---- The game played last, on any console ----

    private void lastPlayed() {
        Entry best = null;
        List<String> on = consoles(a);
        if (games != null) for (Entry e : games) if (e.last > 0 && on.contains(e.console) && (best == null || e.last > best.last) && (e.s2 == null || e.s2.canPlay(a))) best = e;
        String open = dev.peanuts.GameReturn.running(a), open2 = null;
        for (Entry e : games == null ? List.<Entry>of() : games) {   // a Switch 2 game still open behind Home: that one, whatever was played after it
            if (e.s2 == null || !on.contains(e.console)) continue;
            if (open2 == null && (open2 = dev.peanuts.GameReturn.runningSwitch2(a)) == null) break;
            if (e.s2.titleId.equalsIgnoreCase(open2) && (best == null || best.s2 == null || !best.s2.titleId.equalsIgnoreCase(open2) || e.last > best.last)) best = e;
        }
        boolean back2 = open2 != null && best != null && best.s2 != null && best.s2.titleId.equalsIgnoreCase(open2);
        String[] own = Library.continueGame(a), s1 = own != null && !on.contains(AllGamesActivity.SWITCH) && !own[0].equalsIgnoreCase(open) ? null : own;   // a hidden Switch 1: only a game that is still open
        boolean mine = false;
        long at = 0;
        if (s1 != null) {
            try { at = Long.parseLong(s1[2]); } catch (NumberFormatException ignored) { }
            mine = best == null || at >= best.last && !back2 || s1[0].equalsIgnoreCase(open);
        }
        if (games == null && !failed && early(s1, open)) return;
        if (!mine && best == null) {
            heroKey = ""; hero.removeAllViews();
            LastGame had = LastGame.read(a);
            if (games != null && had != null && !had.switch1()) LastGame.keep(a, null);   // that game is gone
            return;
        }
        boolean back = mine ? s1[0].equalsIgnoreCase(open) : back2;
        String key = mine ? "s:" + s1[0] : best.key, name = mine ? s1[1] : best.name, console = mine ? "Switch 1" : best.kind;
        Bitmap cover = mine ? SwitchGamesPort.cover(s1[0]) : PICTURES.get(key);
        if (games != null) note(mine ? new LastGame(at, key, AllGamesActivity.SWITCH, console, name) : new LastGame(best.last, key, best.console, console, name), own != null);
        String look = key + back + (cover != null);
        if (look.equals(heroKey)) { room(); return; }   // nothing to draw again
        heroKey = look;
        room();
        Entry e = best;
        Runnable go = mine ? () -> Library.playGame(a, s1[0]) : () -> play(e);
        boolean focus = hero.hasFocus();
        hero.removeAllViews();
        hero.addView(heroCard(name, console, cover, back, go), fill(4));
        if (focus) hero.getChildAt(0).requestFocus();
        if (cover == null && !mine) {
            Context c = a.getApplicationContext();
            int px = Ui.dp(a, 170);
            new Thread(() -> {
                Bitmap b = picture(c, e, px);
                if (b == null) return;
                PICTURES.put(key, b);
                a.runOnUiThread(() -> { if (current == this) lastPlayed(); });
            }, "home-front-last").start();
        }
    }

    /** 3DECKER-NX: for the next cold start (LastGame). Not over a Switch 1 game while that library is still read */
    private void note(LastGame g, boolean library) {
        LastGame had = LastGame.read(a);
        if (library || had == null || !had.switch1()) LastGame.keep(a, g);
    }

    /** 3DECKER-NX: Continue before the other consoles' games are read (LastGame.early): true when it is drawn here, the game noted last, or its room kept empty; false: Switch 1's */
    private boolean early(String[] s1, String open) {
        LastGame g = LastGame.read(a);
        if (s1 == null && g == null) return false;   // nothing played: as ever
        long at = 0;
        if (s1 != null) try { at = Long.parseLong(s1[2]); } catch (NumberFormatException ignored) { }
        String open2 = S2.present() ? dev.peanuts.GameReturn.runningSwitch2(a) : null;
        int what = LastGame.early(g, s1 == null ? null : s1[0], at, s1 != null && s1[0].equalsIgnoreCase(open), open2, g != null && consoles(a).contains(g.console));
        if (what == LastGame.SWITCH1) return false;
        boolean wait = what == LastGame.WAIT, back = open2 != null;
        String look = wait ? "early" : "early " + g.key + back;   // never an entry's own: it is drawn again once they are read, with its cover
        if (look.equals(heroKey)) return true;
        heroKey = look;
        room();
        boolean focus = hero.hasFocus();
        hero.removeAllViews();
        View card = wait ? heroCard(s1 != null ? s1[1] : g.name, "", null, false, () -> { }) : heroCard(g.name, g.kind, PICTURES.get(g.key), back, () -> { wanted = g.key; wantedAt = android.os.SystemClock.uptimeMillis(); });
        if (wait) card.setVisibility(View.INVISIBLE);   // its room: nothing under it moves when the card comes
        hero.addView(card, fill(4));
        if (focus && !wait) hero.getChildAt(0).requestFocus();
        return true;
    }

    /** 3DECKER-NX: the game tapped before it was read, now that it is: started when it is still there and Home is still in front; a game that is gone starts nothing */
    private void wanted() {
        String key = wanted;
        wanted = null;
        if (key == null || android.os.SystemClock.uptimeMillis() - wantedAt > WANTED_MS || !a.hasWindowFocus()) return;
        for (Entry e : games) if (e.key.equals(key)) { play(e); return; }
    }

    private View heroCard(String name, String console, Bitmap cover, boolean back, Runnable go) {
        boolean low = rail;   // a wide screen is low for its width: the games need the room
        ImageView wash = new ImageView(a);   // the cover, dim, behind the card
        FrameLayout f = new FrameLayout(a) {
            @Override protected void onMeasure(int w, int h) {   // as tall as the card's words and cover, whatever the picture's size
                super.onMeasure(w, h);
                wash.measure(View.MeasureSpec.makeMeasureSpec(getMeasuredWidth(), View.MeasureSpec.EXACTLY), View.MeasureSpec.makeMeasureSpec(getMeasuredHeight(), View.MeasureSpec.EXACTLY));
            }
        };
        f.setBackground(Ui.round(Ui.col(a, R.color.bn_card), Ui.dp(a, 24), 0, 0));
        f.setClipToOutline(true);
        int side = Ui.dp(a, low ? 72 : 112), p = Ui.dp(a, low ? 10 : 14);
        if (cover != null) {
            wash.setImageBitmap(cover);
            wash.setScaleType(ImageView.ScaleType.CENTER_CROP);
            wash.setAlpha(0.28f);
            f.addView(wash, new FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, 1));
        }
        LinearLayout row = new LinearLayout(a);
        row.setGravity(Gravity.CENTER_VERTICAL);
        row.setPadding(p, p, p, p);
        FrameLayout art = new FrameLayout(a);
        art.setBackground(Ui.round(Ui.col(a, R.color.bn_tint), Ui.dp(a, 18), 0, 0));
        art.setClipToOutline(true);
        if (cover != null) {
            ImageView i = new ImageView(a);
            i.setImageBitmap(cover);
            i.setScaleType(ImageView.ScaleType.FIT_CENTER);
            art.addView(i, new FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
        } else {
            TextView l = Ui.text(a, name.isEmpty() ? "?" : name.substring(0, 1).toUpperCase(Locale.ROOT), 44, R.color.bn_text_2, 800);
            l.setGravity(Gravity.CENTER);
            art.addView(l, new FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
        }
        row.addView(art, new LinearLayout.LayoutParams(side, side));
        LinearLayout words = new LinearLayout(a);
        words.setOrientation(LinearLayout.VERTICAL);
        String label = back ? Lang.any(a, "Still open") : Lang.any(a, "Continue playing · " + console);
        TextView top = Ui.text(a, label, 12, R.color.bn_accent, 800), n = Ui.text(a, name, 17, R.color.bn_text, 800);
        top.setMaxLines(1);
        top.setEllipsize(TextUtils.TruncateAt.END);
        n.setMaxLines(2);
        n.setEllipsize(TextUtils.TruncateAt.END);
        words.addView(top);
        words.addView(n);
        android.widget.Button b = Ui.button(a, Lang.any(a, back ? "Back to the game" : "Play"), Ui.Kind.PRIMARY, v -> go.run());
        b.setCompoundDrawablesRelativeWithIntrinsicBounds(Ui.icon(a, R.drawable.ic_play, R.color.bn_on_banana), null, null, null);
        b.setCompoundDrawablePadding(Ui.dp(a, 6));
        b.setContentDescription(b.getText() + ", " + name);
        LinearLayout.LayoutParams bl = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        bl.topMargin = Ui.dp(a, 8);
        if (low) { bl.topMargin = 0; bl.setMarginStart(p); } else words.addView(b, bl);
        LinearLayout.LayoutParams wl = new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1);
        wl.setMarginStart(p);
        row.addView(words, wl);
        if (low) row.addView(b, bl);   // beside the words
        f.addView(row, new FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));
        f.setOnClickListener(v -> go.run());
        f.setFocusable(false);   // a controller goes to its button
        return f;
    }

    // ---- The console's colour behind the page ----

    private void glow() {
        View back = frame.getChildAt(0);
        glow = new GradientDrawable(GradientDrawable.Orientation.TOP_BOTTOM, new int[] {0, 0});
        glowColor = color(chosen);
        back.getOverlay().add(glow);
        Runnable fit = () -> { glow.setBounds(0, 0, back.getWidth(), back.getHeight() * 2 / 3); back.invalidate(); };
        fit.run();
        back.addOnLayoutChangeListener(fitted = (v, l, t, r, b, ol, ot, or, ob) -> fit.run());   // the first layout, a fold
    }

    private void color(int to, boolean glide) {
        if (glowing != null) glowing.cancel();
        if (!glide) { tint(to); return; }
        glowing = ValueAnimator.ofArgb(glowColor, to);
        glowing.setDuration(350);
        glowing.addUpdateListener(v -> tint((int) v.getAnimatedValue()));
        glowing.start();
    }

    private void tint(int c) {
        glowColor = c;
        glow.setColors(new int[] {(c & 0x00FFFFFF) | 0x66000000, c & 0x00FFFFFF});
        frame.getChildAt(0).invalidate();
        View top = frame.getChildAt(2);   // the strip behind the status bar (Ui.page): the same colour, or it cut the page's with a dark edge
        if (top != null && top.getBackground() instanceof android.graphics.drawable.ColorDrawable) top.setBackgroundColor((mix(Ui.col(a, R.color.bn_bg), c, 0.4f) & 0x00FFFFFF) | 0xEE000000);
    }

    // ---- The consoles' looks ----

    static String label(String k) { return ALL.equals(k) ? "All" : AllGamesActivity.consoleLabel(k); }

    static int color(String k) {
        switch (k) {
            case AllGamesActivity.SWITCH: return 0xFFFF7A6E;
            case AllGamesActivity.SWITCH2: return 0xFF7AB4FF;
            case OtherGames.GC: return 0xFFB69CFF;
            case OtherGames.WIIU: return 0xFF4CC9F0;
            case OtherGames.N3DS: return 0xFFF2B54A;
            case OtherGames.GBA: return 0xFF9BBC0F;
            case OtherGames.NDS: return 0xFFE86A8E;
            case OtherGames.N64K: return 0xFF3BA55C;
            case OtherGames.NES: return 0xFFE05A4E;
            case OtherGames.SNES: return 0xFF9A8AE0;
            case OtherGames.SEGA: return 0xFF4C8DE6;
            case OtherGames.PS1: return 0xFF8C9BB5;
            case OtherGames.PSP: return 0xFF5FB3A8;
            case OtherGames.DC: return 0xFFF08A3C;
            default: return Small.row(k) != null ? Small.row(k).color : 0xFF5AD18A;   // 3DECKER-NX: android/smalllib
        }
    }

    static int icon(String k) {
        switch (k) {
            case AllGamesActivity.SWITCH: return R.drawable.ic_switch1;
            case AllGamesActivity.SWITCH2: return R.drawable.ic_switch2;
            case OtherGames.GC: return R.drawable.ic_gamecube;
            case OtherGames.WIIU: return R.drawable.ic_wiiu;
            case OtherGames.N3DS: return R.drawable.ic_3ds;
            case OtherGames.GBA: return R.drawable.ic_gameboy;
            case OtherGames.NDS: return R.drawable.ic_nds;
            case OtherGames.N64K: return R.drawable.ic_n64;
            case OtherGames.NES: return R.drawable.ic_nes;
            case OtherGames.SNES: return R.drawable.ic_snes;
            case OtherGames.SEGA: return R.drawable.ic_sega;
            case OtherGames.PS1: return R.drawable.ic_ps1;
            case OtherGames.PSP: return R.drawable.ic_psp;
            case OtherGames.DC: return R.drawable.ic_dc;
            default: return Small.row(k) != null ? Small.row(k).icon : R.drawable.ic_all_consoles;
        }
    }

    private static int mix(int under, int over, float part) {
        int out = 0xFF000000;
        for (int s = 0; s <= 16; s += 8) out |= Math.round((under >> s & 0xFF) * (1 - part) + (over >> s & 0xFF) * part) << s;
        return out;
    }

    private LinearLayout.LayoutParams fill(int topDp) {
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        lp.topMargin = Ui.dp(a, topDp);
        return lp;
    }
}
