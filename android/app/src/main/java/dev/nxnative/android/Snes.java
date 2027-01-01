package dev.nxnative.android;

import android.app.Activity;
import android.content.Context;
import android.content.Intent;

import java.io.File;
import java.util.List;

import dev.peanuts.ui.Lang;

/**
 * 3DECKER-NX: Super Nintendo (Super Famicom), played by the Supafaust libretro core (android/neslib, built from source) on the Game Boy's screen, GbaActivity, in
 * its process :retro, as the NES (Nes). An APK built without android/neslib's AAR has none: present() is the build's word. Battery saves and save states live in
 * the app's external files folder, snes/ (saves/, states/, system/). It needs no file from a console; a cartridge with a chip the core lacks says so (SnesCart).
 */
final class Snes {
    private Snes() {}

    /** GbaActivity's intent extra "console" for a Super Nintendo game, and the console's folder */
    static final String CONSOLE = "snes";
    static final String[] EXT = {".sfc", ".smc", ".swc", ".fig", ".zip"};
    static final String FOLDERS = "snes_folders";

    static boolean present() {
        return BuildConfig.NX_SNES && Pieces.has("libsupafaust_libretro_android.so");
    }

    static List<String> folders(Context c) { return Gba.folders(c, FOLDERS); }

    /** A .zip that holds a Super Nintendo game first (its first entry's name), else false */
    static boolean zipHasGame(Context c, String path) { return GbaFiles.snesGame(Gba.zipFirst(c, path)); }

    /** The app's folder for this console: saves/, states/ and system/ */
    static File dir(Context c) { return Gba.dir(c, CONSOLE); }

    /** The game screen's intent: the Game Boy's, saying it is a Super Nintendo game */
    static Intent intent(Context c, String path, String name, String fileName) {
        return Gba.intent(c, path, name, fileName).putExtra("console", CONSOLE);
    }

    /** Home's Super Nintendo button: All consoles showing its games; with no folder yet, its page offers to add one */
    static void open(Activity a) {
        AllGamesActivity.openConsole(a, OtherGames.SNES);
    }

    /** The folders sheet: each folder (tap to remove it) and Add games folder */
    static void foldersSheet(Activity a, int request, Runnable changed) {
        Gba.foldersSheet(a, request, changed, FOLDERS, Lang.any(a, "Super Nintendo games folders"));
    }
}
