package dev.nxnative.android;

import java.io.File;

/**
 * 3DECKER-NX: texture packs of the PSP and the Dreamcast, where their cores look for them, a folder for each game: whether there is any, so that a core is told to look only
 * then. Both load a pack while the game runs and take nothing else from it (pictures and, on the PSP, its list, textures.ini). Pure, for the JVM test
 * (dm/tools/tests/test_android_texpacks.py).
 */
final class TexPacks {
    private TexPacks() {}

    /** PPSSPP's: {@code <the game's code, ULUS10000>/}, its pack unpacked or as textures.zip; dir: the console's folder (Psp.dir) */
    static File psp(File dir) { return new File(dir, "saves/PSP/TEXTURES"); }

    /** Flycast's: {@code <the disc's number, MK-51000, spaces as _>/}; dir: the console's folder (Dc.dir) */
    static File dc(File dir) { return new File(dir, "system/dc/textures"); }

    /** Whether a game's folder there has something in it. Hidden names do not count: PPSSPP makes the folder itself, with a .nomedia */
    static boolean any(File root) {
        File[] games = root.listFiles();
        if (games != null) for (File g : games) {
            if (g.getName().startsWith(".")) continue;
            String[] in = g.list();   // null for a file
            if (in != null) for (String n : in) if (!n.startsWith(".")) return true;
        }
        return false;
    }

    /** The value of the cores' options */
    static String word(File root) { return any(root) ? "enabled" : "disabled"; }
}
