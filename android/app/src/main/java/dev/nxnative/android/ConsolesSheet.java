package dev.nxnative.android;

import android.app.Dialog;
import android.content.Context;
import android.content.res.ColorStateList;
import android.graphics.Color;
import android.graphics.drawable.ColorDrawable;
import android.graphics.drawable.Drawable;
import android.graphics.drawable.GradientDrawable;
import android.graphics.drawable.RippleDrawable;
import android.os.SystemClock;
import android.text.TextUtils;
import android.view.Gravity;
import android.view.KeyEvent;
import android.view.View;
import android.view.ViewGroup;
import android.view.Window;
import android.view.WindowManager;
import android.widget.FrameLayout;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;

import dev.peanuts.ui.Lang;

import java.util.ArrayList;
import java.util.List;
import java.util.Map;

/**
 * 3DECKER-NX: Home's Consoles button (MainActivity.headerButtons, with three consoles or more, or two on a narrow screen): a sheet up from the bottom with
 * Continue playing (the game played last, on any console that keeps when it was played), a card for each console this APK has (its games, and whether it is
 * ready), and for the chosen card Open, Add games and Settings. A tap chooses a card; a double tap or a long press opens it. Every number comes from what the
 * app already keeps: Home's library for Switch 1, Asterwake's list for Switch 2, and for the others the folders and lists their emulators keep (OtherGames),
 * read on a thread; a console whose list cannot be read without starting it says "Open to see your games".
 * The cards show as a grid or as a carousel (the button beside Close; a player asked for it): one large card in the middle, moved with a finger or a controller,
 * opened with a tap or A. Home's front (HomeFront) has the consoles on Home itself; this sheet is for a Home without it.
 */
final class ConsolesSheet {
    private ConsolesSheet() {}

    private static final int BG = 0xFF141B29, HANDLE = 0xFF4A5570, ROW = 0xFF1F2A3F, CARD = 0xFF1A2233, CLOSE_BG = 0xFF222C40, TEXT = 0xFFE8ECF4,
            TEXT_2 = 0xFFC9D2E3, PURPLE = 0xFFB69CFF, ON_PURPLE = 0xFF1A1033, INK = 0xFF0E1420, CYAN = 0xFF4CC9F0, ON_CYAN = 0xFF0B1A24, LINE = 0xFF3A4766,
            GREEN = 0xFF5AD18A, AMBER = 0xFFF2B54A, GREY = 0xFFA9B3C7, CORAL = 0xFFFF7A6E;
    private static final int UNKNOWN = -1;
    private static final long DOUBLE_TAP_MS = 350;
    private static final int PINNED_MIN_DP = 520;

    private enum State { READY, ONE_STEP, NO_GAMES, UNKNOWN }

    /** One console's card */
    private static final class Console {
        final String name;
        final int icon, color;
        final boolean here;
        final Runnable open, add, settings;   // settings null: no settings page this app can open
        String settingsWord = "Settings";
        Console folders() { settingsWord = "Games folders"; return this; }   // 3DECKER-NX: the app keeps this console's folders: its games are added and taken off there
        Runnable picture;   // 3DECKER-NX: this console's Picture settings (RetroPicture); null: they are in Settings
        Console picture(Runnable r) { picture = r; return this; }
        Runnable pad;   // 3DECKER-NX: this console's controller buttons (N64PadUi); null: they cannot be changed here
        Console pad(Runnable r) { pad = r; return this; }
        int count = UNKNOWN, ready = UNKNOWN;   // ready: Switch 1 only
        State state = State.UNKNOWN;
        boolean loading;
        LinearLayout card;
        TextView countLine, statusWord;
        View dot;
        LinearLayout statusRow;
        Console(String name, int icon, int color, boolean here, Runnable open, Runnable add, Runnable settings) {
            this.name = name; this.icon = icon; this.color = color; this.here = here; this.open = open; this.add = add; this.settings = settings;
        }
    }

    /** The game played last: its console's word, its name, when, and how it starts */
    private static final class Last {
        final String console, name; final long at; final Runnable play;
        Last(String console, String name, long at, Runnable play) { this.console = console; this.name = name; this.at = at; this.play = play; }
    }

    private static final String CAROUSEL = "consoles_carousel";

    static void show(MainActivity a, Runnable settings) {
        new ConsolesSheet.Shown(a, settings).show();
    }

    /** The carousel's row: a push or a finger lifted stops it on a card, and the sheet, not Android, says where a card with the focus goes (the middle) */
    static final class Strip extends android.widget.HorizontalScrollView {
        int step = 1;   // from one card's start to the next one's
        java.util.function.IntConsumer stopped;
        int first = -1;   // the card in the middle when it opens (before the first layout there is nothing to scroll)
        private boolean flung;
        Strip(Context c) { super(c); }
        @Override protected void onLayout(boolean changed, int l, int t, int r, int b) {
            super.onLayout(changed, l, t, r, b);
            if (first >= 0) { scrollTo(x(first), 0); first = -1; }
        }
        /** Where a card stands in the middle. 3DECKER-NX: in a page from the right the cards go to the left; the scroll itself always counts from the left */
        int x(int card) { return place(card) * step; }
        private int place(int card) {
            View row = getChildAt(0);
            return row != null && dev.peanuts.ui.Rtl.on(row) ? ((ViewGroup) row).getChildCount() - 1 - card : card;
        }
        @Override public void fling(int velocity) { flung = true; stop(Math.signum(velocity) * Math.min(3f, Math.max(0.5f, Math.abs(velocity) / getResources().getDisplayMetrics().density / 1200f))); }   // a hard push goes on over two or three cards
        @android.annotation.SuppressLint("ClickableViewAccessibility")
        @Override public boolean onTouchEvent(android.view.MotionEvent e) {
            flung = false;
            boolean r = super.onTouchEvent(e);
            if (!flung && (e.getActionMasked() == android.view.MotionEvent.ACTION_UP || e.getActionMasked() == android.view.MotionEvent.ACTION_CANCEL)) stop(0);
            return r;
        }
        private void stop(float more) { if (stopped != null) stopped.accept(place(Math.round((float) getScrollX() / step + more))); }
        @Override protected int computeScrollDeltaToGetChildRectOnScreen(android.graphics.Rect r) { return 0; }
    }

    private static int dp(Context c, float v) { return Ui.dp(c, v); }

    /** The sheet itself (one per opening) */
    private static final class Shown {
        final MainActivity a;
        final Dialog d;
        final Runnable settingsPage;
        final boolean carousel;
        Strip strip;   // the carousel's; null: the grid
        final List<Console> consoles = new ArrayList<>();
        final Map<Small.Console, Console> small = new java.util.LinkedHashMap<>();
        Console switch1, switch2, gc, wiiu, n3ds, gba, nds, n64, nes, snes, sega, ps1, psp, dc, all;
        int selected;
        LinearLayout continueRow, panel, buttons;
        ScrollView scroll;
        boolean pinned;   // the panel is under the scroll, not in it
        TextView continueLabel, continueName, panelTitle;
        Last last;
        long lastTap;
        int lastTapIndex = -1;

        Shown(MainActivity a, Runnable settings) {
            this.a = a;
            settingsPage = settings;
            carousel = Prefs.of(a).getBoolean(CAROUSEL, false);
            d = new Dialog(a);
            switch1 = new Console("Switch 1", R.drawable.ic_switch1, CORAL, true, () -> {}, a::addGame, settings);
            consoles.add(switch1);
            if (HiddenConsoles.shows(a, AllGamesActivity.SWITCH2)) consoles.add(switch2 = new Console("Switch 2", R.drawable.ic_switch2, 0xFF7AB4FF, false,
                    () -> ConsoleIntro.open(a, ConsoleIntro.SWITCH2, () -> S2.open(a)), null, null));
            if (HiddenConsoles.shows(a, OtherGames.GC)) consoles.add(gc = new Console("GameCube / Wii", R.drawable.ic_gamecube, PURPLE, false,
                    () -> ConsoleIntro.open(a, ConsoleIntro.GC, () -> Gc.open(a)), null, () -> Gc.openSettings(a)));
            if (HiddenConsoles.shows(a, OtherGames.WIIU)) consoles.add(wiiu = new Console("Wii U", R.drawable.ic_wiiu, CYAN, false,
                    () -> ConsoleIntro.open(a, ConsoleIntro.WIIU, () -> WiiU.open(a)), null, null));
            if (HiddenConsoles.shows(a, OtherGames.N3DS)) consoles.add(n3ds = new Console("3DS", R.drawable.ic_3ds, AMBER, false,
                    () -> ConsoleIntro.open(a, ConsoleIntro.N3DS, () -> N3ds.open(a)), null, () -> N3ds.openSettings(a)));
            if (HiddenConsoles.shows(a, OtherGames.GBA)) consoles.add(gba = new Console("Game Boy", R.drawable.ic_gameboy, 0xFF9BBC0F, false,
                    () -> ConsoleIntro.open(a, ConsoleIntro.GBA, () -> Gba.open(a)), null, () -> AllGamesActivity.openFolders(a, OtherGames.GBA)).folders().picture(() -> RetroPicture.open(a, OtherGames.GBA)));   // 3DECKER-NX: the app's own screen; its folders are on All consoles
            if (HiddenConsoles.shows(a, OtherGames.NDS)) consoles.add(nds = new Console("Nintendo DS", R.drawable.ic_nds, 0xFFE86A8E, false,
                    () -> ConsoleIntro.open(a, ConsoleIntro.NDS, () -> Nds.open(a)), null, () -> AllGamesActivity.openFolders(a, OtherGames.NDS)).folders().picture(() -> RetroPicture.open(a, OtherGames.NDS)));   // 3DECKER-NX: the Game Boy's screen with melonDS DS; its folders are on All consoles
            if (HiddenConsoles.shows(a, OtherGames.N64K)) consoles.add(n64 = new Console("Nintendo 64", R.drawable.ic_n64, 0xFF3BA55C, false,
                    () -> AllGamesActivity.openConsole(a, OtherGames.N64K), null, () -> AllGamesActivity.openFolders(a, OtherGames.N64K)).folders().picture(() -> RetroPicture.open(a, OtherGames.N64K)).pad(() -> N64PadUi.open(a, 0, null, null)));   // 3DECKER-NX: its own screen (:n64); its folders are on All consoles
            if (HiddenConsoles.shows(a, OtherGames.NES)) consoles.add(nes = new Console("NES", R.drawable.ic_nes, 0xFFE05A4E, false,
                    () -> ConsoleIntro.open(a, ConsoleIntro.NES, () -> Nes.open(a)), null, () -> AllGamesActivity.openFolders(a, OtherGames.NES)).folders().picture(() -> RetroPicture.open(a, OtherGames.NES)));   // 3DECKER-NX: the Game Boy's screen with Nestopia
            if (HiddenConsoles.shows(a, OtherGames.SNES)) consoles.add(snes = new Console("Super Nintendo", R.drawable.ic_snes, 0xFF9A8AE0, false,
                    () -> ConsoleIntro.open(a, ConsoleIntro.SNES, () -> Snes.open(a)), null, () -> AllGamesActivity.openFolders(a, OtherGames.SNES)).folders().picture(() -> RetroPicture.open(a, OtherGames.SNES)));   // 3DECKER-NX: the same with Supafaust
            if (HiddenConsoles.shows(a, OtherGames.SEGA)) consoles.add(sega = new Console("Sega", R.drawable.ic_sega, 0xFF4C8DE6, false,
                    () -> ConsoleIntro.open(a, ConsoleIntro.SEGA, () -> Sega.open(a)), null, () -> AllGamesActivity.openFolders(a, OtherGames.SEGA)).folders().picture(() -> RetroPicture.open(a, OtherGames.SEGA)));   // 3DECKER-NX: the same screen with BlastEm
            if (HiddenConsoles.shows(a, OtherGames.PS1)) consoles.add(ps1 = new Console("PlayStation", R.drawable.ic_ps1, 0xFF8C9BB5, false,
                    () -> ConsoleIntro.open(a, ConsoleIntro.PS1, () -> Ps1.open(a)), null, () -> AllGamesActivity.openFolders(a, OtherGames.PS1)).folders().picture(() -> RetroPicture.open(a, OtherGames.PS1)));   // 3DECKER-NX: and with SwanStation
            if (HiddenConsoles.shows(a, OtherGames.PSP)) consoles.add(psp = new Console("PSP", R.drawable.ic_psp, 0xFF5FB3A8, false,
                    () -> ConsoleIntro.open(a, ConsoleIntro.PSP, () -> Psp.open(a)), null, () -> AllGamesActivity.openFolders(a, OtherGames.PSP)).folders().picture(() -> RetroPicture.open(a, OtherGames.PSP)));   // 3DECKER-NX: and with PPSSPP
            if (HiddenConsoles.shows(a, OtherGames.DC)) consoles.add(dc = new Console("Dreamcast", R.drawable.ic_dc, 0xFFF08A3C, false,
                    () -> ConsoleIntro.open(a, ConsoleIntro.DC, () -> Dc.open(a)), null, () -> AllGamesActivity.openFolders(a, OtherGames.DC)).folders().picture(() -> RetroPicture.open(a, OtherGames.DC)));   // 3DECKER-NX: and with Flycast
            for (Small.Console s : Small.all()) if (HiddenConsoles.shows(a, s.key)) {   // 3DECKER-NX: android/smalllib's consoles
                Console k = new Console(s.word, s.icon, s.color, false, () -> s.open(a), null, () -> AllGamesActivity.openFolders(a, s.key)).folders().picture(() -> RetroPicture.open(a, s.key));
                consoles.add(k);
                small.put(s, k);
            }
            if (HiddenConsoles.present(a).size() > (S2.present() ? 2 : 1))   // a console beside Switch 1 and 2; also with those hidden: Consoles to show is on its page
                consoles.add(all = new Console("All consoles", R.drawable.ic_all_consoles, GREEN, false, () -> AllGamesActivity.open(a), () -> AllGamesActivity.openAdd(a), null));
            selected = consoles.size() > 1 ? 1 : 0;   // the first console that is not this one
            for (Console c : consoles) c.loading = c != switch1;
        }

        void show() {
            Context c = a;
            d.requestWindowFeature(Window.FEATURE_NO_TITLE);
            LinearLayout root = new LinearLayout(c);
            root.setOrientation(LinearLayout.VERTICAL);
            GradientDrawable bg = new GradientDrawable();
            bg.setColor(BG);
            float r = dp(c, 28);
            bg.setCornerRadii(new float[] {r, r, r, r, 0, 0, 0, 0});
            root.setBackground(bg);
            root.setPadding(dp(c, 16), dp(c, 12), dp(c, 16), 0);

            View handle = new View(c);
            handle.setBackground(Ui.round(HANDLE, dp(c, 2), 0, 0));
            LinearLayout.LayoutParams hl = new LinearLayout.LayoutParams(dp(c, 40), dp(c, 4));
            hl.gravity = Gravity.CENTER_HORIZONTAL;
            root.addView(handle, hl);

            LinearLayout head = new LinearLayout(c);
            head.setOrientation(LinearLayout.HORIZONTAL);
            head.setGravity(Gravity.CENTER_VERTICAL);
            TextView title = text(c, "Consoles", 20, TEXT, 700);
            title.setAccessibilityHeading(true);
            head.addView(title, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1));
            TextView look = text(c, carousel ? "Grid" : "Carousel", 13, TEXT, 600);   // the other way to see the cards
            look.setGravity(Gravity.CENTER);
            look.setMinHeight(dp(c, 44));
            look.setPadding(dp(c, 16), 0, dp(c, 16), 0);
            look.setBackground(pressable(c, CLOSE_BG, 999, 0, 0));
            look.setFocusable(true);
            look.setClickable(true);
            look.setOnClickListener(v -> {
                Prefs.of(a).edit().putBoolean(CAROUSEL, !carousel).apply();
                d.dismiss();
                ConsolesSheet.show(a, settingsPage);
            });
            LinearLayout.LayoutParams lookL = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT);
            lookL.setMarginEnd(dp(c, 8));
            head.addView(look, lookL);
            ImageView close = new ImageView(c);
            Drawable x = c.getDrawable(R.drawable.ic_close).mutate();
            x.setTint(TEXT);
            close.setImageDrawable(x);
            close.setScaleType(ImageView.ScaleType.CENTER_INSIDE);
            close.setPadding(dp(c, 12), dp(c, 12), dp(c, 12), dp(c, 12));
            close.setBackground(pressable(c, CLOSE_BG, 999, 0, 0));
            close.setContentDescription("Close");
            close.setFocusable(true);
            close.setClickable(true);
            close.setOnClickListener(v -> d.dismiss());
            head.addView(close, new LinearLayout.LayoutParams(dp(c, 44), dp(c, 44)));
            LinearLayout.LayoutParams headL = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
            headL.topMargin = dp(c, 10);
            root.addView(head, headL);

            // the rest scrolls: a phone held sideways is short
            scroll = new ScrollView(c);
            scroll.setFillViewport(false);
            scroll.setClipToPadding(false);
            LinearLayout body = new LinearLayout(c);
            body.setOrientation(LinearLayout.VERTICAL);
            body.setPadding(0, dp(c, 4), 0, dp(c, 24));
            scroll.addView(body);
            LinearLayout.LayoutParams sl = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
            sl.topMargin = dp(c, 10);
            sl.weight = 1;   // too tall for the screen: only the cards give way
            root.addView(scroll, sl);

            body.addView(continueRow(c), gap(c, 4));
            body.addView(carousel ? strip(c) : grid(c), gap(c, 14));
            // 3DECKER-NX: the chosen card's buttons stay in sight under the cards: at the end of the scroll a tap on a card seemed to do nothing on a phone's screen.
            // Too short for both (held sideways): they scroll with the cards, and a tap brings them into view (select)
            pinned = c.getResources().getConfiguration().screenHeightDp >= PINNED_MIN_DP;
            if (pinned) {
                LinearLayout.LayoutParams pl = gap(c, 4);
                pl.bottomMargin = dp(c, 12);
                root.addView(panel(c), pl);
                body.setPadding(0, dp(c, 4), 0, dp(c, 10));
            } else body.addView(panel(c), gap(c, 14));

            d.setContentView(root);
            dev.peanuts.ui.Rtl.window(d.getWindow());
            d.setCanceledOnTouchOutside(true);
            d.setOnKeyListener((di, k, e) -> {
                if (k != KeyEvent.KEYCODE_BUTTON_B) return false;
                if (e.getAction() == KeyEvent.ACTION_UP) d.dismiss();
                return true;
            });
            Window w = d.getWindow();
            if (w != null) {
                w.setTitle(Lang.any(c, "Consoles"));   // the window's name for TalkBack (on the window: this panel is a plain Dialog with no title view, not a Sheet)
                w.getAttributes().setTitle(Lang.any(c, "Consoles"));
                w.setBackgroundDrawable(new ColorDrawable(Color.TRANSPARENT));
                int screen = c.getResources().getDisplayMetrics().widthPixels;
                w.setLayout(Math.min(screen, dp(c, 720)), ViewGroup.LayoutParams.WRAP_CONTENT);
                w.setGravity(Gravity.BOTTOM | Gravity.CENTER_HORIZONTAL);
                w.setWindowAnimations(android.R.style.Animation_InputMethod);   // up from the bottom edge, back down
                w.addFlags(WindowManager.LayoutParams.FLAG_DIM_BEHIND);
            }
            select(selected, false);
            d.show();
            if (w != null) { PadFocus.watch(w); Lang.watch(w); }
            View first = consoles.get(selected).card;   // a controller starts on the chosen card
            if (first != null && !first.isInTouchMode()) first.requestFocus();
            load();
        }

        private LinearLayout.LayoutParams gap(Context c, int dpTop) {
            LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
            lp.topMargin = dp(c, dpTop);
            return lp;
        }

        // ---- Continue playing ----

        private View continueRow(Context c) {
            continueRow = new LinearLayout(c);
            continueRow.setOrientation(LinearLayout.HORIZONTAL);
            continueRow.setGravity(Gravity.CENTER_VERTICAL);
            continueRow.setMinimumHeight(dp(c, 56));
            continueRow.setPadding(dp(c, 12), dp(c, 12), dp(c, 12), dp(c, 12));
            continueRow.setBackground(pressable(c, ROW, 16, 0, 0));
            continueRow.setFocusable(true);
            continueRow.setClickable(true);
            continueRow.addView(tile(c, R.drawable.ic_play, CORAL, true), new LinearLayout.LayoutParams(dp(c, 40), dp(c, 40)));
            LinearLayout words = new LinearLayout(c);
            words.setOrientation(LinearLayout.VERTICAL);
            continueLabel = text(c, "", 12, PURPLE, 600);
            continueLabel.setSingleLine(true);
            continueLabel.setEllipsize(TextUtils.TruncateAt.END);
            words.addView(continueLabel);
            continueName = text(c, "", 15, TEXT, 600);
            continueName.setSingleLine(true);
            continueName.setEllipsize(TextUtils.TruncateAt.END);
            words.addView(continueName);
            LinearLayout.LayoutParams wl = new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1);
            wl.setMarginStart(dp(c, 12));
            continueRow.addView(words, wl);
            continueRow.setOnClickListener(v -> { Last l = last; if (l == null) return; d.dismiss(); l.play.run(); });
            String[] s1 = dev.peanuts.ui.Library.continueGame(a);
            if (s1 != null) {
                long at = 0;
                try { at = Long.parseLong(s1[2]); } catch (NumberFormatException ignored) { }
                String id = s1[0];
                showLast(new Last("Switch 1", s1[1], at, () -> dev.peanuts.ui.Library.playGame(a, id)));
                // 3DECKER-NX: another console's game may be the last one: the row waits for load(), its room kept (LastGame)
                if (consoles.size() > 1 && LastGame.early(LastGame.read(a), id, at, id.equalsIgnoreCase(dev.peanuts.GameReturn.running(a)), dev.peanuts.GameReturn.runningSwitch2(a), true) != LastGame.SWITCH1) continueRow.setVisibility(View.INVISIBLE);
            } else continueRow.setVisibility(View.GONE);
            return continueRow;
        }

        private void showLast(Last l) {
            last = l;
            if (l == null) { continueRow.setVisibility(View.GONE); return; }
            String label = "Continue playing · " + l.console;   // the table's "Continue playing · {}"
            continueLabel.setText(label);
            continueName.setText(l.name);
            continueRow.setContentDescription(Lang.any(a, label) + ", " + l.name);
            continueRow.setVisibility(View.VISIBLE);
        }

        // ---- The cards ----

        private View grid(Context c) {
            LinearLayout g = new LinearLayout(c);
            g.setOrientation(LinearLayout.VERTICAL);
            int widthDp = Math.min(c.getResources().getConfiguration().screenWidthDp, 720);
            int cols = widthDp >= 600 ? 3 : 2;
            int gap = dp(c, 10);
            LinearLayout row = null;
            for (int i = 0; i < consoles.size(); i++) {
                if (i % cols == 0) {
                    row = new LinearLayout(c);
                    row.setOrientation(LinearLayout.HORIZONTAL);
                    LinearLayout.LayoutParams rl = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
                    if (i > 0) rl.topMargin = gap;
                    g.addView(row, rl);
                }
                LinearLayout.LayoutParams cl = new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.MATCH_PARENT, 1);
                if (i % cols > 0) cl.setMarginStart(gap);
                row.addView(card(c, consoles.get(i), i), cl);
            }
            if (row != null) for (int k = consoles.size() % cols; k > 0 && k < cols; k++) {   // the last row's cards as wide as the others
                LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.MATCH_PARENT, 1);   // not 1 px: a row whose only sized child is 1 px tall made its cards 1 px tall too (All consoles vanished alone on a third row)
                lp.setMarginStart(gap);
                row.addView(new View(c), lp);
            }
            return g;
        }

        /** The carousel: every card in one row, with room at both ends for the first and the last one to stand in the middle */
        private View strip(Context c) {
            android.content.res.Configuration conf = c.getResources().getConfiguration();
            int view = Math.min(c.getResources().getDisplayMetrics().widthPixels, dp(c, 720)) - dp(c, 32), wide = Math.min(dp(c, 250), view * 62 / 100), gap = dp(c, 12);
            strip = new Strip(c);
            strip.step = wide + gap;
            strip.first = selected;
            strip.stopped = i -> { int k = Math.max(0, Math.min(consoles.size() - 1, i)); if (k != selected) select(k, true); else strip.smoothScrollTo(strip.x(k), 0); };
            strip.setLayoutDirection(View.LAYOUT_DIRECTION_LTR);   // the scroll; the row in it follows the language
            strip.setHorizontalScrollBarEnabled(false);
            strip.setOverScrollMode(View.OVER_SCROLL_NEVER);
            strip.setFocusable(false);
            LinearLayout row = new LinearLayout(c);
            row.setLayoutDirection(dev.peanuts.ui.Rtl.direction(c));
            row.setOrientation(LinearLayout.HORIZONTAL);
            row.setPadding((view - wide) / 2, 0, (view - wide) / 2, 0);
            boolean low = conf.screenHeightDp < PINNED_MIN_DP;
            for (int i = 0; i < consoles.size(); i++) {
                LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(wide, ViewGroup.LayoutParams.MATCH_PARENT);
                if (i > 0) lp.setMarginStart(gap);
                row.addView(bigCard(c, consoles.get(i), i, low), lp);
            }
            strip.addView(row);
            return strip;
        }

        /** The carousel's card: the console's picture, name, games and state. The one in the middle opens with a tap or A; another one comes to the middle */
        private View bigCard(Context c, Console k, int index, boolean low) {
            LinearLayout card = new LinearLayout(c);
            card.setOrientation(LinearLayout.VERTICAL);
            card.setGravity(Gravity.CENTER);
            card.setMinimumHeight(dp(c, low ? 150 : 250));
            card.setPadding(dp(c, 14), dp(c, 14), dp(c, 14), dp(c, 14));
            card.setFocusable(true);
            card.setClickable(true);
            FrameLayout picture = new FrameLayout(c);
            picture.setBackground(Ui.round(k.color, dp(c, low ? 18 : 28), 0, 0));
            ImageView i = new ImageView(c);
            Drawable dr = c.getDrawable(k.icon).mutate();
            dr.setTint(INK);
            i.setImageDrawable(dr);
            picture.addView(i, new FrameLayout.LayoutParams(dp(c, low ? 40 : 72), dp(c, low ? 40 : 72), Gravity.CENTER));
            picture.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO_HIDE_DESCENDANTS);
            card.addView(picture, new LinearLayout.LayoutParams(dp(c, low ? 68 : 120), dp(c, low ? 68 : 120)));
            TextView name = text(c, k.name, low ? 17 : 21, TEXT, 700);
            name.setGravity(Gravity.CENTER);
            card.addView(name, gap(c, low ? 6 : 12));
            k.countLine = text(c, "…", 14, TEXT_2, 400);
            k.countLine.setGravity(Gravity.CENTER);
            card.addView(k.countLine, gap(c, 4));
            statusRow(c, k);
            k.statusRow.setGravity(Gravity.CENTER);
            card.addView(k.statusRow, gap(c, 6));
            card.setOnClickListener(v -> { if (index == selected) open(k); else select(index, true); });
            card.setOnFocusChangeListener((v, has) -> { if (has && index != selected) select(index, false); });
            card.setOnKeyListener((v, code, e) -> {
                int key = dev.peanuts.ui.Rtl.key(v, code), to = index + (key == KeyEvent.KEYCODE_DPAD_RIGHT ? 1 : key == KeyEvent.KEYCODE_DPAD_LEFT ? -1 : 0);
                if (to == index) return false;
                if (e.getAction() == KeyEvent.ACTION_DOWN && to >= 0 && to < consoles.size()) consoles.get(to).card.requestFocus();
                return true;   // at an end the focus stays on the card
            });
            k.card = card;
            fill(k);
            return card;
        }

        private View card(Context c, Console k, int index) {
            LinearLayout card = new LinearLayout(c);
            card.setOrientation(LinearLayout.VERTICAL);
            card.setMinimumHeight(dp(c, 118));
            card.setPadding(dp(c, 12), dp(c, 12), dp(c, 12), dp(c, 12));
            card.setFocusable(true);
            card.setClickable(true);
            card.setLongClickable(true);
            LinearLayout top = new LinearLayout(c);
            top.setOrientation(LinearLayout.HORIZONTAL);
            top.setGravity(Gravity.CENTER_VERTICAL);
            top.addView(tile(c, k.icon, k.color, false), new LinearLayout.LayoutParams(dp(c, 40), dp(c, 40)));
            if (k.here) {
                TextView pill = text(c, "You're here", 11, ON_CYAN, 700);
                pill.setSingleLine(true);
                pill.setPadding(dp(c, 8), dp(c, 3), dp(c, 8), dp(c, 3));
                pill.setBackground(Ui.round(CYAN, dp(c, 999), 0, 0));
                LinearLayout.LayoutParams pl = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT);
                pl.setMarginStart(dp(c, 8));
                top.addView(pill, pl);
            }
            card.addView(top);
            TextView name = text(c, k.name, 16, TEXT, 700);
            card.addView(name, gap(c, 8));
            k.countLine = text(c, "…", 13, TEXT_2, 400);
            card.addView(k.countLine, gap(c, 4));
            statusRow(c, k);
            card.addView(k.statusRow, gap(c, 6));
            card.setOnClickListener(v -> {
                long now = SystemClock.uptimeMillis();
                boolean twice = lastTapIndex == index && now - lastTap < DOUBLE_TAP_MS;
                lastTap = now; lastTapIndex = index;
                if (twice) { open(k); return; }
                select(index, true);
            });
            card.setOnLongClickListener(v -> { open(k); return true; });
            k.card = card;
            fill(k);
            return card;
        }

        /** The state's dot and word */
        private void statusRow(Context c, Console k) {
            k.statusRow = new LinearLayout(c);
            k.statusRow.setOrientation(LinearLayout.HORIZONTAL);
            k.statusRow.setGravity(Gravity.CENTER_VERTICAL);
            k.dot = new View(c);
            k.statusRow.addView(k.dot, new LinearLayout.LayoutParams(dp(c, 8), dp(c, 8)));
            k.statusWord = text(c, "", 12, GREY, 600);
            LinearLayout.LayoutParams swl = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT);
            swl.setMarginStart(dp(c, 6));
            k.statusRow.addView(k.statusWord, swl);
        }

        /** A 40 dp rounded tile in the console's color with its icon in dark ink */
        private View tile(Context c, int icon, int color, boolean solid) {
            FrameLayout t = new FrameLayout(c);
            t.setBackground(Ui.round(color, dp(c, 12), 0, 0));
            ImageView i = new ImageView(c);
            Drawable dr = c.getDrawable(icon).mutate();
            dr.setTint(INK);
            i.setImageDrawable(dr);
            i.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);
            t.addView(i, new FrameLayout.LayoutParams(dp(c, 22), dp(c, 22), Gravity.CENTER));
            t.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);
            return t;
        }

        /** The card's count, state and spoken words, from what is known now */
        private void fill(Console k) {
            String count = countWords(k), status = stateWords(k.state);
            k.countLine.setText(count);
            int col = k.state == State.READY ? GREEN : k.state == State.ONE_STEP ? AMBER : GREY;
            k.dot.setBackground(Ui.round(col, dp(a, 4), 0, 0));
            k.statusWord.setTextColor(col);
            k.statusWord.setText(status);
            k.statusRow.setVisibility(k.loading || k.state == State.UNKNOWN ? View.GONE : View.VISIBLE);
            StringBuilder s = new StringBuilder(Lang.any(a, k.name));
            if (k.here) s.append(", ").append(Lang.any(a, "You're here"));
            if (!k.loading) s.append(", ").append(Lang.any(a, count));
            if (!k.loading && k.state != State.UNKNOWN) s.append(", ").append(status);
            k.card.setContentDescription(s.toString());
            k.card.setSelected(consoles.indexOf(k) == selected);
        }

        private String countWords(Console k) {
            if (k.loading) return "…";
            if (k.count == UNKNOWN) return "Open to see your games";
            if (k.ready != UNKNOWN) return k.count + " games · " + k.ready + " ready";   // the table's "{} games · {} ready"
            return k.count == 1 ? Lang.pick(a, "1 game", "1 juego", "1 jogo") : Lang.pick(a, k.count + " games", k.count + " juegos", k.count + " jogos");
        }

        private String stateWords(State s) {
            switch (s) {
                case READY: return Lang.pick(a, "Ready", "Lista", "Pronto");   // the console, so "Lista": the table's "Ready" row says "Listo"
                case ONE_STEP: return "One step left";
                case NO_GAMES: return "No games yet";
                default: return "";
            }
        }

        // ---- The chosen card's actions ----

        private View panel(Context c) {
            panel = new LinearLayout(c);
            panel.setOrientation(LinearLayout.VERTICAL);
            panel.setPadding(dp(c, 14), dp(c, 14), dp(c, 14), dp(c, 14));
            panel.setBackground(Ui.round(ROW, dp(c, 18), 0, 0));
            panelTitle = text(c, "", 14, TEXT, 700);
            panel.addView(panelTitle);
            buttons = new LinearLayout(c);
            buttons.setOrientation(LinearLayout.HORIZONTAL);
            panel.addView(buttons, gap(c, 10));
            return panel;
        }

        private void select(int index, boolean fromTap) {
            selected = index;
            Console k = consoles.get(index);
            for (Console o : consoles) {
                boolean on = o == k;
                o.card.setBackground(pressable(a, CARD, 18, on ? PURPLE : Color.TRANSPARENT, 2));
                o.card.setSelected(on);
                if (strip != null) { o.card.setAlpha(on ? 1f : 0.6f); o.card.setScaleX(on ? 1f : 0.92f); o.card.setScaleY(on ? 1f : 0.92f); }
            }
            if (strip != null && strip.first < 0) strip.smoothScrollTo(strip.x(index), 0);   // not before its first layout (Strip.first)
            panelTitle.setText(k.name);
            buttons.removeAllViews();
            addButton("Open", true, () -> open(k));
            if (k.add != null) addButton("Add games", false, () -> { d.dismiss(); k.add.run(); });   // none where adding games is the emulator's own list (the same as Open)
            if (k.picture != null) addButton("Picture", false, () -> { d.dismiss(); k.picture.run(); });
            if (k.pad != null) addButton("Buttons", false, () -> { d.dismiss(); k.pad.run(); });
            if (k.settings != null) addButton(k.settingsWord, false, () -> { d.dismiss(); k.settings.run(); });
            if (fromTap) k.card.performHapticFeedback(android.view.HapticFeedbackConstants.CLOCK_TICK);
            if (fromTap && !pinned && strip == null) scroll.post(() -> scroll.smoothScrollTo(0, panel.getBottom()));
        }

        private void addButton(String word, boolean primary, Runnable r) {
            Context c = a;
            TextView b = text(c, word, primary ? 14 : 13, primary ? ON_PURPLE : TEXT, primary ? 700 : 600);
            b.setGravity(Gravity.CENTER);
            b.setMinHeight(dp(c, 48));
            b.setMaxLines(2);
            b.setEllipsize(TextUtils.TruncateAt.END);
            b.setPadding(dp(c, 6), dp(c, 4), dp(c, 6), dp(c, 4));
            b.setBackground(primary ? pressable(c, PURPLE, 12, 0, 0) : pressable(c, Color.TRANSPARENT, 12, LINE, 1));
            b.setFocusable(true);
            b.setClickable(true);
            b.setOnClickListener(v -> r.run());
            LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.MATCH_PARENT, 1);
            if (buttons.getChildCount() > 0) lp.setMarginStart(dp(c, 8));
            buttons.addView(b, lp);
        }

        private void open(Console k) {
            d.dismiss();
            k.open.run();
        }

        // ---- The numbers ----

        /** Switch 1 at once (Home's library is on this screen); the others on a thread, as they read files and folders */
        private void load() {
            int[] n = dev.peanuts.ui.Library.counts(a);
            boolean keys = dev.peanuts.PeanutsPrefs.hasKeys(a);
            if (n != null) {
                switch1.count = n[0];
                switch1.ready = n[1];
                switch1.state = n[1] > 0 ? State.READY : !keys || n[0] > 0 ? State.ONE_STEP : State.NO_GAMES;   // games to build, or the keys still missing
            } else switch1.state = keys ? State.UNKNOWN : State.ONE_STEP;
            fill(switch1);
            if (consoles.size() == 1) return;
            Context app = a.getApplicationContext();
            new Thread(() -> {
                int s2Count = UNKNOWN, gcCount = UNKNOWN, wiiuCount = UNKNOWN, n3dsCount = UNKNOWN, gbaCount = UNKNOWN, ndsCount = UNKNOWN, n64Count = UNKNOWN, nesCount = UNKNOWN, snesCount = UNKNOWN, segaCount = UNKNOWN, ps1Count = UNKNOWN, pspCount = UNKNOWN, dcCount = UNKNOWN;
                Map<Small.Console, Integer> smallCounts = new java.util.HashMap<>();
                Last best = last;
                if (switch2 != null) {
                    List<AllGamesActivity.S2Game> s2 = AllGamesActivity.s2Games(app);
                    s2Count = s2.size();
                    for (AllGamesActivity.S2Game g : s2) if (g.used > 0 && (best == null || g.used > best.at) && g.canPlay(app)) {
                        best = new Last("Switch 2", g.name, g.used, () -> { if (UpdateRestoreUi.holds(a, ShortcutKeys.SWITCH2, g.titleId) == null) a.startActivity(g.start(a)); });
                    }
                }
                if (all != null) {
                    java.util.Set<String> unread = new java.util.HashSet<>();   // a folder that could not be read now: "no games" would be wrong
                    List<OtherGames.Game> games = OtherGames.scan(app, unread);
                    HiddenConsoles.read(app, AllGamesActivity.s2Games(app), games, unread);
                    int g0 = 0, w0 = 0, t0 = 0, b0 = 0, d0 = 0, s0 = 0, e0 = 0, f0 = 0, h0 = 0, i0 = 0, j0 = 0, k0 = 0;
                    for (OtherGames.Game g : games) {
                        if (OtherGames.GC.equals(g.console)) g0++; else if (OtherGames.WIIU.equals(g.console)) w0++; else if (OtherGames.GBA.equals(g.console)) b0++; else if (OtherGames.NDS.equals(g.console)) d0++; else if (OtherGames.N64K.equals(g.console)) s0++; else if (OtherGames.N3DS.equals(g.console)) t0++;
                        else if (OtherGames.NES.equals(g.console)) e0++; else if (OtherGames.SNES.equals(g.console)) f0++;
                        else if (OtherGames.SEGA.equals(g.console)) h0++; else if (OtherGames.PS1.equals(g.console)) i0++; else if (OtherGames.PSP.equals(g.console)) j0++; else if (OtherGames.DC.equals(g.console)) k0++;
                    }
                    if (gba != null) gbaCount = OwnConsoles.none(app, Gba.FOLDERS) ? UNKNOWN : known(b0, unread.contains(OtherGames.GBA));
                    if (nds != null) ndsCount = OwnConsoles.none(app, Nds.FOLDERS) ? UNKNOWN : known(d0, unread.contains(OtherGames.NDS));
                    if (n64 != null) n64Count = OwnConsoles.none(app, N64.FOLDERS) ? UNKNOWN : known(s0, unread.contains(OtherGames.N64K));
                    if (nes != null) nesCount = OwnConsoles.none(app, Nes.FOLDERS) ? UNKNOWN : known(e0, unread.contains(OtherGames.NES));
                    if (snes != null) snesCount = OwnConsoles.none(app, Snes.FOLDERS) ? UNKNOWN : known(f0, unread.contains(OtherGames.SNES));
                    if (sega != null) segaCount = OwnConsoles.none(app, Sega.FOLDERS) ? UNKNOWN : known(h0, unread.contains(OtherGames.SEGA));
                    if (ps1 != null) ps1Count = OwnConsoles.none(app, Ps1.FOLDERS) ? UNKNOWN : known(i0, unread.contains(OtherGames.PS1));
                    if (psp != null) pspCount = OwnConsoles.none(app, Psp.FOLDERS) ? UNKNOWN : known(j0, unread.contains(OtherGames.PSP));
                    if (dc != null) dcCount = OwnConsoles.none(app, Dc.FOLDERS) ? UNKNOWN : known(k0, unread.contains(OtherGames.DC));
                    for (Small.Console s : small.keySet()) {
                        int n1 = 0;
                        for (OtherGames.Game g : games) if (s.key.equals(g.console)) n1++;
                        smallCounts.put(s, OwnConsoles.none(app, s.folders()) ? UNKNOWN : known(n1, unread.contains(s.key)));
                    }
                    java.io.File ext = app.getExternalFilesDir(null);
                    // a list the emulator has never written (it was never opened) is not known; 3DS games installed from a .cia are not in its folder, so none found is not known either
                    if (gc != null) gcCount = ext != null && new java.io.File(ext, "dolphin/Config/Dolphin.ini").isFile() ? known(g0, unread.contains(OtherGames.GC)) : UNKNOWN;
                    if (wiiu != null) wiiuCount = ext != null && new java.io.File(ext, "cemu/title_list_cache.xml").isFile() ? w0 : UNKNOWN;
                    if (n3ds != null) n3dsCount = t0 > 0 ? t0 : UNKNOWN;
                    Map<String, AllGamesPlay.Entry> played = AllGamesPlay.all(app);
                    // A game screen of ours still running (its own process: Game Boy :retro, Nintendo 64 :n64) holds the game started last on it:
                    // that game is the one to continue, whatever was stamped later (the card used to point at a GameCube game while N64 ran)
                    java.util.Set<String> running = runningProcesses(app);
                    Last runningBest = null;
                    for (OtherGames.Game g : games) {
                        AllGamesPlay.Entry p = played.get(g.console + ":" + g.path);
                        if (p == null || p.last <= 0 || HiddenConsoles.hidden(app, g.console)) continue;
                        String word = Small.of(g.console) != null ? Small.of(g.console).word : OtherGames.GC.equals(g.console) ? "GameCube and Wii" : OtherGames.WIIU.equals(g.console) ? "Wii U" : OtherGames.GBA.equals(g.console) ? "Game Boy"
                                : OtherGames.NDS.equals(g.console) ? "Nintendo DS" : OtherGames.N64K.equals(g.console) ? "Nintendo 64" : OtherGames.NES.equals(g.console) ? "NES" : OtherGames.SNES.equals(g.console) ? "Super Nintendo"
                                : OtherGames.SEGA.equals(g.console) ? "Sega" : OtherGames.PS1.equals(g.console) ? "PlayStation" : OtherGames.PSP.equals(g.console) ? "PSP" : OtherGames.DC.equals(g.console) ? "Dreamcast" : "3DS";
                        // Game Boy, Nintendo DS, NES, Super Nintendo, Sega, PlayStation, PSP and Dreamcast games share the :retro screen
                        String proc = Small.of(g.console) != null || OtherGames.GBA.equals(g.console) || OtherGames.NDS.equals(g.console) || OtherGames.NES.equals(g.console) || OtherGames.SNES.equals(g.console)
                                || OtherGames.SEGA.equals(g.console) || OtherGames.PS1.equals(g.console) || OtherGames.PSP.equals(g.console) || OtherGames.DC.equals(g.console) ? ":retro" : OtherGames.N64K.equals(g.console) ? ":n64" : null;
                        if (proc != null && running.contains(app.getPackageName() + proc) && (runningBest == null || p.last > runningBest.at)) {
                            runningBest = new Last(word, g.name, p.last, () -> OtherGames.start(a, g));
                        }
                        if (best != null && p.last <= best.at) continue;
                        best = new Last(word, g.name, p.last, () -> OtherGames.start(a, g));
                    }
                    if (runningBest != null) best = runningBest;
                }
                final int s2n = s2Count, gcn = gcCount, wun = wiiuCount, tdn = n3dsCount, gbn = gbaCount, dsn = ndsCount, n6n = n64Count, nen = nesCount, snn = snesCount, sgn = segaCount, psn = ps1Count, ppn = pspCount, dcn = dcCount;
                final Last found = best;
                a.runOnUiThread(() -> {
                    if (!d.isShowing()) return;
                    set(switch2, s2n);
                    set(gc, gcn);
                    set(wiiu, wun);
                    set(n3ds, tdn);
                    set(gba, gbn);
                    set(nds, dsn);
                    set(n64, n6n);
                    set(nes, nen);
                    set(snes, snn);
                    set(sega, sgn);
                    set(ps1, psn);
                    set(psp, ppn);
                    set(dc, dcn);
                    for (Map.Entry<Small.Console, Console> s : small.entrySet()) set(s.getValue(), smallCounts.getOrDefault(s.getKey(), UNKNOWN));
                    if (all != null) {
                        int total = 0;
                        boolean known = false;
                        for (Console k : consoles) if (k != all && k.count != UNKNOWN) { total += k.count; known = true; }
                        set(all, known ? total : UNKNOWN);
                    }
                    if (found != last || continueRow.getVisibility() == View.INVISIBLE) showLast(found);
                });
            }, "consoles-sheet").start();
        }

        /** This app's processes running now (an app sees its own in getRunningAppProcesses) */
        private static java.util.Set<String> runningProcesses(Context c) {
            java.util.Set<String> out = new java.util.HashSet<>();
            android.app.ActivityManager am = (android.app.ActivityManager) c.getSystemService(Context.ACTIVITY_SERVICE);
            List<android.app.ActivityManager.RunningAppProcessInfo> list = am == null ? null : am.getRunningAppProcesses();
            if (list != null) for (android.app.ActivityManager.RunningAppProcessInfo i : list) out.add(i.processName);
            return out;
        }

        /** A count of none is not known when a folder of the console could not be read */
        private static int known(int count, boolean unread) { return count == 0 && unread ? UNKNOWN : count; }

        private void set(Console k, int count) {
            if (k == null) return;
            k.loading = false;
            k.count = count;
            k.state = count == UNKNOWN ? State.UNKNOWN : count > 0 ? State.READY : State.NO_GAMES;
            fill(k);
        }
    }

    // ---- Small parts ----

    private static TextView text(Context c, CharSequence s, float sp, int color, int weight) {
        TextView t = new TextView(c);
        t.setText(s);
        t.setTextSize(sp);
        t.setTextColor(color);
        t.setTypeface(Ui.face(weight));
        return t;
    }

    /** A rounded fill (and an outline) with a light touch ripple */
    private static Drawable pressable(Context c, int fill, float radiusDp, int stroke, float strokeDp) {
        GradientDrawable shape = Ui.round(fill, dp(c, radiusDp), stroke, strokeDp > 0 ? dp(c, strokeDp) : 0);
        GradientDrawable mask = new GradientDrawable();
        mask.setColor(Color.BLACK);
        mask.setCornerRadius(dp(c, radiusDp));
        return new RippleDrawable(ColorStateList.valueOf(0x33FFFFFF), shape, mask);
    }
}
