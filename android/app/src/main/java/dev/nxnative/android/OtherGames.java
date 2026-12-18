package dev.nxnative.android;

import android.app.Activity;
import android.content.Context;
import android.content.Intent;
import android.database.Cursor;
import android.net.Uri;
import android.os.Handler;
import android.os.Looper;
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
 * folder (its "game_path" in azahar_preferences). Folders picked in an emulator are document trees this app was granted, so this process reads them too.
 */
final class OtherGames {
    private OtherGames() {}

    static final String GC = "gc", WIIU = "wiiu", N3DS = "3ds";

    static final class Game {
        final String console, name, path;
        Game(String console, String name, String path) { this.console = console; this.name = name; this.path = path; }
    }

    static final String[] GC_EXT = {".iso", ".rvz", ".gcz", ".wbfs", ".ciso", ".wia", ".gcm", ".wad", ".dol", ".elf", ".tgc", ".nfs"};
    static final String[] N3DS_EXT = {".3ds", ".cci", ".cxi", ".3dsx", ".app", ".elf", ".axf"};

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
            if (path != null && !path.isEmpty()) out.add(new Game(WIIU, name == null || name.isEmpty() ? path : unxml(name), unxml(path)));
        }
        return out;
    }

    private static String tag(String body, String t) {
        Matcher m = Pattern.compile("<" + t + ">(.*?)</" + t + ">", Pattern.DOTALL).matcher(body);
        return m.find() ? m.group(1).trim() : null;
    }

    static String unxml(String s) { return s.replace("&lt;", "<").replace("&gt;", ">").replace("&quot;", "\"").replace("&apos;", "'").replace("&amp;", "&"); }

    /** Every game found, by console, then by name; on a thread of its own (it reads folders) */
    static List<Game> scan(Context c) {
        List<Game> out = new ArrayList<>();
        File ext = c.getExternalFilesDir(null);
        if (Gc.present() && ext != null) {
            for (String f : dolphinFolders(read(new File(ext, "dolphin/Config/Dolphin.ini")))) walk(c, f, GC, GC_EXT, out);
        }
        if (WiiU.present() && ext != null) out.addAll(cemuTitles(read(new File(ext, "cemu/title_list_cache.xml"))));
        if (N3ds.present()) {
            @SuppressWarnings("deprecation") String p = c.getSharedPreferences("azahar_preferences", Context.MODE_MULTI_PROCESS).getString("game_path", "");
            if (p != null && !p.isEmpty()) walk(c, p, N3DS, N3DS_EXT, out);
        }
        List<Game> sorted = new ArrayList<>();
        for (String k : new String[] {GC, WIIU, N3DS}) {
            List<Game> one = new ArrayList<>();
            for (Game g : out) if (g.console.equals(k)) one.add(g);
            Collections.sort(one, (a, b) -> a.name.compareToIgnoreCase(b.name));
            sorted.addAll(one);
        }
        return sorted;
    }

    private static String read(File f) {
        try { return f.isFile() ? new String(Files.readAllBytes(f.toPath()), StandardCharsets.UTF_8) : null; } catch (IOException e) { return null; }
    }

    /** A folder (a document tree's URI or a plain path), two levels down at most */
    private static void walk(Context c, String folder, String console, String[] exts, List<Game> out) {
        if (folder.startsWith("content://")) {
            try {
                Uri tree = Uri.parse(folder);
                String doc = DocumentsContract.isDocumentUri(c, tree) ? DocumentsContract.getDocumentId(tree) : DocumentsContract.getTreeDocumentId(tree);
                walkTree(c, tree, doc, console, exts, out, 0);
            } catch (RuntimeException e) { /* a folder no longer granted or gone: skipped */ }
        } else {
            walkFile(new File(folder), console, exts, out, 0);
        }
    }

    private static void walkTree(Context c, Uri tree, String doc, String console, String[] exts, List<Game> out, int depth) {
        Uri kids = DocumentsContract.buildChildDocumentsUriUsingTree(tree, doc);
        try (Cursor q = c.getContentResolver().query(kids, new String[] {DocumentsContract.Document.COLUMN_DOCUMENT_ID, DocumentsContract.Document.COLUMN_DISPLAY_NAME,
                DocumentsContract.Document.COLUMN_MIME_TYPE}, null, null, null)) {
            if (q == null) return;
            while (q.moveToNext() && out.size() < 2000) {
                String id = q.getString(0), name = q.getString(1), mime = q.getString(2);
                if (DocumentsContract.Document.MIME_TYPE_DIR.equals(mime)) {
                    if (depth < 2) walkTree(c, tree, id, console, exts, out, depth + 1);
                    continue;
                }
                String e = name == null ? null : ext(name, exts);
                if (e != null) out.add(new Game(console, nameOf(name, e), DocumentsContract.buildDocumentUriUsingTree(tree, id).toString()));
            }
        } catch (RuntimeException ignored) { /* a folder that cannot be read: skipped */ }
    }

    private static void walkFile(File dir, String console, String[] exts, List<Game> out, int depth) {
        File[] l = dir.listFiles();
        if (l == null) return;
        for (File f : l) {
            if (f.isDirectory()) { if (depth < 2) walkFile(f, console, exts, out, depth + 1); continue; }
            String e = ext(f.getName(), exts);
            if (e != null) out.add(new Game(console, nameOf(f.getName(), e), f.getPath()));
        }
    }

    static String consoleWord(String k) { return GC.equals(k) ? "GameCube / Wii" : WIIU.equals(k) ? "Wii U" : "Nintendo 3DS"; }

    /** The game started straight in its emulator (each in its own process, as from its own list) */
    static void start(Activity a, Game g) {
        try {
            Intent i = new Intent();
            switch (g.console) {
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
            }
            a.startActivity(i);
        } catch (RuntimeException e) {
            Toast.makeText(a, Lang.pick(a, "Could not start it: ", "No se pudo iniciar: ") + e.getMessage(), Toast.LENGTH_LONG).show();
        }
    }

    /** Home's All consoles: the list, read on a thread, then shown; a tap starts the game */
    static void show(Activity a) {
        boolean es = Lang.spanish(a);
        Toast.makeText(a, es ? "Buscando juegos…" : "Looking for games…", Toast.LENGTH_SHORT).show();
        Handler ui = new Handler(Looper.getMainLooper());
        new Thread(() -> {
            List<Game> games = scan(a.getApplicationContext());
            ui.post(() -> {
                if (a.isFinishing() || a.isDestroyed()) return;
                dev.peanuts.ui.Sheet s = new dev.peanuts.ui.Sheet(a).setTitle(es ? "Juegos de todas las consolas" : "Games of every console");
                if (games.isEmpty()) {
                    s.setMessage(es ? "Todavía no hay juegos de GameCube, Wii, Wii U ni 3DS. Abre la consola en Home y agrega la carpeta donde tienes tus juegos; aparecerán aquí. Los juegos de Switch están en Home."
                            : "No GameCube, Wii, Wii U or 3DS games yet. Open the console from Home and add the folder with your games; they show here. Switch games are on Home.")
                            .setPositiveButton("OK", null).show();
                    return;
                }
                String[] items = new String[games.size()];
                for (int i = 0; i < items.length; i++) items[i] = games.get(i).name + "\n" + consoleWord(games.get(i).console);
                s.setItems(items, (d, w) -> start(a, games.get(w))).setNegativeButton(es ? "Cerrar" : "Close", null).show();
            });
        }, "other-games").start();
    }
}
