package dev.nxnative.android;

import android.app.Activity;
import android.content.Context;
import android.content.Intent;

import java.io.File;
import java.util.List;

import dev.peanuts.ui.Lang;

/**
 * 3DECKER-NX: Dreamcast, experimental, played by the Flycast libretro core (android/dclib, built from source) on the Game Boy's screen, GbaActivity, in its process
 * :retro. An APK built without android/dclib's AAR has none: present() is the build's word. Each game's memory card (saves/, a VMU image) and the save states live in
 * the app's external files folder, dc/. No file from a console is needed: the core has its own replacement of the BIOS.
 */
final class Dc {
    private Dc() {}

    /** GbaActivity's intent extra "console" for a Dreamcast game, and the console's folder */
    static final String CONSOLE = "dc";
    static final String[] EXT = {".gdi", ".cue", ".chd", ".cdi", ".m3u"};
    static final String FOLDERS = "dc_folders";

    static boolean present() {
        return BuildConfig.NX_DC && Pieces.has("libflycast_libretro_android.so");
    }

    static List<String> folders(Context c) { return Gba.folders(c, FOLDERS); }

    /** The app's folder for this console: saves/, states/ and system/ */
    static File dir(Context c) { return Gba.dir(c, CONSOLE); }

    /** The game screen's intent: the Game Boy's, saying it is a Dreamcast game */
    static Intent intent(Context c, String path, String name, String fileName) {
        return Gba.intent(c, path, name, fileName).putExtra("console", CONSOLE);
    }

    /** Home's Dreamcast button: All consoles showing its games; with no folder yet, its page offers to add one */
    static void open(Activity a) {
        AllGamesActivity.openConsole(a, OtherGames.DC);
    }

    /** The folders sheet: each folder (tap to remove it) and Add games folder */
    static void foldersSheet(Activity a, int request, Runnable changed) {
        Gba.foldersSheet(a, request, changed, FOLDERS, Lang.any(a, "Dreamcast games folders"));
    }
}
