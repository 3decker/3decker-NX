package dev.nxnative.android;

import android.app.Activity;
import android.content.Context;
import android.content.Intent;

import java.io.File;
import java.util.List;

import dev.peanuts.ui.Lang;

/**
 * 3DECKER-NX: Nintendo DS, played by the melonDS DS libretro core (android/ndslib, built from source) on the Game Boy's screen, GbaActivity, in its process
 * :retro (one core per process: a game of either console closes the open one first). An APK built without android/ndslib's AAR has no DS: present() is the
 * build's word. Games are the player's own dumps in the folders picked here (document trees, kept as the Game Boy's are); battery saves, save states and an
 * optional BIOS live in the app's external files folder, nds/ (saves/, states/, system/).
 */
final class Nds {
    private Nds() {}

    /** GbaActivity's intent extra "console" for a DS game */
    static final String CONSOLE = "nds";
    static final String[] EXT = {".nds", ".zip"};
    static final String FOLDERS = "nds_folders";

    static boolean present() {
        return BuildConfig.NX_NDS && Pieces.has("libmelondsds_libretro_android.so");
    }

    static List<String> folders(Context c) { return Gba.folders(c, FOLDERS); }

    /** A .zip that holds a DS game first (its first entry's name), else false */
    static boolean zipHasGame(Context c, String path) { return GbaFiles.ndsGame(Gba.zipFirst(c, path)); }

    /** The app's folder for this console: saves/, states/ and system/ (an optional BIOS and firmware: bios7.bin, bios9.bin, firmware.bin) */
    static File dir(Context c) {
        File ext = c.getExternalFilesDir(null);
        File d = new File(ext != null ? ext : c.getFilesDir(), "nds");
        for (String s : new String[] {"saves", "states", "system"}) //noinspection ResultOfMethodCallIgnored
            new File(d, s).mkdirs();
        return d;
    }

    /** The game screen's intent: the Game Boy's, saying it is a DS game */
    static Intent intent(Context c, String path, String name, String fileName) {
        return Gba.intent(c, path, name, fileName).putExtra("console", CONSOLE);
    }

    /** Home's Nintendo DS button: All consoles showing the DS games; with no folder yet, its page offers to add one */
    static void open(Activity a) {
        AllGamesActivity.openConsole(a, OtherGames.NDS);
    }

    /** The folders sheet: each folder (tap to remove it) and Add games folder */
    static void foldersSheet(Activity a, int request, Runnable changed) {
        Gba.foldersSheet(a, request, changed, FOLDERS, Lang.any(a, "Nintendo DS games folders"));
    }
}
