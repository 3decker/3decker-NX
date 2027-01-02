package dev.nxnative.android;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.Intent;
import android.content.res.Configuration;
import android.net.Uri;
import android.os.Bundle;
import android.provider.DocumentsContract;
import android.provider.Settings;
import android.text.TextUtils;
import android.view.Gravity;
import android.view.KeyEvent;
import android.view.View;
import android.view.ViewGroup;
import android.widget.Button;
import android.widget.FrameLayout;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.TextView;
import android.widget.Toast;

import java.io.File;
import java.io.IOException;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;

/**
 * The launcher. Two pages in one activity (so every picker's result comes back here): Home, the short path to playing (pick your dump, prepare it, Play), and Settings
 * (the defaults of every game, GPU driver, folders, the Readiness check, the self-test, logs, the build), opened with the gear in Home's header; Back returns to Home.
 * <p>
 * Home: the All files access card while it is missing, a game being prepared (Ondevice: shown while there is a job), then the games, each a square tile (TileGrid) with its letter or icon, name,
 * state chip and warning badge, no button: a tap opens the game's page (GameSettings: its settings, saves, folders, Prepare again, removal; Play in its header);
 * a state that needs an action (Prepare, Pick it again) is done by tapping its chip. A controller works as in the in-game panel (PadFocus). With no game, a single card says what to do and has Add game. "Add game" takes a dump folder or .nup of any game this APK has a profile for
 * (Profile: one host per game), or a folder that holds several (all added, one summary: addAll): the best pack PackFind finds (the picked pack folder, the app's,
 * beside the game, &lt;id&gt;-work/&lt;any&gt; up to three folders above it) is used when it fits or only needs the automatic shader update, else the app offers to
 * prepare one on the phone (or a card with Prepare, from a folder of games). A game without a profile in this APK is refused with a sentence (Profile.missing),
 * never started.
 * <p>
 * Each page sits in one ScrollView over the drifting bananas, so it scrolls on any screen (the folded phone's outer display, landscape, a split window), at a
 * readable width, centered on a wide window. The activity handles rotation itself (configChanges), so a size change builds the page again (onConfigurationChanged).
 */
public final class MainActivity extends Activity {
    private static final int PICK_GAME = 1, PICK_PACK = 2, PICK_DLL = 3, PICK_DRIVER = 4, PICK_NUP = 5, PICK_NUP_HERE = 6;

    private final List<Game> games = new ArrayList<>();
    private LinearLayout gameBox;   // the game cards (refresh)
    private BananaBackgroundView bananas;   // the drifting bananas behind the screen
    private TextView poppedText;   // Settings › About: "Bananas Popped: n" (null when Settings is not shown)
    private Ui.Setting overlayRow, resRow, capRow, upsRow, sharpRow, drsRow, lsfgRow, gpuRow, updateRow, timeRow;
    public boolean resumed, settingsPage;
    public boolean advancedOpen;   // the Advanced page (AdvancedPage) is open over Settings or a game's page
    private String advancedTitleId, advancedName;   // its game (null: Settings' page for every game)
    public Game settingsGame;   // the game whose settings page shows (GameSettings), else null
    private dev.peanuts.ui.PagePlace libraryPlace;   // PEANUTS: touch scroll of the library under a game page
    private String libraryCover;   // controller focus returns to this game, even if its cover moved
    private dev.peanuts.ui.PagePlace homePlace;   // PEANUTS: touch scroll of Home under Settings (3decker-nx)
    private boolean merged;   // the list's duplicates were merged (Game.collapse) since this activity started
    private File pendingGame;   // a game folder (or .nup) waiting for its pack folder
    private String pendingId;
    private File pendingPackPick;   // the pack folder the user just picked (remembered in Prefs once it is accepted)

    @Override protected void onCreate(Bundle saved) {
        super.onCreate(saved);
        if (saved == null) dev.peanuts.ui.Seasonal.left();   // 3DECKER-NX: a fresh Home (opened again after Back) is a new opening for the fireworks
        Prefs.dropXboxSwap(this);   // PEANUTS: Xbox button label swap removed
        Prefs.capModel(this);   // 3DECKER-NX: stored frame rate caps in FrameCap's model, once (before any screen reads or shares one)
        if (saved != null) settingsPage = saved.getBoolean("settings");
        if (saved != null && saved.getString("game_settings") != null)   // a fold or unfold makes the activity again: the game's settings page stays open
            for (Game g : Game.load(this)) if (g.gameDir.equals(saved.getString("game_settings")) && !GameList.otherProgram(g.titleId, saved.getString("game_settings_id"), g.gameDir)) { settingsGame = g; break; }
        if (saved != null && settingsGame != null) pageBack = saved.getStringArray("page_back");
        FrameLayout frame = new FrameLayout(this);
        bananas = new BananaBackgroundView(this);
        bananas.stopWhenIdle();   // Home stops drawing while nobody uses it (dev.peanuts.ui.Ambient)
        frame.addView(bananas, new FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
        bananas.setOnPop(() -> {   // a popped banana: counted, a light tick, and Settings' counter if it shows
            long n = Prefs.addBananaPopped(this);
            bananas.performHapticFeedback(android.view.HapticFeedbackConstants.CLOCK_TICK);
            if (poppedText != null) poppedText.setText(poppedLine(n));
        });
        dev.peanuts.ui.BottomScreen.onPop(this, () -> { long n = Prefs.addBananaPopped(this); if (poppedText != null) poppedText.setText(poppedLine(n)); });   // PEANUTS: a peanut popped on the bottom screen counts as these do (dev.peanuts.ui.BottomPanel; its own tick)
        setContentView(frame);
        PadFocus.watch(getWindow());   // a controller: the focus frame (PadFocus)
        build();
        if (!onHome()) dev.peanuts.ui.PagePlace.restore(saved, pageScroll());   // PEANUTS: made again (a fold, dark mode, Android ended the process): the page where it was (dev.peanuts.ui.PagePlace)
        else if (saved != null && saved.getInt("home_y", 0) > 0) dev.peanuts.ui.PagePlace.at(saved.getInt("home_y")).restore(pageScroll());   // PEANUTS: Home too, its scroll only (3decker-nx)
        if (saved == null) { setIntent(gated(getIntent())); fromIntent(getIntent()); if (!dev.peanuts.GameReturn.back(this, getIntent())) { dev.peanuts.users.WhoPlaysActivity.appOpened(this, getIntent()); if (Intent.ACTION_MAIN.equals(getIntent().getAction()) && getIntent().hasCategory(Intent.CATEGORY_LAUNCHER) && AllGamesActivity.openHere(this)) AllGamesActivity.open(this); } /* PEANUTS: Home made anew by the app's icon while a game runs (GameReturn); else, opened by the icon, "Who's playing?" first with two users or more (dev.peanuts.users) */ }   // start() reads no_pause from getIntent() too
        if (saved == null) { android.content.Context app = getApplicationContext(); new Thread(() -> dev.peanuts.launch.RecentGames.refresh(app), "peanuts-shortcuts").start(); }   // 3DECKER-NX: the icon's Choose GPU driver before any game was played, in the app's language
        if (saved == null) dev.peanuts.ui.BuildLogUi.sweep(this);   // PEANUTS: the copies of logs made for sharing go after a day
        GpuGl.probe(this, () -> { if (!isFinishing() && settingsGame != null) gameSettingsAgain(); });   // the GPU's name and, before any readiness check, the system driver's facts for the recommendations
        dev.peanuts.ui.Seasonal.splash(this);   // 3DECKER-NX: the launch screen's icon for the next start in the season (Android 13+)
        Updater.onStart(this);   // the release app: a newer release on GitHub opens the update popup (once per process start: not on a resume or a rotation)
        ConsolesPage.start(this);   // 3DECKER-NX: the consoles to have, on a first start or after a change
        if (FollowUp.fromNotification(getIntent())) FollowUp.checkNow(this); else FollowUp.onStart(this);   // 3DECKER-NX: a question from the developer about a report this phone sent (the notification's tap: at once)
        dev.peanuts.ctl.Ctl.attach(this);   // PEANUTS: control commands that waited for this screen run now (they come from dev.peanuts.ctl's own queue, never from this intent)
    }

    @Override protected void onSaveInstanceState(Bundle out) {
        super.onSaveInstanceState(out);
        out.putBoolean("settings", settingsPage);
        if (pageBack != null) out.putStringArray("page_back", pageBack);
        if (settingsGame != null) { out.putString("game_settings", settingsGame.gameDir); out.putString("game_settings_id", settingsGame.titleId); }   // PEANUTS: the title too: a collection's games share one .nup
        if (!onHome()) dev.peanuts.ui.PagePlace.save(out, pageScroll(), advancedOpen);   // PEANUTS: the page's scroll position and focused row (dev.peanuts.ui.PagePlace)
        else if (pageScroll() != null) out.putInt("home_y", pageScroll().getScrollY());   // 3DECKER-NX: Home's scroll, for the activity made again (Android ended it during a game)
    }

    /** Rotation, a window resize: the same page again */
    @Override public void onConfigurationChanged(Configuration c) {
        super.onConfigurationChanged(c);
        libraryPlace = null;   // Home may have a different number of columns
        int y = settingsGame != null ? scrollY() : 0;
        dev.peanuts.ui.PagePlace place = onHome() ? null : dev.peanuts.ui.PagePlace.of(pageScroll());   // PEANUTS: Settings and Advanced keep their place too, and every page its focused row (dev.peanuts.ui.PagePlace)
        build();
        if (settingsGame != null) scrollTo(y);
        if (place != null) place.restore(pageScroll());   // PEANUTS
        if (resumed) { onResumeViews(); if (onHome()) Ondevice.resume(this); }
    }

    /** Home shows (not Settings, not a game's settings page) */
    boolean onHome() { return !settingsPage && settingsGame == null; }

    /** Home ↔ Settings */
    /** The Advanced page in place of the current one (AdvancedPage); Back returns to it */
    public void openAdvanced(String titleId, String name) {
        advancedOpen = true;
        advancedTitleId = titleId;
        advancedName = name;
        dev.peanuts.ui.PagePlace.cover(pageScroll());   // PEANUTS: where the page under Advanced is, for Back (dev.peanuts.ui.PagePlace)
        build();
    }

    public void closeAdvanced() {
        advancedOpen = false;
        build();
        dev.peanuts.ui.PagePlace.uncover(pageScroll());   // PEANUTS: the page back where it was when Advanced opened
        if (resumed) onResumeViews();
    }

    String[] pageBack;   // 3DECKER-NX: where All consoles was when it opened this game's page (GamePageLink), null when the page came from Home

    /** 3DECKER-NX: Back from a game's page or from Settings: Home, or All consoles again when the page came from there */
    private void leavePage() {
        String[] back = pageBack;
        page(false);
        if (back != null) AllGamesActivity.again(this, back);
    }

    public void page(boolean settings) {
        advancedOpen = false;
        pageBack = null;
        if (settingsPage == settings && settingsGame == null) return;
        boolean backFromGame = !settings && settingsGame != null;
        boolean backFromSettings = !settings && settingsPage && settingsGame == null;
        if (settings && onHome() && pageScroll() != null && pageScroll().isInTouchMode()) homePlace = dev.peanuts.ui.PagePlace.of(pageScroll());   // PEANUTS: Home's scroll, for Back from Settings (3decker-nx)
        settingsPage = settings;
        settingsGame = null;
        if (settings) Ondevice.pause(this);   // its card is on Home only: no updates while Settings shows
        if (backFromGame && libraryCover != null) dev.peanuts.ui.Library.restoreCover(this, libraryCover);
        build();
        if (backFromGame) {
            if (libraryPlace != null && pageScroll() != null && pageScroll().isInTouchMode()) libraryPlace.restore(pageScroll());   // PEANUTS
            libraryPlace = null;
            libraryCover = null;
        }
        if (backFromSettings) {   // 3DECKER-NX: Home comes back where it was, not at its top
            if (homePlace != null && pageScroll() != null && pageScroll().isInTouchMode()) homePlace.restore(pageScroll());
            homePlace = null;
        }
        if (resumed) { onResumeViews(); if (!settings) { Ondevice.resume(this); OpinionForm.again(this); } }
    }

    /** A game's settings page (a tap on its tile, GameSettings): a full page in place of Home; Back returns to Home */
    void gameSettings(Game g) {
        if (onHome() && gameBox != null) {
            if (gameBox.isInTouchMode()) libraryPlace = dev.peanuts.ui.PagePlace.of(pageScroll());   // PEANUTS
            libraryCover = g.titleId;
        }
        if (settingsGame == null || !settingsGame.titleId.equalsIgnoreCase(g.titleId)) pageBack = null;
        advancedOpen = false;
        settingsGame = g;
        settingsPage = false;
        Ondevice.pause(this);
        build();
        dev.peanuts.ui.Feel.page(pageRoot(), 0);   // PEANUTS: the page enters (not when it is built again after a choice: gameSettingsAgain)
        if (resumed) onResumeViews();
    }

    /** The game's settings page again, scrolled where it was, while it still shows titleId: a check read off the main thread came back (GameSettings.shaderUpdateCard) */
    void gameSettingsAgainFor(String titleId) {
        if (!isFinishing() && settingsGame != null && settingsGame.titleId.equals(titleId)) gameSettingsAgain();
    }

    /** The game's settings page again after a choice changed its rows, scrolled where it was */
    private void gameSettingsAgain() {
        if (settingsGame == null) return;
        int y = scrollY();
        View f = getCurrentFocus();
        int at = f == null ? -1 : PadFocus.focusables(pageRoot()).indexOf(f);   // a controller's focus stays on the same row after the page is built again
        build();
        scrollTo(y);
        if (at >= 0 && !pageRoot().isInTouchMode()) pageRoot().post(() -> { java.util.ArrayList<View> l = PadFocus.focusables(pageRoot()); if (at < l.size()) l.get(at).requestFocus(); });
    }

    private View pageRoot() { return bananas.getParent() instanceof View ? (View) bananas.getParent() : bananas; }

    /** Controller shortcuts for Home and settings pages. Android handles focus and activation. */
    @Override public boolean dispatchKeyEvent(KeyEvent e) {
        awake();   // input moves Home's background again (dev.peanuts.ui.Ambient)
        int k = e.getKeyCode();
        // PEANUTS begin: handle Home's Settings shortcut before dispatching to the focused view
        if (k == KeyEvent.KEYCODE_BUTTON_X && !settingsPage && settingsGame == null && !advancedOpen) {
            if (e.getAction() == KeyEvent.ACTION_DOWN && e.getRepeatCount() == 0) page(true);
            return true;
        }
        // PEANUTS end
        if (PadFocus.isBack(k) && (settingsPage || settingsGame != null || advancedOpen)) {
            if (e.getAction() == KeyEvent.ACTION_UP) onBackPressed();
            return true;
        }
        int step = PadFocus.tabStep(k);
        if (step != 0 && front != null && onHome() && !advancedOpen) return e.getAction() != KeyEvent.ACTION_DOWN || e.getRepeatCount() != 0 || front.step(step);   // 3DECKER-NX: L and R: the console before or after
        if (step != 0 && settingsGame != null) {
            if (e.getAction() == KeyEvent.ACTION_DOWN && e.getRepeatCount() == 0 && GameSettings.stepTab(settingsGame, step)) gameSettingsTop();
            return true;
        }
        return super.dispatchKeyEvent(e);
    }

    // every touch and stick on Home keeps its background moving; 15 s without one and it stands still (dev.peanuts.ui.Ambient)
    @Override public boolean dispatchTouchEvent(android.view.MotionEvent e) { awake(); return super.dispatchTouchEvent(e); }
    @Override public boolean dispatchGenericMotionEvent(android.view.MotionEvent e) { awake(); return super.dispatchGenericMotionEvent(e); }
    private static void awake() { dev.peanuts.ui.Ambient.poke(android.os.SystemClock.uptimeMillis()); }

    /** The game's page at its top (another tab) */
    public void gameSettingsTop() { if (settingsGame != null) dev.peanuts.ui.Feel.tab(pageRoot(), 2, this::build); }   // PEANUTS: was build(); a tab's tap and L1 / R1 click, and what is under the header and the tabs (children 0 and 1, GameSettings.build) enters

    /** The page's ScrollView (Ui.page: the first view above the bananas) */
    private android.widget.ScrollView pageScroll() {
        FrameLayout frame = (FrameLayout) bananas.getParent();
        return frame.getChildCount() > 1 && frame.getChildAt(1) instanceof android.widget.ScrollView ? (android.widget.ScrollView) frame.getChildAt(1) : null;
    }
    private int scrollY() { android.widget.ScrollView s = pageScroll(); return s == null ? 0 : s.getScrollY(); }
    private void scrollTo(int y) { android.widget.ScrollView s = pageScroll(); if (s != null && y > 0) s.post(() -> s.scrollTo(0, y)); }

    @SuppressWarnings("deprecation")
    @Override public void onBackPressed() {
        if (HomeTour.back()) { OpinionForm.again(this); return; }   // 3DECKER-NX: the Home tour closes first
        if (ReleasePage.back(this)) { OpinionForm.again(this); return; }   // the release page over Home
        if (dev.peanuts.ui.SettingsPage.onBack(this)) return;   // PEANUTS: a tablet's Settings: from a section's page back to the tiles of the sections (dev.peanuts.ui.SettingsPage)
        if (advancedOpen) closeAdvanced();
        else if (settingsPage || settingsGame != null) leavePage();
        else super.onBackPressed();
    }

    /** (Re)builds the current page above the bananas (Ui.page: the same gutter, width and header spacing as every screen; a game's settings page wider on a wide window, for its rail) */
    public void build() {
        FrameLayout frame = (FrameLayout) bananas.getParent();
        if (front != null) { front.gone(); front = null; }
        while (frame.getChildCount() > 1) frame.removeViewAt(1);
        boolean wide = getResources().getConfiguration().screenWidthDp >= 600;
        LinearLayout content = Ui.page(this, frame, settingsGame != null && !advancedOpen && wide ? 1040 : onHome() && !advancedOpen ? HomeFront.pageDp(this) : 900);   // PEANUTS: four covers per row on a handheld (upstream: 640)
        poppedText = null;
        if (settingsGame != null) for (Game x : Game.load(this)) if (x.gameDir.equals(settingsGame.gameDir) && !GameList.otherProgram(x.titleId, settingsGame.titleId, x.gameDir)) { settingsGame = x; break; }   // its folders as they are now (Folders, Import pack)
        if (advancedOpen) { gameBox = null; overlayRow = null; AdvancedPage.build(this, content, advancedTitleId, advancedName, this::closeAdvanced); }
        else if (settingsGame != null) { gameBox = null; overlayRow = null; GameSettings.build(this, content, settingsGame, this::gameSettingsAgain, this::leavePage); }
        else if (settingsPage) buildSettings(content);
        else if (dev.peanuts.ui.BuildsPage.lay(this, content)) { gameBox = null; overlayRow = null; }   // PEANUTS: the Builds page in Home's place while it is open (dev.peanuts.ui.BuildsPage)
        else { buildHome(content); frame.addView(addButton(), addButtonPlace()); dev.peanuts.ui.Seasonal.home(this, frame); }   // 3DECKER: Add game floats at Home's bottom right, as on the Switch 2 side; 3DECKER-NX: the season's snow behind the page, New Year's fireworks once a day (dev.peanuts.ui.Seasonal)
        bananaTaps(frame);
        if (settingsGame != null || settingsPage || advancedOpen) frame.post(() -> {   // a controller (not touch mode): the focus starts on the page's selected tab, else its first row (Home: refresh puts it on the first tile)
            if (frame.isInTouchMode() || getCurrentFocus() != null && frame.hasFocus()) return;
            View v = PadFocus.first(PadFocus.focusables(frame));
            if (v != null) v.requestFocus();
        });
        dev.peanuts.ctl.Ctl.screen();   // PEANUTS: the control interface's status file names the page that shows
        dev.peanuts.ui.DirectCheckUi.page(this, settingsGame == null ? null : settingsGame.titleId);   // 3DECKER-NX: Check data ends with its game's page
    }

    /**
     * A tap on the page where nothing is (no button, no card, no text row with a background) pops the banana behind it (BananaBackgroundView.popAt). The page's
     * ScrollView gets only the touches no child took, and this never takes one: scrolling goes on, and a drag is not a tap.
     */
    private void bananaTaps(FrameLayout frame) {
        android.widget.ScrollView scroll = pageScroll();
        if (scroll == null) return;
        final float slop = android.view.ViewConfiguration.get(this).getScaledTouchSlop();
        final float[] down = new float[3];   // x, y, whether a tap may still follow (1)
        scroll.setOnTouchListener((v, e) -> {
            switch (e.getActionMasked()) {
                case android.view.MotionEvent.ACTION_DOWN:
                    down[0] = e.getX(); down[1] = e.getY(); down[2] = emptyAt(scroll, e.getX(), e.getY()) ? 1 : 0;
                    break;
                case android.view.MotionEvent.ACTION_MOVE:
                    if (Math.abs(e.getX() - down[0]) > slop || Math.abs(e.getY() - down[1]) > slop) down[2] = 0;
                    break;
                case android.view.MotionEvent.ACTION_UP:
                    if (down[2] == 1 && e.getEventTime() - e.getDownTime() < android.view.ViewConfiguration.getLongPressTimeout()) bananas.popAt(e.getX(), e.getY());
                    down[2] = 0;
                    break;
                default:
                    down[2] = 0;
            }
            return false;
        });
    }

    /** No view with a background (a card, a row, a button) is at this point of the scroll view: the bananas show there */
    private static boolean emptyAt(ViewGroup root, float x, float y) {
        for (int i = root.getChildCount() - 1; i >= 0; i--) {
            View c = root.getChildAt(i);
            float cx = x + root.getScrollX() - c.getLeft(), cy = y + root.getScrollY() - c.getTop();
            if (cx < 0 || cy < 0 || cx >= c.getWidth() || cy >= c.getHeight() || c.getVisibility() != View.VISIBLE) continue;
            if (c.getBackground() != null) return false;
            if (c instanceof ViewGroup && !emptyAt((ViewGroup) c, cx, cy)) return false;
        }
        return true;
    }

    /** PEANUTS: the count Peanuts' About shows (dev.peanuts.ui.Cracked, made from these taps), in its words: upstream's line said "Bananas Popped" (n: the taps, now in it) */
    private String poppedLine(long n) { return "Circuits lit: " + java.text.NumberFormat.getIntegerInstance().format(dev.peanuts.ui.Cracked.total(this)); }

    /** The player wiki (its pages are written and kept up to date on the project's site, so the app links to it and keeps no copy) */
    static final String WIKI_URL = "https://github.com/3decker/3decker-NX/blob/main/peanuts-docs/players/faq/README.md";   // 3DECKER-NX: the answers themselves (was the project's first page)   // PEANUTS: this fork's questions and answers, a folder of topic pages whose README is the index (upstream: Banana Native's player wiki, which describes that app's screens and games)

    // PEANUTS begin: FAQ, Settings and the user playing now end Home's bar (dev.peanuts.ui.HomeBar)
    private void headerButtons(LinearLayout bar) {
        // 3DECKER-NX: the other consoles this APK has, each its own launcher over this one: Switch 2 (Asterwake, android/s2lib), GameCube and Wii (Dolphin,
        // android/gclib, its process :gc), Wii U (Cemu, android/wiiulib, its processes :wiiu and :wiiu_emu)
        java.util.List<String> words = new java.util.ArrayList<>(), descriptions = new java.util.ArrayList<>();
        java.util.List<Integer> icons = new java.util.ArrayList<>();
        java.util.List<Runnable> opens = new java.util.ArrayList<>();
        if (S2.present()) { words.add("Switch 2"); descriptions.add("Switch 2 games"); icons.add(R.drawable.ic_switch2); opens.add(() -> ConsoleIntro.open(this, ConsoleIntro.SWITCH2, () -> S2.open(this))); }
        if (Gc.present()) { words.add("GameCube / Wii"); descriptions.add("GameCube and Wii games"); icons.add(R.drawable.ic_gamecube); opens.add(() -> ConsoleIntro.open(this, ConsoleIntro.GC, () -> Gc.open(this))); }
        if (WiiU.present()) { words.add("Wii U"); descriptions.add("Wii U games"); icons.add(R.drawable.ic_wiiu); opens.add(() -> ConsoleIntro.open(this, ConsoleIntro.WIIU, () -> WiiU.open(this))); }
        if (N3ds.present()) { words.add("3DS"); descriptions.add("Nintendo 3DS games"); icons.add(R.drawable.ic_3ds); opens.add(() -> ConsoleIntro.open(this, ConsoleIntro.N3DS, () -> N3ds.open(this))); }   // Azahar, android/3dslib, its process :n3ds
        if (Gba.present()) { words.add("Game Boy"); descriptions.add("Game Boy, Game Boy Color and Game Boy Advance games"); icons.add(R.drawable.ic_gameboy); opens.add(() -> ConsoleIntro.open(this, ConsoleIntro.GBA, () -> Gba.open(this))); }   // 3DECKER-NX: mGBA on LibretroDroid, android/gbalib, its process :retro
        if (Nds.present()) { words.add("Nintendo DS"); descriptions.add("Nintendo DS games"); icons.add(R.drawable.ic_nds); opens.add(() -> ConsoleIntro.open(this, ConsoleIntro.NDS, () -> Nds.open(this))); }   // 3DECKER-NX: melonDS DS on the Game Boy's screen, android/ndslib, its process :retro
        if (Nes.present()) { words.add("NES"); descriptions.add("NES games"); icons.add(R.drawable.ic_nes); opens.add(() -> ConsoleIntro.open(this, ConsoleIntro.NES, () -> Nes.open(this))); }   // 3DECKER-NX: Nestopia on the Game Boy's screen, android/neslib
        if (Snes.present()) { words.add("Super Nintendo"); descriptions.add("Super Nintendo games"); icons.add(R.drawable.ic_snes); opens.add(() -> ConsoleIntro.open(this, ConsoleIntro.SNES, () -> Snes.open(this))); }   // 3DECKER-NX: Supafaust, the same way
        if (Sega.present()) { words.add("Sega"); descriptions.add("Sega games"); icons.add(R.drawable.ic_sega); opens.add(() -> ConsoleIntro.open(this, ConsoleIntro.SEGA, () -> Sega.open(this))); }   // 3DECKER-NX: BlastEm, android/segalib
        if (Ps1.present()) { words.add("PlayStation"); descriptions.add("PlayStation games"); icons.add(R.drawable.ic_ps1); opens.add(() -> ConsoleIntro.open(this, ConsoleIntro.PS1, () -> Ps1.open(this))); }   // 3DECKER-NX: SwanStation, android/ps1lib
        if (Psp.present()) { words.add("PSP"); descriptions.add("PSP games"); icons.add(R.drawable.ic_psp); opens.add(() -> ConsoleIntro.open(this, ConsoleIntro.PSP, () -> Psp.open(this))); }   // 3DECKER-NX: PPSSPP, android/psplib
        if (Dc.present()) { words.add("Dreamcast"); descriptions.add("Dreamcast games"); icons.add(R.drawable.ic_dc); opens.add(() -> ConsoleIntro.open(this, ConsoleIntro.DC, () -> Dc.open(this))); }   // 3DECKER-NX: Flycast, android/dclib
        for (Small.Console s : Small.all()) { words.add(s.word); descriptions.add(dev.peanuts.ui.Lang.format(this, "{} games", s.word)); icons.add(s.icon); opens.add(() -> s.open(this)); }   // 3DECKER-NX: android/smalllib
        if (Gc.present() || WiiU.present() || N3ds.present() || Gba.present()) { words.add("All consoles"); descriptions.add("Games of every console on one page"); icons.add(R.drawable.ic_all_consoles); opens.add(() -> AllGamesActivity.open(this)); }   // 3DECKER-NX: AllGamesActivity, covers of every console; a tap starts the game
        // 3DECKER-NX: a button each only for one or two consoles on a wide screen; with Switch 2, GC / Wii, Wii U, 3DS and All consoles the Fold open
        // (about 880 dp) had no room left beside the library's tools, and FAQ and Settings went off the bar
        if (!HomeFront.shows(this) && (words.size() == 1 || (!words.isEmpty() && words.size() <= 2 && getResources().getConfiguration().screenWidthDp >= 600))) {
            // one console, or two on a wide screen (600 dp or more: the Fold open, a tablet): a button each, its word beside its icon
            for (int i = 0; i < words.size(); i++) {
                Runnable open = opens.get(i);
                dev.peanuts.ui.HomeBar.Item b = dev.peanuts.ui.HomeBar.item(this, icons.get(i), words.get(i), descriptions.get(i), null, v -> open.run());
                b.word.setText(words.get(i));
                b.word.setVisibility(View.VISIBLE);
                bar.addView(b);
            }
        } else if (!words.isEmpty() && !HomeFront.shows(this)) {   // Home's front has them on the page
            // several on a narrow screen, where a button each would squeeze the title and push FAQ and Settings off the bar: one Consoles button and its sheet
            // (ConsolesSheet: Continue playing, a card per console with its games and state, and Open, Add games and Settings for the chosen one)
            dev.peanuts.ui.HomeBar.Item b = dev.peanuts.ui.HomeBar.item(this, R.drawable.ic_all_consoles, "Consoles", String.join(", ", words) + " games", null,
                    v -> ConsolesSheet.show(this, () -> page(true)));
            b.word.setText("Consoles");
            b.word.setVisibility(View.VISIBLE);
            bar.addView(b);
        }
        bar.addView(dev.peanuts.ui.HomeBar.item(this, R.drawable.ic_wiki, "FAQ",
                "Questions and answers", null, v -> openLink(WIKI_URL)));
        bar.addView(dev.peanuts.ui.HomeBar.item(this, R.drawable.ic_settings, "Settings",
                "Settings (X)", dev.peanuts.ui.BottomScreen.settingsGlyph(this, 14), v -> page(true)));
        bar.addView(dev.peanuts.users.ProfileButton.make(this, () -> page(true)));   // the user playing now, with two users or more: Profile and switching (dev.peanuts.users)
    }
    // PEANUTS end

    private void buildHome(LinearLayout content) {
        overlayRow = null;
        // PEANUTS begin: one bar at the top right (dev.peanuts.ui.HomeBar): the library's Find, Sort, View and Build all and the app's update
        // (dev.peanuts.ui.Library.headerTools; on a phone held upright the library's are the dock's), then FAQ and Settings. Screens off is on the Builds page, where builds are
        LinearLayout trailing = dev.peanuts.ui.Library.headerTools(this);
        headerButtons(trailing);
        // PEANUTS end
        content.addView(dev.peanuts.ui.Library.homeHeader(Ui.header(this, Ui.badge(this, 44), "3decker-NX", (HomeFront.shows(this) ? "" : "Switch 1 · ") + Prefs.homeVersion(), trailing)));   // the build identifier under the title (Prefs.buildId, the part of the overlay's build tag after the app's name), so a screenshot of Home names its build; Settings › About has the full tag   // PEANUTS: rebrand; homeHeader: the build line is no focus stop
        dev.peanuts.ui.Seasonal.lights(this, content);   // 3DECKER-NX: Christmas lights under the top bar (dev.peanuts.ui.Seasonal)
        dev.peanuts.ui.BottomScreen.home(this, () -> page(true));   // PEANUTS: bottom screen (dev.peanuts.ui.BottomScreen)
        Ondevice.attach(this, content, content.getChildCount());   // a game being prepared and its progress (hidden when there is none)
        content.addView(new PrepareStrip(this));   // 3DECKER-NX: the game being prepared, on every console's page (gone while there is none). After it: the first-run setup knows the card above by its place
        fixGap(content, Ui.GAP);
        firstSteps = new LinearLayout(this);   // 3DECKER-NX: the First steps card (FirstSteps), above the games
        firstSteps.setOrientation(LinearLayout.VERTICAL);
        Ui.add(content, firstSteps, 0);
        gameBox = new LinearLayout(this);
        gameBox.setOrientation(LinearLayout.VERTICAL);
        Ui.add(content, gameBox, HomeFront.shows(this) ? 10 : 16);
        if (HomeFront.shows(this)) front = new HomeFront(this, (FrameLayout) bananas.getParent(), content, gameBox);   // 3DECKER-NX: the consoles and the game played last over the games
        if (HiddenConsoles.present(this).isEmpty()) { gameBox.setVisibility(View.GONE); Ui.add(content, ConsolesPage.empty(this), 16); }   // 3DECKER-NX: no console at all (Pieces)
        content.addView(new View(this), new LinearLayout.LayoutParams(1, dp(88)));   // 3DECKER: room under the last row for the floating Add game
        refresh();
    }

    /** 3DECKER: Add game, a round button in the primary color at the bottom right of Home (the Switch 2 side's addButton): a dump from outside the game folder */
    private View addButton() {
        android.widget.ImageView b = new android.widget.ImageView(this);
        b.setImageDrawable(Ui.icon(this, R.drawable.ic_add, R.color.bn_on_banana));
        b.setPadding(dp(15), dp(15), dp(15), dp(15));
        b.setBackground(Ui.round(Ui.col(this, R.color.bn_banana), dp(999), 0, 0));
        b.setElevation(dp(6));
        b.setContentDescription("Add game");
        b.setTooltipText("Add game");
        b.setClickable(true);
        b.setFocusable(true);
        b.setOnClickListener(v -> { if (front == null || !front.add()) addGame(); });   // 3DECKER-NX: to the console Home shows
        dev.peanuts.ui.Library.addButton(this, b);   // 3DECKER-NX: not over the first-run setup's own buttons
        return b;
    }

    private FrameLayout.LayoutParams addButtonPlace() {
        FrameLayout.LayoutParams fl = new FrameLayout.LayoutParams(dp(60), dp(60), android.view.Gravity.END | android.view.Gravity.BOTTOM);
        fl.setMarginEnd(dp(20));
        fl.bottomMargin = dp(20);
        return fl;
    }

    /** The Ondevice card is added without a margin: give it the cards' gap */
    private void fixGap(LinearLayout col, int gapDp) {
        for (int k = 1; k < col.getChildCount(); k++) {
            View v = col.getChildAt(k);
            ViewGroup.LayoutParams p = v.getLayoutParams();
            if (p instanceof LinearLayout.LayoutParams && ((LinearLayout.LayoutParams) p).topMargin == 0) ((LinearLayout.LayoutParams) p).topMargin = dp(gapDp);
        }
    }

    // ---- Settings page ----

    private void buildSettings(LinearLayout content) {
        gameBox = null;
        content.addView(Ui.header(this, Ui.back(this, v -> page(false)), "Settings", null));

        dev.peanuts.ui.LibrarySettings.add(this, content);   // PEANUTS: Settings › Library (folders, keys, fonts, rescan, the companions catalog)
        // Updates first, so the version and the check are easy to find (Updater: the release app also checks at every fresh start)
        Ui.add(content, Ui.section(this, "Updates"), 16);
        LinearLayout upd = settingsCard(content);
        updateRow = new Ui.Setting(this, "🔄", "Check for updates", v -> Updater.checkNow(this)).chevron(this);
        upd.addView(updateRow.view);
        upd.addView(new Ui.Setting(this, "📖", "Questions and answers", v -> openLink(WIKI_URL)).chevron(this)   // PEANUTS: was "Player wiki" (WIKI_URL)
                .value("Building, playing, updating and what to try when something fails (opens the browser)").view);   // PEANUTS

        Ui.add(content, Ui.section(this, "Display"), Ui.SECTION_GAP);
        LinearLayout play = settingsCard(content);
        Ui.add(content, Ui.section(this, "Controls"), Ui.SECTION_GAP);
        LinearLayout ctl = settingsCard(content);
        Ui.add(content, Ui.section(this, "Performance and picture"), Ui.SECTION_GAP);
        LinearLayout perf = settingsCard(content);
        overlayRow = new Ui.Setting(this, "👀", "Overlay", v -> overlayItems())
                .toggle(this, Prefs.overlay(this), (b, on) -> { Prefs.overlay(this, on); refreshSettings(); });
        play.addView(overlayRow.view);
        Ui.Setting pads = new Ui.Setting(this, "", "Controllers", v -> dev.peanuts.controllers.ControllersActivity.open(this)).chevron(this)   // the Controllers page: buttons, set-up, sticks and rumble
                .value(dev.peanuts.controllers.ControllersActivity.summary(this));
        pads.view.removeViewAt(0);   // player 1's controller as it looks, in place of the icon tile
        pads.view.addView(dev.peanuts.controllers.ControllersActivity.picture(this), 0, new LinearLayout.LayoutParams(Ui.dp(this, 104), Ui.dp(this, 80)));   // 0.77: room above for the tilted shoulders
        dev.peanuts.controllers.ControllersActivity.follow(this, pads.view, pads.value);   // a controller that comes or goes while Settings shows
        ctl.addView(pads.view);
        ctl.addView(new Ui.Setting(this, "🎮", "On-screen controller", v -> TouchPage.open(this)).chevron(this)   // its own page: layout, when it shows, look and feel
                .value("Layout, when it shows, size, opacity and vibration").view);
        Ui.Setting rot = new Ui.Setting(this, "🔄", "Screen rotation", null).chevron(this);
        rot.view.setOnClickListener(v -> new dev.peanuts.ui.Sheet(this).setTitle("Screen rotation")
                .setSingleChoiceItems(Prefs.ROTATION_NAMES, Prefs.rotation(this), (d, w) -> { Prefs.rotation(this, w); rot.value(rotationLabel(w)); d.dismiss(); })
                .setNegativeButton("Cancel", null).show());
        rot.value(rotationLabel(Prefs.rotation(this)));
        play.addView(rot.view);
        // How a controller opens the in-game panel (PadPanel); the panel opens by touch with a swipe in from the right edge or Back
        Ui.Setting padPanel = new Ui.Setting(this, "🎛️", "Controller: in-game panel", null).chevron(this);
        padPanel.view.setOnClickListener(v -> new dev.peanuts.ui.Sheet(this).setTitle("Open the in-game panel with a controller")
                .setSingleChoiceItems(PadPanel.OPEN_NAMES, Prefs.panelPad(this), (d, w) -> { Prefs.panelPad(this, w); padPanel.value(padPanelLabel(w)); d.dismiss(); })
                .setNegativeButton("Cancel", null).show());
        padPanel.value(padPanelLabel(Prefs.panelPad(this)));
        ctl.addView(padPanel.view);
        resRow = new Ui.Setting(this, "🖼️", "Resolution", v -> gameRes()).chevron(this);
        perf.addView(resRow.view);
        if (!Profile.anyResolution()) resRow.view.setVisibility(View.GONE);   // no game of this APK has a window_fn or graphics_scale lever: the default would do nothing
        capRow = new Ui.Setting(this, "⏱️", "Frame rate cap", v -> fpsCap()).chevron(this);
        perf.addView(capRow.view);
        perf.addView(Fps30.defaultRow(this).view);   // 3DECKER-NX (Fps30)
        perf.addView(ScreenMode.defaultRow(this).view);   // PEANUTS: Console mode's default for every game
        Ui.Setting light = new Ui.Setting(this, "🪶", "Light mode for entry-level phones", null).chevron(this);   // 3DECKER-NX (LightMode)
        light.view.setOnClickListener(v -> new dev.peanuts.ui.Sheet(this).setTitle("Light mode for entry-level phones").setMessage(LightMode.NOTE)
                .setSingleChoiceItems(LightMode.NAMES, LightMode.mode(this), (d, w) -> { LightMode.mode(this, w); light.value(LightMode.value(this)); d.dismiss(); recreate(); })
                .setNegativeButton("Cancel", null).show());
        light.value(LightMode.value(this));
        perf.addView(light.view);
        perf.addView(ResScale.defaultRow(this).view);   // PEANUTS: Resolution scale's default for every game
        Ui.Setting gpuClock = GpuClock.defaultRow(this);   // 3DECKER-NX (GpuClock)
        perf.addView(BatterySaver.defaultRow(this, () -> gpuClock.value(GpuClock.label(this))).view);   // 3DECKER-NX (BatterySaver)
        perf.addView(gpuClock.view);
        perf.addView(HeatMode.defaultRow(this).view);   // 3DECKER-NX (HeatMode)
        perf.addView(new Ui.Setting(this, "🌡️", "Heat guard", null).toggle(this, ThermalGuard.on(this), (b, on) -> ThermalGuard.on(this, on))   // 3DECKER-NX (ThermalGuard)
                .value("Lowers the resolution scale while the phone is hot").view);
        perf.addView(AutoAdjust.defaultRow(this).view);   // 3DECKER-NX (AutoAdjust)
        perf.addView(AutoTune.defaultRow(this).view);   // 3DECKER-NX (AutoTune)
        perf.addView(Cores.defaultRow(this).view);   // 3DECKER-NX (Cores), the old Use fast cores switch
        // PEANUTS: the Xbox button label swap row is removed (owner 2026-11-26; Prefs.dropXboxSwap)
        upsRow = new Ui.Setting(this, "🔍", "Upscaler", v -> pick("Upscaler", GameUpscaler.MODES, GameUpscaler.mode(this), w -> GameUpscaler.modeDefault(this, w))).chevron(this);
        perf.addView(upsRow.view);
        sharpRow = new Ui.Setting(this, "✨", "FSR sharpness", v -> pick("FSR sharpness", GameUpscaler.SHARP_NAMES, GameUpscaler.sharpIndex(GameUpscaler.sharp(this)),
                w -> GameUpscaler.sharpDefault(this, GameUpscaler.SHARPS[w]))).chevron(this);
        perf.addView(sharpRow.view);
        Ui.Setting crt = new Ui.Setting(this, "📼", "CRT filter", null).chevron(this);   // PEANUTS: the default for every game (CrtFilter)
        crt.view.setOnClickListener(v -> new dev.peanuts.ui.Sheet(this).setTitle("CRT filter")
                .setSingleChoiceItems(CrtFilter.MODES, CrtFilter.mode(this), (d, w) -> { CrtFilter.modeDefault(this, w); crt.value(CrtFilter.label(w)); d.dismiss(); })
                .setNegativeButton("Cancel", null).show());
        crt.value(CrtFilter.label(CrtFilter.mode(this)));
        perf.addView(crt.view);
        if (dev.peanuts.CompanionCrt.supported())   // PEANUTS: the CRT filter on the companion's page too (dev.peanuts.CompanionCrt; Android 13 and later)
            perf.addView(new Ui.Setting(this, "🖥️", "CRT filter on the bottom screen", null).toggle(this, CrtFilter.bottom(this), (b, on) -> CrtFilter.bottom(this, on))
                    .value("The same look on a game's companion screen").view);
        perf.addView(PictureFx.defaultRow(this).view);   // 3DECKER-NX
        perf.addView(PictureFx.defaultTexRow(this).view);   // 3DECKER-NX
        drsRow = new Ui.Setting(this, "📐", "Dynamic resolution", v -> DrsSlider.dialog(this, "", Prefs.drs(this), null, true, w -> Prefs.drsDefault(this, w),
                this::refreshSettings)).chevron(this);
        perf.addView(drsRow.view);
        lsfgRow = new Ui.Setting(this, "✨", "Frame generation", v -> frameGen()).chevron(this);   // 3DECKER-NX: Legacy says (experimental) on the page it opens (Lsfg.title): this title places the row in Speed (SettingsSections)
        perf.addView(lsfgRow.view);
        TextView hint = Ui.small(this, "A game's own settings (tap its tile) override these.");
        hint.setPadding(dp(4), 0, dp(4), 0);
        Ui.add(content, hint, 8);

        Ui.add(content, Ui.section(this, "System"), Ui.SECTION_GAP);
        LinearLayout sys = settingsCard(content);
        gpuRow = new Ui.Setting(this, "🎮", "GPU driver", v -> dev.peanuts.ui.DriverActivity.open(this)).chevron(this);   // PEANUTS: the GPU driver page (dev.peanuts.ui.DriverActivity) in place of GpuDriver.dialog
        sys.addView(gpuRow.view);
        timeRow = new Ui.Setting(this, "🕒", "Time of day", v -> TimeOfDay.dialog(this, this::refreshSettings)).chevron(this);   // the clock the next start gives the game (Prefs.timeOverride → DM_TIME)
        sys.addView(timeRow.view);
        Ui.Setting usersRow = new Ui.Setting(this, "👤", "Users", null).chevron(this);   // the console's users and the one games start with (UsersUi.java)
        usersRow.view.setOnClickListener(v -> UsersUi.dialog(this, () -> usersRow.value(UsersUi.summary(this))));
        usersRow.value(UsersUi.summary(this));
        sys.addView(usersRow.view);
        // PEANUTS(upstream-candidate): global console language row in Settings > System
        Ui.Setting langRow = new Ui.Setting(this, "🌐", "Console language", null).chevron(this);
        langRow.view.setOnClickListener(v -> {
            String[] labels = new String[GameLanguage.CODES.length + 1];
            labels[0] = GameLanguage.label(null, GameSettings.phoneTag());
            System.arraycopy(GameLanguage.NAMES, 0, labels, 1, GameLanguage.NAMES.length);
            String cur = Prefs.consoleLang(this);
            int checked = cur == null ? 0 : 1 + Math.max(0, java.util.Arrays.asList(GameLanguage.CODES).indexOf(cur));
            new dev.peanuts.ui.Sheet(this).setTitle("Console language")
                    .setSingleChoiceItems(labels, checked, (x, w) -> {
                        String picked = w == 0 ? null : GameLanguage.CODES[w - 1];
                        Prefs.consoleLang(this, picked);
                        langRow.value(GameLanguage.label(picked, GameSettings.phoneTag()));
                        x.dismiss();
                    }).setNegativeButton("Cancel", null).show();
        });
        langRow.value(GameLanguage.label(Prefs.consoleLang(this), GameSettings.phoneTag()));
        sys.addView(langRow.view);
        // 3DECKER-NX: the app's own language (dev.peanuts.ui.Lang): Automatic follows the phone, Español shows the pages in Spanish
        Ui.Setting appLang = new Ui.Setting(this, "🗣️", "App language", null).chevron(this);
        appLang.view.setOnClickListener(v -> new dev.peanuts.ui.Sheet(this).setTitle("App language")
                .setSingleChoiceItems(dev.peanuts.ui.Lang.NAMES, java.util.Arrays.asList(dev.peanuts.ui.Lang.CODES).indexOf(dev.peanuts.ui.Lang.code(this)), (d, w) -> {
                    d.dismiss();
                    dev.peanuts.ui.Lang.code(this, dev.peanuts.ui.Lang.CODES[w]);
                    recreate();   // the page again, in the language picked
                }).setNegativeButton("Cancel", null).show());
        appLang.value(dev.peanuts.ui.Lang.NAMES[Math.max(0, java.util.Arrays.asList(dev.peanuts.ui.Lang.CODES).indexOf(dev.peanuts.ui.Lang.code(this)))]);
        sys.addView(appLang.view);
        sys.addView(new Ui.Setting(this, "🎮", "All consoles on Home", null).toggle(this, HomeFront.on(this), (b, on) -> HomeFront.on(this, on))
                .value("Home shows every console and the game you played last. Off: only your Switch 1 games, as before").view);
        Ui.Setting shown = new Ui.Setting(this, "🎮", "Consoles to show", null).chevron(this);
        shown.view.setOnClickListener(v -> HiddenConsoles.sheet(this, () -> shown.value(HiddenConsoles.words(this))));
        sys.addView(shown.value(HiddenConsoles.words(this)).view);
        if (ConsolesPage.here()) sys.addView(new Ui.Setting(this, "🧩", "Installed consoles", v -> ConsolesPage.open(this)).value("Add the ones you want, and free the space of those you do not use").chevron(this).view);   // 3DECKER-NX
        // 3DECKER-NX: the app's icon opens Consoles › All consoles (AllGamesActivity) over Home
        sys.addView(new Ui.Setting(this, "🏠", "Open on All consoles", null).toggle(this, AllGamesActivity.openHere(this), (b, on) -> AllGamesActivity.openHere(this, on))
                .value("The app's icon opens every console's games; Back goes to Home").view);
        Ui.Setting advRow = new Ui.Setting(this, "🛠️", "Advanced", null).chevron(this);   // every switch the host offers, by area, with search (AdvancedPage.java)
        advRow.view.setOnClickListener(v -> AdvancedPage.show(this, null, null, () -> advRow.value(AdvancedSettings.count(this, null) == 0 ? "Search every switch; each starts at Auto" : AdvancedSettings.count(this, null) + " set")));
        advRow.value(AdvancedSettings.count(this, null) == 0 ? "Search every switch; each starts at Auto" : AdvancedSettings.count(this, null) + " set");
        sys.addView(advRow.view);
        sys.addView(new Ui.Setting(this, "📁", "Folders", v -> Folders.dialog(this)).value("Where one game's files, pack and saves are").chevron(this).view);
        sys.addView(new Ui.Setting(this, "🧹", "Storage", v -> StorageUi.dialog(this)).value("Remove leftovers and old files; never saves").chevron(this).view);   // (StorageUi.java)
        // some phones stop or slow a background job once the screen is off (GitHub discussion 58): Home keeps the screen on while preparing (Ondevice), the service its wake lock
        autoBackupRow = new Ui.Setting(this, "🛟", "Automatic save backups", null).toggle(this, AutoBackup.on(this), (b, on) -> { AutoBackup.on(this, on); autoBackupRow(); });   // 3DECKER-NX (AutoBackup)
        autoBackupRow();
        sys.addView(autoBackupRow.view);
        sys.addView(new Ui.Setting(this, "💾", "Saves of every game", v -> SaveBulk.sheet(this)).value("Where they are, export all, import from another emulator").chevron(this).view);   // 3DECKER-NX (SaveBulk)
        sys.addView(new Ui.Setting(this, "🔆", "Keep the screen on while preparing", null).toggle(this, Prefs.keepScreenPreparing(this), (b, on) -> Prefs.keepScreenPreparing(this, on))
                .value("While Home shows a game being prepared").view);   // the game, pack and save folders, kept across updates (Folders.java)

        Ui.add(content, Ui.section(this, "Help"), Ui.SECTION_GAP);
        LinearLayout help = settingsCard(content);
        help.addView(new Ui.Setting(this, "🛟", "A game fails or runs slow", v -> startActivityForResult(AllGamesActivity.reportPick(this), AllGamesActivity.REPORT_PICK))
                .value("Pick the game and tell us what happens").chevron(this).view);   // 3DECKER-NX: the game, then its report as on its own page (onActivityResult)
        help.addView(new Ui.Setting(this, "📋", "Readiness check", v -> startActivityForResult(new Intent(this, ReadinessActivity.class), ReadinessActivity.REQUEST))
                .value("Can this phone run your games?").chevron(this).view);   // (ReadinessActivity.java)
        help.addView(new Ui.Setting(this, "🧪", "Graphics self-test", v -> startActivity(new Intent(this, SelftestActivity.class))).value("Needs no game").chevron(this).view);
        help.addView(new Ui.Setting(this, "📨", "Share log", v -> dev.peanuts.ui.BuildLogUi.shareLog(this, this::shareLog)).value("The newest log").chevron(this).view);   // PEANUTS: the newest build instead, when a build log changed after the newest run (Share build log)
        help.addView(new Ui.Setting(this, "📖", "Tutorial with pictures", v -> TutorialTip.open(this))   // 3DECKER-NX: TutorialTip, the page on the project's site
                .value("Step by step: add games, play, change the GPU driver (opens the browser)").chevron(this).view);
        help.addView(new Ui.Setting(this, "🚀", "Getting started", v -> GettingStarted.show(this, null))   // 3DECKER-NX: GettingStarted, again
                .value("What to do first: keys, your games folder, Prepare, Play").chevron(this).view);
        help.addView(new Ui.Setting(this, "📦", "I come from Peanuts", v -> FromPeanuts.show(this))   // 3DECKER-NX: FromPeanuts
                .value("Use the games you have there without preparing them all again").chevron(this).view);
        help.addView(new Ui.Setting(this, "🗂️", "Files each console reads", v -> ConsoleIntro.guide(this))   // 3DECKER-NX: ConsoleIntro's pages again
                .value("Every console, from NES to Switch 2").chevron(this).view);
        help.addView(new Ui.Setting(this, "🩺", "Check my game files", v -> GameFileScan.open(this))   // 3DECKER-NX: FileCheck over the game folders
                .value("Finds files damaged while copying").chevron(this).view);
        help.addView(new Ui.Setting(this, "🔎", "Does my game work?", v -> GameFinder.open(this))   // 3DECKER-NX: the compatible games list, searched (GameFinder, CompatList)
                .value("Every compatible game and what players report").chevron(this).view);
        help.addView(new Ui.Setting(this, "🙋", "Request a game", v -> openLink(dev.peanuts.ui.AboutData.REQUEST_GAME))   // 3DECKER: Discussions › Ideas
                .value("Ask for a game to be added (opens GitHub Discussions)").chevron(this).view);
        if (!SuggestIdea.ASK_URL.isEmpty()) {   // 3DECKER-NX: an idea for the app, sent with no account (SuggestIdea), and the web help chat
            help.addView(new Ui.Setting(this, "🧾", "Report from another emulator", v -> OtherEmuReport.open(this, null))   // 3DECKER-NX: OtherEmuReport
                    .value("A game you ran in another app, with its logs and pictures").chevron(this).view);
            help.addView(new Ui.Setting(this, "❓", "Ask the developer", v -> AskDevForm.open(this))   // 3DECKER-NX: AskDevForm; the answer comes back in FollowUp's popup
                    .value("A question about the app: the answer comes back here").chevron(this).view);
            if (TeamReplies.any(this)) help.addView(new Ui.Setting(this, "💌", "Answers from the team", v -> TeamReplies.open(this))   // 3DECKER-NX: TeamReplies, once there is one
                    .value("What the team wrote to you about your comments").chevron(this).view);
            help.addView(new Ui.Setting(this, "⭐", "Give us your opinion", v -> OpinionForm.open(this))   // 3DECKER-NX: OpinionForm, which also asks once a week at most
                    .value("Stars and a comment on how the app is going for you").chevron(this).view);
            help.addView(new Ui.Setting(this, "🗳️", "Survey about the app", v -> OpinionForm.survey(this))   // 3DECKER-NX: OpinionForm, which also offers it by itself, twice at most
                    .value("What you like most, and what we should improve").chevron(this).view);
            help.addView(new Ui.Setting(this, "💡", "Suggest an improvement", v -> SuggestIdea.open(this))
                    .value("A new option, a change or a fix: sent to the developer").chevron(this).view);
        }
        help.addView(new Ui.Setting(this, "💬", "Help chat", v -> dev.peanuts.ui.HelpAsk.open(this, helpWays()))   // 3DECKER-NX: HelpAsk, on the phone; the help page on the web is in it
                .value("Answers to common questions, and a way to ask the developer").chevron(this).view);
        help.addView(new Ui.Setting(this, "🔗", "Share 3decker-NX", v -> ShareApp.menu(this))   // 3DECKER-NX: ShareApp, also offered after an opinion
                .value("Pass the link to a friend, or show them a QR code").chevron(this).view);
        if (Gc.present()) {   // 3DECKER-NX: Dolphin's own RetroAchievements (GameCube and Wii; Azahar has none)
            String[] ra = Gc.achievements(this);
            String raLine = ra == null ? dev.peanuts.ui.Lang.any(this, "Off. GameCube and Wii: turn on and log in with your RetroAchievements account")
                    : ra[0].isEmpty() ? dev.peanuts.ui.Lang.any(this, "On, not logged in")
                    : dev.peanuts.ui.Lang.any(this, "Logged in as {}").replace("{}", ra[0]) + ("true".equals(ra[1]) ? " · " + dev.peanuts.ui.Lang.any(this, "Hardcore") : "");
            help.addView(new Ui.Setting(this, "🏆", "Achievements (RetroAchievements)", v -> { if (!Gc.openAchievements(this)) Gc.open(this); }).value(raLine).chevron(this).view);
        }
        if (SamsungTips.samsung()) help.addView(new Ui.Setting(this, "📱", "Samsung tips", v -> SamsungTips.show(this))   // 3DECKER-NX: Game Launcher, Game Booster, Pause USB PD charging
                .value("Game Launcher, Game Booster and charging while you play").chevron(this).view);
        help.addView(new Ui.Setting(this, "🧰", "Tester settings", null).toggle(this, Prefs.testerRows(this), (b, on) -> Prefs.testerRows(this, on))
                .says("Showing the rows made for testing: Advanced resolution, Upscaler and Dynamic resolution", "Hidden: a game with Resolution choices shows just those").view);   // (Prefs.simpleRes)
        if (BuildConfig.NX_RELEASE) {   // a test build always takes adb's commands (Prefs.adbControl); PEANUTS: the Peanuts release has the switch too
            Ui.Setting adb = new Ui.Setting(this, "🛠", "ADB control (debug)", null)
                    .value("Lets adb commands add games, start Prepare and install GPU drivers. Off: only you, in the app");
            adb.toggle(this, Prefs.adbControl(this), (b, on) -> {
                if (on == Prefs.adbControl(this)) return;   // the switch set back to what is stored (below): nothing to do
                if (!on) { Prefs.adbControl(this, false); return; }
                b.setChecked(false);   // stays off until confirmed
                Ui.confirmDanger(this, "Turn ADB control on?", "While it is on, adb, and any other app on this phone, can add games, start Prepare and install or pick a GPU "
                        + "driver through 3decker-NX's launcher, without asking you. A GPU driver is code that runs inside the game. Turn it on only while you use adb, then off again.",   // PEANUTS: rebrand
                        "Turn on", () -> { Prefs.adbControl(this, true); b.setChecked(true); });
            });
            help.addView(adb.view);
        }

        Ui.add(content, Ui.section(this, "About"), Ui.SECTION_GAP);
        LinearLayout about = Ui.add(content, Ui.card(this), 8);
        TextView tag = Ui.chip(this, Prefs.buildTag(this));   // which build this is (also the first line of every log)
        tag.setTextIsSelectable(true);
        about.addView(tag, Ui.wrap());
        poppedText = Ui.small(this, poppedLine(Prefs.bananasPopped(this)));   // the background's bananas pop when tapped (BananaBackgroundView)
        Ui.add(about, poppedText, 10);
        StringBuilder ids = new StringBuilder();   // the games this build includes, so a player can tell whether it has theirs (Profile.missing points here)
        for (Profile p : Profile.all()) ids.append("\n· ").append(p.name).append(" (").append(p.titleId).append(")");
        // 3DECKER-NX: the credits and licence texts are in Settings › About › Licenses (dev.peanuts.ui.AboutData, LegalText) and NOTICE, not in this card
        String basedOn = "3decker-NX is free software under the GPL-3.0-or-later. The open-source licenses and credits are in Settings, About, Licenses.";
        TextView t = Ui.small(this, "Games in this app:" + ids + "\n\n" + basedOn + (BuildConfig.NX_LSFG ? "" : " Built without LSFG."));   // PEANUTS: basedOn above
        t.setTextIsSelectable(true);
        Ui.add(about, t, 10);
        refreshSettings();
        dev.peanuts.ui.SettingsPage.lay(this, content);   // PEANUTS: these rows in ten sections, one shown: a sidebar of them on a wide window, a drawer on a phone (dev.peanuts.ui.SettingsPage)
    }

    /** A settings group's card of rows, under its section label */
    private LinearLayout settingsCard(LinearLayout content) { return Ui.add(content, Ui.listCard(this), 8); }

    /** The settings rows' current values (after a dialog, on resume) */
    private Ui.Setting autoBackupRow;
    /** 3DECKER-NX: Automatic save backups: where the copies go now (the file access may have been allowed or taken away meanwhile), and a last one that failed */
    private void autoBackupRow() {
        if (autoBackupRow == null) return;
        autoBackupRow.says(AutoBackup.where(dev.nxnative.android.Compat.allFiles()), "Off: only the backups you make").status(AutoBackup.trouble(this, games));
    }

    private void refreshSettings() {
        if (overlayRow == null) return;
        autoBackupRow();
        updateRow.value("3decker-NX " + Updater.version(this) + (Updater.available(this) ? "" : " · release app only"));   // PEANUTS: rebrand
        boolean ov = Prefs.overlay(this);
        if (overlayRow.toggle.isChecked() != ov) overlayRow.toggle.setChecked(ov);
        int n = 0;
        for (String[] it : Overlay.ITEMS) if (Prefs.overlayItem(this, it[0])) n++;
        overlayRow.value(ov ? "On · " + n + " of " + Overlay.ITEMS.length + " items" : "Off");
        resRow.value(resLabel());
        capRow.value(capLabel(Prefs.fpsCap(this)));
        upsRow.value(GameUpscaler.MODES[GameUpscaler.mode(this)]);
        sharpRow.value(GameUpscaler.sharpName(GameUpscaler.sharp(this)));
        sharpRow.view.setVisibility(GameUpscaler.mode(this) == GameUpscaler.MODE_FSR ? View.VISIBLE : View.GONE);
        drsRow.value(Prefs.DRS_NAMES[Prefs.drs(this)]);
        lsfgRow.value(!BuildConfig.NX_LSFG ? "Not in this build" : Lsfg.on(this) ? "On · " + Lsfg.engineName(this) + " · " + Lsfg.multiplier(this) + "x" + (Lsfg.engine(this) == 1 && Lsfg.find(this) == null ? " · Lossless.dll missing" : "") : "Off");   // 3DECKER-NX: the engine named
        GpuDriver.Info d = GpuDriver.selected(this);
        gpuRow.value(d == null ? "System" : d.label());
        timeRow.value(TimeOfDay.label(this));
    }

    @Override public void onWindowFocusChanged(boolean focus) {
        super.onWindowFocusChanged(focus);
        awake();   // a focus change (a dialog came or went) moves the background again (dev.peanuts.ui.Ambient)
        if (focus) refreshSettings();   // back from a dialog (GPU driver, Folders, …)
        if (!focus && resumed) DonateAsk.covered();   // 3DECKER-NX: another window came over Home
        if (focus) OpinionForm.again(this);   // 3DECKER-NX: Home was not free (a slow start, another window) when its turn came
    }

    @Override protected void onNewIntent(Intent i) {
        super.onNewIntent(i);
        if (dev.peanuts.GameReturn.back(this, i)) return;   // PEANUTS: the app's icon while a game runs: back to the game, not Home (the launcher's start closed the game's screen above this singleTask root)
        fromIntent(i);
        if (FollowUp.fromNotification(i)) FollowUp.checkNow(this);   // 3DECKER-NX: the question notification's tap (FollowUpJob)
        dev.peanuts.ctl.Ctl.attach(this);   // PEANUTS: as in onCreate
    }

    /** 3DECKER-NX: this resume follows a program switch's start (fromIntent): no automatic save backup now */
    private boolean switchedStart;

    /** adb: am start -n dev.nxnative.android/.MainActivity --es game <game folder> [--es pack <pack folder>] [--es save <save folder>] [--ez run true] adds the game without
     *  the pickers (peanuts-docs/development/android/TESTING.md); --es add_game <folder or .nup> takes Add game's own path instead (gamePicked: all of a folder's games added, Prepare asked); save is the save folder Folders would pick for it (test runs of a play or release app keep away from the user's saves/<id>) */
    private void fromIntent(Intent i) {
        i = gated(i);
        ProgramSwitchActivity.Handoff switched = ProgramSwitchActivity.take(i);   // oe::ExecuteProgram: the next program, which ProgramSwitchActivity checked, starts as Play starts a game
        if (switched != null) {
            Runnable go = () -> { switchedStart = true; startWithDriver(switched.game, switched); };
            if (!Folders.askSave(this, switched.game, go)) go.run();   // 3DECKER-NX: as launch
            return;
        }
        if ((settingsPage || settingsGame != null) && (i.hasExtra("game") || i.hasExtra("add_game") || i.hasExtra("ondevice_dump") || i.hasExtra("ondevice_pause"))) page(false);   // these act on Home's cards
        Ondevice.fromIntent(this, i);   // --es ondevice_dump <dump folder> [--ez ondevice_start true] (Ondevice)
        dev.peanuts.ui.BuildsPage.fromIntent(this, i);   // PEANUTS: a build's notification opens the Builds page (dev.peanuts.ui.BuildsPage)
        GpuDriver.fromIntent(this, i);   // --es gpu_driver_zip <zip> / --es gpu_driver <name | system>
        if (!BuildConfig.NX_RELEASE && i.getBooleanExtra("release_page_sample", false)) Updater.popup(this, ReleasePage.sample(this));   // test builds: --ez release_page_sample true shows the release page with a sample body
        PackUi.fromIntent(this, i);   // test app: --es pack_title <id> --es pack_export <folder> | --es pack_import <zip or folder>
        String fg = i.getStringExtra("frontend_game");   // FrontendLaunch: a game it could not start at once
        if (fg != null) { fromFrontend(new File(fg)); return; }
        String ag = i.getStringExtra("add_game");   // Add game's own path for a picked folder or .nup (gamePicked), without the picker
        if (ag != null) { if (!needAccess(new File(ag))) gamePicked(new File(ag)); return; }
        if (GamePageLink.take(this, i)) return;   // 3DECKER-NX: a Switch 1 game's page, from All consoles
        if (fromSwitch2Taken()) return;   // 3DECKER-NX: a Switch 1 game picked on the Switch 2 side (fromSwitch2)
        String game = i.getStringExtra("game");
        if (game == null) return;
        File dir = new File(game);   // a game folder or a .nup (NUP.md)
        String id;
        try { id = Pack.playableIdOf(dir); } catch (IOException e) { error(e.getMessage()); return; }   // (a Switch 2 Edition this APK runs beside a game it does not)
        String p = i.getStringExtra("pack");
        File pack = p != null ? new File(p) : Folders.packFor(this, dir, id);
        if (pack == null) { error("No pack found for " + id + " next to " + game + "."); return; }
        if (!addWithPack(dir, id, pack)) return;
        String save = i.getStringExtra("save");
        if (save != null) Folders.pickSave(this, id, new File(save).getPath());
        if (i.getBooleanExtra("run", false)) for (Game g : games) if (GameList.samePath(g.gameDir, dir.getPath())) { launch(g); break; }
    }

    /** The intent without its adb control extras (AdbControl) while Prefs.adbControl refuses them: MainActivity is exported, so any app may send them (a toast and a
     *  log line say that some were dropped). Ported from Anka Native 0.2.2 (EddizEge, MIT; its issue #7) */
    private Intent gated(Intent i) {
        if (i == null || Prefs.adbControl(this)) return i;
        List<String> asked = AdbControl.asked(i::hasExtra);
        if (asked.isEmpty()) return i;
        android.util.Log.w("nxnative", "launcher intent from " + getReferrer() + " with " + asked + " ignored: ADB control is off (Settings › Help › ADB control)");
        if (!dev.peanuts.smooth.DevView.plain(this)) dev.peanuts.ui.Toasts.makeText(this, "A command from another app was ignored (Settings › ADB control is off)", Toast.LENGTH_LONG).show();   // PEANUTS: Developer view off: the log only (the line above)
        Intent out = new Intent(i);
        for (String k : asked) out.removeExtra(k);
        return out;
    }

    /** A game a frontend sent that needs the user (FrontendLaunch.ready): its card's Play says what is missing and offers the fix; a new game takes the steps of a picked one */
    private void fromFrontend(File game) {
        if (!onHome()) page(false);
        refresh();   // FrontendLaunch may have added its card
        if (needAccess(game)) return;
        for (Game g : games) if (GameList.samePath(g.gameDir, game.getPath())) { launch(g); return; }
        gamePicked(game);
    }

    @Override protected void onStart() {
        super.onStart();
        dev.peanuts.ui.Seasonal.opened(this);   // 3DECKER-NX: New Year's fireworks each time the app is opened
    }

    /** 3DECKER-NX: every startActivity comes through here: the season's icon waits while another app's page is open (Seasonal) */
    @Override public void startActivityForResult(Intent i, int request, android.os.Bundle options) {
        super.startActivityForResult(i, request, options);
        dev.peanuts.ui.Seasonal.started(this, i);
    }

    @Override protected void onUserLeaveHint() {
        super.onUserLeaveHint();
        dev.peanuts.ui.Seasonal.left();
    }

    @Override protected void onResume() {
        super.onResume();
        resumed = true;
        PsCable.repair(this);   // 3DECKER-NX: a controller read over USB, if its game's process ended without giving it back
        TvFocus.resume(this);   // 3DECKER-NX: the controller comes back from a TV when its game ends
        if (gameBox != null) {   // a card FrontendLaunch added while Home was in the background; 3DECKER-NX: the list parsed off the UI thread
            android.content.Context app = getApplicationContext();
            ExitWatch.BG.execute(() -> {
                int n = Game.load(app).size();
                runOnUiThread(() -> { if (resumed && !isFinishing() && gameBox != null && n != games.size()) refresh(); });
            });
        }
        onResumeViews();
        if (front != null) HomeFront.read(this);   // 3DECKER-NX: back from a game or a folder picked: its time and games
        Ondevice.resume(this);
        OpinionForm.resume(this);   // 3DECKER-NX: as the next one
        OtherEmuReport.resume(this);   // 3DECKER-NX: its form again after a fold made this screen anew
        GameCopy.resume(this);   // how a copy into the app ended, when the screen that started it is gone
        Updater.resume(this);   // back from "Install unknown apps" with an update download waiting
        dev.peanuts.ui.LibrarySettings.resume(this);   // PEANUTS: back from Android's All files access page: a firmware folder picked before the access is read now (GitHub issue #42)
        ExitWatch.resume(this);
        dev.peanuts.play.PlayMode.renew(this);   // the Nextendo game token renewed in the background, so the next Play reads a fresh one
        updateTick();   // a game that ended unexpectedly: "The game stopped unexpectedly", once (and every 2 s while a game runs and Home shows)
        if (ModsPanel.takeRestart(this)) return;   // the in-game panel's Restart: the game again at once, no "How did it run?"
        // 3DECKER-NX: the save of the session that just ended, backed up; never while a program switch's next program starts on that save (its lock: the
        // start would meet the backup). The session stays to be looked at the next time Home shows
        if (switchedStart) switchedStart = false;
        else AutoBackup.afterSession(this, games);
        if (!AutoBackup.say(this, games) && !offerPlayed() && !AfterPlay.ask(this, games) && !MaliApkTip.offer(this) && !ApkTip.offer(this) && !SamsungTips.offer(this)) OpinionForm.later(this); else OpinionForm.notNow();   // 3DECKER-NX: "How did it run?" once after a session of 5 minutes or more; else, on a Mali or PowerVR GPU in another APK, the Mali APK once (MaliApkTip); else, on a Samsung, its game tools once
    }

    public void onResumeViews() {
        if (gameBox != null) dev.peanuts.ui.Library.accessNeeded(this, !dev.nxnative.android.Compat.allFiles() && listNeedsAccess());   // Home: "Allow file access" over its tabs (Library.accessRow)
        awake();   // back on Home: the background moves again (dev.peanuts.ui.Ambient)
        bananas.setRunning(true);
        refreshSettings();
        dev.peanuts.ui.SettingsPage.glancesNow();   // PEANUTS: a phone's cards say what they are set to again (a controller paired in Android's settings meanwhile)
    }

    /** 3DECKER-NX: Home's library lets go of this activity (dev.peanuts.ui.Library.current held it, and with it every view, after Back left the app) */
    @Override protected void onDestroy() {
        dev.peanuts.ui.Library.destroyed(this);
        dev.peanuts.ui.DirectCheckUi.gone(this, isChangingConfigurations());   // 3DECKER-NX: a check of a direct game's data has no Stop without its page
        super.onDestroy();
    }

    /** The bananas stop while the screen is covered (a game, the self-test, settings) or off */
    @Override protected void onPause() {
        resumed = false;
        DonateAsk.left();
        bananas.setRunning(false);
        Ondevice.pause(this);
        ExitWatch.pause();
        TvFocus.pause();
        updateUi.removeCallbacks(updateRun);
        super.onPause();
    }

    // ---- A game card whose shaders are updated in the background (Ondevice.autoUpdate) while it stays playable: its state line carries the update's count and time left,
    // every 2 s while Home shows ("Ready · updating shaders 1,234 / 22,852 · about 12 min left"); when the job is done the cards are checked again ----
    private final java.util.Map<TextView, Game> updating = new java.util.HashMap<>();
    private final android.os.Handler updateUi = new android.os.Handler(android.os.Looper.getMainLooper());
    private final Runnable updateRun = this::updateTick;
    private String updateDone;

    private void updateTick() {
        updateUi.removeCallbacks(updateRun);
        if (!resumed || updating.isEmpty()) return;
        boolean done = false;
        for (java.util.Map.Entry<TextView, Game> e : updating.entrySet()) {
            if (e.getKey().getParent() == null) continue;   // a card of an older list
            Game g = e.getValue();
            Job j = Ondevice.cardJob(this, g);
            if (j == null) {   // no update runs for this card: say why instead of "updating" with no count
                String why = Ondevice.busy(this) ? "Ready · shader update waits for the other game's preparing"
                        : Ondevice.deltaShaders(new File(g.packDir), g.titleId) < 0 ? "Ready · update" : "Ready · shader update starting";
                Ui.status(e.getKey(), why, R.color.bn_leaf);
                continue;
            }
            String s = j.state();
            if (s.equals("done")) {   // once per finished job: a card that still reads as updating after the check is not checked again and again
                String key = j.file.getPath() + ":" + j.file.lastModified();
                if (!key.equals(updateDone)) { updateDone = key; done = true; }
                continue;
            }
            if (j.currentStep().equals("rewrite")) { Ui.status(e.getKey(), s.equals("running") ? "Ready in a few minutes · updating game code" : "Ready · game code update paused", R.color.bn_leaf); continue; }   // (its progress once the rewrite step reports one)
            Ui.status(e.getKey(), ShaderLibs.updatingText(java.util.Locale.getDefault(), j.shadersDone(), j.shadersTotal(), Job.etaText(j.shadersEta()), !s.equals("running")), R.color.bn_leaf);
        }
        if (done) { refresh(); return; }   // the new library is in: the cards' states are checked again ("Ready")
        updateUi.postDelayed(updateRun, 2000);
    }

    private int dp(int v) { return Math.round(v * getResources().getDisplayMetrics().density); }

    /** Home's games: a heading with Add game over one card per game (also over no card while a game is being prepared); with none, a single card that says what to do */
    private LinearLayout firstSteps;
    private HomeFront front;   // 3DECKER-NX: null: turned off, or another page shows

    /** 3DECKER-NX: FirstSteps' All files access step */
    void openAccessSettingsForSteps() { openAccessSettings(); }

    void refresh() {
        updating.clear();
        games.clear();
        games.addAll(Game.load(this));
        if (gameBox == null) return;
        if (!merged && games.size() > 1) {   // a list an older version left with two entries of one game: one card each (GameList.collapse; reads the dumps: off the main thread)
            merged = true;
            new Thread(() -> { if (Game.collapse(this)) runOnUiThread(() -> { if (!isFinishing()) refresh(); }); }, "nx-list-merge").start();
        }
        gameBox.removeAllViews();
        if (firstSteps != null) {   // 3DECKER-NX: First steps, again after each step (keys, access, folder, driver)
            firstSteps.removeAllViews();
            View season = SeasonCard.card(this, this::refresh);   // 3DECKER-NX: New Year's countdown, then Happy {year} (SeasonCard)
            if (season != null) {
                LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT);
                lp.bottomMargin = dp(16);
                firstSteps.addView(season, lp);
            }
            View fs = FirstSteps.card(this, this::refresh);
            if (fs != null) {
                LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT);
                lp.bottomMargin = dp(16);
                firstSteps.addView(fs, lp);
            }
        }
        dev.peanuts.ui.Library.fill(this, gameBox, games, Ondevice.cardView(), Ondevice::shows, this::gameCard, this::manage, this::refresh);   // PEANUTS: the library is Home's game list (the cover grid, the Building filter with the build card and the progress card)
        if (!settingsPage && settingsGame == null && !advancedOpen && !GettingStarted.maybe(this, () -> { if (onHome() && !advancedOpen) HomeTour.maybe(this, this.games.size()); }))   // 3DECKER-NX: Getting started once for a new player, then
            HomeTour.maybe(this, games.size());   // 3DECKER-NX: the Home tour, once
    }

    /**
     * A game's tile (TileGrid): its letter or icon, name, a state chip and, where there is one, a warning badge. No button or icon else: a tap (or a long press) opens
     * the game's page (GameSettings: settings, saves, storage, Play in its header). When the state needs an action (Prepare, Pick it again, Fix the save folder) the
     * state chip itself does it; a reason and its details sit behind a "Why?" badge
     */
    private View gameCard(Game g) {
        LinearLayout c = Ui.card(this);
        c.setGravity(Gravity.CENTER_HORIZONTAL);
        c.setPadding(dp(10), dp(14), dp(10), dp(12));
        TextView tile = Ui.tile(this, g.name, 56);
        c.addView(tile);
        TextView name = Ui.text(this, g.name, 15, R.color.bn_text, 700);
        // the full name, wrapped over as many lines as it needs (the grid row grows with its tallest tile)
        name.setGravity(Gravity.CENTER);
        LinearLayout.LayoutParams np = Ui.fill();
        np.topMargin = dp(8);
        c.addView(name, np);
        GameMeta.loadControl(new File(g.gameDir), Edition.control(this, g), m -> { if (m.icon != null) Ui.tileIcon(tile, m.icon); });   // with the edition switch on, program 1's icon
        boolean other = Profile.of(g.titleId) == null;   // no profile in this APK: it cannot run here (Profile.missing says why)
        TextView st = other ? Ui.status(this, getString(R.string.not_supported_yet), R.color.bn_danger) : Ui.status(this, "Checking\u2026", R.color.bn_text_2);   // PEANUTS: shared unsupported-game label
        st.setTextSize(12);
        st.setGravity(Gravity.CENTER);
        LinearLayout.LayoutParams sp = Ui.wrap();
        sp.topMargin = dp(8);
        c.addView(Ui.pill(st), sp);
        Ui.focusCard(this, c, v -> manage(g));   // the tile's tap and confirm open the game's page
        c.setForeground(Ui.ripple(this, Ui.round(0, dp(20), 0, 0)));   // a pressed state over the tile
        c.setOnLongClickListener(v -> { manage(g); return true; });
        if (other) {   // nothing on this tile can work in this app: the sentence is behind a badge (the page still has its folders, saves and Remove)
            TextView n = Ui.warnChip(this, "Why?", getString(R.string.not_supported_yet), Profile.missing(g.titleId, g.name));   // PEANUTS: shared unsupported-game label
            LinearLayout.LayoutParams wl = Ui.wrap();
            wl.topMargin = dp(8);
            c.addView(n, wl);
            return c;
        }
        // The action a state needs (check sets its label and click); it is never shown as a button: the state chip runs it
        Ui.Action act = Ui.action(this, 0, "", Ui.Kind.PRIMARY, v -> launch(g));
        check(g, st, act, c);
        return c;
    }

    /** Why a game cannot start as it is, in a few words (unfinished or busy pack code, another game build, no current shader library), and whether Prepare fixes it */
    private static final class Problem {
        final String label;
        final boolean prepare;   // Prepare (on the phone, from the dump) makes what is missing
        boolean shadersOnly;   // only the shader library is missing
        boolean playable;      // ... and an older library of the same ABI plays while the update makes it (Pack.playableLibrary)
        boolean legacy;        // ... or only one made before versioned updates, played with a warning (Pack.legacyLibrary)
        boolean anyway;        // Play still starts it after a warning (an untested game version, another version's RomFS: MainActivity.launch)
        boolean resume;        // a Prepare beside the dump stopped part way: the button continues it
        boolean repick;        // the game's file is gone (GameFile): the button picks it again
        File saveGone;         // the picked save folder is gone: the button asks (the app's save, or pick the folder again)
        String savesFolder;    // PEANUTS: the saves folder of Settings › Library is out of reach for this game: the button says why (Folders.savesFolderDialog)
        String reason = "";    // one short line under the state: why, and what the button does
        String detail = "";    // the technical part (what was compared: build IDs, the pack's error, its folder), in the card's Details and the log

        Problem(String label, boolean prepare) { this.label = label; this.prepare = prepare; }
    }

    /** The card's short state when the game cannot start as it is; null when it can */
    private Problem problem(Game g) {
        File pd = new File(g.packDir), gd = new File(g.gameDir);
        File saveGone = Folders.goneSave(this, g);
        if (saveGone != null) {   // a picked save folder that is gone: the start would make a new empty save there, so it asks first
            Problem s = new Problem("Save folder gone", false);
            s.saveGone = saveGone;
            s.reason = GameFile.saveGoneText(saveGone.getName());
            s.detail = saveGone.getPath();
            return s;
        }
        String sf = Folders.savesFolderProblem(this, g);
        if (sf != null) {   // PEANUTS: the saves folder out of reach: the start would refuse, so the card says it before Play
            Problem s = new Problem(DefaultSaves.unreachable(this, dev.peanuts.PeanutsPrefs.saveDir(this)) != null ? "Saves folder out of reach" : "Game's save folder gone", false);   // (only this game's folder gone: the dialog's own title)
            s.savesFolder = sf;
            s.reason = sf;
            s.detail = String.valueOf(dev.peanuts.PeanutsPrefs.saveDir(this));
            return s;
        }
        String gone = gone(g);
        if (gone != null) {   // deleted, moved, renamed (or, for a .nup used where it is, its permission taken back): nothing else can be told
            Problem s = new Problem("Game file gone", false);
            s.repick = true;
            s.reason = GameFile.goneText(gd.getName());
            s.detail = gone;
            return s;
        }
        boolean dump = Ondevice.isDump(gd);
        Pack p;
        String readError = null;
        try { p = Pack.read(pd); } catch (IOException e) { p = null; readError = e.getMessage(); }
        String unfinished = p == null ? null : p.unfinishedModule();
        if (p == null || unfinished != null) {
            // Why it needs preparing, so the card does not only say "Needs preparing": no pack yet, one that cannot be read, code left unfinished, or a Prepare that
            // stopped part way (its job beside the dump: the button continues it rather than asking to start over)
            Job j = stoppedJob(gd, g.titleId);
            Problem s = new Problem(j != null ? "Build not finished" : dump ? "Not prepared yet" : p == null ? "No build" : "Build unfinished", dump || j != null);   // PEANUTS: build text in the player's words (0.1.8)
            s.resume = j != null;
            s.reason = dump || j != null ? PrepareText.needsPreparing(pd.isDirectory() && readError != null && new File(pd, "pack.tsv").isFile(), unfinished != null, j != null)
                    : "This game has no build that fits, and these game files cannot be built from here. Pick a build on the game page under Folders.";
            s.detail = (j != null ? j.statusText(this) + "\n\n" : "") + (readError != null ? readError : unfinished + ".android.key is missing: the rewrite of " + unfinished + " did not finish.")
                    + "\nPack: " + pd + (j != null ? "\n" + j.errorDetail() : "");
            return s;
        }
        if (PackCheck.rewriting(this, pd, gd, p.titleId) != null) return new Problem("Preparing…", false);
        BuildCheck.Result b = BuildCheck.build(p, gd);
        if (!b.ok()) {
            android.util.Log.w("nxnative", g.titleId + " " + g.gameDir + " with pack " + g.packDir + ": " + b.label() + ": " + b.detail);
            Problem s = new Problem(b.label(), dump && (b.kind == BuildCheck.Kind.OTHER_BUILD || b.kind == BuildCheck.Kind.MISSING));   // Prepare makes a pack of the dump's build; it cannot fix unreadable files, an unsupported build or another version's data
            s.anyway = b.kind == BuildCheck.Kind.UNSUPPORTED || b.kind == BuildCheck.Kind.ROMFS;
            s.reason = s.anyway ? "Untested: it may not start or may crash. Play asks first." : s.prepare ? "The pack is for another update of this game. Prepare again rewrites the game's code (a few minutes; shaders are kept)." : "";
            s.detail = b.message + "\n\n" + b.detail + "\nPack: " + pd;
            return s;
        }
        if (Pack.libraryProblem(pd, g.titleId) != null) {
            Problem s = new Problem("Shaders needed", dump);
            s.shadersOnly = true;
            s.playable = Pack.playableLibrary(pd, g.titleId) != null;
            s.legacy = !s.playable && Pack.legacyLibrary(pd, g.titleId) != null;
            if (!s.playable && !s.legacy) {
                int delta = Ondevice.deltaShaders(pd, g.titleId);
                Profile prof = Profile.of(g.titleId);
                if (dump && delta == 0) {
                    s.reason = "Shaders up to date: nothing to translate.";
                } else if (dump && delta > 0 && prof != null) {
                    s.reason = String.format(Locale.getDefault(), "Translating %,d new shaders (the other %,d are reused; code is kept).", delta, prof.shaderTotal - delta);
                } else {
                    s.reason = dump ? "This app version needs new shaders. Prepare shaders translates them from your dump (the game's code is kept)." : "The pack has no shaders for this app version.";
                }
                s.detail = Pack.libraryProblem(pd, g.titleId);
            }
            return s;
        }
        return null;
    }

    /** Why a game's file or folder is gone, for Details; null when it is there (or cannot be told: no All files access for a game read by its path) */
    String gone(Game g) {
        File gd = new File(g.gameDir);
        if (PickedNup.is(this, g.gameDir)) return PickedNup.problem(this, gd);
        boolean readable = dev.nxnative.android.Compat.allFiles() || CopyPlan.inApp(AppStorage.root(this), g.gameDir);
        return GameFile.gone(gd.exists(), readable) ? gd.getPath() + " is not there." : null;
    }

    /** A Prepare of this dump that stopped part way (its job.json beside the dump, not done), else null */
    private static Job stoppedJob(File dump, String titleId) {
        File f = Job.fileOf(DumpCheck.workOf(dump, titleId));
        try {
            Job j = f.isFile() ? Job.read(f) : null;
            return j != null && !"done".equals(j.state()) && !j.state().isEmpty() ? j : null;
        } catch (IOException e) {
            return null;
        }
    }

    /** The card's state, checked off the main thread (NSO headers, the stamp, and for a ready pack the rewriter's key, which hashes the modules) */
    private void check(Game card, TextView st, Ui.Action play, LinearLayout info) {
        new Thread(() -> {
            Game g = Folders.repack(this, card);   // a remembered pack folder that is gone: the usual search instead (app storage first)
            // An APK update whose shaders did not change: the pack's older library becomes this version's by its header (Pack.restamp), before anything else is decided
            dev.peanuts.build.ShaderUpgrade.cleanStale(new File(g.packDir), BuildConfig.NX_DMSH_VK_CHAIN, System.currentTimeMillis());   // PEANUTS: a killed upgrade's .tmp would keep a restamp out of this version's folder
            String restamped = Pack.restamp(new File(g.packDir), g.titleId);
            if (restamped != null) android.util.Log.i("nxnative", g.titleId + ": shader library v-" + restamped + " taken over as v-" + BuildConfig.NX_DMSH_VK_CHAIN + " (restamp)");
            Problem problem = problem(g);
            Boolean ok = null;
            if (problem == null) try { ok = PackCheck.code(this, Pack.read(new File(g.packDir)), new File(g.gameDir)); } catch (IOException e) { ok = null; }
            Boolean code = ok;
            boolean variant = dev.peanuts.build.ModdedBuild.isVariantPack(new File(g.packDir));   // PEANUTS: a build with code mods (a variant's pack): only its own build remakes it (dev.peanuts.build.Prepare.runModded); upstream's background jobs would rewrite it as the game's own pack, without the mods
            boolean own = !variant && Boolean.FALSE.equals(ok) && Ondevice.ownPack(new File(g.gameDir), new File(g.packDir), g.titleId);   // the app's own pack, its code from older tools   // PEANUTS: !variant
            runOnUiThread(() -> {
                if (info.getParent() == null) return;
                // An APK update's new shaders: made in the background with no question when the pack's older library is one the delta manifest knows (Ondevice.autoUpdate)
                if (!variant && problem != null && problem.shadersOnly && problem.prepare) Ondevice.autoUpdate(this, new File(g.gameDir), new File(g.packDir), g.titleId);   // PEANUTS: !variant (above)
                if (problem == null) Ui.status(st, "Ready", R.color.bn_leaf);
                else if (problem.playable && Pack.deltaShaders(new File(g.packDir), g.titleId) < 0) Ui.status(st, "Ready · update", R.color.bn_accent);   // an optional shader update: the game's page offers it (GameSettings.shaderUpdateCard)
                else if (problem.playable) { Ui.status(st, "Ready · updating shaders", R.color.bn_leaf); updating.put(st, g); updateTick(); }   // the count follows (updateTick)
                else if (problem.legacy) Ui.status(st, "Ready · shaders need one update", R.color.bn_accent);
                else Ui.status(st, problem.label, problem.prepare || problem.anyway ? R.color.bn_accent : R.color.bn_danger);
                if (problem != null && !problem.playable && !problem.legacy && (!problem.reason.isEmpty() || !problem.detail.isEmpty())) {   // why, and what the chip does, behind a badge
                    TextView why = Ui.warnChip(this, "Why?", problem.label, problem.reason);
                    why.setOnClickListener(v -> Ui.explain(this, problem.label, problem.reason.isEmpty() ? problem.label : problem.reason, problem.detail).setPositiveButton("OK", null).show());
                    LinearLayout.LayoutParams wl = Ui.wrap();
                    wl.topMargin = dp(6);
                    info.addView(why, wl);
                }
                // an untested build: the tile opens the page; Play there asks first (launch)
                if (problem != null && problem.saveGone != null) {
                    play.setText("Fix the save folder");
                    play.setOnClickListener(v -> Folders.saveGoneDialog(this, g, problem.saveGone));
                    st.setOnClickListener(v -> play.performClick());   // the state chip does what the state needs
                    st.setContentDescription(play.label.getText() + ": " + st.getText());
                }
                if (problem != null && problem.savesFolder != null) {   // PEANUTS: the saves folder out of reach (Settings › Library)
                    play.setText("Fix the saves folder");
                    play.setOnClickListener(v -> Folders.savesFolderDialog(this, g, problem.savesFolder));
                    st.setOnClickListener(v -> play.performClick());
                    st.setContentDescription(play.label.getText() + ": " + st.getText());
                }
                if (problem != null && problem.repick) {
                    play.setText("Pick it again");
                    play.setIcon(R.drawable.ic_add);
                    play.setOnClickListener(v -> relink(g));
                    st.setOnClickListener(v -> play.performClick());   // the state chip does what the state needs
                    st.setContentDescription(play.label.getText() + ": " + st.getText());
                }
                if (problem != null && problem.legacy) {   // Play stays Play; a chip says why the shaders want one more update
                    TextView n = Ui.warnChip(this, "Shaders need one update", "Shaders need one update", ShaderLibs.LEGACY_WARNING);
                    LinearLayout.LayoutParams wl = Ui.wrap();
                    wl.topMargin = dp(6);
                    info.addView(n, wl);
                }
                if (problem != null && problem.prepare && !problem.playable && !problem.legacy) {   // the big button prepares (Ondevice asks first and says what it will make)
                    play.setText(problem.resume ? "Continue preparing" : problem.shadersOnly ? "Prepare shaders" : "Prepare");
                    play.setIcon(R.drawable.ic_build);
                    play.setOnClickListener(v -> { if (!needAccess(new File(g.gameDir))) Ondevice.prepare(this, new File(g.gameDir), false, g.titleId); });
                    st.setOnClickListener(v -> play.performClick());   // the state chip does what the state needs
                    st.setContentDescription(play.label.getText() + ": " + st.getText());
                }
                if (!Boolean.FALSE.equals(code)) return;
                // The app's own pack whose code older tools made (an APK update changed the rewriter or the profile's patches): updated in the background, no question;
                // the card says so like a shader update. Play stays on: the new code is swapped in only when the rewrite is complete
                if (own) {
                    if (Ondevice.autoCodeUpdate(this, new File(g.gameDir), new File(g.packDir))) {
                        Ui.status(st, "Ready in a few minutes · updating game code", R.color.bn_leaf);
                        updating.put(st, g); updateTick();
                    } else Ui.status(st, "Ready · game code update waits", R.color.bn_leaf);   // a game or another job runs (or it was tried this run): the next check starts it
                    return;
                }
                // A pack whose code other tools made shows no chip: it usually runs; the game page offers Prepare again
            });
        }, "nx-pack-check").start();
    }

    /** The game's Manage sheet, also from its progress card while it is being prepared (Ondevice) */
    void manageGame(Game g) { manage(g); }

    /** The optional shader update from the game's page: Home, then Prepare (Ondevice asks first and says what it will make) */
    // PEANUTS: the card's Update shaders opens this fork's build sheet, as the Build again row does (upstream: Ondevice.prepare(this, new File(g.gameDir), true)): a build
    // from the sheet keeps the pack's note, its companion and its builds with mods in step (dev.peanuts.build.Prepare), which upstream's own Prepare card does not know
    void updateShaders(Game g) {
        Runnable sheet = () -> { if (isFinishing() || isDestroyed()) return; page(false); dev.peanuts.ui.GameSheet.open(this, g.titleId); };
        if (dev.peanuts.build.ShaderUpgradeUi.before(this, g.titleId, new File(g.packDir), shaderInputs(g.titleId), false, sheet)) return;   // PEANUTS: an in-place upgrade first (seconds); the sheet then shows what is left
        sheet.run();
    }

    /** A game's page (a tap or long press on its tile; GameSettings): its settings, saves and storage under tabs, Play in its header */
    private void manage(Game g) { GameSettings.open(this, g); }

    /**
     * A game's page, its Saves tab (save backups in &lt;Switch2&gt;/save-backups/&lt;id&gt;/, verified; a restore backs up the current save first: SaveUi, SaveStore) or its
     * Storage tab: Prepare again from a dump, the pack as one .zip out and in (PackUi, PackZip: an import goes into the app's packs/&lt;id&gt; and is checked before
     * it replaces anything), its folders, the home screen shortcut, its log, its facts (title ID, folders) under a closed Details, and Remove game apart at the
     * bottom (its sheet lists the game's files and app data, nothing ticked at first: GameFiles). An action that works on Home's card (Prepare, Remove) goes back to Home first
     */
    void gameTab(LinearLayout content, Game g, boolean savesTab) {
        String noProfile = Profile.missing(g.titleId, g.name);
        if (savesTab) {
            UserSaves.picker(this, content, g);   // PEANUTS: whose save the rows work on, with two or more users (UserSaves, #422)
            LinearLayout saves = Ui.add(content, Ui.listCard(this), 16);
            long autoAt = AutoBackup.last(this, g.titleId);   // 3DECKER-NX: when the last automatic backup was made
            String bl = dev.peanuts.ui.Lang.any(this, SaveUi.backupLine(this, g)) + (autoAt > 0 ? "\n" + dev.peanuts.ui.Lang.any(this, "Last automatic backup: {}").replace("{}",
                    android.text.format.DateUtils.getRelativeTimeSpanString(autoAt, System.currentTimeMillis(), android.text.format.DateUtils.MINUTE_IN_MILLIS)) : "") + AutoBackup.line(this, g);
            saves.addView(new Ui.Setting(this, "💾", "Back up saves", v -> SaveUi.backup(this, g)).value(bl).chevron(this).view);
            saves.addView(new Ui.Setting(this, "♻️", "Restore saves", v -> SaveUi.restoreList(this, g)).value("From a backup; the current save is backed up first").chevron(this).view);
            saves.addView(new Ui.Setting(this, "📥", "Import save", v -> SaveUi.importPick(this, g)).value("A .zip or a save folder").chevron(this).view);
            SaveShare.row(this, saves, g);   // 3DECKER-NX: the save in a folder for other apps
            UserSaves.copyRow(this, saves, g);   // PEANUTS: Copy to another user
            saves.addView(new Ui.Setting(this, "🗑", "Delete save data", v -> SaveUi.delete(this, g)).value("Backed up first; the game starts from the beginning").chevron(this).view);   // PEANUTS
            File save = UserSaves.save(this, g);   // PEANUTS: the picked user's save (upstream: Folders.save)
            TextView where = Ui.add(content, Ui.small(this, "The save: " + (save != null ? save.getPath() : "not set")), 6);
            UserSaves.where(where, g);   // PEANUTS: kept on the picked user's
            SaveShare.where(where, g);   // 3DECKER-NX
            where.setTextSize(12);
            where.setTextIsSelectable(true);
            where.setPadding(dp(4), 0, dp(4), 0);
            return;
        }
        // What the dump holds: base, updates, DLC (DumpLayout.contents, read off the main thread: a .nup's TOC is hashed)
        Ui.add(content, Ui.section(this, "Game files"), 16);
        LinearLayout files = Ui.add(content, Ui.listCard(this), 6);
        TextView reading = Ui.small(this, "Reading the game files…");
        reading.setPadding(dp(10), dp(10), dp(10), dp(10));
        files.addView(reading);
        new Thread(() -> {
            List<DumpLayout.Item> items = DumpLayout.contents(new File(g.gameDir), Profile.of(g.titleId));
            runOnUiThread(() -> {
                if (isFinishing()) return;
                files.removeAllViews();
                for (DumpLayout.Item it : items) {
                    String emoji = it.kind.equals("base") ? "🎮" : it.kind.equals("update") ? "⬆️" : it.kind.equals("dlc") ? "🧩" : "⚠️";
                    Ui.Setting s = new Ui.Setting(this, emoji, it.title, null).value(it.detail);
                    if (it.kind.equals("problem")) s.status(it.title);
                    s.view.setClickable(false);
                    s.view.setFocusable(false);
                    files.addView(s.view);
                }
                dev.peanuts.ui.Feel.added(files);   // PEANUTS: the rows read off the main thread fade in
            });
        }, "nx-game-files").start();
        Ui.add(content, Ui.section(this, "Pack"), 16);
        LinearLayout pack = Ui.add(content, Ui.listCard(this), 6);
        if (Ondevice.isDump(new File(g.gameDir)) && noProfile == null)
            pack.addView(new Ui.Setting(this, "🔁", "Prepare again", v -> { page(false); Ondevice.prepare(this, new File(g.gameDir), true, g.titleId); }).value("Remakes what does not fit").chevron(this).view);
        if (Ondevice.shows(g))   // its card is the progress card: the job's own Manage (Forget, the deletes)
            pack.addView(new Ui.Setting(this, "⏳", "Preparing", v -> { page(false); Ondevice.manageJob(this); }).value("Forget the job or delete its files").chevron(this).view);
        pack.addView(new Ui.Setting(this, "📦", "Export pack…", v -> PackUi.exportPick(this, g)).value("One .zip, into a folder you pick").chevron(this).view);
        if (noProfile == null)
            pack.addView(new Ui.Setting(this, "📲", "Import pack…", v -> PackUi.importPick(this, g)).value("A .zip or a pack folder").chevron(this).view);
        pack.addView(new Ui.Setting(this, "📁", "Folders", v -> Folders.dialog(this, g)).value("Game, pack and save folders").chevron(this).view);
        Ui.add(content, Ui.section(this, "More"), 16);
        LinearLayout more = Ui.add(content, Ui.listCard(this), 6);
        CharSequence played = dev.peanuts.launch.PlayTime.line(this, g.titleId); if (played != null) more.addView(new Ui.Setting(this, "⏱️", "Played", null).value(played).view);   // PEANUTS: total play time (dev.peanuts.launch.PlayTime)
        if (noProfile == null && Shortcuts.supported(this))
            more.addView(new Ui.Setting(this, "🏠", "Add to home screen", v -> Shortcuts.pin(this, g)).value("A shortcut that starts this game").chevron(this).view);
        more.addView(new Ui.Setting(this, "📨", "Share log…", v -> dev.peanuts.ui.BuildLogUi.shareLog(this, g.titleId, g.name, null, () -> shareLog(g.titleId))).value("This game's newest run or build").chevron(this).view);   // PEANUTS: one row asks which (dev.peanuts.ui.BuildLogUi.shareLog; upstream: Share log, shareLog(g.titleId))
        more.addView(new Ui.Setting(this, "📝", "Report this game", v -> ReportIssue.pick(this, g)).value("What works, or a problem, on GitHub").chevron(this).view);   // 3DECKER: the issue form with this phone, driver and settings filled (ReportIssue)
        String lp = Pack.libraryProblem(new File(g.packDir), g.titleId);
        File save = Folders.save(this, g);
        Ui.Details info = Ui.details(this, "Title ID: " + g.titleId + "\nGame: " + (PickedNup.is(this, g.gameDir) ? new File(g.gameDir).getName() + " (.nup used where it is, picked with the file picker)"
                : g.gameDir + (Nup.isNup(new File(g.gameDir)) ? " (.nup)" : "")) + "\nPack: " + g.packDir
                + "\nShaders: " + (lp == null ? "present (" + BuildConfig.NX_DMSH_VK_CHAIN + ")" : lp) + "\nSaves: " + (save != null ? save.getPath() : "not set"));
        info.text.setTextSize(12);
        Ui.add(content, info, 8);
        Ui.add(content, Ui.divider(this), 12, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, dp(1)));
        Ui.add(content, Ui.button(this, "Remove game", Ui.Kind.DANGER, v -> { page(false); confirmRemove(g); }), 12, Ui.wrap());
    }

    private void openAccessSettings() {
        if (Compat.askStorage(this)) return;   // 3DECKER-NX: Android 10 asks the storage permission instead
        try {
            startActivity(new Intent(Settings.ACTION_MANAGE_APP_ALL_FILES_ACCESS_PERMISSION, Uri.parse("package:" + getPackageName())));
        } catch (Exception e) {
            startActivity(new Intent(Settings.ACTION_MANAGE_ALL_FILES_ACCESS_PERMISSION));
        }
    }

    /** A game in app storage (Copy into the app, GameCopy) or a .nup picked in place (PickedNup: its stand-in path is in app storage) is read without All files access */
    public boolean needAccess(File game) { return (game == null || !CopyPlan.inApp(AppStorage.root(this), game.getPath())) && needAccess(); }

    /** Whether Home's access card is worth showing: no game yet, or one that is read where it is by its path */
    private boolean listNeedsAccess() {
        List<Game> l = Game.load(this);
        if (l.isEmpty()) return true;
        for (Game g : l) if (!CopyPlan.inApp(AppStorage.root(this), g.gameDir)) return true;
        return false;
    }

    /** A game copied into the app (Add game › Copy into the app): it is added as a picked one */
    void copied(File game) {
        dev.peanuts.ui.Toasts.makeText(this, "Copied into the app: " + game.getName(), Toast.LENGTH_LONG).show();
        gamePicked(game);
    }

    boolean needAccess() {
        if (dev.nxnative.android.Compat.allFiles()) return false;
        new dev.peanuts.ui.Sheet(this).setTitle("Allow file access").setMessage("The app needs All files access to read your game dump. Allow it, then come back.")
                .setPositiveButton("Open settings", (d, w) -> openAccessSettings()).setNegativeButton("Cancel", null).show();
        return true;
    }

    void pickFolder(int request, String title) {
        dev.peanuts.ui.Toasts.makeText(this, title, Toast.LENGTH_LONG).show();
        Intent i = new Intent(Intent.ACTION_OPEN_DOCUMENT_TREE);
        i.putExtra(DocumentsContract.EXTRA_INITIAL_URI, Uri.parse("content://com.android.externalstorage.documents/document/primary%3A"));
        startActivityForResult(i, request);
    }

    /** Add game: the dump is a folder (base/, updates/) or one .nup file (NUP.md); the user says which, then the system picker opens for it */
    void addGame() {
        if (!Pieces.switch1() && ConsolesPage.need(this, AllGamesActivity.SWITCH, () -> { })) return;
        if (!Pieces.switch1()) { new dev.peanuts.ui.Sheet(this).setMessage(dev.peanuts.ui.Lang.any(this, Pieces.NO_SWITCH1)).setPositiveButton(android.R.string.ok, null).show(); return; }
        addSwitchGame();
    }

    private void addSwitchGame() { ConsoleIntro.open(this, ConsoleIntro.SWITCH, this::addGameNow); }   // 3DECKER-NX: the first time, which files a game can be and the .nup's update

    private void addGameNow() {
        if (!dev.nxnative.android.Compat.allFiles()) { addWithoutAccess(); return; }
        new dev.peanuts.ui.Sheet(this).setTitle("Add game: your dump is…")
                .setItems(new String[] {dev.peanuts.ui.Lang.any(this, "A folder (with your .nup, or with base/, and updates/ if any)"), dev.peanuts.ui.Lang.any(this, "A .nup file, or an NSP Box .nsp file")}, (d, w) -> {
                    if (w == 0) pickFolder(PICK_GAME, "Pick your game's folder (with your .nup, or with base/, and updates/ if any)");
                    else pickNup();
                })
                .setNegativeButton("Cancel", null).show();
    }

    /**
     * Add game without All files access: a .nup is used where it is (PickedNup: the picker's read permission, kept; nothing copied); a dump folder is copied into the
     * app's own storage (GameCopy: the game opens its RomFS files by path, and the picker gives no path); or the user turns All files access on to read dumps where
     * they are
     */
    private void addWithoutAccess() {
        new dev.peanuts.ui.Sheet(this).setTitle("Add game: your dump is…")
                .setItems(new String[] {"A .nup or .nsp file (used where it is)", "A dump folder (copied into the app: a folder needs All files access to be read where it is)",
                        "Allow All files access"}, (d, w) -> {
                    if (w == 0) pickNupHere();
                    else if (w == 1) { dev.peanuts.ui.Toasts.makeText(this, "Pick your dump folder (with base/, and updates/ if any)", Toast.LENGTH_LONG).show(); GameCopy.pickTree(this); }
                    else openAccessSettings();
                })
                .setNegativeButton("Cancel", null).show();
    }

    /** The file picker for a .nup used where it is (PickedNup) */
    void pickNupHere() {
        dev.peanuts.ui.Toasts.makeText(this, "Pick your Switch 1 game's .nup or .nsp file", Toast.LENGTH_LONG).show();
        startActivityForResult(PickedNup.pickIntent(), PICK_NUP_HERE);
    }

    /** The card whose gone file is being picked again (relink): the next picked game goes to it */
    private Game relinkFor;

    /**
     * Pick the file again for a card whose file is gone (GameFile): a .nup with the file picker (used where it is without All files access, by its path with it), a
     * dump folder with the folder picker (All files access). The picked file takes the card's place when it holds the same game (relinkTo)
     */
    void relink(Game g) {
        boolean nup = Nup.extOf(g.gameDir) != null;
        if (!nup && needAccess()) return;
        relinkFor = g;
        if (!nup) pickFolder(PICK_GAME, "Pick " + g.name + "'s dump folder again");
        else if (dev.nxnative.android.Compat.allFiles()) pickNup();
        else pickNupHere();
    }

    /** The picked file in the card's place (its pack, settings and saves stay: they belong to the card and its title ID), when it holds the same game */
    private void relinkTo(Game g, File game) {
        new Thread(() -> {
            String id = null, err;
            try { id = Pack.playableIdOf(game); err = GameFile.relinkProblem(g.titleId, g.name, id, game.getName()); } catch (IOException e) { err = e.getMessage(); }
            if (err == null) {
                synchronized (Game.class) {
                    List<Game> list = Game.load(this);
                    int i = GameFile.index(list, g.gameDir);
                    if (i >= 0) list.set(i, new Game(g.titleId, g.name, game.getPath(), g.packDir, list.get(i).used));
                    else list.add(new Game(g.titleId, g.name, game.getPath(), g.packDir, g.used));
                    Game.save(this, list);
                }
                if (!game.getPath().equals(g.gameDir)) PickedNup.forget(this, new File(g.gameDir));   // the old .nup's permission, when it was one used where it is
            } else if (!game.getPath().equals(g.gameDir)) PickedNup.forget(this, game);   // a picked file of another game: not kept
            String fe = err;
            runOnUiThread(() -> {
                if (isFinishing()) return;
                if (fe != null) { error(fe); return; }
                dev.peanuts.ui.Toasts.makeText(this, g.name + " now uses " + game.getName() + ".", Toast.LENGTH_LONG).show();
                refresh();
            });
        }, "nx-relink").start();
    }

    /** A .nup picked to use where it is: its permission kept and the file opened off the main thread, then added as any picked game */
    private void nupHere(Uri u) {
        new Thread(() -> {
            File f = null;
            String err = null;
            boolean streamed = false, packed = false;   // packed: a .rar, .zip or .7z
            try { f = PickedNup.picked(this, u); } catch (PickedNup.Compressed e) { packed = true; } catch (PickedNup.Streamed e) { err = e.getMessage(); streamed = true; } catch (IOException e) { err = e.getMessage(); }
            File ff = f;
            String fe = err;
            boolean fs = streamed, fp = packed;
            boolean more = ff != null && !dev.nxnative.android.Compat.allFiles() && Nup.mayHaveMore(ff);   // 3DECKER-NX: the files beside it cannot be seen
            runOnUiThread(() -> {
                if (isFinishing()) return;
                if (ff == null) {
                    boolean relinking = relinkFor != null;
                    Game g = relinkFor;
                    relinkFor = null;
                    if (fp) { dev.peanuts.ui.GameSheet.compressed(this, () -> { relinkFor = g; pickNupHere(); }); return; }
                    Runnable plain = () -> {
                        AlertDialog.Builder b = Ui.explain(this, "Cannot use this file", fe, u.toString()).setNegativeButton("OK", null);
                        if (fs) b.setPositiveButton("Copy into the app", (d, w) -> GameCopy.copyNup(this, u));
                        b.show();
                    };
                    if (fs || relinking) plain.run();
                    else consoleCheck(null, u, TitleProbe.nameOf(this, u), plain);   // 3DECKER-NX: an XCI or another console's game says so, not "not a .nup"
                    return;
                }
                if (relinkFor != null) { Game g = relinkFor; relinkFor = null; relinkTo(g, ff); return; }
                pickedUri = u;
                if (more) besideUnseen(ff);
                else addAll(List.of(ff), true);
            });
        }, "nx-pick-nup").start();
    }

    /** 3DECKER-NX: a .nup used where it is without All files access: an update or DLC in a file beside it cannot be seen, and nothing else would say so */
    private void besideUnseen(File game) {
        new dev.peanuts.ui.Sheet(this).setTitle("Allow file access")
                .setMessage("Without All files access the app sees only the file you picked. If this game's update or DLC is in a .nup of its own in the same folder, turn the access on and add the game again: the app uses them together. With Not now, the game is added without them.")
                .setPositiveButton("Open settings", (d, w) -> openAccessSettings())
                .setNegativeButton("Not now", (d, w) -> addAll(List.of(game), true)).show();
    }

    /**
     * The system file picker for a .nup; its document is turned into its /storage path (PathUtil.documentToPath), as a picked folder is. A document without such a path
     * (Recent, Downloads) is used where it is (PickedNup), so the picker asks for a lasting read permission too
     */
    private void pickNup() {
        dev.peanuts.ui.Toasts.makeText(this, "Pick your Switch 1 game's .nup or .nsp file", Toast.LENGTH_LONG).show();
        Intent i = new Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("*/*")
                .addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION | Intent.FLAG_GRANT_PERSISTABLE_URI_PERMISSION);
        i.putExtra(DocumentsContract.EXTRA_INITIAL_URI, Uri.parse("content://com.android.externalstorage.documents/document/primary%3A"));
        startActivityForResult(i, PICK_NUP);
    }

    @Override protected void onActivityResult(int request, int result, Intent data) {
        super.onActivityResult(request, result, data);
        if (dev.peanuts.ui.LibrarySettings.result(this, request, result, data)) return;   // PEANUTS: the library's pickers (keys, folders, the sheet's files)
        if (Ondevice.activityResult(this, request, result, data)) return;
        if (OtherEmuReport.activityResult(this, request, result, data)) return;   // 3DECKER-NX: before the getData check: several files come as ClipData
        if (request == ReadinessActivity.REQUEST) { if (result == ReadinessActivity.FIX_DRIVER) dev.peanuts.ui.DriverActivity.open(this); return; }   // its "Pick a GPU driver"; PEANUTS: the GPU driver page
        if (request == dev.peanuts.ui.DriverActivity.REQUEST_GAME) {   // PEANUTS: refresh the driver label after returning from the game's driver page
            if (settingsGame != null) gameSettingsAgain();
            return;
        }
        if (request == AllGamesActivity.REPORT_PICK) {   // 3DECKER-NX: Help › A game fails or runs slow: the game picked there
            String id = result != RESULT_OK || data == null ? null : data.getStringExtra(AllGamesActivity.REPORT_TITLE);
            if (id == null) return;
            Game g = gameById(id);
            if (g != null && Game.ready(g)) ReportIssue.pick(this, g);
            else FeedbackFlow.build(this, id, data.getStringExtra(AllGamesActivity.REPORT_NAME));   // no build yet: what failed is preparing it
            return;
        }
        if (result != RESULT_OK || data == null || data.getData() == null) return;
        if (request == PICK_DRIVER) { GpuDriver.picked(this, data.getData()); return; }
        if (GameCopy.activityResult(this, request, data)) return;
        if (PackUi.documentResult(this, request, data.getData())) return;
        if (SaveUi.documentResult(this, request, data.getData())) return;
        if (SaveBulk.documentResult(this, request, data.getData())) return;   // 3DECKER-NX: Saves of every game
        if (request == PICK_NUP_HERE) { nupHere(data.getData()); return; }
        if (request == PICK_NUP) {
            String p = PathUtil.documentToPath(data.getData());
            if (p == null) { nupHere(data.getData()); return; }   // Recent, Downloads: no path, but the file can be used where it is (PickedNup)
            pickedUri = null;
            gamePicked(new File(p));
            return;
        }
        if (request == PICK_DLL) {
            String err = Lsfg.install(this, data.getData());
            dev.peanuts.ui.Toasts.makeText(this, err == null ? "Lossless.dll installed" : "Lossless.dll not installed: " + err, Toast.LENGTH_LONG).show();
            return;
        }
        String path = PathUtil.treeToPath(data.getData());
        if (path == null) { error("That folder is not on this phone's storage (" + data.getData() + ")."); return; }
        File dir = new File(path);
        if (Folders.activityResult(this, request, dir)) return;
        if (PackUi.activityResult(this, request, dir)) return;
        if (request == PICK_GAME) { pickedUri = null; gamePicked(dir); }
        else if (request == PICK_PACK && pendingGame != null) { pendingPackPick = dir; addWithPack(pendingGame, pendingId, dir); }
    }

    /**
     * A picked game: one .nup, one dump folder (base/exefs/main.npdm or exefs/main.npdm), or a folder that holds games (PackFind.gamesIn: its .nup files and
     * dump subfolders), all of which are added (addAll); a folder with one game is that game
     */
    private void gamePicked(File game) {
        if (CompressedPick.kind(game) != null) {   // 3DECKER-NX: a .rar was "an empty folder"
            Game g = relinkFor;
            relinkFor = null;
            dev.peanuts.ui.GameSheet.compressed(this, () -> { relinkFor = g; pickNup(); });
            return;
        }
        if (relinkFor != null) { Game g = relinkFor; relinkFor = null; relinkTo(g, game); return; }
        if (Nup.isNup(game) || Nup.wrongCase(game)) { nupPicked(game); return; }
        if (!game.isDirectory() && game.getName().toLowerCase(java.util.Locale.ROOT).matches(".*\\.(xci|nsz|xcz)")) {   // 3DECKER-NX: not read by Add game: which console, and the Library's way
            consoleCheck(game, null, game.getName(), () -> libraryOffer(game, null));
            return;
        }
        if (Pack.npdmOf(game) != null) { addAll(List.of(game), true); return; }
        List<File> found = PackFind.gamesIn(game);
        if (found.size() == 1) { gamePicked(found.get(0)); return; }
        if (found.isEmpty()) {
            // 3DECKER-NX: what is in the folder and where those files go (FolderHelp), not "no main.npdm"
            new Thread(() -> {
                String msg = FolderHelp.words(game, FolderHelp.look(game), dev.peanuts.ui.Lang.spanish(this));
                runOnUiThread(() -> { if (!isFinishing()) error(msg); });
            }, "nx-folder-help").start();
            return;
        }
        addAll(found, false);
    }

    /** A single .nup (NUP.md): its name and access checked here, the rest as every game (addAll) */
    private void nupPicked(File nup) {
        if (Nup.wrongCase(nup)) { error(nup.getName() + ": rename it so that its name ends in \".nup\" or \".nsp\" (lower case); the game and the tools read only that name."); return; }
        if (!Nup.picked(nup) && !nup.canRead()) { error(nup + " cannot be read. Check that All files access is on."); return; }
        addAll(List.of(nup), true);
    }

    /** What the background check of Add game found for one game */
    private static final class Pick {
        final File game;
        String id, name, error;   // error: why it cannot be added (unreadable, no profile in this APK), in a sentence
        String plain;             // an NSP this app does not read (Nsp.Refused): what to tell the player; error is then the technical detail
        boolean unsupported;      // no profile in this APK
        boolean dump;             // a dump Prepare starts from (Pack.isDump)
        PackFind.Found pack;      // a pack that plays now or after the automatic shader update (Folders.find), null: none
        DumpLayout.Found found;   // without a pack: the version Prepare would start from, or why it cannot (DumpLayout.find)
        String key;               // its game build (Game.key: title, version, main's build ID), null when it cannot be told
        final List<Game> others = new ArrayList<>();   // Home's entries of the same title that are another dump (GameList.others): the user decides
        Game owner;               // 3DECKER-NX: the listed game this update or DLC file is beside (ownerOf): it is that game's, not a game of its own

        Pick(File game) { this.game = game; name = game.getName(); }
    }

    /** Add game's checks of one pick whose title ID is known (addAll): this app runs it, its pack (Folders.find), Prepare's start, the other dumps of it */
    private void fill(Pick k, boolean single) {
        File g = k.game;
        String why = Profile.missing(k.id, single ? null : g.getName());
        if (why != null) { k.unsupported = true; k.error = why; return; }
        k.name = Profile.of(k.id).name;
        k.dump = Pack.isDump(g);
        String pp = Folders.pickedPack(this, k.id);
        File pd = pp == null ? null : new File(pp);
        try { if (pd != null && !Pack.read(pd).titleId.equals(k.id)) pd = null; } catch (IOException e) { pd = null; }
        k.pack = Folders.find(this, pd, g, k.id);
        if (k.pack == null) k.found = DumpLayout.find(g);   // no pack: whether Prepare can start from it (any layout), or why not (another build, incomplete)
        else if (!k.pack.pack.gameVersion(g).equals(k.pack.pack.version))   // the pack's build under another version number of this dump: the same code, played as it is
            android.util.Log.i("nxnative", "Add game: " + g.getName() + " keeps the pack's build (version " + k.pack.pack.version + ") as version " + k.pack.pack.gameVersion(g) + ": same build IDs, same code");
        k.key = Game.key(g.getPath(), k.id);   // read here, off the main thread: the add takes the keys from the cache
        List<Game> list = Game.load(this);
        for (int i : GameList.others(list, k.id, g.getPath(), k.key, Game::key)) k.others.add(list.get(i));
        android.util.Log.i("nxnative", "Add game: " + g + " (" + k.id + ", " + k.key + "): " + (k.pack == null ? "no usable pack" : "pack " + k.pack.dir + (k.pack.tier == PackFind.READY ? " (ready)" : " (shader update)"))
                + (k.others.isEmpty() ? "" : "; " + k.others.size() + " other dump(s) of it on the list"));
    }

    /**
     * Add game for one or more games: each is identified off the main thread (a .nup's TOC is hashed) with its best pack (Folders.find: the picked folder,
     * the app's, beside the game, &lt;id&gt;-work/&lt;any&gt; above it) and checked (PackCheck.blocking), then added on the main thread. A game with a pack that plays
     * now or after the automatic shader update is added with it, with no question. single: one picked game, as before: a dump without such a pack goes to Prepare
     * (Ondevice asks first; it offers an existing pack folder or Import pack… too), a one-version folder to the pack folder picker, and a problem is one message.
     * Several (a picked folder's games): a dump without a usable pack gets a card with its Prepare button (one job at a time is the user's to start), and one
     * message sums up what was added, what this app cannot run and what needs Prepare.
     * One card per game (GameList): the same file or the same title and build replaces its entry; another dump of a title on the list is asked about (single:
     * replace it or keep both) or kept beside it (several, said in the summary)
     */
    private void addAll(List<File> picked, boolean single) {
        dev.peanuts.ui.Toasts.makeText(this, single ? "Checking " + picked.get(0).getName() + "…" : "Checking " + picked.size() + " games…", Toast.LENGTH_SHORT).show();
        new Thread(() -> {
            List<Pick> out = new ArrayList<>();
            for (File g : picked) {
                Pick k = new Pick(g);
                out.add(k);
                if (Nup.wrongCase(g)) { k.error = g.getName() + ": rename it so that its name ends in \".nup\" or \".nsp\" (lower case)."; continue; }
                if ((k.owner = ownerOf(g)) != null) continue;
                try { k.id = Pack.playableIdOf(g); } catch (IOException e) {   // playableIdOf: program 0, else a program n > 0 this APK runs (a Switch 2 Edition)
                    k.error = e.getMessage();
                    if (e instanceof Nsp.Refused) k.plain = ((Nsp.Refused) e).plain;
                    android.util.Log.w("nxnative", "[RED] Add game: " + g.getName() + ": " + e);
                    continue;
                }
                List<String> members = Pack.nupMembers(g);   // a collection's .nup: a card per game in it, each with its own pack
                fill(k, single && members.size() < 2);
                for (int m = 1; m < members.size(); m++) {
                    Pick o = new Pick(g);
                    o.id = members.get(m);
                    out.add(o);
                    fill(o, false);
                }
            }
            boolean one = single && out.size() == 1;   // a collection picked alone sums up its games as several do
            runOnUiThread(() -> { if (!isFinishing()) added(out, one); });
        }, "nx-add-game").start();
    }

    private void added(List<Pick> picks, boolean single) {
        if (single) {
            Pick k = picks.get(0);
            if (k.owner != null) { attached(k.game, k.owner); return; }
            if (k.error != null) {
                Uri from = pickedUri;
                if (k.unsupported && wrongConsole(k.id, k.game, from, k.game.getName())) return;   // 3DECKER-NX: a Switch 2 game, or one without a profile here
                if (k.plain != null) {
                    Runnable plain = Nsp.ENCRYPTED.equals(k.plain) ? () -> libraryOffer(k.game, from)
                            : () -> Ui.explain(this, "Cannot use this NSP", k.plain, k.error).setPositiveButton("OK", null).show();
                    consoleCheck(k.game, from, k.game.getName(), plain);   // 3DECKER-NX: its ticket says which game it is before anything else
                }
                else error(k.error);
                return;
            }
            askReplace(k.name, k.game, k.others, replace -> {
                if (k.pack != null) { addWithPack(k.game, k.id, k.pack.dir, replace); return; }
                if (replace != null) removeEntries(replace);   // the user chose this dump: the other's card goes now (nothing is deleted), this one's comes with its pack
                if (k.found != null && k.found.error == null) {
                    if (k.found.build >= 0 && k.found.build != k.found.version)
                        android.util.Log.i("nxnative", "Add game: " + k.game.getName() + " " + DumpLayout.name(k.found.version) + " is " + Profile.of(k.id).buildName(k.found.build) + " by its build IDs");
                    Ondevice.prepare(this, k.game, false);
                    return;
                }   // a dump of a supported build: Prepare makes its pack
                if (k.found != null && k.found.otherBuild) { Ondevice.prepare(this, k.game, false); return; }   // a build this app does not list: Prepare says so and offers Try anyway
                pendingGame = k.game;
                pendingId = k.id;
                // Why Prepare cannot start from it (another build than this app's, an incomplete dump), plainly; a pack made elsewhere can still be picked
                String why = k.found != null && k.found.error != null ? k.found.error
                        : "No prepared game was found here, and the app cannot prepare this one as it is. Add the game's NSP or XCI file, or its complete dump folder.";
                if (k.found == null || k.found.error == null) { String bad = DumpLayout.damaged(k.game); if (bad != null) why = bad; }   // 3DECKER-NX: a .nup with a broken index says so
                Ui.explain(this, "This game is not prepared", why + "\n\nIf it was prepared before, tap Pick its folder and choose the folder that has pack.tsv in it.",
                                k.found != null ? k.found.detail : "")
                        .setPositiveButton("OK", null)
                        .setNeutralButton("Pick its folder", (d, w) -> pickFolder(PICK_PACK, "Pick the folder of the prepared game (the one with pack.tsv and shaders/)")).show();
            });
            return;
        }
        List<String> ok = new ArrayList<>(), unsupported = new ArrayList<>(), prepare = new ArrayList<>(), noPack = new ArrayList<>(), failed = new ArrayList<>(), twice = new ArrayList<>();
        for (Pick k : picks) {
            if (k.owner != null) continue;   // 3DECKER-NX: an update or DLC beside its game: the game finds it there (Nup.companions)
            if (k.unsupported) { unsupported.add(k.game.getName() + " (" + k.id + ")"); continue; }
            if (k.error != null) { failed.add(k.plain != null ? k.game.getName() + ": " + k.plain : k.error); continue; }
            if (k.pack != null) {
                String err = add(k.game, k.id, k.pack.dir, null);
                if (err == null) ok.add(k.pack.pack.name.isEmpty() ? k.name : k.pack.pack.name);
                else failed.add(k.game.getName() + ": " + dev.peanuts.ui.Lang.any(this, err));
            } else if (k.dump) {
                cardFor(k.game, k.id);
                prepare.add(k.name);
            } else noPack.add(k.game.getName());
            if (!k.others.isEmpty() && (k.pack != null || k.dump)) twice.add(k.game.getName());
        }
        refresh();
        StringBuilder m = new StringBuilder();
        if (!ok.isEmpty()) m.append("Added: ").append(TextUtils.join(", ", ok)).append(".");
        if (!prepare.isEmpty()) m.append(m.length() > 0 ? "\n\n" : "").append("Not prepared yet: ").append(TextUtils.join(", ", prepare))
                .append(". Tap Prepare on each one's card. They are prepared one at a time.");
        if (!unsupported.isEmpty()) m.append(m.length() > 0 ? "\n\n" : "").append(getString(R.string.not_supported_yet)).append(": ").append(TextUtils.join(", ", unsupported))   // PEANUTS: shared unsupported-game label
                .append(". Install a build that includes them (Settings › About lists the games this one has).");
        if (!noPack.isEmpty()) m.append(m.length() > 0 ? "\n\n" : "").append(dev.peanuts.ui.Lang.format(this, "No prepared game was found for: {}. Add each one on its own, then pick the folder it was prepared in.", TextUtils.join(", ", noPack)));
        if (!failed.isEmpty()) m.append(m.length() > 0 ? "\n\n" : "").append("Not added: ").append(TextUtils.join(" ", failed));
        if (!twice.isEmpty()) m.append(m.length() > 0 ? "\n\n" : "").append(dev.peanuts.ui.Lang.format(this,
                "Another dump of the same game was on the list already, so both cards are kept: {}. the game page › Remove game takes one away (with nothing ticked, nothing is deleted).",
                TextUtils.join(", ", twice)));
        android.util.Log.i("nxnative", "Add game: " + m.toString().replace("\n\n", " | "));
        new dev.peanuts.ui.Sheet(this).setTitle(ok.isEmpty() && prepare.isEmpty() ? "No game added" : "Games added").setMessage(m).setPositiveButton("OK", null).show();
    }

    /** 3DECKER-NX: the listed game whose file a .nup with no base package (an update or DLC) is beside (Nup.companions), null when none */
    private Game ownerOf(File f) {
        try { if (!Nup.isNup(f) || Nup.open(f).base() != null) return null; } catch (IOException | RuntimeException e) { return null; }
        File me = f.getAbsoluteFile(), dir = me.getParentFile();
        for (Game g : Game.load(this)) {
            File gf = new File(g.gameDir).getAbsoluteFile();
            if (gf.equals(me) || dir == null || !dir.equals(gf.getParentFile())) continue;
            for (Nup c : Nup.companions(gf)) if (c.file.getAbsoluteFile().equals(me)) return g;
        }
        return null;
    }

    /** 3DECKER-NX: an update or DLC file added beside its game (ownerOf): the game goes on as it was prepared; Prepare takes the file in */
    private void attached(File file, Game g) {
        android.util.Log.i("nxnative", "Add game: update or DLC kept beside its game " + g.gameDir + ": " + file);
        refresh();
        new dev.peanuts.ui.Sheet(this).setTitle(dev.peanuts.ui.Lang.format(this, "Added to {}", g.name))
                .setMessage(dev.peanuts.ui.Lang.format(this, "{} stays a file of its own beside the game, as its update or DLC. The game keeps the version it was prepared with until you prepare it again: then the app joins the file to it. Your saves stay.", file.getName()))
                .setPositiveButton("Prepare", (d, w) -> {
                    long update = 0;
                    try { for (Nup.Pkg p : Nup.open(file).of(Nup.UPDATE)) update = Math.max(update, p.version); } catch (IOException e) { /* Prepare says what is wrong */ }
                    if (update > 0) dev.peanuts.PeanutsPrefs.takeUpdate(this, g.titleId, update);
                    dev.peanuts.build.UpdateFound.asked.add(g.titleId);
                    Ondevice.prepare(this, new File(g.gameDir), true, g.titleId);
                })
                .setNegativeButton("Not now", null).show();
    }

    /**
     * Another dump of a game that is on the list (another file, another build or one that cannot be told): asks whether this one replaces it (its list entry
     * only; nothing is deleted) or both are kept. then gets the entries' game paths to replace, or null to keep them; nothing to ask: null at once
     */
    private void askReplace(String name, File game, List<Game> others, java.util.function.Consumer<List<String>> then) {
        if (others.isEmpty()) { then.accept(null); return; }
        List<String> dirs = new ArrayList<>();
        StringBuilder s = new StringBuilder();
        for (Game o : others) { dirs.add(o.gameDir); s.append("\n• ").append(o.gameDir); }
        new dev.peanuts.ui.Sheet(this).setTitle("Replace " + name + "?")
                .setMessage("Another dump of " + name + " is on your list:" + s + "\n\nUse " + game.getName() + " instead? Only the list entry changes: no dump, pack or save is deleted.")
                .setPositiveButton("Replace", (d, w) -> then.accept(dirs))
                .setNeutralButton("Keep both", (d, w) -> then.accept(null))
                .setNegativeButton("Cancel", null).show();
    }

    /** These game paths' list entries go (exact paths, as the list keeps them); nothing on the storage changes */
    private void removeEntries(List<String> gameDirs) {
        synchronized (Game.class) {
            List<Game> list = Game.load(this);
            list.removeIf(x -> gameDirs.contains(x.gameDir));
            Game.save(this, list);
        }
        refresh();
    }

    /**
     * The list entry of a game, made when it has none: a game that still needs its pack gets a card whose pack folder is the app's packs/&lt;id&gt;, where Prepare
     * and Import pack… put it (the card says "Needs preparing" and its button prepares). An existing entry of the same game (the same file, or the same title and
     * build: GameList.matches) is kept as it is
     */
    Game cardFor(File game, String id) {
        List<Game> list = Game.load(this);
        List<Integer> same = GameList.matches(list, id, game.getPath(), Game.key(game.getPath(), id), Game::key);
        if (!same.isEmpty()) return list.get(same.get(0));
        Profile p = Profile.of(id);
        Game g = Game.put(this, new Game(id, p == null ? id : p.name, game.getPath(), AppStorage.pack(this, id).getPath()));
        refresh();
        return g;
    }

    /** Prepare's "Use an existing pack…": the picked pack folder becomes the game's (addWithPack; remembered for this title like a pack picked in Folders) */
    void pickPackFor(File game, String id) {
        pendingGame = game;
        pendingId = id;
        pickFolder(PICK_PACK, "Pick the folder of the prepared game (the one with pack.tsv and shaders/)");
    }

    private boolean addWithPack(File game, String id, File packDir) { return addWithPack(game, id, packDir, null); }

    private boolean addWithPack(File game, String id, File packDir, List<String> replace) {
        String err = add(game, id, packDir, replace);
        if (err != null) { error(err); return false; }
        refresh();
        if (packDir.equals(pendingPackPick)) Folders.pickedPack(this, id, packDir.getPath());   // a pack folder the user picked is remembered for this game's next pick and updates
        String note = "";
        String lp = Pack.libraryProblem(packDir, id);
        if (lp != null) { note += " " + Pack.libraryText(packDir, id); android.util.Log.i("nxnative", id + ": added with " + packDir + ": " + lp); }   // PEANUTS: plain words in the toast; the folders in the log
        String name;
        try { name = Pack.read(packDir).name; } catch (IOException e) { name = id; }
        dev.peanuts.ui.Toasts.makeText(this, "Added " + (name.isEmpty() ? id : name) + "." + note, Toast.LENGTH_LONG).show();
        return true;
    }

    /**
     * The game into the list with this pack folder (Game.put: replacing the entries of the same file or the same title and build, and those in replace, which
     * the user chose to replace); null when added, else why not in a sentence
     */
    private String add(File game, String id, File packDir, List<String> replace) {
        Pack pack;
        try { pack = Pack.read(packDir); } catch (IOException e) { return e.getMessage(); }
        if (!pack.titleId.equals(id)) return "The pack is for " + pack.titleId + ", the game " + (Nup.isNup(game) ? ".nup" : "folder") + " holds " + id + ".";
        String why = Profile.missing(id, pack.name.isEmpty() ? null : pack.name);
        if (why != null) return why;
        if (Nup.isNup(game) || DumpLayout.Direct.is(game)) {   // PEANUTS: direct NSP/XCI has no romfs/ directory
            String romfs;
            try { romfs = pack.romfsPath(game); } catch (IOException e) { return game.getName() + " cannot be used: " + e.getMessage(); }
            if (romfs == null) return game.getName() + " has no " + pack.romfsSelector() + " with a RomFS (the pack is for version " + pack.version + ").";
        } else if (pack.romfs(game) == null) return "No RomFS in " + game + " (looked for " + pack.romfsRel + ", romfs/ and updates/<version>/romfs).";
        Game.put(this, new Game(id, pack.name.isEmpty() ? id : pack.name, game.getPath(), packDir.getPath()), replace);
        return null;
    }

    /**
     * Remove game (the game page's Storage tab): the list entry, and the game's files the player ticks, each listed with its size (GameFiles, issue #2924).
     * Without them a game whose .nup is in a library or build folder comes back on the next scan; saves and settings always stay.
     */
    private void confirmRemove(Game g) {
        List<Game> games = Game.load(this);
        android.content.Context app = getApplicationContext();
        new Thread(() -> {   // the sizes walk the game's folders: off the main thread
            StorageScan.Roots r = StorageUi.roots(app, games);
            GameFiles.Folders fs = gameFolders(app);
            List<StorageScan.Listed> listed = StorageUi.listed(games);
            GameFiles.Plan plan = GameFiles.plan(r, fs, new StorageScan.Listed(g.titleId, g.gameDir, g.packDir), listed);
            runOnUiThread(() -> { if (!isFinishing() && !isDestroyed()) confirmRemove(g, r, fs, plan); });
        }, "nx-remove-plan").start();
    }

    static GameFiles.Folders gameFolders(android.content.Context c) {
        List<File> builds = new ArrayList<>();
        for (String d : dev.peanuts.PeanutsPrefs.buildDirs(c)) builds.add(new File(d));
        return new GameFiles.Folders(builds, dev.peanuts.PeanutsPrefs.roots(c));
    }

    /**
     * The sheet: what stays (saves, settings), a line that says what Remove does with what is ticked now, and two groups of check boxes, off at first: the
     * game's files (its build folder's insides, or its .nup and pack) and the app's data about it. A group's box ticks all of its items, and shows ticked when
     * they all are. Nothing ticked: Remove from list, the entry only; else Remove and delete &lt;size&gt;
     */
    private void confirmRemove(Game g, StorageScan.Roots r, GameFiles.Folders fs, GameFiles.Plan plan) {
        for (String s : plan.skipped) android.util.Log.i("peanuts", "[remove] not offered: " + s);
        File save = Folders.save(this, g);
        dev.peanuts.ui.Sheet.Body box = new dev.peanuts.ui.Sheet.Body(this);
        box.text("Your saves and the game's settings stay" + (save != null ? " (" + save.getPath() + ")" : "") + ".");
        boolean savesInApp = savesInApp(g, save);   // 3DECKER-NX: saves in the app's own storage go when the app is uninstalled
        if (savesInApp) box.note("Your saves live inside the app: uninstalling the app deletes them. Back up saves keeps a copy outside the app.");
        TextView says = box.text("");
        List<android.widget.CheckBox> boxes = new ArrayList<>();
        List<GameFiles.Item> order = new ArrayList<>();
        Runnable[] sum = {null};
        for (boolean gameFiles : new boolean[] {true, false}) {
            List<GameFiles.Item> items = new ArrayList<>();
            for (GameFiles.Item it : plan.group(gameFiles)) if (it.bytes > 0 || it.file.isFile()) items.add(it);   // an empty folder (no DLC links) is no choice
            if (items.isEmpty()) continue;
            android.widget.CheckBox all = new android.widget.CheckBox(this);
            all.setText((gameFiles ? "Game files" : "App data") + " \u00b7 " + StorageScan.bytes(GameFiles.Plan.total(items)));
            box.group(all);
            if (gameFiles && plan.folder != null) indent(box.note(plan.folder.getPath()), 32);
            List<android.widget.CheckBox> mine = new ArrayList<>();
            boolean[] quiet = {false};   // a group's box set by its items: not passed back down
            for (GameFiles.Item it : items) {
                android.widget.CheckBox cb = new android.widget.CheckBox(this);
                cb.setText(GameFiles.name(it) + " \u00b7 " + StorageScan.bytes(it.bytes));
                indent(cb, 32);
                box.add(cb, dev.peanuts.ui.Sheet.LABEL);
                cb.setOnCheckedChangeListener((b, on) -> {
                    boolean every = true;
                    for (android.widget.CheckBox x : mine) every &= x.isChecked();
                    quiet[0] = true; all.setChecked(every); quiet[0] = false;
                    sum[0].run();
                });
                mine.add(cb); boxes.add(cb); order.add(it);
            }
            all.setOnCheckedChangeListener((b, on) -> { if (!quiet[0]) for (android.widget.CheckBox x : mine) x.setChecked(on); });
        }
        dev.peanuts.ui.Sheet sheet = Ui.sheet(this, "Remove " + g.name + "?", box);
        sheet.setPositiveButton("Remove from list", (x, w) -> {
                    List<GameFiles.Item> ticked = new ArrayList<>();
                    for (int k = 0; k < boxes.size(); k++) if (boxes.get(k).isChecked()) ticked.add(order.get(k));
                    if (ticked.isEmpty()) dropEntry(g); else deleteGame(g, r, fs, plan, ticked);
                })
                .setNegativeButton("Cancel", null);
        if (savesInApp) sheet.setNeutralButton("Back up saves", (x, w) -> SaveUi.backup(this, g));
        AlertDialog d = sheet.create();
        sum[0] = () -> {
            List<GameFiles.Item> ticked = new ArrayList<>();
            for (int k = 0; k < boxes.size(); k++) if (boxes.get(k).isChecked()) ticked.add(order.get(k));
            String size = StorageScan.bytes(GameFiles.Plan.total(ticked));
            boolean gameFile = false, pack = false;
            for (GameFiles.Item it : ticked) { gameFile |= GameFiles.isGameFile(it); pack |= GameFiles.isPack(it); }
            if (ticked.isEmpty()) says.setText("Only the list entry goes. Its files stay, and while they're in one of your folders the next scan adds it back.");
            else if (gameFile) says.setText("Deletes " + size + ". This can't be undone: the game needs a new build to play again.");
            else says.setText("Deletes " + size + ". This can't be undone. The game's file stays, so the next scan adds the game back" + (pack ? " as Not prepared yet." : "."));
            Button b = d.getButton(AlertDialog.BUTTON_POSITIVE);
            if (b != null) b.setText(ticked.isEmpty() ? "Remove from list" : "Remove and delete " + size);
        };
        d.setOnShowListener(x -> {
            Button b = d.getButton(AlertDialog.BUTTON_POSITIVE);
            if (b != null) b.setTextColor(Ui.col(this, R.color.bn_danger));
            Button n = d.getButton(AlertDialog.BUTTON_NEGATIVE);
            if (n != null) n.requestFocus();
            sum[0].run();
        });
        sum[0].run();
        d.show();
    }

    /** 3DECKER-NX: whether the game's save is in the app's own storage (Android/data/<package>, which uninstalling the app deletes) and holds a file */
    private boolean savesInApp(Game g, File save) {
        if (save == null) return false;
        try {
            String root = AppStorage.root(this).getCanonicalPath() + File.separator;
            if (!save.getCanonicalPath().startsWith(root)) return false;
        } catch (IOException e) { return false; }
        for (File p : SaveStore.parts(save).values()) { String[] l = p.list(); if (l != null && l.length > 0) return true; }
        return false;
    }

    /** v moved in by dp under its group's box */
    private <V extends View> V indent(V v, int dp) {
        LinearLayout.LayoutParams lp = v.getLayoutParams() instanceof LinearLayout.LayoutParams ? (LinearLayout.LayoutParams) v.getLayoutParams()
                : new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        lp.setMarginStart(Ui.dp(this, dp));
        v.setLayoutParams(lp);
        return v;
    }

    /** The list entry alone */
    void dropEntry(Game g) {
        Game.remove(this, x -> x.gameDir.equals(g.gameDir) && !GameList.otherProgram(x.titleId, g.titleId, g.gameDir));   // 3DECKER-NX: the copy it had replaced comes back
        FinishedJobs.removed(this, g.gameDir);   // its finished job too: its card came back at the next start
        PickedNup.forget(this, new File(g.gameDir));   // a .nup used where it is: its read permission goes back (another entry of it keeps it)
        refresh();
    }

    /** The list entry and the game's files (GameFiles), refused while the game runs, builds or waits to; then the folders are scanned again */
    private void deleteGame(Game g, StorageScan.Roots r, GameFiles.Folders fs, GameFiles.Plan plan, List<GameFiles.Item> ticked) {
        String why = StorageUi.busy(this, Game.load(this));
        dev.peanuts.build.BuildQueue q = dev.peanuts.build.BuildPipeline.queueNow();
        if (why == null && q != null && q.of(g.titleId) != null) why = g.name + " is in the build queue: remove it from the queue first.";
        if (why != null) { error(why); return; }
        dropEntry(g);
        AlertDialog wait = new dev.peanuts.ui.Sheet(this).setMessage("Deleting " + g.name + "…").setCancelable(false).show();
        new Thread(() -> {
            StorageScan.Result res = GameFiles.delete(r, fs, plan, ticked);
            runOnUiThread(() -> {
                if (SaveUi.closed(this, wait)) return;
                refresh();
                dev.peanuts.ui.CtlPort.rescan(this);   // the scan's last look still has the game: it goes from Home once the folders are read again
                String done = g.name + " deleted. " + StorageScan.bytes(res.freed) + " freed.";
                if (res.problems.isEmpty()) new dev.peanuts.ui.Sheet(this).setMessage(done).setPositiveButton("OK", null).show();
                else Ui.explain(this, "Not everything was deleted", done, String.join("\n", res.problems)).setPositiveButton("OK", null).show();
            });
        }, "nx-remove-files").start();
    }

    /** 3DECKER-NX: little free storage (PhoneRoom), said before a start once a game and day; go is the start as asked. True when it asked */
    private boolean littleRoom(Game g, Runnable go) {
        long free = PhoneRoom.free(getCacheDir()), today = java.time.LocalDate.now().toEpochDay();
        android.content.SharedPreferences said = dev.peanuts.SafePrefs.open(this, "phone_room");   // of this screen alone: no setting, in no backup of the settings
        if (g == null || !PhoneRoom.says(free, said.getLong(g.titleId, -1), today)) return false;
        said.edit().putLong(g.titleId, today).apply();
        new dev.peanuts.ui.Sheet(this).setTitle(dev.peanuts.ui.Lang.any(this, PhoneRoom.TITLE)).setMessage(dev.peanuts.ui.Lang.any(this, PhoneRoom.ASK).replace("{}", PhoneRoom.amount(free)))
                .setPositiveButton("Play anyway", (d, w) -> go.run())
                .setNeutralButton("Free up space", (d, w) -> {
                    try { startActivity(new Intent(android.provider.Settings.ACTION_INTERNAL_STORAGE_SETTINGS)); }
                    catch (RuntimeException e) { android.util.Log.w("nxnative", "the phone's storage settings: " + e); }
                })
                .setNegativeButton("Cancel", null).show();
        return true;
    }

    public void launch(Game card) {
        DonateAsk.starting();   // 3DECKER-NX: its window never comes over a start
        final Game first = card;
        if (dev.peanuts.ui.Library.updateFirst(this, card.titleId, () -> launch(first))) return;   // 3DECKER-NX: an app update left its pack behind: Update, or Play now
        if (DamagedAsk.ask(this, card, () -> launch(first))) return;   // 3DECKER-NX: a .nup whose copy was cut: said before the start, once a file
        if (littleRoom(card, () -> launch(first))) return;
        if (AfterPlay.memoryAsk(this, card)) return;   // 3DECKER-NX: little free memory for a game that needs much: close other apps first, or Play anyway
        final Game asked = card;   // PEANUTS: the card as asked for, before its edition switch: what Play without mods starts again (modsNotReady)
        dev.peanuts.play.PlayMode.launching(this, card.titleId);   // PEANUTS: the device's player ID for Peanuts Local, made in the launcher before any start, and a fresh Nextendo game token (PlayMode)
        if (needAccess(new File(card.gameDir))) return;
        if (Edition.on(this, card.titleId) && Edition.offered(card)) {   // the card's edition switch: program 1 of its set, as a game of its own (Edition.forPlay)
            Game e = Edition.forPlay(this, card);
            if (e == null) {
                Ui.explain(this, "The Switch 2 Edition is not ready", dev.peanuts.ui.Lang.format(this, "{} is not prepared, and this phone cannot prepare it yet. To play now, turn off "
                        + "the Switch 2 Edition switch on the game's page: the Switch game plays, with the same save.", Edition.name(card)),
                        "Game: " + card.gameDir + "\nOn a computer: scripts/pack_android.py --program 1, then the app's packs/" + Edition.program1(new File(card.gameDir))).setPositiveButton("OK", null).show();
                return;
            }
            card = e;
        }
        Game g0 = Folders.repack(this, card);   // a remembered pack folder that is gone: the usual search instead
        // PEANUTS begin: code mods that are on play from their own build's pack (dev.peanuts.settings.ModsSection), whatever started the game; off or deleted: the
        // normal pack. On and their build not ready (not made yet, or made by another version of the app): no start at all (issue #514: the game without its code
        // mods read the modded game's save and wrote over it at its start, before the first picture), but a question that says when the build is ready and offers
        // Play without mods after a warning (withoutMods: that one start of the normal pack)
        boolean plain = withoutMods.remove(g0.gameDir), notBuilt[] = {false};
        String modPack = dev.peanuts.settings.ModsSection.packToPlay(this, g0.titleId, g0.gameDir, g0.packDir, plain ? null : () -> notBuilt[0] = true);
        // ...and the same when the launcher's own check would refuse that pack (a variant built before the game was updated or rebuilt), in place of the "pack cannot
        // start" dialog, whose Prepare again makes the normal pack and never the variant
        Game gm = modPack == null || modPack.equals(g0.packDir) ? g0 : new Game(g0.titleId, g0.name, g0.gameDir, modPack, g0.used);
        boolean stale = false;
        if (gm != g0) {
            boolean refuse;
            boolean toVariant = dev.peanuts.build.ModdedBuild.isVariantPack(new File(gm.packDir));   // (not: the list named a variant and the Mods code gave the game's own pack back)
            try { refuse = PackCheck.blocking(this, Pack.read(new File(gm.packDir)), new File(gm.gameDir)) != null; } catch (IOException e) { refuse = true; }
            if (!refuse && toVariant && Pack.libraryProblem(new File(gm.packDir), gm.titleId) != null) refuse = true;   // no shader update of the game on a variant's folder (Ondevice.autoUpdate below): the Mods section rebuilds it
            if (refuse && toVariant) {
                gm = g0;
                stale = !plain;
            }
        }
        if (notBuilt[0] || stale) { modsNotReady(asked, gm, stale); return; }
        final Game g = gm;
        // PEANUTS end
        File saveGone = Folders.goneSave(this, g);
        if (saveGone != null) { Folders.saveGoneDialog(this, g, saveGone); return; }
        String savesFolder = Folders.savesFolderProblem(this, g);   // PEANUTS: the saves folder of Settings › Library out of reach
        if (savesFolder != null) { Folders.savesFolderDialog(this, g, savesFolder); return; }
        if (Folders.askSave(this, g, () -> { if (plain) withoutMods.add(asked.gameDir); launch(asked); })) return;   // 3DECKER-NX: a game of a collection whose picked save folder no start has honoured yet
        String gone = gone(g);
        if (gone != null) {
            Ui.explain(this, "Game file gone", GameFile.goneText(new File(g.gameDir).getName()), gone)
                    .setPositiveButton("Pick it again", (d, w) -> relink(g)).setNeutralButton("Remove", (d, w) -> confirmRemove(g)).setNegativeButton("Cancel", null).show();
            return;
        }
        String why = Profile.missing(g.titleId, g.name);
        if (why != null) { error(why); return; }
        if (SaveUi.busy(g.titleId)) { error("A save backup or restore of " + g.name + " is still working: Play waits for it."); return; }
        if (PackUi.busy(g.titleId)) { error("An export or import of " + g.name + "'s pack is still working: Play waits for it."); return; }
        File gd = new File(g.gameDir);
        boolean dump = Ondevice.isDump(gd);
        Runnable pickPack = () -> { pendingGame = gd; pendingId = g.titleId; pickFolder(PICK_PACK, "Pick the folder of the prepared game (the one with pack.tsv and shaders/)"); };
        Pack p;
        try {
            p = Pack.read(new File(g.packDir));
        } catch (IOException e) {
            if (dump) packProblem(g, "This game is not prepared yet.", e.getMessage(), pickPack);
            else Ui.explain(this, "This game is not prepared", "Its prepared files are missing or cannot be read. Go to the game's page › Files › Folders and pick the folder they are in.", e.getMessage() + "\nPack: " + g.packDir)
                    .setPositiveButton("OK", null).show();
            return;
        }
        // The pack's code must be of the game build in the folder (else the game crashes at once): a plain message, and Prepare again from the dump, instead of a
        // start that cannot work. A build this app has not been tested with (a pack made with Try anyway, or elsewhere) or another version's RomFS can still start:
        // Play anyway, after a warning
        String bad = PackCheck.blocking(this, p, gd);
        if (bad != null) {
            BuildCheck.Result b = BuildCheck.build(p, gd);
            boolean untested = p.unfinishedModule() == null && PackCheck.rewriting(this, p.dir, gd, p.titleId) == null
                    && (b.kind == BuildCheck.Kind.UNSUPPORTED || b.kind == BuildCheck.Kind.ROMFS);
            if (!untested) {
                int cut = bad.indexOf("\n\n");   // BuildCheck: the build IDs that differ follow the sentence
                packProblem(g, cut > 0 ? bad.substring(0, cut) : bad, cut > 0 ? bad.substring(cut + 2) : "", pickPack);
                return;
            }
            // From upstream PR #3347: "Don't show for this game again", kept per game and per pack version (3DECKER-NX: a later untested version asks again)
            String rememberKey = Prefs.gameKey("untested_version_skip", g.titleId);
            boolean remembered = String.valueOf(p.version).equals(Prefs.of(this).getString(rememberKey, null));
            if (!remembered && !playAnyway.contains(g.gameDir)) {
                android.widget.CheckBox again = new android.widget.CheckBox(this);
                again.setText("Don't show for this game again");
                final String packVersion = String.valueOf(p.version);
                dev.peanuts.ui.Sheet.Body untestedBox = new dev.peanuts.ui.Sheet.Body(this);   // Ui.explain's body, with the check box under it
                untestedBox.text(b.message + "\n\n" + PrepareText.ANYWAY_WARNING);
                untestedBox.add(Ui.details(this, b.detail + "\nPack: " + g.packDir), dev.peanuts.ui.Sheet.LABEL);
                untestedBox.group(again);
                new dev.peanuts.ui.Sheet(this).setTitle("Untested game version").setView(untestedBox).setPositiveButton("Play anyway", (d, w) -> {
                            if (again.isChecked()) Prefs.of(this).edit().putString(rememberKey, packVersion).commit();
                            playAnyway.add(g.gameDir);
                            launch(g);
                        })
                        .setNegativeButton("Cancel", null).show();
                return;
            }
            android.util.Log.w("nxnative", g.titleId + ": Play anyway: " + b.kind + ": " + b.detail);
        }
        // PEANUTS begin: an older app version's shaders that this version's tools upgrade in place (seconds, no game files: dev.peanuts.build.ShaderUpgradeUi)
        // are upgraded first, behind a short wait; then, or when there is nothing to upgrade or the upgrade cannot be made, the launch goes on as before
        if (dev.peanuts.build.ShaderUpgradeUi.before(this, g.titleId, new File(g.packDir), shaderInputs(g.titleId), true, () -> launchModShaders(g, gd, dump, pickPack))) return;
        launchModShaders(g, gd, dump, pickPack);
    }

    /** PEANUTS: the shaders the game's files mods bring, translated first where a mod has none for this app version yet (dev.peanuts.build.ModShadersUi); then launch's end */
    private void launchModShaders(Game g, File gd, boolean dump, Runnable pickPack) {
        if (isFinishing() || isDestroyed()) return;
        if (dev.peanuts.build.ModShadersUi.before(this, g.titleId, new File(g.packDir), dev.peanuts.build.NspDirect.gameHome(gd), true, () -> launchShaders(g, gd, dump, pickPack))) return;   // PEANUTS: the mods' home (beside direct/ for a direct NSP/XCI game)
        launchShaders(g, gd, dump, pickPack);
    }

    /** 3DECKER-NX: graphics the last games lacked and saved, offered once (PlayedShadersUi) */
    private boolean offerPlayed() {
        java.util.List<dev.peanuts.build.PlayedShadersUi.Of> l = new ArrayList<>();
        for (Game g : games) if (Prefs.playedShaders(this, g.titleId)) l.add(new dev.peanuts.build.PlayedShadersUi.Of(g.titleId, g.name, g.packDir, () -> Prefs.playedShaders(this, g.titleId, false)));
        return dev.peanuts.build.PlayedShadersUi.offer(this, l);
    }

    /** PEANUTS: the profile's shader inputs for the in-place shader upgrade (ShaderUpgradeUi: a library of other shader tables gets none), null without a profile */
    private static String shaderInputs(String titleId) { Profile p = Profile.of(titleId); return p == null ? null : p.shaderInputs; }

    /** PEANUTS: launch's end, from its shader check on (split off so that it can run after an in-place shader upgrade, ShaderUpgradeUi) */
    private void launchShaders(Game g, File gd, boolean dump, Runnable pickPack) {
        if (isFinishing() || isDestroyed()) return;   // PEANUTS: the launcher went while the shaders were upgraded
        // PEANUTS end
        // The host loads <pack>/shaders/v-<its DMSH_VK_CHAIN>/dmsh_vk.lib: without it the game runs but draws nothing. Say so, and offer to prepare the shaders
        // (a dump) or another pack folder
        String lp = Pack.libraryProblem(new File(g.packDir), g.titleId);
        if (lp != null && Pack.playableLibrary(new File(g.packDir), g.titleId) != null) {   // the older library plays while the update makes this version's (vka_shader.c lib_load)
            if (dump) Ondevice.autoUpdate(this, gd, new File(g.packDir), g.titleId);
            start(g);
            return;
        }
        if (lp != null && Pack.legacyLibrary(new File(g.packDir), g.titleId) != null) {   // made before versioned updates: never blocks Play, says so (the host warns in its log too)
            if (dump) Ondevice.autoUpdate(this, gd, new File(g.packDir), g.titleId);
            dev.peanuts.ui.Toasts.makeText(this, ShaderLibs.LEGACY_WARNING, Toast.LENGTH_LONG).show();
            start(g);
            return;
        }
        if (lp != null) {
            AlertDialog.Builder b = new dev.peanuts.ui.Sheet(this).setTitle("Shaders missing")
                    .setMessage((dump ? Ondevice.shadersText(new File(g.packDir), g.titleId) : "Without them the game draws nothing.")
                            + "\n\n" + lp)
                    .setNeutralButton("Pick its folder", (d, w) -> pickPack.run()).setNegativeButton("Cancel", null);
            if (dump) b.setPositiveButton("Prepare", (d, w) -> Ondevice.prepare(this, gd, false, g.titleId));
            else b.setPositiveButton("Start anyway", (d, w) -> start(g));
            b.show();
            return;
        }
        start(g);
    }

    /** The games Play anyway was chosen for in this process (an untested game version): asked once per launcher start, not at every Play */
    private static final java.util.Set<String> playAnyway = new java.util.HashSet<>();

    // PEANUTS begin: Play while code mods are on and their build with mods is not ready (issue #514). The build is started when it is due (ModsSection.due, as
    // the game's page does), and the question says how far it is (ModsSection.waitText). Play without mods asks again, with the warning, and then starts the
    // normal pack once (withoutMods, by game folder: taken by that one start)
    private static final java.util.Set<String> withoutMods = new java.util.HashSet<>();
    private static final java.util.Set<String> noModsStart = new java.util.HashSet<>();   // 3DECKER-NX: games (by folder) whose next start takes no mod at all (playWithoutMods)

    /** 3DECKER-NX: ExitWatch's Play without mods: this game's next start with no mod at all (the normal pack, and GameActivity's no_mods extra), once */
    void playWithoutMods(String titleId, String gameDir) {
        for (Game g : Game.load(this)) {
            if (!g.titleId.equals(titleId) || gameDir != null && !g.gameDir.equals(gameDir)) continue;
            noModsStart.add(g.gameDir);
            withoutMods.add(g.gameDir);
            launch(g);
            withoutMods.remove(g.gameDir);
            return;
        }
        error("This game is no longer on Home.");
    }

    private void modsNotReady(Game card, Game g, boolean stale) {
        dev.peanuts.settings.ModsSection.due(this, g.titleId, g.name, g.gameDir, g.packDir);
        Runnable plain = () -> Ui.confirmDanger(this, "Play without mods?", dev.peanuts.build.ModdedBuild.withoutModsWarning(g.name),
                "Play without mods", () -> { withoutMods.add(g.gameDir); launch(card); withoutMods.remove(g.gameDir); });   // removed again: a launch that stopped earlier (an access question) leaves no plain start for later
        if (dev.peanuts.settings.ModsSection.convertAsk(this, g.titleId, g.name, g.gameDir, g.packDir, plain)) return;   // a mod made for another version, which its mod kit converts
        new dev.peanuts.ui.Sheet(this).setTitle("The build with mods is not ready")
                .setMessage(dev.peanuts.settings.ModsSection.waitText(g.titleId, g.name, stale))
                .setPositiveButton("OK", null)
                .setNeutralButton("Play without mods", (d, w) -> plain.run())
                .show();
    }
    // PEANUTS end

    /** A pack that cannot run with this game folder: why (its technical part in Details), then Prepare again from the dump (the default), or another pack folder */
    private void packProblem(Game g, String why, String detail, Runnable pickPack) {
        File gd = new File(g.gameDir);
        boolean dump = Ondevice.isDump(gd);
        AlertDialog.Builder b = Ui.explain(this, "This game cannot start yet", why + (dump ? "\n\nPrepare again rewrites the game's code from your dump (a few minutes; shaders are kept)." : ""),
                        (detail.isEmpty() ? "" : detail + "\n") + "Pack: " + g.packDir)
                .setNegativeButton("Cancel", null).setNeutralButton("Pick its folder", (d, w) -> pickPack.run());
        if (dump) b.setPositiveButton("Prepare again", (d, w) -> Ondevice.prepare(this, gd, false, g.titleId));
        b.show();
    }

    private void start(Game g) {
        // PEANUTS begin: recommend Turnip before a system-driver launch, or warn before a known bad driver build's, each with a one-launch bypass.
        if (GpuDriver.launchesSystem(this, g.titleId) && Readiness.customDriversFit(Prefs.facts(this, Recommend.SYSTEM))) {   // only where a custom driver can load: a Mali, Xclipse or PowerVR GPU has its system driver alone
            new dev.peanuts.ui.Sheet(this).setTitle("Turnip recommended")
                    .setMessage("You're about to play with the system GPU driver. We recommend Turnip for better game compatibility and stability."
                            + (GpuDriver.selected(this, g.titleId) != null ? "\n\nAn extra driver setting is forcing the system driver. Change that setting to use your selected driver." : ""))
                    .setPositiveButton("Choose driver", (d, w) -> {
                        gameSettings(g);
                        dev.peanuts.ui.DriverActivity.openForGame(this, g.titleId, g.name);
                    })
                    .setNeutralButton("Play anyway", (d, w) -> startWithDriver(g))
                    .setNegativeButton("Cancel", null).show();
            return;
        }
        // 3DECKER-NX: a driver for another maker's GPU (a Turnip on a Mali phone, report #352): the game does not start with it; one tap goes to the phone's own
        GpuDriver.Info mine = GpuDriver.launchesSystem(this, g.titleId) ? null : GpuDriver.selected(this, g.titleId);
        if (GpuDriver.otherGpu(this, mine) != null) {
            new dev.peanuts.ui.Sheet(this).setTitle(GpuDriver.otherGpuTitle()).setMessage(GpuDriver.otherGpuNotice(this, mine))
                    .setPositiveButton("Use the system driver", (d, w) -> {
                        if (GpuDriver.choice(this, g.titleId) == null && mine.dir.equals(dirOf(GpuDriver.selected(this)))) GpuDriver.select(this, null);   // the pick for all games: it fits none
                        else GpuDriver.choice(this, g.titleId, GpuDriver.SYSTEM);
                        startWithDriver(g);
                    })
                    .setNeutralButton("Play anyway", (d, w) -> { GpuDriver.ignore(this, mine); startWithDriver(g); })
                    .setNegativeButton("Cancel", null).show();
            return;
        }
        // 3DECKER-NX: a driver for another Adreno family (report #539): it may run, so the player can ignore the warning, once for that driver, and a report says it
        if (GpuDriver.asksFamily(this, mine)) {
            new dev.peanuts.ui.Sheet(this).setTitle(GpuDriver.otherGpuTitle()).setMessage(GpuDriver.familyNotice(this, mine))
                    .setPositiveButton("Change driver", (d, w) -> {
                        gameSettings(g);
                        dev.peanuts.ui.DriverActivity.openForGame(this, g.titleId, g.name);
                    })
                    .setNeutralButton("Ignore and play", (d, w) -> { GpuDriver.ignore(this, mine); startWithDriver(g); })
                    .setNegativeButton("Cancel", null).show();
            return;
        }
        // A known bad build (KnownDrivers) on this GPU: asked at each start, the player decides
        KnownDrivers.Bad bad = GpuDriver.launchesSystem(this, g.titleId) ? null : GpuDriver.problem(this, GpuDriver.selected(this, g.titleId));
        if (bad != null) {
            dev.peanuts.ui.DriverAdvice.Advice adv = FirstSteps.advice(this);   // 3DECKER-NX: for a row that names no driver instead
            new dev.peanuts.ui.Sheet(this).setTitle(KnownDrivers.NOTICE_TITLE)
                    .setMessage(KnownDrivers.notice(bad, adv == null ? null : adv.en))
                    .setPositiveButton("Change driver", (d, w) -> {
                        gameSettings(g);
                        dev.peanuts.ui.DriverActivity.openForGame(this, g.titleId, g.name);
                    })
                    .setNeutralButton("Play anyway", (d, w) -> startWithDriver(g))
                    .setNegativeButton("Cancel", null).show();
            return;
        }
        if (recommendedAsk(g)) return;   // 3DECKER-NX: the game's own pick is not the driver its profile recommends here
        startWithDriver(g);
        // PEANUTS end
    }

    private static java.io.File dirOf(GpuDriver.Info i) { return i == null ? null : i.dir; }

    /**
     * 3DECKER-NX: a game set to a driver of the player's (Game settings › Driver) while its profile recommends another installed one on this phone
     * (Prefs.recommendedDriver: game.tsv's recommend rows): asked once for that pair, Use recommended or Keep mine. True when it asked (the start follows the answer)
     */
    private boolean recommendedAsk(Game g) {
        String mine = GpuDriver.choice(this, g.titleId), rec = Prefs.recommendedDriver(this, g.titleId);
        if (mine == null || rec == null || mine.equals(rec)) return false;
        String key = Prefs.gameKey("driver_rec_asked", g.titleId);
        if ((mine + "|" + rec).equals(Prefs.of(this).getString(key, null))) return false;
        Prefs.of(this).edit().putString(key, mine + "|" + rec).apply();
        String recName = driverName(rec), mineName = driverName(mine);
        new dev.peanuts.ui.Sheet(this).setTitle("Recommended driver")
                .setMessage(g.name + " runs best here with " + recName + ". You set it to " + mineName + ". Use the recommended driver for this game?")
                .setPositiveButton("Use recommended", (d, w) -> { GpuDriver.choice(this, g.titleId, null); startWithDriver(g); })
                .setNeutralButton("Keep mine", (d, w) -> startWithDriver(g))
                .setNegativeButton("Cancel", null).show();
        return true;
    }

    private String driverName(String dir) {
        if (GpuDriver.SYSTEM.equals(dir)) return "the system driver";
        for (GpuDriver.Info i : GpuDriver.installed(this)) if (i.dir.getName().equals(dir)) return i.label();
        return dir;
    }

    private void startWithDriver(Game g) {   // PEANUTS: the existing launch continues after the driver choice
        if (Prefs.motionInvertSpec(this, g.titleId).isEmpty() || Prefs.motionInvertAnswered(this, g.titleId)) { startWithDriver(g, null); return; }
        new Thread(() -> {   // 3DECKER-NX: Invert motion made up for a controller whose motion is right now: asked once, never cleared by the app (MotionFixed)
            boolean ask = asksInvert(this, g.titleId);
            runOnUiThread(() -> { if (isFinishing() || isDestroyed()) return; if (ask) motionAsk(g); else startWithDriver(g, null); });
        }, "nx-motion").start();
    }

    /** 3DECKER-NX: whether this game's start asks about its Invert motion (MotionFixed): a controller is connected whose axes are read another way than before. Off the UI thread */
    static boolean asksInvert(android.content.Context c, String titleId) {
        String inverted = Prefs.motionInvertSpec(c, titleId);
        if (inverted.isEmpty() || Prefs.motionInvertAnswered(c, titleId)) return false;
        boolean own = false;
        for (String l : GpuDriver.startLines(c, titleId)) if (l.startsWith("DM_MOTION_AXES=")) own = l.length() > "DM_MOTION_AXES=".length();   // the last one counts
        for (int id : android.view.InputDevice.getDeviceIds()) {
            android.view.InputDevice d = android.view.InputDevice.getDevice(id);
            if (d != null && dev.peanuts.controllers.PadPrefs.gamepad(d) && MotionFixed.asks(inverted, false, own, d.getVendorId(), PadMotion.gives(d))) return true;
        }
        return false;
    }

    /** 3DECKER-NX: the start follows the answer; Cancel starts nothing, and the next start asks again */
    private void motionAsk(Game g) {
        new dev.peanuts.ui.Sheet(this).setTitle(MotionFixed.TITLE).setMessage(MotionFixed.TEXT)
                .setPositiveButton(MotionFixed.OFF, (d, w) -> { Prefs.motionInvert(this, g.titleId, new boolean[Prefs.MOTION_AXES.length]); startWithDriver(g, null); })
                .setNeutralButton(MotionFixed.KEEP, (d, w) -> { Prefs.motionInvertAnswered(this, g.titleId, true); startWithDriver(g, null); })
                .setNegativeButton("Cancel", null).show();
    }

    /** switched: the start of oe::ExecuteProgram's next program (ProgramSwitchActivity.take), with its launch parameter, its user and the display of the program before */
    private void startWithDriver(Game g, ProgramSwitchActivity.Handoff switched) {
        if (UpdateRestoreUi.holds(this, ShortcutKeys.SWITCH, g.titleId, Folders.saveId(this, g)) != null) return;   // 3DECKER-NX: its save may be half restored
        DonateAsk.starting();
        Game.touch(this, g);   // the entry played last is the one kept if the list ever holds this game twice
        Intent intent = new Intent(this, GameActivity.class).putExtra("title_id", g.titleId).putExtra("name", g.name).putExtra("game", g.gameDir).putExtra("pack", g.packDir);
        if (noModsStart.remove(g.gameDir)) intent.putExtra("no_mods", true);   // 3DECKER-NX: Play without mods (playWithoutMods)
        if (getIntent().getBooleanExtra("no_pause", false) || switched != null && switched.noPause) intent.putExtra("no_pause", true);
        if (getIntent().getBooleanExtra("show_when_locked", false) || switched != null && switched.showWhenLocked) intent.putExtra("show_when_locked", true);   // PEANUTS: a test run over the lock screen (GameActivity, issue #198)
        if (switched != null) {
            intent.putExtra("oe_launch_param", switched.paramFile);
            if (switched.fromProgram >= 0) intent.putExtra("oe_prev_program", switched.fromProgram);   // PEANUTS: oe::GetPreviousProgramIndex
            if (switched.who != null) intent.putExtra(dev.peanuts.users.WhoPlays.EXTRA, switched.who);
        }
        // PEANUTS begin: the title ID the list holds for this game. A card whose edition switch is on starts program 1 as a game of its own (Edition.forPlay: another
        // title ID, the same game folder), which the list does not hold: a shortcut, the way back to the game and a control command's Play name the list's entry
        String listId = g.titleId;
        { boolean held = false; String byDir = null;
          for (Game x : Game.load(this)) { if (x.titleId.equalsIgnoreCase(g.titleId)) held = true; else if (x.gameDir.equals(g.gameDir) && byDir == null) byDir = x.titleId; }
          if (!held && byDir != null) listId = byDir; }
        if (!listId.equals(g.titleId)) intent.putExtra("peanuts_list_id", listId);
        // PEANUTS end
        dev.peanuts.ctl.Ctl.started(listId, g.gameDir, g.packDir);   // PEANUTS: a control command's Play learns that the game was started, and with which pack
        dev.peanuts.GameReturn.remember(this, listId, g.name, g.gameDir, g.packDir);   // PEANUTS: the app's icon goes back to this game while it runs (GameReturn)
        TvFocus.starting();
        if (switched != null) {   // the next program on the display of the program before, else here
            int display = switched.display;
            if (display == android.view.Display.INVALID_DISPLAY || display == android.view.Display.DEFAULT_DISPLAY || !dev.peanuts.Screens.startOn(this, intent, display)) startActivity(intent);
            return;
        }
        dev.peanuts.Screens.startGame(this, intent);   // PEANUTS: Swap screens falls back to the current display if Android refuses the other one (#131)
    }

    /** The overlay's master switch and its items (Overlay.rows); the main screen's switch follows the master switch */
    private void overlayItems() {
        LinearLayout box = new LinearLayout(this);
        box.setOrientation(LinearLayout.VERTICAL);
        Overlay.rows(this, box, null);
        dev.peanuts.overlay.HudSettings.rows(this, box);   // PEANUTS: overlay style and preset
        Ui.sheet(this, "Overlay", box).setPositiveButton("Done", null).setOnDismissListener(d -> refreshSettings()).show();
    }

    private String resLabel() { return Prefs.windowName(Prefs.window(this), true); }

    /** Game resolution: the window size the host gives the game (DM_WINDOW), from the next start */
    private void gameRes() {
        int i = Math.max(0, java.util.Arrays.asList(Prefs.WINDOWS).indexOf(Prefs.window(this)));
        new dev.peanuts.ui.Sheet(this).setTitle("Game resolution").setSingleChoiceItems(Prefs.WINDOW_NAMES, i, (d, w) -> { Prefs.window(this, Prefs.WINDOWS[w]); refreshSettings(); d.dismiss(); })
                .setNegativeButton("Cancel", null).show();
    }

    static String capLabel(int v) { return v < 0 ? "Default" : v == 0 ? "The game's own" : v + " fps"; }

    /** The frame rate cap the next start uses (Prefs.fpsCap, DM_FPS_TARGET); the in-game panel changes it while the game runs */
    private void fpsCap() {
        int cur = Prefs.fpsCap(this), n = Prefs.FPS_CAPS.length;
        String[] labels = new String[n + 1];
        labels[0] = capLabel(-1);
        int checked = 0;
        for (int k = 0; k < n; k++) {
            int v = Prefs.FPS_CAPS[k];
            labels[k + 1] = capLabel(v);
            if (v == cur) checked = k + 1;
        }
        new dev.peanuts.ui.Sheet(this).setTitle("Frame rate cap")
                .setSingleChoiceItems(labels, checked, (d, w) -> { Prefs.fpsCap(this, w == 0 ? -1 : Prefs.FPS_CAPS[w - 1]); refreshSettings(); d.dismiss(); })
                .setNegativeButton("Cancel", null).show();
    }

    /** Frame generation's settings and the Lossless.dll found (or a manual pick when it is in none of the known places) */
    private void frameGen() {
        dev.peanuts.ui.Sheet.Body box = new dev.peanuts.ui.Sheet.Body(this);
        File dll = Lsfg.find(this);
        Lsfg.rows(this, box, Lsfg.note + (dll != null ? "" : Lsfg.engine(this) == 1 ? "\nPut it in Documents/Emulation/bios or Switch2, or pick it." : "\nThe built-in engine (ZeroFG) needs no file."), null, () -> {});   // 3DECKER-NX: no file needed for ZeroFG
        box.group(Ui.small(this, "Lossless.dll is your own file; it is never part of the app. License: Settings › About."));
        box.group(Ui.small(this, "The built-in engine is ZeroFG by ZeroFGLabs (Apache-2.0 or GPL-2.0-or-later)."));   // 3DECKER-NX
        Ui.sheet(this, "Frame generation", box).setPositiveButton("Done", null).setOnDismissListener(d -> refreshSettings())
                .setNeutralButton("Pick Lossless.dll", (d, w) -> {
                    Intent i = new Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("*/*");
                    startActivityForResult(i, PICK_DLL);
                }).show();
    }

    private void shareLog() { shareLog((String) null); }

    /** The newest log of a game (titleId), or of any run (null) */
    private void shareLog(String titleId) {
        File log = LogProvider.newest(this, titleId);
        if (log == null) { error(titleId == null ? "No log yet." : "No log of this game yet."); return; }
        shareLog(log);
    }

    /** One log file */
    void shareLog(File log) { shareLog(log, null); }

    /** One log file, with its digest beside it when there is one (ExitWatch's notice: the log of the run that ended and LogDigest's text of it): cleaned copies of them go */
    public void shareLog(File log, File digest) { dev.peanuts.ui.BuildLogUi.shareClean(this, log, digest); }   // PEANUTS

    /** A web page (a rule's doc from ExitWatch's notice) in the phone's browser */
    /** 3DECKER-NX: the game with this title ID in Home's list, or null (FeedbackFlow.crash) */
    Game gameById(String id) {
        if (id != null) for (Game g : games) if (id.equalsIgnoreCase(g.titleId)) return g;
        return null;
    }

    /** 3DECKER-NX: Help chat's ways out when it has no answer (HelpAsk); without the reports service only the report's own page */
    private dev.peanuts.ui.HelpAsk.Ways helpWays() {
        boolean net = !SuggestIdea.ASK_URL.isEmpty();
        return new dev.peanuts.ui.HelpAsk.Ways(() -> startActivityForResult(AllGamesActivity.reportPick(this), AllGamesActivity.REPORT_PICK),
                net ? () -> AskDevForm.open(this) : null, net ? () -> openLink(SuggestIdea.helpUrl(this)) : null);
    }

    void openLink(String url) {
        try { startActivity(new Intent(Intent.ACTION_VIEW, Uri.parse(url))); }
        catch (android.content.ActivityNotFoundException e) { error("No app can open " + url); }
    }

    private static String[] fromSwitch2;   // 3DECKER-NX: {path, document} of a Switch 1 game the Switch 2 side handed over (its toSwitch1), taken by fromIntent

    /** 3DECKER-NX: the Switch 2 side's hand-over of a Switch 1 game (by reflection, from dev.nxnative.android.s2.MainActivity.toSwitch1): a path or a picked document */
    public static synchronized void fromSwitch2(String path, String uri) { fromSwitch2 = new String[] {path, uri}; }

    private static boolean foldersWanted;   // 3DECKER-NX: Game folders was tapped on the Switch 2 side, taken by fromIntent

    /** 3DECKER-NX: Settings › Library's folders, from the Switch 2 side's Settings (S2Hooks.gameFolders). By a call, as fromSwitch2: an intent's extras could come from any app */
    static void gameFolders(android.app.Activity from) {
        foldersWanted = true;
        from.startActivity(new Intent(from, MainActivity.class).addFlags(Intent.FLAG_ACTIVITY_CLEAR_TOP | Intent.FLAG_ACTIVITY_SINGLE_TOP));
    }

    private boolean fromSwitch2Taken() {
        if (foldersWanted) { foldersWanted = false; GamePagePort.showSettings(this, "Folders"); return true; }
        String[] h;
        synchronized (MainActivity.class) { h = fromSwitch2; fromSwitch2 = null; }
        if (h == null) return false;
        if (h[1] != null) { nupHere(Uri.parse(h[1])); return true; }
        pickedUri = null;
        File f = new File(h[0]);
        if (!needAccess(f)) gamePicked(f);
        return true;
    }

    private Uri pickedUri;   // 3DECKER-NX: the picked document the game being added came from (nupHere), handed to the Switch 2 side when it is a Switch 2 game

    /**
     * 3DECKER-NX: a picked game's console, read before it is built (TitleProbe: its own ID, its ticket, or its name), off the main thread: a Switch 2 game is
     * offered to the Switch 2 side, a Switch 1 game without a profile here says so at once; anything else, or no ID, runs otherwise
     */
    private void consoleCheck(File f, Uri u, String name, Runnable otherwise) {
        new Thread(() -> {
            String id = f != null ? TitleProbe.of(f) : TitleProbe.of(this, u);
            runOnUiThread(() -> {
                if (isFinishing()) return;
                android.util.Log.i("nxnative", "Add game: " + name + " looks like " + (id == null ? "an unknown title" : id) + " before its build");
                if (!wrongConsole(id, f, u, name)) otherwise.run();
            });
        }, "nx-title-probe").start();
    }

    /** 3DECKER-NX: what the console check says for id (consoleCheck); false when it says nothing (a Switch 1 game this app runs, or no ID) */
    private boolean wrongConsole(String probed, File f, Uri u, String name) {
        if (probed == null) return false;
        String id = GameRequest.baseId(probed);   // an update's or add-on's ID (a file of several packages may name one of them first) as its game's
        if (id.startsWith("04") && Profile.of(id) == null) {
            if (!S2.present()) return false;
            new dev.peanuts.ui.Sheet(this).setTitle("A Switch 2 game")
                    .setMessage(name + " is a Nintendo Switch 2 game (" + id + "). Switch 2 games run on the Switch 2 side of this app: add it there.")
                    .setPositiveButton("Add on Switch 2", (d, w) -> {
                        Intent i = new Intent().setClassName(this, "dev.nxnative.android.s2.MainActivity");
                        if (u != null) i.putExtra("tdx_add_switch2_uri", u.toString()).addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
                        else if (f != null) i.putExtra("tdx_add_switch2_path", f.getAbsolutePath());
                        startActivity(i);
                    })
                    .setNegativeButton("Cancel", null).show();
            return true;
        }
        if (id.startsWith("01") && Profile.of(id) == null && Profile.otherPrograms(id).isEmpty()) {
            // 3DECKER-NX: kept as a Not supported yet card (All consoles), with Request this game (GameRequestUi): its version as its file name gives it (an update's:
            // the update's); the file (path or picked document) stays on the phone for Add it now when a profile ships. Another region's release of a game the app has: said too
            GameRequestUi.added(this, new GameRequest.Entry(id, GameRequest.SWITCH1, name, dev.peanuts.ui.GameSearch.fileVersion(name),
                    u != null ? u.toString() : f != null ? f.getAbsolutePath() : "", System.currentTimeMillis(), false), Profile.otherRegionText(id, name));
            return true;
        }
        return false;
    }

    /**
     * 3DECKER-NX: a Switch 1 game this app runs, in an NSP or XCI that Add game does not read (encrypted, or an XCI): the Library reads those, with the console's
     * keys, from a game folder; the folder that holds it is offered as one (or, for a document without a path, where to add it)
     */
    private void libraryOffer(File f, Uri u) {
        File dir = f == null || Nup.picked(f) ? null : f.getAbsoluteFile().getParentFile();
        String name = f != null ? f.getName() : TitleProbe.nameOf(this, u);
        dev.peanuts.ui.Sheet s = new dev.peanuts.ui.Sheet(this).setTitle("Add it from a game folder");
        if (dir == null) {
            s.setMessage(name + " is read from a game folder, with your console's prod.keys: add the folder that holds it in Settings › Library › Add folder.")
                    .setPositiveButton("OK", null).show();
            return;
        }
        s.setMessage(name + " is read from a game folder, with your console's prod.keys: the app finds the game in it and prepares it. Add " + dir.getPath() + " as a game folder?")
                .setPositiveButton("Add folder", (d, w) -> dev.peanuts.ui.LibraryFolders.addGameFolder(this, dir.getPath()))
                .setNegativeButton("Cancel", null).show();
    }

    void error(String msg) { new dev.peanuts.ui.Sheet(this).setMessage(msg).setPositiveButton("OK", null).show(); }

    private static String padPanelLabel(int v) {
        return PadPanel.OPEN_NAMES[v] + ". By touch: swipe in from the left edge, or the right edge for the quick menu, or Back";   // PEANUTS: the in-game menus (InGamePanel)
    }
    /** By Prefs.ROTATION_NAMES' order */
    private static String rotationLabel(int r) {
        return new String[] {"Landscape: the game window stays horizontal on a phone", "Landscape (fixed): the game window keeps one landscape side and never flips",
                "Reverse landscape (fixed): the game window keeps the other landscape side and never flips", "Automatic: the game follows the phone's rotation, portrait too"}[r];
    }
    /** A default's choice in Settings (no "Default" entry: this is the default) */
    private void pick(String title, String[] items, int cur, java.util.function.IntConsumer set) {
        new dev.peanuts.ui.Sheet(this).setTitle(title).setSingleChoiceItems(items, cur, (d, w) -> { set.accept(w); refreshSettings(); d.dismiss(); }).setNegativeButton("Cancel", null).show();
    }
}
