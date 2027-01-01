package dev.nxnative.android;

import android.app.Activity;
import android.content.Context;
import android.content.Intent;

import java.io.File;
import java.util.ArrayList;
import java.util.List;

import dev.peanuts.folders.OwnFolder;
import dev.peanuts.ui.Lang;

/**
 * 3DECKER-NX: the small consoles: each has one row here, and the app's lists ask this table (of, all). Their cores (android/smalllib, one AAR, built from source) run
 * on the Game Boy's screen, GbaActivity, in its process :retro. An APK built without that AAR has none of them: present() is the build's word. Battery saves and save
 * states live in the app's external files folder, in a folder by the console's key (saves/, states/, system/). None needs a file from a console.
 */
final class Small {
    private Small() {}

    static final class Console {
        final String key, word, core, version;
        final String[] ext;
        final int icon, color;

        /** key: the console's in every list, and its folder; word: its name, also its folder's in the app's games folder; core: its library; version: the core, for a report */
        Console(String key, String word, String[] ext, int icon, int color, String core, String version) {
            this.key = key; this.word = word; this.ext = ext; this.icon = icon; this.color = color; this.core = core; this.version = version;
        }

        /** The preferences key of its games folders */
        String folders() { return key + "_folders"; }

        /** Its extensions as the folders' page says them (".ws, .wsc") */
        String files() { return String.join(", ", java.util.Arrays.copyOf(ext, ext[ext.length - 1].equals(".zip") ? ext.length - 1 : ext.length)); }

        /** Its row in the folders' window: what it reads */
        String note(Context c) {
            return ext[ext.length - 1].equals(".zip") ? Lang.format(c, "{} games ({}, or one in a .zip) in these folders show here.", word, files()) : Lang.format(c, "{} games ({}) in these folders show here.", word, files());
        }

        File dir(Context c) { return Gba.dir(c, key); }

        /** The game's own console (SmallFiles.kind), a .zip's by its first entry; null when the file is none */
        String kind(Context c, String path, String fileName) {
            return SmallFiles.kind(key, fileName.toLowerCase(java.util.Locale.ROOT).endsWith(".zip") ? Gba.zipFirst(c, path) : fileName);
        }

        Intent intent(Context c, String path, String name, String fileName) { return Gba.intent(c, path, name, fileName).putExtra("console", key); }

        /** Home's button: its first page, then All consoles showing its games */
        void open(Activity a) { ConsoleIntro.open(a, key, () -> AllGamesActivity.openConsole(a, key)); }

        void foldersSheet(Activity a, Runnable changed) { Gba.foldersSheet(a, PICK + index(key), changed, folders(), Lang.format(a, "{} games folders", word)); }
    }

    private static final Console[] ALL = {
            new Console(SmallFiles.WS, OwnFolder.WONDERSWAN, new String[] {".ws", ".wsc", ".zip"}, R.drawable.ic_wonderswan, 0xFFE3B7D4, "libmednafen_wswan_libretro_android.so", "Beetle WonderSwan 77d26500ac"),
            new Console(SmallFiles.NGP, OwnFolder.NEO_GEO_POCKET, new String[] {".ngp", ".ngc", ".zip"}, R.drawable.ic_neogeopocket, 0xFFC9A27A, "libmednafen_ngp_libretro_android.so", "Beetle NeoPop a50d5ac288"),
            new Console(SmallFiles.LYNX, OwnFolder.LYNX, new String[] {".lnx", ".lyx", ".zip"}, R.drawable.ic_lynx, 0xFFE8894A, "libhandy_libretro_android.so", "Handy bc55d462f0"),
            new Console(SmallFiles.PCE, OwnFolder.PC_ENGINE, new String[] {".pce", ".zip"}, R.drawable.ic_pcengine, 0xFFD9D9C8, "libmednafen_pce_fast_libretro_android.so", "Beetle PCE Fast 2e08e70fdb"),
    };

    static boolean present() { return BuildConfig.NX_SMALL && Pieces.has("libhandy_libretro_android.so"); }

    /** The small consoles of this APK; PlayStation 2, Saturn and Xbox 360, in a build asked to have them (Ps2, Saturn, X360) */
    static List<Console> all() {
        List<Console> l = present() ? new ArrayList<>(java.util.Arrays.asList(ALL)) : new ArrayList<>();
        if (Ps2.present()) l.add(Ps2.ROW);
        if (X360.present()) l.add(X360.ROW);
        if (Saturn.present()) l.add(Saturn.ROW);
        return l;
    }

    /** The console by its key; null for any other, and in an APK without them */
    static Console of(String key) {
        for (Console k : all()) if (k.key.equals(key)) return k;
        return null;
    }

    /** The console's row also when this app or this phone does not have it: its symbol and color on the page that offers it (ConsolesPage) */
    static Console row(String key) {
        for (Console k : new Console[] {Ps2.ROW, X360.ROW, Saturn.ROW}) if (k.key.equals(key)) return k;
        return of(key);
    }

    /** By its own folder's name in the app's games folder (OwnFolder) */
    static Console byFolder(String name) {
        for (Console k : all()) if (k.word.equals(name)) return k;
        return null;
    }

    private static int index(String key) {
        for (int i = 0; i < ALL.length; i++) if (ALL[i].key.equals(key)) return i;
        return Ps2.CONSOLE.equals(key) ? ALL.length : Saturn.CONSOLE.equals(key) ? ALL.length + 2 : X360.CONSOLE.equals(key) ? ALL.length + 1 : -1;
    }

    /** All consoles' request codes for a folder picked for one of them: this and up */
    private static final int PICK = 120;

    /** The console a folder was picked for (onActivityResult), or null */
    static Console picked(int request) {
        if (Ps2.present() && request == PICK + ALL.length) return Ps2.ROW;
        if (X360.present() && request == PICK + ALL.length + 1) return X360.ROW;
        if (Saturn.present() && request == PICK + ALL.length + 2) return Saturn.ROW;
        return present() && request >= PICK && request < PICK + ALL.length ? ALL[request - PICK] : null;
    }

    static void pickFolder(Activity a, Console k) { Gba.pickFolder(a, PICK + index(k.key)); }

    /** Their names in one line, for a text that lists consoles */
    static String words() {
        StringBuilder s = new StringBuilder();
        for (Console k : all()) s.append(s.length() == 0 ? "" : ", ").append(k.word);
        return s.toString();
    }
}
