package dev.nxnative.android;

import android.app.Activity;
import android.content.Context;
import android.content.Intent;
import android.net.Uri;

import java.io.File;
import java.util.ArrayList;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Locale;
import java.util.Set;

import dev.peanuts.ui.Lang;

/**
 * 3DECKER-NX: Nintendo 64, played by mupen64plus-next built without GLideN64 (paraLLEl-RDP on Vulkan, paraLLEl-RSP) through LibretroDroid with its Vulkan
 * bridge (android/n64lib: all built from source), on this app's own game screen N64Activity, in its own process :n64. A prototype: an APK has it only when
 * android/n64lib's AARs were built (BuildConfig.NX_N64); every other build is unchanged. Games are the player's own dumps in the folders picked here;
 * saves and states live in the app's external files folder, n64/.
 */
final class N64 {
    private N64() {}

    static final String SCREEN = "dev.nxnative.android.N64Activity";
    static final String PROCESS = ":n64";
    static final String[] EXT = {".z64", ".n64", ".v64"};
    static final String FOLDERS = "n64_folders";

    static boolean present() {
        return BuildConfig.NX_N64;
    }

    /** A Nintendo 64 game's file by its extension (pure) */
    static boolean isGame(String fileName) {
        String n = fileName == null ? "" : fileName.toLowerCase(Locale.ROOT);
        for (String e : EXT) if (n.endsWith(e)) return true;
        return false;
    }

    /** A save's name: the game file's name without its extension (pure) */
    static String saveName(String fileName) {
        String n = fileName == null ? "game" : fileName;
        int dot = n.lastIndexOf('.');
        return (dot > 0 ? n.substring(0, dot) : n).replaceAll("[\\\\/:*?\"<>|]", "_");
    }

    static List<String> folders(Context c) { return Gba.folders(c, FOLDERS); }

    static void addFolder(Context c, Uri tree) { Gba.addFolder(c, tree, FOLDERS); }

    /** The app's folder for this console: saves/, states/ and system/ */
    static File dir(Context c) {
        File ext = c.getExternalFilesDir(null);
        File d = new File(ext != null ? ext : c.getFilesDir(), "n64");
        for (String s : new String[] {"saves", "states", "system"}) //noinspection ResultOfMethodCallIgnored
            new File(d, s).mkdirs();
        return d;
    }

    static Intent intent(Context c, String path, String name, String fileName) {
        Intent i = new Intent().setClassName(c, SCREEN).putExtra("path", path).putExtra("tdx_name", name).putExtra("file", fileName);
        if (path.startsWith("content://")) i.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
        return i;
    }

    /** The folders sheet, as the Game Boy's: each folder (tap to remove it), Add games folder and the console's games off the list */
    static void foldersSheet(Activity a, int request, Runnable changed) {
        Gba.foldersSheet(a, request, changed, FOLDERS, Lang.any(a, "Nintendo 64 games folders"));
    }
}
