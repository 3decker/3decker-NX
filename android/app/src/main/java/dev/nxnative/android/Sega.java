package dev.nxnative.android;

import android.app.Activity;
import android.content.Context;
import android.content.Intent;
import android.net.Uri;

import java.io.File;
import java.io.IOException;
import java.io.InputStream;
import java.util.List;

import dev.peanuts.ui.Lang;

/**
 * 3DECKER-NX: Sega Genesis (Mega Drive), Master System, Game Gear, Sega CD and 32X, played by the BlastEm libretro core (android/segalib, built from source) on the
 * Game Boy's screen, GbaActivity, in its process :retro. One console in the app's lists, as the Game Boy family is: each game knows its own (Game.sub, DiscFiles).
 * An APK built without android/segalib's AAR has none: present() is the build's word. Battery saves and save states live in the app's external files folder, sega/
 * (saves/, states/, system/). Cartridges need no file from a console; a Sega CD disc needs the player's own BIOS, and a 32X cartridge its two or three, in system/.
 */
final class Sega {
    private Sega() {}

    /** GbaActivity's intent extra "console" for a Sega game, and the console's folder */
    static final String CONSOLE = "sega";
    static final String[] EXT = {".md", ".gen", ".smd", ".bin", ".sms", ".gg", ".32x", ".cue", ".chd", ".iso", ".m3u", ".zip"};
    static final String FOLDERS = "sega_folders";
    /** What the 32X needs in system/: the main and the sub processor's BIOS, and the Genesis side's */
    static final String[] X32_BIOS = {"32X_M_BIOS.bin", "32X_S_BIOS.bin", "32X_G_BIOS.bin"};

    static boolean present() {
        return BuildConfig.NX_SEGA && Pieces.has("libblastem_libretro_android.so");
    }

    static List<String> folders(Context c) { return Gba.folders(c, FOLDERS); }

    /** The game's own console (DiscFiles' words), null when the file is none: a .zip by its first entry, a .md or .bin by its header (a README.md, a disc's track) */
    static String kind(Context c, String path, String fileName) {
        if (fileName.toLowerCase(java.util.Locale.ROOT).endsWith(".zip")) {
            String first = Gba.zipFirst(c, path);
            return DiscFiles.segaCartridge(first) ? DiscFiles.segaKind(first) : null;
        }
        String k = DiscFiles.segaKind(fileName);
        if (k == null || !DiscFiles.doubtful(fileName)) return k;
        Boolean game = Looks.of(path, "sega", () -> header(c, path));
        return game != null && game ? k : null;
    }

    /** Whether the file begins as a Mega Drive cartridge does; null when it cannot be read */
    private static Boolean header(Context c, String path) {
        byte[] b = new byte[0x110];
        try (InputStream in = path.startsWith("content://") ? c.getContentResolver().openInputStream(Uri.parse(path)) : new java.io.FileInputStream(path)) {
            if (in == null) return null;
            int n = 0, r;
            while (n < b.length && (r = in.read(b, n, b.length - n)) > 0) n += r;
            return DiscFiles.genesisHeader(b, n);
        } catch (IOException | RuntimeException e) {
            return null;
        }
    }

    /** The app's folder for this console: saves/, states/ and system/ */
    static File dir(Context c) { return Gba.dir(c, CONSOLE); }

    /** The game screen's intent: the Game Boy's, saying it is a Sega game */
    static Intent intent(Context c, String path, String name, String fileName) {
        return Gba.intent(c, path, name, fileName).putExtra("console", CONSOLE);
    }

    /** Home's Sega button: All consoles showing its games; with no folder yet, its page offers to add one */
    static void open(Activity a) {
        AllGamesActivity.openConsole(a, OtherGames.SEGA);
    }

    /** The folders sheet: each folder (tap to remove it) and Add games folder */
    static void foldersSheet(Activity a, int request, Runnable changed) {
        Gba.foldersSheet(a, request, changed, FOLDERS, Lang.any(a, "Sega games folders"));
    }
}
