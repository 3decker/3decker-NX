package dev.nxnative.android;

import android.content.Context;

import java.io.File;
import java.util.ArrayList;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Set;

import dev.peanuts.folders.OwnFolder;

/**
 * 3DECKER-NX: the consoles that get a folder in the app's own games folder (OwnFolder): Switch, and those whose folders the app keeps itself and reads by path
 * too (OtherGames.walk): Game Boy, Nintendo DS, Nintendo 64, NES, Super Nintendo, Sega and PlayStation. GameCube, Wii, Wii U and 3DS keep the folders their own screens pick, and Switch 2 its own list
 */
public final class OwnConsoles {
    private OwnConsoles() {}

    /** The folders' names, for the consoles this APK has */
    public static List<String> names() {
        List<String> out = new ArrayList<>();
        out.add(OwnFolder.SWITCH);
        for (String c : new String[] {OwnFolder.GAME_BOY, OwnFolder.DS, OwnFolder.N64, OwnFolder.NES, OwnFolder.SNES, OwnFolder.SEGA, OwnFolder.PS1}) if (key(c) != null) out.add(c);
        return out;
    }

    /** The console's folders list in the preferences, null for Switch and for a console this APK does not have */
    private static String key(String console) {
        switch (console) {
            case OwnFolder.GAME_BOY: return Gba.present() ? Gba.FOLDERS : null;
            case OwnFolder.DS: return Nds.present() ? Nds.FOLDERS : null;
            case OwnFolder.N64: return N64.present() ? N64.FOLDERS : null;
            case OwnFolder.NES: return Nes.present() ? Nes.FOLDERS : null;
            case OwnFolder.SNES: return Snes.present() ? Snes.FOLDERS : null;
            case OwnFolder.SEGA: return Sega.present() ? Sega.FOLDERS : null;
            case OwnFolder.PS1: return Ps1.present() ? Ps1.FOLDERS : null;
            default: return null;
        }
    }

    /** Each console's folder into its list, by path (read with All files access: no grant to take). Only when the player creates the games folder */
    public static void add(Context c, File storage) {
        for (String console : OwnFolder.ready(storage, names())) {
            String key = key(console), path = new File(OwnFolder.dir(storage), console).getPath();
            if (key == null || OwnFolder.holds(Gba.folders(c, key), path)) continue;
            Set<String> s = new LinkedHashSet<>(Gba.folders(c, key));
            s.add(path);
            Prefs.of(c).edit().putStringSet(key, s).apply();
        }
    }

    /** Whether a console has no games folder of the player's yet: none, or only the app's own with nothing in it, so its page still offers to add one */
    static boolean none(Context c, String key) {
        for (String f : Gba.folders(c, key)) {
            if (!f.startsWith("/") || !f.contains("/" + OwnFolder.PATH + "/")) return false;
            String[] in = new File(f).list();
            if (in != null && in.length > 0) return false;
        }
        return true;
    }
}
