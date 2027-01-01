package dev.nxnative.android;

import android.app.Activity;
import android.content.Context;
import android.content.Intent;

import java.io.File;
import java.util.List;

import dev.peanuts.ui.Lang;

/**
 * 3DECKER-NX: NES (Famicom), played by the Nestopia libretro core (android/neslib, built from source) on the Game Boy's screen, GbaActivity, in its process
 * :retro (one core per process: a game of any console there closes the open one first). An APK built without android/neslib's AAR has no NES: present() is the
 * build's word. Games are the player's own dumps in the folders picked here (document trees, kept as the Game Boy's are); battery saves and save states live
 * in the app's external files folder, nes/ (saves/, states/, system/). It needs no file from a console. Famicom Disk System games (.fds) are not listed: they
 * need that console's BIOS, and a side changer the screen does not have.
 */
final class Nes {
    private Nes() {}

    /** GbaActivity's intent extra "console" for a NES game, and the console's folder */
    static final String CONSOLE = "nes";
    static final String[] EXT = {".nes", ".unf", ".unif", ".zip"};
    static final String FOLDERS = "nes_folders";

    static boolean present() {
        return BuildConfig.NX_NES && Pieces.has("libnestopia_libretro_android.so");
    }

    static List<String> folders(Context c) { return Gba.folders(c, FOLDERS); }

    /** A .zip that holds a NES game first (its first entry's name), else false */
    static boolean zipHasGame(Context c, String path) { return GbaFiles.nesGame(Gba.zipFirst(c, path)); }

    /** The app's folder for this console: saves/, states/ and system/ */
    static File dir(Context c) { return Gba.dir(c, CONSOLE); }

    /** The game screen's intent: the Game Boy's, saying it is a NES game */
    static Intent intent(Context c, String path, String name, String fileName) {
        return Gba.intent(c, path, name, fileName).putExtra("console", CONSOLE);
    }

    /** Home's NES button: All consoles showing the NES games; with no folder yet, its page offers to add one */
    static void open(Activity a) {
        AllGamesActivity.openConsole(a, OtherGames.NES);
    }

    /** The folders sheet: each folder (tap to remove it) and Add games folder */
    static void foldersSheet(Activity a, int request, Runnable changed) {
        Gba.foldersSheet(a, request, changed, FOLDERS, Lang.any(a, "NES games folders"));
    }
}
