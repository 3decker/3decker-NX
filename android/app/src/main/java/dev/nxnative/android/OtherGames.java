package dev.nxnative.android;

import android.app.Activity;
import android.content.Context;
import android.content.Intent;
import android.database.Cursor;
import android.net.Uri;
import android.provider.DocumentsContract;
import android.widget.Toast;

import java.io.File;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Locale;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

import dev.peanuts.ui.Lang;

/**
 * 3DECKER-NX: the games of the other consoles in one list (Home's All consoles), each started straight in its emulator. Nothing is scanned that the emulator does not
 * already know: Dolphin's game folders (ISOPath lines of dolphin/Config/Dolphin.ini), Cemu's title list (cemu/title_list_cache.xml, names included) and Azahar's games
 * folder (its "game_path" in azahar_preferences); 3DECKER-NX: and the Game Boy games folders picked in the app itself (Gba.folders). Folders picked in an emulator are
 * document trees this app was granted, so this process reads them too.
 */
final class OtherGames {
    private OtherGames() {}

    static final String GC = "gc", WIIU = "wiiu", N3DS = "3ds", GBA = "gba", NDS = "nds", N64K = "n64", NES = "nes", SNES = "snes", SEGA = "sega", PS1 = "ps1", PSP = "psp", DC = "dc";   // 3DECKER-NX: gba is the Game Boy family (GB, GBC, GBA: Game.sub); nds the Nintendo DS; n64 the Nintendo 64 prototype (N64, android/n64lib); sega the Sega family (Sega, Game.sub: DiscFiles' words)

    static final class Game {
        final String console, name, path;
        String azahar;   // 3DECKER-NX: Azahar's own JSON for this game (its list), handed back to it whole when it starts
        String sub;   // 3DECKER-NX: a Game Boy game's own console: GB, GBC or GBA (Gba.kind; a .zip's first entry)
        String file;   // 3DECKER-NX: a Game Boy or Nintendo DS game's file name (its saves are named after it)
        Game(String console, String name, String path) { this.console = console; this.name = name; this.path = path; }
    }

    static final String[] GC_EXT = {".iso", ".rvz", ".gcz", ".wbfs", ".ciso", ".wia", ".gcm", ".wad", ".dol", ".elf", ".tgc", ".nfs"};
    static final String[] N3DS_EXT = {".3ds", ".cci", ".cxi", ".3dsx", ".app", ".elf", ".axf", ".cia", ".zcia", ".zcci", ".zcxi", ".z3dsx"};   // 3DECKER-NX: our Azahar lists and plays a .cia without installing it (azahar patch, Game.ciaExtensions)

    /** The file's extension in this list (lower case), else null */
    static String ext(String name, String[] list) {
        String n = name.toLowerCase(Locale.ROOT);
        for (String e : list) if (n.endsWith(e)) return e;
        return null;
    }

    /** A file's name as a game's: no extension, no bracketed tags at the end, underscores and dots as spaces (pure, for the JVM test) */
    static String nameOf(String file, String ext) {
        String s = ext != null && file.toLowerCase(Locale.ROOT).endsWith(ext) ? file.substring(0, file.length() - ext.length()) : file;
        s = s.replace('_', ' ');
        String t = s.replaceAll("\\s*[\\[(][^\\[\\]()]*[\\])]\\s*$", "");
        while (!t.equals(s)) { s = t; t = s.replaceAll("\\s*[\\[(][^\\[\\]()]*[\\])]\\s*$", ""); }
        s = s.trim();
        return s.isEmpty() ? file : s;
    }

    /** Dolphin.ini's game folders, in order (pure) */
    static List<String> dolphinFolders(String ini) {
        List<String> out = new ArrayList<>();
        if (ini == null) return out;
        boolean general = false;
        for (String line : ini.split("\n")) {
            String l = line.trim();
            if (l.startsWith("[")) { general = l.equalsIgnoreCase("[General]"); continue; }
            if (!general) continue;
            Matcher m = Pattern.compile("^ISOPath(\\d+)\\s*=\\s*(.*)$").matcher(l);
            if (m.matches() && !m.group(2).isEmpty()) out.add(m.group(2));
        }
        return out;
    }

    /** Cemu's title list: name and path of each title (pure) */
    static List<Game> cemuTitles(String xml) {
        List<Game> out = new ArrayList<>();
        if (xml == null) return out;
        Matcher m = Pattern.compile("<title\\b[^>]*>(.*?)</title>", Pattern.DOTALL).matcher(xml);
        while (m.find()) {
            String body = m.group(1);
            String name = tag(body, "name"), path = tag(body, "path");
            if (path != null && !path.isEmpty()) out.add(new Game(WIIU, name == null || name.isEmpty() ? path : DriverStore.unescape(name), DriverStore.unescape(path)));
        }
        return out;
    }

    private static String tag(String body, String t) {
        Matcher m = Pattern.compile("<" + t + ">(.*?)</" + t + ">", Pattern.DOTALL).matcher(body);
        return m.find() ? m.group(1).trim() : null;
    }

    /** Every game found, by console, then by name; on a thread of its own (it reads folders). unread gets the consoles with a folder that could not be read now (right after an app update the document provider can refuse a moment, a card can be out):
     *  none found there does not mean that the player has no games */
    static List<Game> scan(Context c, java.util.Set<String> unread) {
        List<Game> out = new ArrayList<>();
        File ext = c.getExternalFilesDir(null);
        if (Gc.present() && ext != null) {
            List<String> folders = dolphinFolders(read(new File(ext, "dolphin/Config/Dolphin.ini")));
            if (folders.isEmpty()) unread.add(GC + PARTLY);   // 3DECKER-NX: none, or its file could not be read now: the player's own covers wait (OwnCover.WAIT_MS), not gone at once
            for (String f : folders) walk(c, f, GC, GC_EXT, out, unread);
        }
        if (WiiU.present() && ext != null) {
            out.addAll(cemuTitles(read(new File(ext, "cemu/title_list_cache.xml"))));
            WiiULog.tidy(new File(ext, "cemu"));   // 3DECKER-NX: the log kept for a report goes with its game
        }
        if (N3ds.present()) {
            @SuppressWarnings("deprecation") android.content.SharedPreferences az = dev.peanuts.SafePrefs.look(c, "azahar_preferences");
            List<Game> listed = azaharList(az.getStringSet("Games", null));   // 3DECKER-NX: Azahar's own list, with its titles, once it was opened
            if (!listed.isEmpty()) out.addAll(listed);
            else {
                String p = az.getString("game_path", "");
                if (p != null && !p.isEmpty()) walk(c, p, N3DS, N3DS_EXT, out, unread);
            }
        }
        if (Gba.present()) for (String f : Gba.folders(c)) walk(c, f, GBA, Gba.EXT, out, unread);
        if (Nds.present()) for (String f : Nds.folders(c)) walk(c, f, NDS, Nds.EXT, out, unread);   // 3DECKER-NX: the Nintendo DS games folders
        if (N64.present()) for (String f : N64.folders(c)) walk(c, f, N64K, N64.EXT, out, unread);
        if (Nes.present()) for (String f : Nes.folders(c)) walk(c, f, NES, Nes.EXT, out, unread);   // 3DECKER-NX: android/neslib's two consoles
        if (Snes.present()) for (String f : Snes.folders(c)) walk(c, f, SNES, Snes.EXT, out, unread);
        List<Game> sorted = new ArrayList<>();
        if (Sega.present()) for (String f : Sega.folders(c)) walk(c, f, SEGA, Sega.EXT, out, unread);   // 3DECKER-NX: android/segalib and android/ps1lib
        if (Ps1.present()) for (String f : Ps1.folders(c)) walk(c, f, PS1, Ps1.EXT, out, unread);
        if (Psp.present()) for (String f : Psp.folders(c)) walk(c, f, PSP, Psp.EXT, out, unread);   // 3DECKER-NX: android/psplib
        if (Dc.present()) for (String f : Dc.folders(c)) walk(c, f, DC, Dc.EXT, out, unread);   // 3DECKER-NX: android/dclib
        for (Small.Console s : Small.all()) for (String f : Gba.folders(c, s.folders())) walk(c, f, s.key, s.ext, out, unread);   // 3DECKER-NX: android/smalllib
        dropListed(c, out);
        for (String k : new String[] {GC, WIIU, N3DS, GBA, NDS, N64K, NES, SNES, SEGA, PS1, PSP, DC}) {
            List<Game> one = new ArrayList<>();
            for (Game g : out) if (g.console.equals(k)) one.add(g);
            Collections.sort(one, (a, b) -> a.name.compareToIgnoreCase(b.name));
            sorted.addAll(one);
        }
        for (Small.Console s : Small.all()) {
            List<Game> one = new ArrayList<>();
            for (Game g : out) if (g.console.equals(s.key)) one.add(g);
            Collections.sort(one, (a, b) -> a.name.compareToIgnoreCase(b.name));
            sorted.addAll(one);
        }
        tidyCovers(c, ext, sorted, unread);
        return sorted;
    }

    /**
     * 3DECKER-NX (issue #123): the player's own covers of games that are on no list any more go (OwnCover.tidy). At once when the console's folders were read whole;
     * after a while when that is not known: a folder inside that did not read, or a list its emulator keeps (Wii U, 3DS, GameCube without Dolphin's settings), which
     * can be empty for a moment. Never for a console whose folder could not be read: its card may be out
     */
    private static void tidyCovers(Context c, File ext, List<Game> games, java.util.Set<String> unread) {
        java.util.Set<String> keys = new java.util.HashSet<>();
        for (Game g : games) keys.add(ShortcutKeys.otherKey(g.console, g.path));
        OwnCover.tidy(c.getFilesDir(), keys, k -> !AllGamesActivity.has(k) || unread.contains(k),
                k -> !WIIU.equals(k) && !N3DS.equals(k) && !unread.contains(k + PARTLY) && (!GC.equals(k) || ext != null && new File(ext, "dolphin/Config/Dolphin.ini").isFile()),
                System.currentTimeMillis());
    }

    /** 3DECKER-NX: the discs an .m3u beside them names, and the .iso a .cue names, are that one game: they are not listed again by themselves */
    private static void dropListed(Context c, List<Game> all) {
        java.util.Set<String> named = new java.util.HashSet<>();
        boolean iso = false;   // no .iso in the lists: no .cue has to be read
        for (Game g : all) if (g.file != null && g.file.toLowerCase(Locale.ROOT).endsWith(".iso")) iso = true;
        for (Game g : all) {
            boolean cue = iso && g.file != null && g.file.toLowerCase(Locale.ROOT).endsWith(".cue");
            if (g.file == null || !cue && !g.file.toLowerCase(Locale.ROOT).endsWith(".m3u")) continue;
            List<String> discs = Looks.of(g.path, "discs", () -> discs(c, g.path, cue));
            if (discs != null) for (String one : discs) named.add(g.console + ":" + parent(g.path) + ":" + one.toLowerCase(Locale.ROOT));
        }
        if (!named.isEmpty()) all.removeIf(g -> g.file != null && named.contains(g.console + ":" + parent(g.path) + ":" + g.file.toLowerCase(Locale.ROOT)));
    }

    /** The files an .m3u or a .cue names; null when it cannot be read */
    private static List<String> discs(Context c, String path, boolean cue) {
        byte[] b = new byte[1 << 14];
        int n = 0, r;
        try (java.io.InputStream in = path.startsWith("content://") ? c.getContentResolver().openInputStream(Uri.parse(path)) : new java.io.FileInputStream(path)) {
            while (in != null && n < b.length && (r = in.read(b, n, b.length - n)) > 0) n += r;
        } catch (IOException | RuntimeException e) { return null; }
        String text = new String(b, 0, n, StandardCharsets.UTF_8);
        List<String> out = new ArrayList<>();
        for (String one : cue ? DiscFiles.cueFiles(text) : DiscFiles.playlist(text)) out.add(one);
        return out;
    }

    /** The folder part of a path or of a document's URI, whose slashes are written %2F (pure) */
    static String parent(String path) {
        int at = Math.max(path.lastIndexOf('/'), path.toLowerCase(Locale.ROOT).lastIndexOf("%2f"));
        return at < 0 ? "" : path.substring(0, at);
    }

    /** Azahar's game list as it keeps it (GameHelper.KEY_GAMES: one JSON Game a string). Games in its folder only: an installed title's path is inside
     *  Azahar's user folder, which only its own process knows, and system titles are not games (pure but for org.json) */
    static List<Game> azaharList(java.util.Set<String> set) {
        List<Game> out = new ArrayList<>();
        if (set == null) return out;
        java.util.Set<String> seen = new java.util.HashSet<>();
        for (String one : set) {
            try {
                org.json.JSONObject o = new org.json.JSONObject(one);
                if (o.optBoolean("isInstalled") || o.optBoolean("isSystemTitle")) continue;
                String path = o.optString("path", ""), title = o.optString("title", "").trim();
                if (path.startsWith("!")) path = path.substring(1);   // Azahar marks a plain file path with "!" (GameHelper.getGameFromIntent); the file itself is after it
                if (path.isEmpty() || !seen.add(path)) continue;
                if (title.isEmpty()) title = o.optString("filename", path);
                Game g = new Game(N3DS, title, path);
                g.azahar = one;
                out.add(g);
            } catch (org.json.JSONException e) { /* an entry of another shape: skipped */ }
        }
        return out;
    }

    private static String read(File f) {
        try { return f.isFile() ? new String(Files.readAllBytes(f.toPath()), StandardCharsets.UTF_8) : null; } catch (IOException e) { return null; }
    }

    /** In unread after a console: its folders were read, but not one inside them, or not to the end (MAX). Only the covers' tidying asks (tidyCovers) */
    private static final String PARTLY = "/partly";

    private static final int MAX = 2000;   // games of one folder: more is a folder picked by mistake

    /** A folder (a document tree's URI or a plain path), two levels down at most */
    private static void walk(Context c, String folder, String console, String[] exts, List<Game> all, java.util.Set<String> unread) {
        List<Game> out = new ArrayList<>();   // each folder has its own MAX: a big one does not hide the next console's games
        if (folder.startsWith("content://")) {
            boolean ok = false;
            try {
                Uri tree = Uri.parse(folder);
                String doc = DocumentsContract.isDocumentUri(c, tree) ? DocumentsContract.getDocumentId(tree) : DocumentsContract.getTreeDocumentId(tree);
                ok = walkTree(c, tree, doc, console, exts, out, 0, unread);
                if (!ok) {   // once more, a moment later
                    out.clear();
                    try { Thread.sleep(400); } catch (InterruptedException e) { Thread.currentThread().interrupt(); }
                    ok = walkTree(c, tree, doc, console, exts, out, 0, unread);
                }
            } catch (RuntimeException e) { /* a folder no longer granted or gone: skipped */ }
            if (!ok) unread.add(console);
        } else if (!walkFile(c, new File(folder), console, exts, out, 0, unread)) unread.add(console);
        if (out.size() >= MAX) unread.add(console + PARTLY);
        all.addAll(out);
    }

    /** false when the folder itself could not be read; one inside it that cannot is only skipped */
    private static boolean walkTree(Context c, Uri tree, String doc, String console, String[] exts, List<Game> out, int depth, java.util.Set<String> unread) {
        Uri kids = DocumentsContract.buildChildDocumentsUriUsingTree(tree, doc);
        try (Cursor q = c.getContentResolver().query(kids, new String[] {DocumentsContract.Document.COLUMN_DOCUMENT_ID, DocumentsContract.Document.COLUMN_DISPLAY_NAME,
                DocumentsContract.Document.COLUMN_MIME_TYPE, DocumentsContract.Document.COLUMN_SIZE, DocumentsContract.Document.COLUMN_LAST_MODIFIED}, null, null, null)) {
            if (q == null) return false;
            while (q.moveToNext() && out.size() < MAX) {
                String id = q.getString(0), name = q.getString(1), mime = q.getString(2);
                if (DocumentsContract.Document.MIME_TYPE_DIR.equals(mime)) {
                    if (depth < 2 && !walkTree(c, tree, id, console, exts, out, depth + 1, unread)) unread.add(console + PARTLY);
                    continue;
                }
                String e = name == null ? null : ext(name, exts);
                if (e == null) continue;
                String path = DocumentsContract.buildDocumentUriUsingTree(tree, id).toString();
                Looks.seen(path, q.isNull(3) ? 0 : q.getLong(3), q.isNull(4) ? 0 : q.getLong(4));
                add(c, out, console, name, e, path);
            }
            return true;
        } catch (RuntimeException e) { return false; }
    }

    private static boolean walkFile(Context c, File dir, String console, String[] exts, List<Game> out, int depth, java.util.Set<String> unread) {
        File[] l = dir.listFiles();
        if (l == null) return false;
        for (File f : l) {
            if (out.size() >= MAX) return true;
            if (f.isDirectory()) { if (depth < 2 && !walkFile(c, f, console, exts, out, depth + 1, unread)) unread.add(console + PARTLY); continue; }
            String e = ext(f.getName(), exts);
            if (e == null) continue;
            Looks.seen(f.getPath(), f.length(), f.lastModified());
            add(c, out, console, f.getName(), e, f.getPath());
        }
        return true;
    }

    /** A file found: a game of the console; 3DECKER-NX: a Game Boy game knows its own console, and a .zip counts only when its first entry is one */
    private static void add(Context c, List<Game> out, String console, String name, String e, String path) {
        Game g = new Game(console, nameOf(name, e), path);
        if (GBA.equals(console)) {
            g.sub = ".zip".equals(e) ? Gba.zipKind(c, path) : Gba.kind(name);
            if (g.sub == null) return;
            g.file = name;
        } else if (NDS.equals(console)) {   // 3DECKER-NX: a .zip counts when its first entry is a DS game
            if (".zip".equals(e) && !Nds.zipHasGame(c, path)) return;
            g.sub = "NDS";
            g.file = name;
        } else if (NES.equals(console) || SNES.equals(console)) {
            if (".zip".equals(e) && !(NES.equals(console) ? Nes.zipHasGame(c, path) : Snes.zipHasGame(c, path))) return;
            g.sub = NES.equals(console) ? "NES" : "SNES";
            g.file = name;
        } else if (SEGA.equals(console)) {   // 3DECKER-NX: which Sega console; a README.md or a disc's track is no game
            g.sub = Sega.kind(c, path, name);
            if (g.sub == null) return;
            g.file = name;
        } else if (PS1.equals(console)) {
            g.sub = "PS1";
            g.file = name;
        } else if (PSP.equals(console)) {
            String own = name;
            if (".pbp".equals(e)) {   // a PlayStation game packed for the PSP is that console's
                String[] d = Looks.of(path, "pbp", () -> { PspDisc x = Psp.about(c, path); return x == null ? null : new String[] {x.ps1() ? "PS1" : "PSP", x.title == null ? "" : x.title.trim()}; });   // not its picture
                if (d != null && d[0].equals("PS1")) return;
                own = PspDisc.fileName(name, path);   // every such game is an EBOOT.PBP in a folder of its own: its states and settings go by the folder (GbaActivity)
                String title = d == null ? "" : d[1];
                if (!own.equals(name)) { g = new Game(console, title.isEmpty() ? nameOf(own, e) : title, path); }
            }
            g.sub = "PSP";
            g.file = name;
        } else if (DC.equals(console)) {   // 3DECKER-NX: a disc's description is often called disc.gdi in a folder with the game's name
            String own = DcDisc.fileName(name, path);
            if (!own.equals(name)) g = new Game(console, nameOf(own, e), path);
            g.sub = "DC";
            g.file = name;
        }
        if (Small.of(console) != null) {   // 3DECKER-NX: which of the console's models, a .zip's by its first entry
            g.sub = Small.of(console).kind(c, path, name);
            if (g.sub == null) return;
            g.file = name;
        }
        if (N64K.equals(console)) { g.sub = "N64"; g.file = name; }   // its box: libretro-thumbnails by the file's name, as a Game Boy game's
        out.add(g);
    }

    /** 3DECKER-NX: the emulator inside the app that plays the console, with the release its AAR is made from (android/gclib, wiiulib, 3dslib), for a report */
    static String core(String k) { return Small.of(k) != null ? Small.of(k).version + " (LibretroDroid 0.14.0)" : GC.equals(k) ? "Dolphin 2609b" : WIIU.equals(k) ? "Cemu 0.5" : GBA.equals(k) ? "mGBA 0.10.5 (LibretroDroid 0.14.0)"
            : NDS.equals(k) ? "melonDS DS 1.4.0 (LibretroDroid 0.14.0)" : N64K.equals(k) ? "mupen64plus-next 8623e490a8 paraLLEl-RDP (LibretroDroid 0.14.0 + Vulkan)"
            : NES.equals(k) ? "Nestopia 2.0.0 d071ee07c3 (LibretroDroid 0.14.0)" : SNES.equals(k) ? "Supafaust 1.29.0 642d1d1b66 (LibretroDroid 0.14.0)"
            : SEGA.equals(k) ? "BlastEm b910633a25 (LibretroDroid 0.14.0)" : PS1.equals(k) ? "SwanStation c79458aa0b (LibretroDroid 0.14.0)" : PSP.equals(k) ? "PPSSPP 2.0.2 facf1f401c (LibretroDroid 0.14.0)" : DC.equals(k) ? "Flycast 2.7 5aa091fde6 (LibretroDroid 0.14.0)" : "Azahar 2127.1.1"; }

    static String consoleWord(String k) { return Small.of(k) != null ? Small.of(k).word : GC.equals(k) ? "GameCube / Wii" : WIIU.equals(k) ? "Wii U" : GBA.equals(k) ? "Game Boy / Color / Advance" : NDS.equals(k) ? "Nintendo DS"
            : N64K.equals(k) ? "Nintendo 64" : NES.equals(k) ? "NES" : SNES.equals(k) ? "Super Nintendo" : SEGA.equals(k) ? "Sega" : PS1.equals(k) ? "PlayStation" : PSP.equals(k) ? "PSP" : DC.equals(k) ? "Dreamcast" : "Nintendo 3DS"; }

    /** Azahar's Game made from the JSON its list keeps (kotlinx: Json.Default.decodeFromString(Game.serializer(), json)); by reflection, so the app
     *  builds without the 3DS library too; null when it cannot be made */
    static android.os.Parcelable azaharGame(String json) {
        if (json == null) return null;
        try {
            Class<?> gameClass = Class.forName("org.citra.citra_emu.model.Game");
            Object companion = gameClass.getField("Companion").get(null);
            Object serializer = companion.getClass().getMethod("serializer").invoke(companion);
            Class<?> jsonClass = Class.forName("kotlinx.serialization.json.Json");
            Object format = jsonClass.getField("Default").get(null);
            Object game = jsonClass.getMethod("decodeFromString", Class.forName("kotlinx.serialization.DeserializationStrategy"), String.class).invoke(format, serializer, json);
            return game instanceof android.os.Parcelable ? (android.os.Parcelable) game : null;
        } catch (ReflectiveOperationException | RuntimeException | LinkageError e) {
            android.util.Log.w("OtherGames", "Azahar's game not made: " + e);
            return null;
        }
    }

    /** The game started straight in its emulator (each in its own process, as from its own list) */
    static void start(Activity a, Game g) { start(a, g, 0); }

    /** The same, with flags for the emulator's screen (ShortcutLaunch: a task of its own); 3DECKER-NX: the sheet shown instead of a start, else null */
    static android.app.Dialog start(Activity a, Game g, int flags) {
        if (GameArt.gbaVirtualConsole(a, g)) {   // the 3DS emulator stops these at once ("a GBA title"): say why instead
            return new dev.peanuts.ui.Sheet(a)
                    .setTitle(g.name)
                    .setMessage(Lang.pick(a,
                            "This is a Game Boy Advance game from the 3DS Virtual Console. The 3DS emulator cannot play those yet.",
                            "Este es un juego de Game Boy Advance de la Consola Virtual de 3DS. El emulador de 3DS todavía no puede jugarlos.",
                            "Este é um jogo de Game Boy Advance do Virtual Console do 3DS. O emulador de 3DS ainda não consegue jogá-los."))
                    .setPositiveButton(Lang.pick(a, "OK", "Entendido", "Entendi"), null)
                    .show();
        }
        android.app.Dialog held = UpdateRestoreUi.holds(a, g.console);   // 3DECKER-NX: its save may be half restored
        if (held != null) return held;
        try {
            Intent i = new Intent();
            Small.Console small = Small.of(g.console);
            if (small != null) i = small.intent(a, g.path, g.name, g.file);   // 3DECKER-NX: the same screen, with android/smalllib's cores
            else switch (g.console) {
                case GBA:   // 3DECKER-NX: the app's own game screen (GbaActivity, its process :retro)
                    i = Gba.intent(a, g.path, g.name, g.file);
                    break;
                case NDS:   // 3DECKER-NX: the same screen, with the Nintendo DS core
                    i = Nds.intent(a, g.path, g.name, g.file);
                    break;
                case NES:   // 3DECKER-NX: the same screen, with the NES and Super Nintendo cores
                    i = Nes.intent(a, g.path, g.name, g.file);
                    break;
                case SNES:
                    i = Snes.intent(a, g.path, g.name, g.file);
                    break;
                case SEGA:   // 3DECKER-NX: the same screen, with android/segalib's and android/ps1lib's cores
                    i = Sega.intent(a, g.path, g.name, g.file);
                    break;
                case PS1:
                    i = Ps1.intent(a, g.path, g.name, g.file);
                    break;
                case PSP:   // 3DECKER-NX: and android/psplib's
                    i = Psp.intent(a, g.path, g.name, g.file);
                    break;
                case DC:   // 3DECKER-NX: and android/dclib's
                    i = Dc.intent(a, g.path, g.name, g.file);
                    break;
                case N64K:   // 3DECKER-NX: the Nintendo 64 prototype's own screen (N64Activity, its process :n64)
                    i = N64.intent(a, g.path, g.name, g.file);
                    break;
                case GC:   // Dolphin's MainActivity starts what an intent names (its StartupHandler), then leaves
                    i.setClassName(a, "org.dolphinemu.dolphinemu.ui.main.MainActivity");
                    if (g.path.startsWith("content://")) { i.setData(Uri.parse(g.path)); i.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION); }
                    else i.putExtra("AutoStartFile", g.path);
                    break;
                case WIIU:   // Cemu's emulation screen takes the title's path (its own list does the same)
                    i.setClassName(a, "info.cemu.cemu.emulation.EmulationActivity");
                    i.setAction(Intent.ACTION_VIEW);
                    i.putExtra("info.cemu.cemu.LaunchPath", g.path);
                    break;
                default:   // Azahar's emulation screen opens the file it is given (as its shortcuts do)
                    i.setClassName(a, "org.citra.citra_emu.activities.EmulationActivity");
                    i.setAction(Intent.ACTION_VIEW);
                    i.setData(g.path.startsWith("content://") ? Uri.parse(g.path) : Uri.fromFile(new File(g.path)));
                    i.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
                    android.os.Parcelable whole = azaharGame(g.azahar);
                    if (whole != null) i.putExtra("game", whole);   // as Azahar's own list starts it: a .cia it plays without installing needs its Game, not only its file
            }
            i.addFlags(flags);
            i.putExtra("tdx_name", g.name);   // the game's name for its pause menu's Report this game (EmuMenus, Cemu's patch); never sent with the path
            AllGamesPlay.starting(a.getApplicationContext(), g.console + ":" + g.path);   // when it was played, and for how long (All consoles)
            LastGame.keep(a, new LastGame(System.currentTimeMillis(), g.console + ":" + g.path, g.console, AllGamesActivity.consoleLabel(g.console), g.name));
            i = RetroEnding.through(a, i);
            // A shortcut on the lower screen's home: the game goes to the main screen, as a Switch game does (Screens.startGame). Only a start with a task of its own can
            if ((flags & Intent.FLAG_ACTIVITY_NEW_TASK) == 0 || !dev.peanuts.Screens.fromBelow(a) || !dev.peanuts.Screens.startOn(a, i, android.view.Display.DEFAULT_DISPLAY)) a.startActivity(i);
        } catch (RuntimeException e) {
            android.util.Log.w("OtherGames", "start: " + g.console, e);
            dev.peanuts.ui.Toasts.makeText(a, Lang.any(a, "The game did not open. Check that its file is still in its folder, then try again."), Toast.LENGTH_LONG).show();
        }
        return null;
    }
}
