package dev.nxnative.android;

import android.app.Activity;
import android.content.Context;

import java.io.File;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.List;
import java.util.Map;
import java.util.Set;

import dev.peanuts.mods.CheatFile;
import dev.peanuts.mods.CheatSources;

/**
 * PEANUTS: what Mods & Cheats (dev.peanuts.mods.CheatsPage) needs of the launcher package about a game's cheats, on its cheat sources
 * (dev.peanuts.mods.CheatSources) instead of upstream's imported/ folder. A Peanuts Native file in upstream's launcher package, as ModCheats.java: Prefs, Pack
 * and Profile are package-private.
 */
public final class CheatsBridge {
    private CheatsBridge() {}

    /** Request codes: a cheat file (.txt, .zip), a cheat folder (60 to 73: LibrarySettings and its neighbours) */
    public static final int REQ_FILE = 83, REQ_FOLDER = 84;

    /** The game's cheats folder: the merged file a start writes (DM_CHEATS) and sources/ with the player's imports */
    public static File folder(Context c, String titleId) { return CheatsUi.folder(c, titleId); }

    /** The game's main builds, first 16 hex digits upper case: its pack's build rows, else its profile's builds (a game not prepared yet); empty when neither knows */
    public static Set<String> builds(String titleId, String packDir) {
        if (packDir != null && !packDir.isEmpty()) {
            try { Set<String> b = Cheats.builds16(String.join(" ", Pack.read(new File(packDir)).builds)); if (!b.isEmpty()) return b; } catch (IOException | RuntimeException ignored) { }
        }
        Profile p = Profile.of(titleId);
        return Cheats.builds16(p == null ? "" : p.builds);
    }

    /** The version game.tsv names for a main build ("2.0.2"), null when it names none */
    public static String version(String titleId, String build16) {
        Profile p = Profile.of(titleId);
        if (p == null || build16 == null) return null;
        try {
            for (Map.Entry<Long, Map<String, String>> e : p.buildMap().entrySet()) {
                String main = e.getValue().get("main");
                if (main != null && main.length() >= 16 && main.substring(0, 16).equalsIgnoreCase(build16)) return p.display(e.getKey());
            }
        } catch (RuntimeException ignored) { }
        return null;
    }

    /** The cheats that come with the app for this build (the profile's file in the pack), null when the pack has none */
    /** The game's name in its profile, else null: what the mod search asks for (the list's own name may be the player's); from Cherry Native 1.2.0 */
    public static String name(String titleId) { Profile p = Profile.of(titleId); return p == null ? null : p.name; }

    public static String appText(String packDir, String build) {
        File f = packDir == null || packDir.isEmpty() ? null : Cheats.packFile(new File(packDir), build);
        if (f == null) return null;
        try { return new String(Files.readAllBytes(f.toPath()), StandardCharsets.UTF_8); } catch (IOException e) { return null; }
    }

    // ---- For the Mods & Cheats page (dev.peanuts.mods.CheatsPage, Part D) ----

    /** The size of main's code in the pack (main.fixups.tsv "# TEXT_END"), which tells a code cheat from a data cheat; -1 when the pack has none */
    public static long textEnd(String packDir) {
        if (packDir == null || packDir.isEmpty()) return -1;
        if (is32(packDir)) return textEnd32(new File(packDir, "main.a32code"));   // 3DECKER-NX: it has no main.fixups.tsv: a data cheat was called a code one
        File f = new File(packDir, "main.fixups.tsv");
        if (!f.isFile()) return -1;
        try (java.io.BufferedReader r = new java.io.BufferedReader(new java.io.InputStreamReader(new java.io.FileInputStream(f), StandardCharsets.UTF_8))) {
            for (String l; (l = r.readLine()) != null && l.startsWith("#"); ) {
                String[] w = l.substring(1).trim().split("\\s+");
                if (w.length >= 2 && w[0].equals("TEXT_END")) return Long.parseLong(w[1].replaceFirst("^0[xX]", ""), 16);
            }
        } catch (IOException | NumberFormatException ignored) { }
        return -1;
    }

    /** 3DECKER-NX: whether the pack is a 32-bit game's: the host refuses its code cheats (cheats_low.h), so the page says it before the game runs */
    public static boolean is32(String packDir) { return packDir != null && !packDir.isEmpty() && Pack.a32(new File(packDir)); }

    /** The end of a 32-bit main's code as the host has it: the first code offset and four bytes for each entry of the table (a32_rt.c a32_code_parse); -1 for another file */
    static long textEnd32(File f) {
        try (java.io.DataInputStream in = new java.io.DataInputStream(new java.io.FileInputStream(f))) {
            byte[] h = new byte[32];
            in.readFully(h);
            java.nio.ByteBuffer b = java.nio.ByteBuffer.wrap(h).order(java.nio.ByteOrder.LITTLE_ENDIAN);
            return h[0] == 'A' && h[1] == '3' && h[2] == '2' && h[3] == 'C' ? (b.getInt(8) & 0xFFFFFFFFL) + 4 * (b.getInt(20) & 0xFFFFFFFFL) : -1;
        } catch (IOException e) { return -1; }
    }

    /**
     * The merge a start would make now (ModCheats.install): the app's cheats, the player's sources and the enabled mods' cheat files of this build, with every
     * cheat's key; textEnd gives the kinds (CheatFile.parse). The page switches by these keys
     */
    public static CheatSources.Merged merged(Context c, String titleId, String gameDir, String packDir, String build, long textEnd) {
        String app = appText(packDir, build);
        List<ModCheats.ModFile> mods = ModCheats.of(modDirs(gameDir, titleId, packDir), build, null);
        return CheatSources.merge(ModCheats.blocks(app == null ? "" : app, folder(c, titleId), build, mods, textEnd));
    }

    /** The enabled mods' cheats folders, as GameActivity.start finds them (dev.peanuts.mods.ModRuntime.cheatsDirs beside the game) */
    static List<File> modDirs(String gameDir, String titleId, String packDir) {
        if (gameDir == null || gameDir.isEmpty()) return java.util.Collections.emptyList();
        File game = new File(gameDir);
        try {
            return dev.peanuts.mods.ModRuntime.cheatsDirs(dev.peanuts.build.NspDirect.gameHome(game), titleId, packDir == null || packDir.isEmpty() ? null : new File(packDir));   // PEANUTS: the mods' home (beside direct/ for a direct NSP/XCI game)
        } catch (RuntimeException e) {
            return java.util.Collections.emptyList();
        }
    }

    /** 3DECKER-NX: the game's Back up saves, from the question before a cheat that can damage a save (CheatsPage.askHarm) */
    public static void backUpSaves(Activity a, String titleId, String gameDir) {
        if (a instanceof MainActivity)
            for (Game g : Game.load(a)) if (g.titleId.equalsIgnoreCase(titleId) && GameList.samePath(g.gameDir, gameDir)) { SaveUi.backup((MainActivity) a, g); return; }
        dev.peanuts.ui.Toasts.makeText(a, "No backup was made. Use Back up saves on the game's Saves tab.", android.widget.Toast.LENGTH_LONG).show();
    }

    /** The player's toggles, by key (the merged file's names) */
    public static Set<String> on(Context c, String titleId) { return Prefs.cheatsOn(c, titleId); }
    public static void on(Context c, String titleId, Set<String> keys) { Prefs.cheatsOn(c, titleId, keys); }
    public static void on(Context c, String titleId, String key, boolean on) { Prefs.cheatOn(c, titleId, key, on); }

    /**
     * Prefs.cheats (PEANUTS hook): whether a start hands the host the game's cheats. Any game may (the profile's cheats rows are no longer asked); it does when a
     * source is on. The first time for a game, its earlier state moves over: the app's own cheats are on when the game's old Cheats switch was (master), and upstream's
     * imported files become sources (CheatSources.migrate)
     */
    public static boolean wanted(Context c, String titleId, boolean master) {
        File folder = folder(c, titleId);
        try {
            Profile p = Profile.of(titleId);
            if (!CheatSources.appKnown(folder) && (master || p != null && p.cheats)) CheatSources.appEnabled(folder, master);   // only a game that has had the switch writes a state
            List<CheatSources.Source> moved = CheatSources.migrate(folder, System.currentTimeMillis());
            if (!moved.isEmpty()) android.util.Log.i("peanuts", "cheats: " + titleId + ": " + moved.size() + " imported file(s) are sources now");
        } catch (IOException | RuntimeException e) {
            android.util.Log.w("peanuts", "cheats: " + titleId + ": the earlier state could not be moved: " + e);
            return master;
        }
        if (Boolean.TRUE.equals(CheatSources.appEnabled(folder))) return true;
        for (CheatSources.Source s : CheatSources.list(folder)) if (s.enabled && !s.files().isEmpty()) return true;
        return false;
    }

    // ---- For the in-game Mods tab (dev.peanuts.mods.ModsTab, Part E), in the game's process ----

    /** Every entry of the host's cheat file: "key\tstate\tflags\treason" a line (Native.cheatStatus, Part B); null when no file is loaded or the host has no such call */
    public static String status() {
        try { return Native.cheatStatus(); } catch (UnsatisfiedLinkError e) { return null; }
    }

    /** The host reads the merged file and its .enabled again (Native.cheatsReload): the entries now loaded, -1 the file could not be read, -2 not in this host */
    public static int reload() {
        try { return Native.cheatsReload(); } catch (UnsatisfiedLinkError e) { return -2; }
    }

    /** A cheat on or off in the running game by its key (Native.cheatSet): 1 done, 0 not a plain cheat (refused, broken), -1 no such key, -2 not in this host */
    public static int set(String key, boolean on) {
        try { return Native.cheatSet(key, on); } catch (UnsatisfiedLinkError e) { return -2; }
    }

    /** The running game stopped and started again (the Mods tab's Restart: a mod's files and code are read at a start) */
    public static void restart(Activity a) { ModsPanel.restart(a); }

    /** The game's old Cheats switch (Game settings › Cheats, Experimental), kept for {@link #wanted}'s first look */
    public static boolean master(Context c, String titleId) { return Prefs.of(c).getBoolean(Prefs.gameKey("cheats", titleId), false); }
}
