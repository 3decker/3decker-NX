package dev.nxnative.android;

import android.app.Activity;
import android.content.Context;
import android.content.Intent;

import java.io.File;
import java.util.List;

import dev.peanuts.ui.Lang;

/**
 * 3DECKER-NX: PlayStation, played by the SwanStation libretro core (android/ps1lib, built from source) on the Game Boy's screen, GbaActivity, in its process
 * :retro. An APK built without android/ps1lib's AAR has none: present() is the build's word. Memory cards (a file a game, or one for all the discs of an .m3u) and
 * save states live in the app's external files folder, ps1/ (saves/, states/, system/). No file from a console is needed: the core carries OpenBIOS (PCSX-Redux's,
 * MIT); the player's own BIOS, in system/, is used instead when it is there.
 */
final class Ps1 {
    private Ps1() {}

    /** GbaActivity's intent extra "console" for a PlayStation game, and the console's folder */
    static final String CONSOLE = "ps1";
    static final String[] EXT = {".cue", ".chd", ".pbp", ".iso", ".m3u"};
    static final String FOLDERS = "ps1_folders";

    static boolean present() {
        return BuildConfig.NX_PS1 && Pieces.has("libswanstation_libretro_android.so");
    }

    static List<String> folders(Context c) { return Gba.folders(c, FOLDERS); }

    /** The app's folder for this console: saves/, states/ and system/ */
    static File dir(Context c) { return Gba.dir(c, CONSOLE); }

    /** The game screen's intent: the Game Boy's, saying it is a PlayStation game */
    static Intent intent(Context c, String path, String name, String fileName) {
        return Gba.intent(c, path, name, fileName).putExtra("console", CONSOLE);
    }

    /** Home's PlayStation button: All consoles showing its games; with no folder yet, its page offers to add one */
    static void open(Activity a) {
        AllGamesActivity.openConsole(a, OtherGames.PS1);
    }

    /** The folders sheet: each folder (tap to remove it) and Add games folder */
    static void foldersSheet(Activity a, int request, Runnable changed) {
        Gba.foldersSheet(a, request, changed, FOLDERS, Lang.any(a, "PlayStation games folders"));
    }
}
