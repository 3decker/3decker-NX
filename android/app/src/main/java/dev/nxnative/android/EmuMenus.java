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
 * Wii U's menu is Compose and cannot be reached from outside: Cemu's patch adds its entry (android/wiiulib). Each starts EmuReportActivity with the console and
 * the title the menu shows. Names are looked up by resource name (getIdentifier: the app never compiles against the AARs); a missing name only means no entry.
 */
final class EmuMenus {
    private EmuMenus() {}

    private static final String DOLPHIN = "org.dolphinemu.dolphinemu.activities.EmulationActivity", AZAHAR = "org.citra.citra_emu.activities.EmulationActivity";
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
            @Override public void onActivityCreated(Activity a, Bundle b) {}
            @Override public void onActivityStarted(Activity a) {}
            @Override public void onActivityPaused(Activity a) {}
            @Override public void onActivityStopped(Activity a) {}
            @Override public void onActivitySaveInstanceState(Activity a, Bundle b) {}
            @Override public void onActivityDestroyed(Activity a) {}
        });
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

    private static final class Dolphin implements Hook {
        final Activity a; final int options, button, titleId;
        Dolphin(Activity a) { this.a = a; options = id(a, "layout_options", "id"); button = id(a, "tdx_gc_report_button", "layout"); titleId = id(a, "text_game_title", "id"); }

        @Override public void check(View decor) {
            if (options == 0 || button == 0) return;
            View v = decor.findViewById(options);
            if (!(v instanceof ViewGroup) || v.findViewWithTag(TAG) != null) return;
            ViewGroup list = (ViewGroup) v;
            View b = a.getLayoutInflater().inflate(button, list, false);   // the activity's inflater: Dolphin's Material button, as its menu's
            b.setTag(TAG);
            if (b instanceof TextView) ((TextView) b).setText(label(a));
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
