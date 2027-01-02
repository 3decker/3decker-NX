package dev.nxnative.android;

import android.app.Activity;
import android.content.Context;
import android.content.Intent;
import android.net.Uri;

import java.io.File;
import java.io.IOException;
import java.io.InputStream;
import java.util.ArrayList;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Set;

import dev.peanuts.ui.Lang;

/**
 * 3DECKER-NX: Game Boy, Game Boy Color and Game Boy Advance, played by the mGBA libretro core through LibretroDroid (android/gbalib: both built from source)
 * on this app's own game screen, GbaActivity, in its own process :retro. An APK built without android/gbalib's AARs has no such screen: present() is the
 * build's word. Games are the player's own dumps in the folders picked here (document trees, kept in the launcher's preferences); battery saves, save
 * states and an optional BIOS live in the app's external files folder, gba/ (saves/, states/, system/).
 */
final class Gba {
    private Gba() {}

    static final String SCREEN = "dev.nxnative.android.GbaActivity";
    /** The game screen's process: its name in the phone's process list is the package's with this after it */
    static final String PROCESS = ":retro";
    static final String[] EXT = {".gba", ".gbc", ".gb", ".zip"};
    static final String FOLDERS = "gba_folders";

    static boolean present() {
        return BuildConfig.NX_GBA && Pieces.has("libmgba_libretro_android.so");
    }

    /** The games folders picked (document tree URIs), in the order they were added */
    static List<String> folders(Context c) {
        return folders(c, FOLDERS);
    }

    static void addFolder(Context c, Uri tree) {
        addFolder(c, tree, FOLDERS);
    }

    /** 3DECKER-NX: a console's folders list, by its preferences key (FOLDERS, Nds.FOLDERS): the Nintendo DS keeps its own the same way */
    static List<String> folders(Context c, String key) {
        return new ArrayList<>(Prefs.of(c).getStringSet(key, new LinkedHashSet<>()));
    }

    static void addFolder(Context c, Uri tree, String key) {
        try { c.getContentResolver().takePersistableUriPermission(tree, Intent.FLAG_GRANT_READ_URI_PERMISSION); } catch (RuntimeException ignored) { /* a provider without lasting grants */ }
        Set<String> s = new LinkedHashSet<>(folders(c, key));
        s.add(tree.toString());
        Prefs.of(c).edit().putStringSet(key, s).apply();
    }

    /** A folder out of a console's list; its read grant is given back only when no console's list still has it */
    static void removeFolder(Context c, String tree, String key) {
        Set<String> s = new LinkedHashSet<>(folders(c, key));
        s.remove(tree);
        Prefs.of(c).edit().putStringSet(key, s).apply();
        release(c, tree);
    }

    /**
     * A folder's lasting grant given back, unless something else still uses it. The grant is the whole app's, one a folder: the same "Games" folder may be another
     * console's in the app's preferences, or one of Dolphin's, Cemu's or Azahar's, which run in this app and would lose their games
     */
    static void release(Context c, String tree) {
        for (java.util.Map.Entry<String, ?> e : Prefs.of(c).getAll().entrySet())
            if (!LastGame.PREF.equals(e.getKey()) && mentions(e.getValue(), tree)) return;   // 3DECKER-NX: the game played last names its file; it is no folder in use
        @SuppressWarnings("deprecation") Object[] azahar = dev.peanuts.SafePrefs.look(c, "azahar_preferences").getAll().values().toArray();
        for (Object v : azahar) if (mentions(v, tree)) return;
        File ext = c.getExternalFilesDir(null);
        for (String f : new String[] {"dolphin/Config/Dolphin.ini", "cemu/settings.xml", "cemu/title_list_cache.xml"}) {
            File one = new File(ext, f);
            if (ext == null || !one.isFile()) continue;
            try { if (mentions(new String(java.nio.file.Files.readAllBytes(one.toPath()), java.nio.charset.StandardCharsets.UTF_8), tree)) return; }
            catch (java.io.IOException | RuntimeException e) { return; }   // not known: the grant stays
        }
        try { c.getContentResolver().releasePersistableUriPermission(Uri.parse(tree), Intent.FLAG_GRANT_READ_URI_PERMISSION); } catch (RuntimeException ignored) { }
    }

    /** A setting (a text or a set of them) that names the folder (pure) */
    static boolean mentions(Object setting, String tree) {
        if (setting instanceof java.util.Collection) {
            for (Object o : (java.util.Collection<?>) setting) if (mentions(o, tree)) return true;
            return false;
        }
        return setting instanceof String && ((String) setting).contains(tree);
    }

    /** The picker for a games folder (ACTION_OPEN_DOCUMENT_TREE); its result goes to addFolder */
    static void pickFolder(Activity a, int request) {
        a.startActivityForResult(new Intent(Intent.ACTION_OPEN_DOCUMENT_TREE).addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION | Intent.FLAG_GRANT_PERSISTABLE_URI_PERMISSION), request);
    }

    /** A folder's name as the player knows it: the last part of its document id ("primary:Games/GBA" → "Games/GBA") (pure) */
    static String folderName(String tree) {
        String s = Uri.decode(tree == null ? "" : tree);
        int t = s.lastIndexOf("/tree/");
        if (t >= 0) s = s.substring(t + 6);
        else if (s.startsWith("/storage/emulated/0/")) return s.substring("/storage/emulated/0/".length());   // a plain path (OwnConsoles)
        int colon = s.indexOf(':');
        return colon >= 0 && colon < s.length() - 1 ? s.substring(colon + 1) : s;
    }

    /** A .zip's kind (its first entry's), or null when it does not hold a Game Boy game first */
    static String zipKind(Context c, String path) {
        return GbaFiles.kind(zipFirst(c, path));
    }

    /** The name of a .zip's first entry (its first local header), or null; 3DECKER-NX: the Nintendo DS's folders read it too */
    static String zipFirst(Context c, String path) { return Looks.of(path, "zip", () -> readZipFirst(c, path)); }   // 3DECKER-NX: opened once while it stays the same (Looks)

    private static String readZipFirst(Context c, String path) {
        byte[] b = new byte[1024];
        try (InputStream in = path.startsWith("content://") ? c.getContentResolver().openInputStream(Uri.parse(path)) : new java.io.FileInputStream(path)) {
            if (in == null) return null;
            int n = 0, r;
            while (n < b.length && (r = in.read(b, n, b.length - n)) > 0) n += r;
            return GbaFiles.zipFirstName(b, n);
        } catch (IOException | RuntimeException e) {
            return null;
        }
    }

    static String kind(String fileName) { return GbaFiles.kind(fileName); }
    static String saveName(String fileName) { return GbaFiles.saveName(fileName); }

    /** The app's folder for this console: saves/, states/ and system/ (an optional BIOS: gba_bios.bin, gb_bios.bin, gbc_bios.bin) */
    static File dir(Context c) { return dir(c, "gba"); }

    /** 3DECKER-NX: the app's folder for a console on the same screen, by its name (NES, Super Nintendo) */
    static File dir(Context c, String console) {
        File ext = c.getExternalFilesDir(null);
        File d = new File(ext != null ? ext : c.getFilesDir(), console);
        for (String s : new String[] {"saves", "states", "system"}) //noinspection ResultOfMethodCallIgnored
            new File(d, s).mkdirs();
        return d;
    }

    /** The game screen's intent: the game's path (a file or a content URI), its name, its file's name (for its saves) */
    static Intent intent(Context c, String path, String name, String fileName) {
        Intent i = new Intent().setClassName(c, SCREEN).putExtra("path", path).putExtra("tdx_name", name).putExtra("file", fileName);
        if (path.startsWith("content://")) i.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
        return i;
    }

    /** Home's Game Boy button: All consoles showing the Game Boy games; with no folder yet, its page offers to add one */
    static void open(Activity a) {
        AllGamesActivity.openConsole(a, OtherGames.GBA);
    }

    /** The folders sheet: each folder (tap to remove it) and Add games folder */
    static void foldersSheet(Activity a, int request, Runnable changed) {
        foldersSheet(a, request, changed, FOLDERS, Lang.any(a, "Game Boy games folders"));
    }

    /**
     * 3DECKER-NX: a console's folders sheet, by its preferences key and title (the Nintendo DS's and Nintendo 64's too): each folder (tap to remove it), Add games
     * folder, and with a folder there, the console's games off the list in one step (report #468)
     */
    static void foldersSheet(Activity a, int request, Runnable changed, String key, String title) {
        List<String> f = folders(a, key);
        String own = OwnConsoles.missing(a, key);   // the app's own folder for this console, for a console that came after the player made the games folder
        int extra = f.isEmpty() ? 1 : 2;
        String[] items = new String[f.size() + extra + (own != null ? 1 : 0)];
        if (own != null) items[f.size() + extra] = "+ " + dev.peanuts.ui.Lang.format(a, "Use the app's folder: {}", own.substring(own.indexOf(dev.peanuts.folders.OwnFolder.PATH)));
        for (int i = 0; i < f.size(); i++) items[i] = "📁 " + folderName(f.get(i));
        items[f.size()] = "+ " + Lang.any(a, "Add games folder");
        if (!f.isEmpty()) items[f.size() + 1] = "✕ " + Lang.any(a, "Take this console's games off the list");
        dev.peanuts.ui.Sheet s = new dev.peanuts.ui.Sheet(a);
        s.setTitle(title);
        if (!f.isEmpty()) s.setMessage(Lang.any(a, "Tap a folder to remove it from the list."));
        s.setItems(items, (d, w) -> {
            if (w == f.size()) { pickFolder(a, request); return; }
            if (own != null && w == f.size() + extra) {
                if (OwnConsoles.use(a, key, own)) { if (changed != null) changed.run(); }
                else android.widget.Toast.makeText(a, Lang.any(a, "The app's games folder could not be created. Check that your phone has free space, or add another folder instead."), android.widget.Toast.LENGTH_LONG).show();
                return;
            }
            boolean all = w > f.size();
            new dev.peanuts.ui.Sheet(a).setTitle(all ? title : folderName(f.get(w)))
                    .setMessage(all ? Lang.any(a, "Remove every folder of this console from the list? Your game files, saves and states stay where they are. Add a folder again to bring its games back.")
                            : Lang.any(a, "Remove this folder from the list? Its games stay where they are."))
                    .setPositiveButton(Lang.any(a, "Remove"), (d2, w2) -> {
                        for (String tree : all ? f : List.of(f.get(w))) removeFolder(a, tree, key);
                        if (changed != null) changed.run();
                    })
                    .setNegativeButton(Lang.any(a, "Cancel"), null).show();
        }).setNegativeButton(Lang.any(a, "Close"), null).show();
    }
}
