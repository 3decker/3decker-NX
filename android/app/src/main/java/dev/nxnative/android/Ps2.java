package dev.nxnative.android;

import android.content.Context;

import java.io.File;

/**
 * 3DECKER-NX: PlayStation 2, experimental: played by the ARMSX2 libretro core (android/ps2lib, built from source) on the Game Boy's screen, GbaActivity, in its
 * process :retro, with the PlayStation's on-screen buttons. An APK has it when android/app/new_consoles.tsv says so: present() is the build's word. The app's lists
 * ask Small's table, where it is one more row. The console's BIOS is needed, from the player's own console: the app asks for the file and keeps a copy
 * (ps2/system/pcsx2/bios). The memory cards are beside it, in ps2/system/pcsx2/memcards.
 */
final class Ps2 {
    private Ps2() {}

    static final String CONSOLE = SmallFiles.PS2;
    static final String LIBRARY = "libarmsx2_libretro_android.so";
    /** The console's BIOS, in system/: the core takes any file of its folder that is one */
    static final String BIOS = "pcsx2/bios/bios.bin";

    static final Small.Console ROW = new Small.Console(CONSOLE, "PlayStation 2", new String[] {".iso", ".chd", ".cso", ".zso", ".m3u"}, R.drawable.ic_ps2, 0xFF6C7BD9, LIBRARY, "ARMSX2 3.1 6812270467");

    static boolean present() { return BuildConfig.NX_PS2 && Pieces.has("libarmsx2_libretro_android.so"); }

    /** Any BIOS in the core's folder, this app's copy or one the player put there */
    static boolean hasBios(Context c) {
        File[] l = new File(new File(ROW.dir(c), "system"), BIOS).getParentFile().listFiles();
        if (l != null) for (File f : l) if (f.length() >= Ps2Files.BIOS_MIN && f.length() <= Ps2Files.BIOS_MAX) return true;
        return false;
    }
}
