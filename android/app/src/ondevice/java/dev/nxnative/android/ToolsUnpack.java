package dev.nxnative.android;

import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.StandardCopyOption;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import java.util.zip.ZipEntry;
import java.util.zip.ZipInputStream;

/**
 * 3DECKER-NX: what of the APK's python.zip and tools.zip goes to the phone's storage, and when (PackNative). The shared tools and every game's small files
 * ({@code game.tsv}, {@code patches.py}, {@code patches.tsv}: the packer reads those of all games) go at the first start of an app version; a game's {@link #TABLES}
 * go when that game is prepared, or another tool runs for it ({@link #game}). Of 1.3 GB, some 40 MB are left for the games not prepared.
 *
 * <p>A profile without a shader_map.tsv has a meaning of its own (ShaderLibs.adoptSplitTables), so nothing may take a game whose tables are not there yet for one:
 * every reader asks {@link PackNative#game} for the folder, or runs through PackNative.packRun, which does for its DM_GAME.
 *
 * <p>No Android classes: peanuts/tests/test_tools_unpack.py runs it. The Switch 2 side has the same file (the test compares them).
 */
final class ToolsUnpack {
    private ToolsUnpack() {}

    /** The tables only their own game's tools read, by file name */
    static final Set<String> TABLES = new HashSet<>(Arrays.asList("shader_map.tsv", "shader_pairs.tsv", "shader_facts.tsv", "shader_files.tsv", "pso_pairs.tsv", "pso_manifest.tsv",
            "vk_delta.tsv", "shader_edits.bin"));
    private static final String GAMES = "dm/games/";

    interface Source { InputStream open() throws IOException; }

    /** The title ID of the game whose table this entry of tools.zip is, null for every other file */
    static String tableOf(String entry) {
        int end = entry.startsWith(GAMES) ? entry.indexOf('/', GAMES.length()) : -1;
        return end > 0 && TABLES.contains(entry.substring(entry.lastIndexOf('/') + 1)) ? entry.substring(GAMES.length(), end) : null;
    }

    /**
     * base/name: the two zips unpacked, without the games' tables. First every other folder of base goes: an older version's, or one left half-way. They are deleted
     * before the new one is written, so the phone needs room for one; the APK has all of it, so a stop here only means unpacking again. A failure leaves nothing
     */
    static synchronized File tools(File base, String name, Source python, Source tools) throws IOException {
        File dir = new File(base, name), tmp = new File(base, name + ".tmp");
        File[] old = base.listFiles();
        if (old != null) for (File f : old) if (!f.getName().equals(name)) delete(f);
        if (dir.isDirectory()) return dir;
        try {
            unzip(python, "python.zip", new File(tmp, "python"), null, false);
            unzip(tools, "tools.zip", new File(tmp, "repo"), null, false);
            if (!tmp.renameTo(dir)) throw new IOException("cannot rename " + tmp + " to " + dir);
        } catch (IOException | RuntimeException e) {
            delete(tmp);
            throw e;
        }
        return dir;
    }

    /**
     * The game's folder in dir (what {@link #tools} made) with its tables in it. They are unpacked beside, each moved into place, then a mark says they are all there: a
     * stop before the mark means they are taken from the APK again. After it they stay as they are, so tables taken from the player's own files (adoptSplitTables) do too
     */
    static synchronized File game(File dir, String title, Source tools) throws IOException {
        File repo = new File(dir, "repo"), marks = new File(dir, "tables"), mark = new File(marks, title), tmp = new File(marks, title + ".tmp");
        File game = new File(repo, GAMES + title);
        if (!title.matches("[0-9A-Za-z]+") || mark.isFile()) return game;
        delete(tmp);
        if (!tmp.mkdirs()) throw new IOException("cannot make " + tmp + (dir.getUsableSpace() == 0 ? ": No space left" : ""));
        try {
            for (String n : unzip(tools, "tools.zip", tmp, title, true)) {
                File to = new File(repo, n);
                to.getParentFile().mkdirs();
                Files.move(new File(tmp, n).toPath(), to.toPath(), StandardCopyOption.REPLACE_EXISTING, StandardCopyOption.ATOMIC_MOVE);
            }
            if (!mark.createNewFile()) throw new IOException("cannot make " + mark);
        } finally {
            delete(tmp);
        }
        return game;
    }

    /** The zip's files into to: title null: all but the games' tables; else that game's tables alone. Their names; sync: written through to the storage */
    private static List<String> unzip(Source zip, String what, File to, String title, boolean sync) throws IOException {
        List<String> out = new ArrayList<>();
        String top = to.getCanonicalPath() + File.separator;
        byte[] buf = new byte[1 << 16];
        try (InputStream in = zip.open(); ZipInputStream z = new ZipInputStream(in)) {
            for (ZipEntry e; (e = z.getNextEntry()) != null; ) {
                String n = e.getName(), of = tableOf(n);
                if (title == null ? of != null : !title.equals(of)) continue;
                File f = new File(to, n);
                if (!f.getCanonicalPath().startsWith(top)) throw new IOException(what + ": entry outside its folder: " + n);
                if (e.isDirectory()) { f.mkdirs(); continue; }
                f.getParentFile().mkdirs();
                InputStream from = f.getName().equals("shader_map.tsv") ? PackedTable.open(z, n)   // packed in the APK, the table's own bytes on the disk (or an IOException)
                        : f.getName().equals("shader_pairs.tsv") || f.getName().equals("pso_pairs.tsv") ? PackedPairs.open(z, n, () -> mapKeys(f)) : z;
                try (FileOutputStream o = new FileOutputStream(f)) {
                    for (int k; (k = from.read(buf)) > 0; ) o.write(buf, 0, k);
                    if (sync) o.getFD().sync();
                }
                out.add(n);
            }
        }
        return out;
    }

    /** The keys of the map beside a pairs table, which the zip has before it; null without a map */
    private static long[] mapKeys(File pairs) throws IOException {
        File map = new File(pairs.getParentFile(), "shader_map.tsv");
        if (!map.isFile()) return null;
        try (InputStream in = new FileInputStream(map)) { return PackedPairs.keys(in); }
    }

    private static void delete(File f) {
        if (!Files.isSymbolicLink(f.toPath())) {
            File[] l = f.listFiles();
            if (l != null) for (File x : l) delete(x);
        }
        f.delete();
    }
}
