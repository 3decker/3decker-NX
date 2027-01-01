package dev.nxnative.android;

import android.content.Context;
import android.content.Intent;
import android.content.pm.ShortcutInfo;
import android.content.pm.ShortcutManager;
import android.graphics.Bitmap;
import android.graphics.Canvas;
import android.graphics.drawable.Drawable;
import android.graphics.drawable.Icon;
import android.widget.Toast;

import java.util.Collections;

import dev.peanuts.ui.Lang;

/**
 * 3DECKER-NX: Add to home screen for a game of any console (All consoles' hold menu and a game's page; player request, report #284). Every shortcut goes to
 * {@link ShortcutLaunch} (not exported: a pinned shortcut starts as this app, so no other app can reach it) with one extra, "key" (ShortcutKeys): a Switch
 * or Switch 2 game's title ID, or another console's game's console and a hash. That game's place (a path or a document URI) is kept here, in the app's
 * private preferences (shared_prefs/console_shortcuts.xml, by key), never in the shortcut, which the launcher keeps and shows to whoever asks it.
 * The icon is the game's cover as All consoles shows it (dev.peanuts.launch.GameShortcuts.coverIcon), else the console's symbol.
 */
final class ConsoleShortcuts {
    private ConsoleShortcuts() {}

    static final String PREFS = "console_shortcuts";
    static final String LAUNCH = "dev.nxnative.android.ShortcutLaunch";

    static boolean supported(Context c) { return dev.peanuts.launch.GameShortcuts.supported(c); }

    /** The intent a shortcut runs: ShortcutLaunch with the key only */
    static Intent intent(Context c, String key) {
        return new Intent(Intent.ACTION_MAIN).setClassName(c.getPackageName(), LAUNCH).putExtra("key", key);
    }

    /** What another console's key stands for, else null (a shortcut from before its game was saved here, or one whose record was cleared) */
    static ShortcutKeys.Record record(Context c, String key) {
        return ShortcutKeys.decode(c.getSharedPreferences(PREFS, Context.MODE_PRIVATE).getString(key, null));
    }

    /** A Switch game: the shortcut its own page pins (GameShortcuts, the same id), with this cover */
    static void pinSwitch(android.app.Activity a, String titleId, String name, Bitmap cover) {
        dev.peanuts.launch.GameShortcuts.pin(a, titleId, name, cover);
    }

    /** A Switch 2 game: the same id as its own page's shortcut (so one replaces the other), through ShortcutLaunch */
    static void pinSwitch2(Context c, String titleId, String name, Bitmap cover) {
        String key = ShortcutKeys.switch2Key(titleId);
        if (key != null) pin(c, key, name, cover, ShortcutKeys.SWITCH2);
    }

    /** A GameCube, Wii, Wii U, 3DS or Game Boy game: its place kept by key, then the shortcut */
    static void pinOther(Context c, OtherGames.Game g, Bitmap cover) {
        String key = ShortcutKeys.otherKey(g.console, g.path);
        if (key == null) return;
        c.getSharedPreferences(PREFS, Context.MODE_PRIVATE).edit()
                .putString(key, ShortcutKeys.encode(new ShortcutKeys.Record(g.console, g.path, g.name, g.file, g.sub, g.azahar))).apply();
        pin(c, key, g.name, cover, g.console);
    }

    /** The game's icon on the home screen, when it is pinned there, with the cover it has now (the player chose another); nothing when it is not */
    static void coverChanged(Context c, OtherGames.Game g, Bitmap cover) {
        String key = ShortcutKeys.otherKey(g.console, g.path);
        ShortcutManager sm = key == null ? null : c.getSystemService(ShortcutManager.class);
        if (sm == null) return;
        try {
            String id = ShortcutKeys.shortcutId(key);
            for (ShortcutInfo s : sm.getPinnedShortcuts()) if (s.getId().equals(id)) {
                sm.updateShortcuts(Collections.singletonList(new ShortcutInfo.Builder(c, id)   // only the icon: what is not set here stays as it is
                        .setIcon(cover != null ? dev.peanuts.launch.GameShortcuts.coverIcon(cover) : symbol(c, g.console)).build()));
                return;
            }
        } catch (RuntimeException e) { android.util.Log.w("nxnative", "ConsoleShortcuts: cover of " + g.console + " not updated: " + e); }
    }

    /** The game the record names, as OtherGames.start takes it */
    static OtherGames.Game game(ShortcutKeys.Record r) {
        OtherGames.Game g = new OtherGames.Game(r.console, r.name == null ? "" : r.name, r.place);
        g.file = r.file;
        g.sub = r.sub;
        g.azahar = r.azahar;
        return g;
    }

    private static void pin(Context c, String key, String name, Bitmap cover, String console) {
        ShortcutManager sm = c.getSystemService(ShortcutManager.class);
        if (sm == null || !sm.isRequestPinShortcutSupported()) {
            dev.peanuts.ui.Toasts.makeText(c, Lang.any(c, "This launcher cannot pin shortcuts."), Toast.LENGTH_LONG).show();
            return;
        }
        String label = name != null && !name.isEmpty() ? name : ShortcutKeys.SWITCH2.equals(console) ? "Switch 2" : OtherGames.consoleWord(console);
        ShortcutInfo info = new ShortcutInfo.Builder(c, ShortcutKeys.shortcutId(key))
                .setShortLabel(label.length() > 25 ? label.substring(0, 24) + "…" : label)
                .setLongLabel(label)
                .setIcon(cover != null ? dev.peanuts.launch.GameShortcuts.coverIcon(cover) : symbol(c, console))
                .setIntent(intent(c, key))
                .build();
        try {
            if (!sm.requestPinShortcut(info, null)) dev.peanuts.ui.Toasts.makeText(c, Lang.any(c, "The launcher did not accept the shortcut."), Toast.LENGTH_LONG).show();
            else sm.updateShortcuts(Collections.singletonList(info));   // already pinned: a renamed game's label and a newly found cover follow
        } catch (RuntimeException e) {
            android.util.Log.w("nxnative", "ConsoleShortcuts: pin " + console + " failed: " + e);
            dev.peanuts.ui.Toasts.makeText(c, Lang.format(c, "Could not add the shortcut: {}", String.valueOf(e.getMessage())), Toast.LENGTH_LONG).show();
        }
    }

    /** The console's symbol on its colour (Home's Consoles sheet's), in the part of an adaptive icon every launcher shows */
    static Icon symbol(Context c, String console) {
        int res, bg;
        switch (console) {
            case ShortcutKeys.SWITCH2: res = R.drawable.ic_switch2; bg = 0xFF7AB4FF; break;
            case ShortcutKeys.GC: res = R.drawable.ic_gamecube; bg = 0xFFB69CFF; break;
            case ShortcutKeys.WIIU: res = R.drawable.ic_wiiu; bg = 0xFF4CC9F0; break;
            case ShortcutKeys.N3DS: res = R.drawable.ic_3ds; bg = 0xFFF2B54A; break;
            case ShortcutKeys.GBA: res = R.drawable.ic_gameboy; bg = 0xFF9BBC0F; break;
            case ShortcutKeys.NDS: res = R.drawable.ic_nds; bg = 0xFFE86A8E; break;
            case ShortcutKeys.N64: res = R.drawable.ic_gameboy; bg = 0xFF5C8DF2; break;   // the prototype has no symbol of its own yet
            case ShortcutKeys.NES: res = R.drawable.ic_nes; bg = 0xFFE05A4E; break;   // 3DECKER-NX: android/neslib's two
            case ShortcutKeys.SNES: res = R.drawable.ic_snes; bg = 0xFF9A8AE0; break;
            case ShortcutKeys.SEGA: res = R.drawable.ic_sega; bg = 0xFF4C8DE6; break;   // 3DECKER-NX: android/segalib, android/ps1lib
            case ShortcutKeys.PS1: res = R.drawable.ic_ps1; bg = 0xFF8C9BB5; break;
            case ShortcutKeys.PSP: res = R.drawable.ic_psp; bg = 0xFF5FB3A8; break;   // 3DECKER-NX: android/psplib
            case ShortcutKeys.DC: res = R.drawable.ic_dc; bg = 0xFFF08A3C; break;   // 3DECKER-NX: android/dclib
            default:
                Small.Console s = Small.of(console);   // 3DECKER-NX: android/smalllib
                res = s != null ? s.icon : R.drawable.ic_switch1;
                bg = s != null ? s.color : 0xFFFF7A6E;
        }
        int size = 432;   // 108 dp at 4x
        Bitmap b = Bitmap.createBitmap(size, size, Bitmap.Config.ARGB_8888);
        Canvas cv = new Canvas(b);
        cv.drawColor(bg);
        Drawable d = c.getDrawable(res);
        if (d != null) {
            d = d.mutate();
            d.setTint(0xFF0E1420);
            int e = size * 32 / 100;   // the middle 72 of 108 dp shows; the symbol a little smaller than that
            d.setBounds(e, e, size - e, size - e);
            d.draw(cv);
        }
        return Icon.createWithAdaptiveBitmap(b);
    }
}
