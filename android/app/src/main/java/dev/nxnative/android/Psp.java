package dev.nxnative.android;

import android.app.Activity;
import android.content.Context;
import android.content.Intent;

import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.IOException;
import java.io.InputStream;
import java.util.List;

import dev.peanuts.ui.Lang;

/**
 * 3DECKER-NX: PSP, experimental, played by the PPSSPP libretro core (android/psplib, built from source) on the Game Boy's screen, GbaActivity, in its process
 * :retro. An APK built without android/psplib's AAR has none, nor has an app without its piece (Pieces): present() says. The memory stick (saves/PSP/SAVEDATA, one for every game, as on the
 * console) and the save states live in the app's external files folder, psp/. No file from a console is needed: PPSSPP has no BIOS, and the fonts are the app's own.
 */
final class Psp {
    private Psp() {}

    /** GbaActivity's intent extra "console" for a PSP game, and the console's folder */
    static final String CONSOLE = "psp";
    static final String[] EXT = {".iso", ".cso", ".chd", ".pbp"};
    static final String FOLDERS = "psp_folders";

    static boolean present() { return BuildConfig.NX_PSP && Pieces.has("libppsspp_libretro_android.so"); }

    static List<String> folders(Context c) { return Gba.folders(c, FOLDERS); }

    /** The app's folder for this console: saves/, states/ and system/ */
    static File dir(Context c) { return Gba.dir(c, CONSOLE); }

    /** The game screen's intent: the Game Boy's, saying it is a PSP game */
    static Intent intent(Context c, String path, String name, String fileName) {
        return Gba.intent(c, path, name, fileName).putExtra("console", CONSOLE);
    }

    /** Home's PSP button: All consoles showing its games; with no folder yet, its page offers to add one */
    static void open(Activity a) {
        AllGamesActivity.openConsole(a, OtherGames.PSP);
    }

    /** The folders sheet: each folder (tap to remove it) and Add games folder */
    static void foldersSheet(Activity a, int request, Runnable changed) {
        Gba.foldersSheet(a, request, changed, FOLDERS, Lang.any(a, "PSP games folders"));
    }

    /** What the game's file says of itself (PspDisc); null when it cannot be read or its format hides it (.chd) */
    static PspDisc about(Context c, String path) {
        try (GameArt.Source s = GameArt.open(c, path)) { return s == null ? null : PspDisc.of(s::read); }
        catch (IOException | RuntimeException e) { return null; }
    }

    /** The core's own files (android/psplib's psp-system.zip) in system/PPSSPP, written when they are missing or of another version of the app. Off the main thread */
    static void prepare(Context c) throws IOException {
        byte[] zip;
        try (InputStream in = c.getAssets().open("psp-system.zip")) {
            ByteArrayOutputStream o = new ByteArrayOutputStream(1 << 20);
            byte[] b = new byte[1 << 16];
            for (int n; (n = in.read(b)) > 0; ) o.write(b, 0, n);
            zip = o.toByteArray();
        }
        PspSystem.unpack(() -> new ByteArrayInputStream(zip), Integer.toHexString(RetroState.crc(zip)), new File(new File(dir(c), "system"), "PPSSPP"));
    }
}
