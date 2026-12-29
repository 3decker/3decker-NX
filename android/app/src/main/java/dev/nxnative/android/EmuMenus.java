package dev.nxnative.android;

import android.app.Activity;
import android.app.Application;
import android.content.Intent;
import android.content.res.Resources;
import android.graphics.drawable.Drawable;
import android.os.Bundle;
import android.view.Menu;
import android.view.MenuItem;
import android.view.View;
import android.view.ViewGroup;
import android.widget.TextView;

import java.util.WeakHashMap;

/**
 * 3DECKER-NX: Send a report (Report this game before 1.6.1) in the pause menus of the GameCube and Wii emulator (Dolphin 2609b) and the 3DS emulator (Azahar 2127.1.1), added from the app's
 * side, so their AARs stay as they are: in their processes (:gc, :n3ds) the app's Application watches for their EmulationActivity and, each time its views are
 * laid out, adds the entry to the menu when the menu is there and lacks it:
 * <ul>
 * <li>Dolphin: its in-game menu (MenuFragment, fragment_ingame_menu.xml) is a list of buttons in layout_options; a button made from gclib/res's
 * tdx_gc_report_button.xml (Dolphin's own InGameMenuOption style, so it looks as its neighbours) goes at the list's end, above Exit;</li>
 * <li>Azahar: its in-game menu is a NavigationView (in_game_menu, menu_in_game.xml); an item goes before Close game, with its own click listener (a menu item's
 * listener runs before the NavigationView's, which never sees it).</li>
 * </ul>
 * On a device with a second screen Dolphin's menu also turns the buttons there on and off (GcPanel).
 * An arcade (Triforce) game in Dolphin, Mario Kart Arcade GP or F-Zero AX, also gets a coin button at the top of its picture and Insert a coin in its menu, for a
 * controller (Dolphin's ThreeDeckerCoin, in its patch).
 * Wii U's menu is Compose and cannot be reached from outside: Cemu's patch adds its entry (android/wiiulib). Each starts EmuReportActivity with the console and
 * the title the menu shows. Names are looked up by resource name (getIdentifier: the app never compiles against the AARs); a missing name only means no entry.
 */
final class EmuMenus {
    private EmuMenus() {}

    private static final String DOLPHIN = "org.dolphinemu.dolphinemu.activities.EmulationActivity", AZAHAR = "org.citra.citra_emu.activities.EmulationActivity";
    private static final String AZAHAR_SETTINGS = "org.citra.citra_emu.features.settings.ui.SettingsActivity";
    private static final String TAG = "tdx-report";
    private static final int REPORT_ITEM = 0x3dec0001;   // the Azahar menu item's ID (any number its menu does not use)

    /** In the emulators' processes only (NxApp, every process) */
    static void install(Application app) {
        String p = Application.getProcessName();
        if (p == null || !(p.endsWith(":gc") || p.endsWith(":n3ds"))) return;
        WeakHashMap<Activity, Boolean> hooked = new WeakHashMap<>();
        app.registerActivityLifecycleCallbacks(new Application.ActivityLifecycleCallbacks() {
            @Override public void onActivityResumed(Activity a) {
                String n = a.getClass().getName();
                boolean gc = DOLPHIN.equals(n);
                if ((!gc && !AZAHAR.equals(n)) || hooked.containsKey(a)) return;
                hooked.put(a, Boolean.TRUE);
                View decor = a.getWindow().getDecorView();
                Hook h = gc ? new Dolphin(a) : new Azahar(a);
                decor.getViewTreeObserver().addOnGlobalLayoutListener(() -> {
                    try { h.check(decor); } catch (RuntimeException | ReflectiveOperationException | LinkageError e) { android.util.Log.w("EmuMenus", "menu entry: " + e); }
                });
            }
            @Override public void onActivityPreCreated(Activity a, Bundle b) {
                if (a.getClass().getName().equals(DOLPHIN)) { GcPads.beforeGame(a); GcButtonPlaces.beforeGame(a); }   // Dolphin reads its controllers as the game starts, its touch buttons' places as the screen is made
                if (b == null && a.getClass().getName().equals(AZAHAR_SETTINGS) && !azaharSettingsLoaded()) a.finish();   // nothing is saved over what could not be read
            }
            @Override public void onActivityCreated(Activity a, Bundle b) {}
            @Override public void onActivityStarted(Activity a) {}
            @Override public void onActivityPaused(Activity a) {}
            @Override public void onActivityStopped(Activity a) {}
            @Override public void onActivitySaveInstanceState(Activity a, Bundle b) {}
            @Override public void onActivityDestroyed(Activity a) {}
        });
    }

    /**
     * Azahar's settings screen opened from the app's own Consoles sheet (N3ds.openSettings), before Azahar's game list: only that list and a game read config.ini, so the screen showed every
     * setting at its default and a change wrote those defaults over the player's own. Read here first, once a process. False when they could not be read
     */
    private static boolean azaharSettingsLoaded() {
        try {
            Class<?> settings = Class.forName("org.citra.citra_emu.features.settings.model.CitraSettings");
            Object companion = settings.getField("Companion").get(null);
            Object active = companion.getClass().getMethod("getActiveSettings").invoke(companion);
            if (!((java.util.Map<?, ?>) settings.getMethod("getAllGlobal").invoke(active)).isEmpty()) return true;
            Class<?> file = Class.forName("org.citra.citra_emu.features.settings.utils.SettingsFile");
            file.getMethod("loadGlobalSettings", settings, Class.forName("org.citra.citra_emu.features.settings.ui.SettingsActivityView")).invoke(file.getField("INSTANCE").get(null), active, null);
            return true;
        } catch (ReflectiveOperationException | RuntimeException | LinkageError e) {
            android.util.Log.w("EmuMenus", "Azahar's settings not read: " + e + (e.getCause() == null ? "" : ", " + e.getCause()));
            return false;
        }
    }

    private interface Hook { void check(View decor) throws ReflectiveOperationException; }

    /** The entry's name: Send a report, as every in-game menu of the app (dev.peanuts.ingame.MenuSpec; Cemu's patch says the same) */
    static String label(Activity a) { return dev.peanuts.ui.Lang.pick(a, "Send a report", "Enviar reporte", "Enviar relatório"); }

    private static int id(Activity a, String name, String type) { return a.getResources().getIdentifier(name, type, a.getPackageName()); }

    /** The title a menu's TextView shows, else the name the app's All consoles put in the launch (OtherGames.start), else null */
    private static String title(Activity a, View root, int titleId) {
        View t = titleId == 0 || root == null ? null : root.findViewById(titleId);
        if (t instanceof TextView && ((TextView) t).getText() != null && ((TextView) t).getText().toString().trim().length() > 0) return ((TextView) t).getText().toString();
        return a.getIntent() == null ? null : a.getIntent().getStringExtra("tdx_name");
    }

    static void report(Activity a, String console, String name) {
        try { a.startActivity(new Intent(a, EmuReportActivity.class).putExtra("console", console).putExtra("name", name)); }
        catch (RuntimeException e) { android.util.Log.w("EmuMenus", "report: " + e); }
    }

    /** The arcade games' coin slot (gclib's patch: ThreeDeckerCoin). By name, as the rest: false or nothing with an AAR that lacks it */
    private static final class Coin {
        private static Object call(String m) {
            try { return Class.forName("org.dolphinemu.dolphinemu.ThreeDeckerCoin").getMethod(m).invoke(null); }
            catch (ReflectiveOperationException | LinkageError e) { return null; }
        }
        static boolean arcade() { return Boolean.TRUE.equals(call("isArcade")); }
        static boolean marioKart() { return Boolean.TRUE.equals(call("isMarioKart")); }
        static void insert() { call("insert"); }
        static void clear() { call("clear"); }
        static String word(Activity a) { return dev.peanuts.ui.Lang.pick(a, "Coin", "Moneda", "Ficha"); }
        static String label(Activity a) { return dev.peanuts.ui.Lang.pick(a, "Insert a coin", "Insertar moneda", "Inserir ficha"); }
        static String buttons(Activity a) {
            return dev.peanuts.ui.Lang.pick(a, "A: accelerate and accept\nB: brake\nX, Y or Z: item\nStick or D-pad: steer",
                    "A: acelerar y aceptar\nB: frenar\nX, Y o Z: objeto\nPalanca o cruceta: girar",
                    "A: acelerar e aceitar\nB: frear\nX, Y ou Z: item\nAnalógico ou direcional: virar");
        }
        static String done(Activity a) { return dev.peanuts.ui.Lang.pick(a, "Coin inserted", "Moneda insertada", "Ficha inserida"); }
    }

    private static final class Dolphin implements Hook {
        private static final String COIN_TAG = "tdx-coin";
        private static final int COIN_LOOKS = 90;   // seconds a game may take to start before the button is given up on: a GameCube or Wii game never gets one

        final Activity a; final int options, button, titleId;
        private int looks;

        /** The coin button on the picture: the game says it is an arcade one only once it runs, so this looks once a second until then */
        private void coinButton() {
            if (a.isFinishing() || a.isDestroyed()) return;
            ViewGroup game = a.findViewById(id(a, "layout_emulation", "id"));
            if (game == null || !Coin.arcade()) {
                if (++looks < COIN_LOOKS) a.getWindow().getDecorView().postDelayed(this::coinButton, 1000);
                return;
            }
            if (game.findViewWithTag(COIN_TAG) != null) return;
            float d = a.getResources().getDisplayMetrics().density;
            TextView b = new TextView(a);
            b.setTag(COIN_TAG);
            b.setText("\uD83E\uDE99 " + Coin.word(a));
            b.setContentDescription(Coin.label(a));
            b.setTextColor(0xffffffff);
            b.setTextSize(15);
            b.setGravity(android.view.Gravity.CENTER);
            b.setMinHeight((int) (48 * d));
            b.setPadding((int) (18 * d), 0, (int) (18 * d), 0);
            android.graphics.drawable.GradientDrawable pill = new android.graphics.drawable.GradientDrawable();
            pill.setColor(0x99202030);
            pill.setStroke((int) d, 0x66ffffff);
            pill.setCornerRadius(24 * d);
            b.setBackground(pill);
            b.setFocusable(false);   // a controller's buttons stay the game's: its way to the coin is the menu's entry
            b.setOnClickListener(x -> { Coin.insert(); b.setAlpha(0.4f); b.animate().alpha(1f).setDuration(250).start(); });
            android.widget.FrameLayout.LayoutParams lp = new android.widget.FrameLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT,
                    android.view.Gravity.TOP | android.view.Gravity.CENTER_HORIZONTAL);
            lp.topMargin = (int) (12 * d);
            game.addView(b, lp);
            if (Coin.marioKart()) buttonsHint(game, d);
        }

        /** Mario Kart Arcade GP's buttons, said for a few seconds: they are ours (gclib's patch), and nothing in the game names them. A touch passes through it */
        private void buttonsHint(ViewGroup game, float d) {
            TextView t = new TextView(a);
            t.setText(Coin.buttons(a));
            t.setTextColor(0xffffffff);
            t.setTextSize(15);
            t.setPadding((int) (18 * d), (int) (12 * d), (int) (18 * d), (int) (12 * d));
            android.graphics.drawable.GradientDrawable box = new android.graphics.drawable.GradientDrawable();
            box.setColor(0xcc202030);
            box.setCornerRadius(16 * d);
            t.setBackground(box);
            android.widget.FrameLayout.LayoutParams lp = new android.widget.FrameLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT,
                    android.view.Gravity.TOP | android.view.Gravity.CENTER_HORIZONTAL);
            lp.topMargin = (int) (72 * d);
            game.addView(t, lp);
            t.postDelayed(() -> t.animate().alpha(0f).setDuration(400).withEndAction(() -> game.removeView(t)).start(), 12000);
        }

        private View menuButton(ViewGroup list, String text) {
            View b = a.getLayoutInflater().inflate(button, list, false);   // the activity's inflater: Dolphin's Material button, as its menu's
            if (b instanceof TextView) ((TextView) b).setText(text);
            ViewGroup.LayoutParams lp = b.getLayoutParams();
            if (lp != null && lp.height > 0) { b.setMinimumHeight(lp.height); lp.height = ViewGroup.LayoutParams.WRAP_CONTENT; }   // a line of two rows (Hide the buttons on the second screen) is not cut
            return b;
        }

        Dolphin(Activity a) { this.a = a; Coin.clear(); a.getWindow().getDecorView().postDelayed(this::coinButton, 1000); options = id(a, "layout_options", "id"); button = id(a, "tdx_gc_report_button", "layout"); titleId = id(a, "text_game_title", "id"); }

        @Override public void check(View decor) {
            if (options == 0 || button == 0) return;
            View v = decor.findViewById(options);
            if (!(v instanceof ViewGroup) || v.findViewWithTag(TAG) != null) return;
            ViewGroup list = (ViewGroup) v;
            if (Coin.arcade()) {
                View c = menuButton(list, Coin.label(a));
                c.setOnClickListener(x -> {
                    Coin.insert();
                    if (!(c instanceof TextView)) return;
                    ((TextView) c).setText(Coin.done(a));
                    c.postDelayed(() -> ((TextView) c).setText(Coin.label(a)), 1200);
                });
                list.addView(c, 0);
            }
            GcPanel second = GcPanel.of(a);
            String words = second == null ? null : second.menuWords();
            if (words != null) {
                View p = menuButton(list, words);
                p.setOnClickListener(x -> { second.toggle(); if (p instanceof TextView && second.menuWords() != null) ((TextView) p).setText(second.menuWords()); });
                list.addView(p);
            }
            View b = menuButton(list, label(a));
            b.setTag(TAG);
            b.setOnClickListener(x -> report(a, OtherGames.GC, title(a, decor, titleId)));
            list.addView(b);
        }
    }

    private static final class Azahar implements Hook {
        final Activity a; final int nav, exit, titleId, icon;
        Azahar(Activity a) {
            this.a = a; nav = id(a, "in_game_menu", "id"); exit = id(a, "menu_exit", "id"); titleId = id(a, "text_game_title", "id");
            icon = id(a, "ic_chat", "drawable");
        }

        @Override public void check(View decor) throws ReflectiveOperationException {
            if (nav == 0) return;
            View v = decor.findViewById(nav);
            if (v == null) return;
            Menu m = (Menu) v.getClass().getMethod("getMenu").invoke(v);   // NavigationView.getMenu (Material, in the AAR's dependencies only)
            if (m == null || m.findItem(REPORT_ITEM) != null) return;
            MenuItem close = exit == 0 ? null : m.findItem(exit);
            CharSequence closeTitle = close == null ? null : close.getTitle();
            Drawable closeIcon = close == null ? null : close.getIcon();
            if (close != null) m.removeItem(exit);   // added again after ours: an item added goes last, and Close game stays the last
            MenuItem r = m.add(Menu.NONE, REPORT_ITEM, Menu.NONE, label(a));
            Drawable own = dev.peanuts.ingame.Look.icon(a, dev.peanuts.ingame.MenuSpec.ICON_REPORT, dev.peanuts.ingame.Look.Ink.MENU);   // the app's menus' Send a report icon
            if (own != null) r.setIcon(own);
            else if (icon != 0) try { r.setIcon(icon); } catch (Resources.NotFoundException ignored) { }
            r.setOnMenuItemClickListener(x -> { report(a, OtherGames.N3DS, title(a, v, titleId)); return true; });
            if (close != null) m.add(Menu.NONE, exit, Menu.NONE, closeTitle).setIcon(closeIcon);
        }
    }
}
