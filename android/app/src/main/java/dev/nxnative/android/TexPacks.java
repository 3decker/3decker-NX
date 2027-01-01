package dev.nxnative.android;

import java.io.File;

/**
 * 3DECKER-NX: texture packs of the PSP, the Dreamcast, GameCube and Wii, where their cores look for them, a folder for each game, and the one switch a game's page has for
 * them. The cores load a pack while the game runs and take nothing else from it (pictures and, on the PSP, its list, textures.ini). A pack switched off waits in the folder
 * beside ({@code <root>.off}), so the core does not see it and nothing is copied. Pure, for the JVM test (dm/tools/tests/test_android_texpacks.py).
 */
final class TexPacks {
    private TexPacks() {}

    /** PPSSPP's: {@code <the game's code, ULUS10000>/}, its pack unpacked or as textures.zip; dir: the console's folder (Psp.dir) */
    static File psp(File dir) { return new File(dir, "saves/PSP/TEXTURES"); }

    /** Flycast's: {@code <the disc's number, MK-51000, spaces as _>/}; dir: the console's folder (Dc.dir) */
    static File dc(File dir) { return new File(dir, "system/dc/textures"); }

    /** Dolphin's: {@code <the disc's ID, GZLE01>/}; dir: Dolphin's folder (the app's external files, dolphin) */
    static File gc(File dir) { return new File(dir, "Load/Textures"); }

    /** Where the switched-off packs of these wait: outside, as Dolphin reads every folder under its own */
    static File off(File root) { return new File(root.getPath() + ".off"); }

    static final int NONE = 0, ON = 1, OFF = 2;

    static int state(File root, String id) { return id == null ? NONE : full(new File(root, id)) ? ON : full(new File(off(root), id)) ? OFF : NONE; }
    static File folder(File root, String id) { return state(root, id) == OFF ? new File(off(root), id) : new File(root, id); }

    /** The pack moved in or out of the core's sight; false when the phone would not */
    static boolean turn(File root, String id, boolean on) {
        File in = new File(root, id), out = new File(off(root), id), from = on ? out : in, to = on ? in : out;
        if (!full(from)) return full(to);
        to.getParentFile().mkdirs();
        clear(to);
        return !to.exists() && from.renameTo(to);
    }

    /** An empty folder (or one with hidden names only), which a core makes by itself: it would stop the move */
    private static void clear(File d) {
        if (full(d)) return;
        File[] in = d.listFiles();
        if (in != null) for (File f : in) f.delete();
        d.delete();
    }

    static long size(File f) {
        File[] in = f.listFiles();
        if (in == null) return f.length();
        long n = 0;
        for (File x : in) n += size(x);
        return n;
    }

    private static boolean full(File game) {
        String[] in = game.list();   // null for a file
        if (in != null) for (String n : in) if (!n.startsWith(".")) return true;
        return false;
    }

    // ---- Dolphin reads packs only with its switch on: the game's own settings file (GameSettings/<ID>.ini), never the one for every game ----

    static final String SECTION = "Video_Settings", HIRES = "HiresTextures";

    /** The file's text without the key, and without the section when nothing else is in it */
    static String without(String text) {
        StringBuilder out = new StringBuilder();
        String[] lines = text.split("(?<=\n)");
        boolean in = false;
        for (int i = 0; i < lines.length; i++) {
            String t = lines[i].trim();
            if (t.startsWith("[")) {
                in = t.equals("[" + SECTION + "]");
                if (in) {
                    boolean other = false;
                    for (int j = i + 1; j < lines.length && !lines[j].trim().startsWith("["); j++) other |= !lines[j].trim().isEmpty() && !key(lines[j]);
                    if (!other) { while (i + 1 < lines.length && !lines[i + 1].trim().startsWith("[")) i++; continue; }
                }
            }
            if (in && key(lines[i])) continue;
            out.append(lines[i]);
        }
        return out.toString();
    }

    private static boolean key(String line) { int e = line.indexOf('='); return e > 0 && line.substring(0, e).trim().equals(HIRES); }

    /** Whether a game's folder there has something in it. Hidden names do not count: PPSSPP makes the folder itself, with a .nomedia */
    static boolean any(File root) {
        File[] games = root.listFiles();
        if (games != null) for (File g : games) {
            if (g.getName().startsWith(".")) continue;
            if (full(g)) return true;
        }
        return false;
    }

    /** The value of the cores' options */
    static String word(File root) { return any(root) ? "enabled" : "disabled"; }
}
