package dev.nxnative.android;

import android.content.Context;

import java.io.File;

/**
 * 3DECKER-NX: Sega Saturn: played by the YabaSanshiro libretro core (android/saturnlib, built from source) on the Game Boy's screen, GbaActivity, in
 * its process :retro, with the Saturn's own on-screen buttons (SaturnPads) and no save states (RetroPlay). An APK has it when android/app/new_consoles.tsv says so. The console's BIOS is needed, from the
 * player's own console: the app asks for the file and keeps a copy (saturn/system). The console's own memory is saves/yabasanshiro/backup.bin.
 */
final class Saturn {
    private Saturn() {}

    static final String CONSOLE = SmallFiles.SATURN;
    static final String LIBRARY = "libyabasanshiro_libretro_android.so";
    /** The console's BIOS, in system/: the first of the names the core looks for */
    static final String BIOS = "saturn_bios.bin";

    static final Small.Console ROW = new Small.Console(CONSOLE, "Sega Saturn", new String[] {".cue", ".chd", ".iso"}, R.drawable.ic_saturn, 0xFF8FA3C8, LIBRARY, "YabaSanshiro 3.4.2 848ad362e9");

    static boolean present() { return BuildConfig.NX_SATURN && Pieces.has("libyabasanshiro_libretro_android.so"); }

    static boolean hasBios(Context c) { return SaturnFiles.biosSize(new File(new File(ROW.dir(c), "system"), BIOS).length()); }
}
