package dev.peanuts.folders;

import java.io.File;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;

/**
 * 3DECKER-NX: the app's own games folder, for a player who has none yet: {@link #PATH} in the phone's shared storage, made only when the player asks (the
 * setup's games step, Settings › Library). One name in every language, so a phone whose language changes keeps the same folder, and "Games" is the word the
 * app's guides already use. Inside, one folder for Switch and one for each console whose games the app itself lists from a plain path. Nothing here moves,
 * renames or deletes: what is there already is used as it is. Plain Java (no android.*): peanuts/tests/test_own_folder.py runs OwnFolderJvmTest on it.
 */
public final class OwnFolder {
    private OwnFolder() {}

    public static final String PATH = "3decker-NX/Games", SWITCH = "Switch", GAME_BOY = "Game Boy", DS = "Nintendo DS", N64 = "Nintendo 64", NES = "NES", SNES = "Super Nintendo", SEGA = "Sega", PS1 = "PlayStation", PSP = "PSP", DC = "Dreamcast";
    public static final String WONDERSWAN = "WonderSwan", NEO_GEO_POCKET = "Neo Geo Pocket", LYNX = "Atari Lynx", PC_ENGINE = "PC Engine";   // 3DECKER-NX: android/smalllib

    /** What {@link #make} did. READY: the folder is there, made now or before; BLOCKED: a file has its name; FAILED: the storage is out, full or read-only */
    public enum Made { READY, NO_ACCESS, BLOCKED, FAILED }

    /** The folder in a shared storage (Environment.getExternalStorageDirectory()) */
    public static File dir(File storage) { return new File(storage, PATH); }

    /** Whether the option to create it shows: it is not one of the game folders. Taken off the list, it is only offered again, never added by itself */
    public static boolean offered(List<String> gameFolders, File storage) { return !holds(gameFolders, dir(storage).getPath()); }

    /** Whether a list has a folder */
    public static boolean holds(List<String> list, String path) {
        for (String d : list) if (FolderList.same(d, path)) return true;
        return false;
    }

    /** The folder and the consoles' folders in it, made where missing. A console's folder that cannot be made is left out ({@link #ready}): the games still go in the folder itself */
    public static Made make(File storage, boolean access, boolean mounted, List<String> consoles) {
        if (!access) return Made.NO_ACCESS;
        if (!mounted) return Made.FAILED;
        File d = dir(storage);
        for (File f : new File[] {d.getParentFile(), d}) if (f.exists() && !f.isDirectory()) return Made.BLOCKED;
        if (!d.isDirectory() && !d.mkdirs() && !d.isDirectory()) return Made.FAILED;
        for (String c : consoles) //noinspection ResultOfMethodCallIgnored
            new File(d, c).mkdir();
        return Made.READY;
    }

    /** The consoles whose folder is there */
    public static List<String> ready(File storage, List<String> consoles) {
        List<String> out = new ArrayList<>();
        for (String c : consoles) if (new File(dir(storage), c).isDirectory()) out.add(c);
        return out;
    }

    /** Whether a file is in another console's folder here: the Switch library does not speak of its archives (a DS game may be a .zip) */
    public static boolean otherConsole(String file) {
        String f = file.toLowerCase(Locale.ROOT);
        for (String c : new String[] {GAME_BOY, DS, N64, NES, SNES, SEGA, PS1, PSP, DC, WONDERSWAN, NEO_GEO_POCKET, LYNX, PC_ENGINE}) if (f.contains("/" + (PATH + "/" + c + "/").toLowerCase(Locale.ROOT))) return true;
        return false;
    }
}
