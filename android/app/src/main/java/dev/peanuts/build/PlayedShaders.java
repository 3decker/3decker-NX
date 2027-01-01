package dev.peanuts.build;

import java.io.BufferedReader;
import java.io.File;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;

/**
 * 3DECKER-NX: the shaders a Switch 1 game asked for that its library lacks. The engine saves them while the game runs (DM_NVN_SHDUMP, dm/gfx/nvn/nvn_shsave.h), back on Home the player is asked
 * whether to add them (PlayedShadersUi), and {@link #TOOL} puts them in a library of their own, which the engine searches after the game's ({@link #ENV}). The game's library is never written.
 * Everything is in &lt;no_backup&gt;/played/&lt;title ID&gt;/ ({@code saved/}, {@code lib/}): parts of the player's game, which no backup, export or report takes, and which go with the game's files
 * (StorageScan.gameExtras). To do this for every game is an idea of Raitchi's (igawa6/Raitchi); no code of it is here. Plain Java (peanuts/tests/test_played_shaders_java.py)
 */
public final class PlayedShaders {
    private PlayedShaders() {}

    /** Whether games save what they lack unless the player says otherwise. Off until a phone has measured it with the game running (the PC's figures are in test_shader_save.py) */
    public static final boolean DEFAULT_ON = false;
    public static final String ENV = "DM_VK_SHLIB_PLAYED", TOOL = "dm/peanuts/mods/played_shaders.py", DIR = "played";
    /** At most this many a game (and 32 MiB: nvn_shsave.h NVN_SHS_BYTES), and this much in all */
    public static final int MAX = 512;
    static final long GAME_BYTES = 32L << 20, ALL_BYTES = 4 * GAME_BYTES;

    public static File home(File noBackup, String titleId) { return new File(new File(noBackup, DIR), titleId.toUpperCase(Locale.ROOT)); }
    /** Where a game's are saved; the games of RuntimeShaderMap.PLAY keep their folder, which Prepare reads */
    public static File saved(File noBackup, File ext, String titleId) { return RuntimeShaderMap.PLAY.contains(titleId) ? RuntimeShaderMap.playDir(ext, titleId) : new File(home(noBackup, titleId), "saved"); }
    public static File lib(File noBackup, String titleId) { return new File(home(noBackup, titleId), "lib"); }

    /** Only Switch 1 games: Switch 2's engine has its own way (Shaders while playing) */
    public static boolean covers(String titleId) { return titleId != null && titleId.startsWith("01"); }

    /** The start's lines: where to save, when on and there is room in all, and the libraries added so far, newest first: a joined one before those it takes the place of (also when saving is off) */
    public static List<String> env(File noBackup, File ext, String titleId, String chain, boolean on) {
        List<String> out = new ArrayList<>();
        if (!covers(titleId)) return out;
        boolean play = RuntimeShaderMap.PLAY.contains(titleId);
        File save = saved(noBackup, ext, titleId);
        if ((play || on && room(new File(noBackup, DIR), titleId)) && (save.isDirectory() || save.mkdirs())) {
            out.add("DM_NVN_SHDUMP=" + save.getPath());
            if (!play) out.add("DM_NVN_SHDUMP_MAX=" + MAX);
        }
        File[] libs = lib(noBackup, titleId).listFiles((d, n) -> n.matches("\\d{1,6}") && new File(d, n + "/v-" + chain + "/dmsh_vk.lib").isFile());
        if (libs == null || libs.length == 0) return out;
        java.util.Arrays.sort(libs, java.util.Comparator.comparingInt((File f) -> -Integer.parseInt(f.getName())));
        StringBuilder b = new StringBuilder(ENV + "=");
        for (File l : libs) b.append(b.length() > ENV.length() + 1 ? ":" : "").append(new File(l, "v-" + chain + "/dmsh_vk.lib").getPath());
        out.add(b.toString());
        return out;
    }

    /** Whether what every game saved leaves room for this one's; four full folders never pass it, so fewer are not read */
    static boolean room(File played, String titleId) {
        File[] games = played.listFiles(File::isDirectory);
        if (games == null || games.length * GAME_BYTES < ALL_BYTES) return true;
        long n = 0;
        for (File g : games) if (!g.getName().equals(titleId)) n += size(new File(g, "saved"));
        return n + GAME_BYTES <= ALL_BYTES;
    }

    private static long size(File dir) {
        long n = 0;
        File[] l = dir.listFiles();
        if (l != null) for (File f : l) n += f.length();
        return n;
    }

    /** Whether the game's library is this version's own. Beside an older one that still plays, the host may leave the added ones out: nothing is offered until it is updated */
    static boolean current(String pack, String chain) { return pack != null && new File(pack, "shaders/v-" + chain + "/dmsh_vk.lib").isFile(); }

    /** What the tool said of each saved shader at this version: key to added, game, bad or failed (retry: it was damaged and may be saved again, so not seen) */
    static Map<String, String> seen(File lib, String chain) {
        Map<String, String> out = new HashMap<>();
        File f = new File(lib, "seen-" + chain + ".tsv");
        if (!f.isFile()) return out;
        try (BufferedReader r = Files.newBufferedReader(f.toPath(), StandardCharsets.UTF_8)) {
            for (String l; (l = r.readLine()) != null; ) { String[] c = l.split("\t"); if (c.length == 2 && !c[1].equals("retry")) out.put(c[0], c[1]); }
        } catch (IOException | RuntimeException e) { out.clear(); }   // not readable: the tool looks at them again
        return out;
    }

    /** The saved shaders (both files there) that the tool has not looked at */
    public static int pending(File saved, File lib, String chain) {
        String[] l = saved.list();
        if (l == null) return 0;
        Set<String> names = new HashSet<>(java.util.Arrays.asList(l));
        Map<String, String> seen = seen(lib, chain);
        int n = 0;
        for (String s : l) if (s.matches("[0-9a-f]{16}\\.code") && names.contains(s.substring(0, 16) + ".ctl") && !seen.containsKey(s.substring(0, 16))) n++;
        return n;
    }

    public static int added(File lib, String chain) { int n = 0; for (String s : seen(lib, chain).values()) if (s.equals("added")) n++; return n; }

    /** How many the offer names: none when no more are there than when the player last said not now (or a run failed) */
    public static int offer(File saved, File lib, String chain) { int n = pending(saved, lib, chain); return n > asked(lib) ? n : 0; }

    private static int asked(File lib) {
        try { return Integer.parseInt(new String(Files.readAllBytes(new File(lib, "asked").toPath()), StandardCharsets.UTF_8).trim()); } catch (IOException | RuntimeException e) { return 0; }
    }

    /** The question was answered with n waiting; 0 after they were added: the next new one is offered */
    public static void asked(File lib, int n) {
        try { lib.mkdirs(); Files.write(new File(lib, "asked").toPath(), String.valueOf(n).getBytes(StandardCharsets.UTF_8)); } catch (IOException e) { /* asked again the next time */ }
    }
}
