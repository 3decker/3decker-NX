package dev.nxnative.android;

import java.io.File;
import java.io.IOException;
import java.nio.file.FileVisitResult;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.SimpleFileVisitor;
import java.nio.file.attribute.BasicFileAttributes;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;

/**
 * 3DECKER-NX (public issue 28): "Clear this build", what the builds of one game left, and its deletion, so that the next build starts from nothing.
 * <ul>
 * <li>Goes: the game's pack in the app's packs/&lt;title ID&gt; or in &lt;build folder&gt;/&lt;title ID&gt;/pack (with a cut import's .partial and .replaced), the packs of its
 *     builds with mods, the job's folder &lt;title ID&gt;-work/ondevice, a cut import's .nup.part, the build's results and temporary files in the app's own folders, its
 *     build log, and the .nup, only when the caller knows that this app made it and that the files it was made from are still there.</li>
 * <li>Stays: everything else. A work folder's other folders (companions, a pack made on a computer), saves, mods, cheats, settings, the player's own files.</li>
 * </ul>
 * Every item is a known folder and a name of an exact shape under it ({@link #refuse}), checked when it is listed and again right before it is deleted: a symbolic
 * link anywhere below the known folder, a save, a library or app folder, or a folder that holds a game file or a key file is refused. A pack loses its pack.tsv
 * first, so a deletion that stops part way never leaves a pack that counts as ready. No Android classes: BuildCleanJvmTest runs it.
 */
final class BuildClean {
    private BuildClean() {}

    /** What an item is, in the order they are deleted: the packs first (nothing counts as ready any more), the .nup last */
    enum Kind {
        PACK("Prepared game (pack)"), MOD_PACK("Prepared game with mods"), JOB_COPY("Working files"), WORK("Working files"), RESULTS("Working files"),
        TEMP("Temporary files"), PART("Unfinished import"), LOG("Build log"), DIRECT("Game files made by the app"), NUP("Game file made by the app (.nup)");
        final String label;
        Kind(String label) { this.label = label; }
    }

    /** One file or folder that goes: rel under root, a folder the app knows */
    static final class Item {
        final Kind kind;
        final File root, file;
        final String rel;
        final long bytes;
        Item(Kind kind, File root, String rel) { this.kind = kind; this.root = root; this.rel = rel; this.file = new File(root, rel); this.bytes = StorageScan.size(file); }
        @Override public String toString() { return kind + " " + file; }
    }

    /** Where this game's builds may have written */
    static final class Where {
        final String titleId;
        /** The folders that hold (or would hold) its .nup and its &lt;title ID&gt;-work; its &lt;build folder&gt;/&lt;title ID&gt; folders */
        final List<File> homes = new ArrayList<>(), buildGames = new ArrayList<>();
        /** The .nup files an import of it writes: a cut one leaves &lt;name&gt;.part beside it */
        final List<File> imports = new ArrayList<>();
        /** The app's copies of its jobs (no_backup/build-jobs/&lt;uuid&gt;.json) */
        final List<File> jobCopies = new ArrayList<>();
        /** Files that are the player's: whatever holds one stays */
        final List<File> players = new ArrayList<>();
        /** The game's .nup when this app made it and can make it again, else null */
        File nup;
        /** The folder of the game's code this app took out of an NSP/XCI it plays in place (NspDirect; its manifest is only ever this app's), else null */
        File direct;
        Where(String titleId) { this.titleId = titleId; }
    }

    static final class Plan {
        final List<Item> items = new ArrayList<>();
        /** What was there and stays, with why (logged) */
        final List<String> skipped = new ArrayList<>();
        long total() { long n = 0; for (Item i : items) n += i.bytes; return n; }
        boolean has(Kind k) { for (Item i : items) if (i.kind == k) return true; return false; }
    }

    static final class Result {
        long freed;
        boolean gameGone;
        final List<String> problems = new ArrayList<>();
    }

    private static final String ID = StorageScan.TITLE, MOD = "-mod-[0-9a-f]{6,}";
    /** NspDirect.MANIFEST, repeated so this class compiles alone */
    static final String DIRECT_MANIFEST = "nsp-direct.tsv";

    static Plan plan(StorageScan.Roots r, GameFiles.Folders fs, Where w, List<StorageScan.Listed> listed) {
        Plan p = new Plan();
        String id = w.titleId;
        if (id == null || !id.matches(ID)) return p;
        if (r.ext != null) {
            File packs = new File(r.ext, "packs");
            // .replaced before the pack: AppStorage.pack puts it back as soon as the pack is gone (PackZip.recover)
            for (String s : new String[] {StorageScan.PACK_REPLACED, StorageScan.PACK_PARTIAL, ""}) add(r, fs, w, listed, p, Kind.PACK, packs, id + s);
            for (String n : names(packs)) if (n.matches("(?i)" + id + "\\.[1-9]\\.replaced")) add(r, fs, w, listed, p, Kind.PACK, packs, n);   // the PC program's (StorageScan)
            for (String n : names(packs)) if (n.matches("(?i)" + id + "-mod-.*")) add(r, fs, w, listed, p, Kind.MOD_PACK, packs, n);
        }
        for (File b : w.buildGames) {
            for (String s : new String[] {StorageScan.PACK_REPLACED, StorageScan.PACK_PARTIAL, ""}) add(r, fs, w, listed, p, Kind.PACK, b, "pack" + s);
            for (String n : names(b)) if (n.startsWith("mod-")) add(r, fs, w, listed, p, Kind.MOD_PACK, b, n + "/pack");
        }
        if (r.noBackup != null) for (File c : w.jobCopies) add(r, fs, w, listed, p, Kind.JOB_COPY, r.noBackup, "build-jobs/" + c.getName());
        for (File h : w.homes) {
            add(r, fs, w, listed, p, Kind.WORK, h, id + "-work/ondevice");
            for (String n : names(h)) if (n.matches("(?i)" + id + "-mod-.*-work")) add(r, fs, w, listed, p, Kind.WORK, h, n + "/ondevice");
        }
        if (r.noBackup != null) for (String d : new String[] {"reuse", "split.scan", "ue", "xlate"}) add(r, fs, w, listed, p, Kind.RESULTS, r.noBackup, d + "/" + id);
        if (r.ext != null) add(r, fs, w, listed, p, Kind.TEMP, r.ext, "temp/" + id);
        for (File n : w.imports) {
            add(r, fs, w, listed, p, Kind.PART, n.getParentFile(), n.getName() + ".part");
            add(r, fs, w, listed, p, Kind.PART, n.getParentFile(), "." + n.getName() + ".part.unpack");
        }
        if (r.ext != null) for (String s : new String[] {".log", ".1.log"}) add(r, fs, w, listed, p, Kind.LOG, r.ext, "build-logs/" + id.toUpperCase(Locale.ROOT) + s);
        if (w.direct != null) add(r, fs, w, listed, p, Kind.DIRECT, w.direct.getParentFile(), w.direct.getName());
        if (w.nup != null) add(r, fs, w, listed, p, Kind.NUP, w.nup.getParentFile(), w.nup.getName());
        return p;
    }

    private static String[] names(File d) {
        String[] l = d.list();
        if (l == null) return new String[0];
        java.util.Arrays.sort(l);
        return l;
    }

    private static void add(StorageScan.Roots r, GameFiles.Folders fs, Where w, List<StorageScan.Listed> listed, Plan p, Kind k, File root, String rel) {
        if (root == null || !Files.exists(new File(root, rel).toPath(), java.nio.file.LinkOption.NOFOLLOW_LINKS)) return;
        Item it = new Item(k, root, rel);
        for (Item x : p.items) if (x.file.equals(it.file)) return;
        String why = refuse(r, fs, w, listed, it);
        if (why == null) p.items.add(it); else p.skipped.add(it.file + ": " + why);
    }

    /** Whether rel is a name this kind has for this game */
    private static boolean shape(Kind k, String id, String rel) {
        String i = "(?i:" + id + ")", cut = "(\\.partial|(\\.[1-9])?\\.replaced)?";
        switch (k) {
            case PACK: return rel.matches("(" + i + "|pack)" + cut);
            case MOD_PACK: return rel.matches(i + MOD + "|mod-[0-9a-f]{6,}/pack");
            case WORK: return rel.matches(i + "(" + MOD + ")?-work/ondevice");
            case JOB_COPY: return rel.matches("build-jobs/[0-9a-f-]{36}\\.json");
            case RESULTS: return rel.matches("(reuse|split\\.scan|ue|xlate)/" + i);
            case TEMP: return rel.matches("temp/" + i);
            case LOG: return rel.matches("build-logs/" + i + "(\\.1)?\\.log");
            case PART: return rel.matches("[^/\\\\]+\\.nup\\.part|\\.[^/\\\\]+\\.nup\\.part\\.unpack");
            case DIRECT: return rel.equals("direct");   // BuildService's folder
            case NUP: return rel.matches("(?i)[^/\\\\]+\\.nup");
            default: return false;
        }
    }

    /** null when the item may be deleted, else why not */
    static String refuse(StorageScan.Roots r, GameFiles.Folders fs, Where w, List<StorageScan.Listed> listed, Item it) {
        if (!w.titleId.matches(ID) || !shape(it.kind, w.titleId, it.rel)) return "not a build's file of this game";
        String c, want;
        try {
            c = it.file.getCanonicalPath();
            want = new File(it.root.getCanonicalFile(), it.rel).getPath();
        } catch (IOException e) { return "cannot resolve it"; }
        if (!c.equals(want) || Files.isSymbolicLink(it.file.toPath())) return "a link, or below one";
        if (StorageScan.copying(it.file)) return "a copy that is being written now";
        if (it.kind == Kind.NUP && (w.nup == null || !it.file.equals(w.nup) || !it.file.isFile())) return "not known to be made by this app";
        if (it.kind == Kind.DIRECT && (!it.file.equals(w.direct) || !new File(it.file, DIRECT_MANIFEST).isFile())) return "not known to be made by this app";
        List<File> keep = new ArrayList<>(fs.builds);
        keep.addAll(fs.library);
        keep.addAll(r.all());
        for (File k : keep) if (holds(c, k)) return "a library or app folder, or holds one";
        String save = StorageScan.refuseSave(r, it.file, c, true);
        if (save != null) return save;
        for (File f : w.players) if (holds(c, f)) return "holds one of your game files";
        for (StorageScan.Listed o : listed)   // a collection's .nup, a pack folder two entries name
            if (!o.titleId.equalsIgnoreCase(w.titleId) && (o.gameDir != null && holds(c, new File(o.gameDir)) || o.packDir != null && !o.packDir.isEmpty() && holds(c, new File(o.packDir))))
                return "game " + o.titleId + " on your list uses it too";
        if (it.kind != Kind.NUP) {
            String g = gameFileIn(it.file);
            if (g != null) return "holds a game or key file (" + g + ")";
        }
        return null;
    }

    /** Whether f is at or below the canonical path c; a path that cannot be resolved counts as held */
    private static boolean holds(String c, File f) {
        try { String p = f.getCanonicalPath(); return p.equals(c) || p.startsWith(c + File.separator); } catch (IOException e) { return true; }
    }

    /** The first game or key file in a folder by its name (a build makes none), null when it has none; a folder that cannot be read whole counts as having one */
    private static String gameFileIn(File f) {
        String[] hit = {null};
        try {
            Files.walkFileTree(f.toPath(), new SimpleFileVisitor<Path>() {
                @Override public FileVisitResult visitFile(Path x, BasicFileAttributes a) {
                    if (x.getFileName().toString().toLowerCase(Locale.ROOT).matches(".*\\.(nsp|nsz|xci|xcz|nca|ncz|nup|keys)")) { hit[0] = x.getFileName().toString(); return FileVisitResult.TERMINATE; }
                    return FileVisitResult.CONTINUE;
                }
            });
        } catch (IOException | SecurityException e) { return "it could not be read"; }
        return hit[0];
    }

    /**
     * Deletes the plan's items in its order, each checked again first. The game's build lock (StorageScan.reuseLock, which the packer holds while it works on the game)
     * is held meanwhile: without it nothing is deleted. The .nup goes only when everything before it went
     */
    static Result delete(StorageScan.Roots r, GameFiles.Folders fs, Where w, List<StorageScan.Listed> listed, Plan p) {
        Result res = new Result();
        StorageScan.ReuseLock held = StorageScan.reuseLock(r.noBackup, w.titleId, false);
        if (held == null) { res.problems.add("a build of this game is using its files. Nothing was removed"); return res; }
        try {
            for (Item it : p.items) {
                if ((it.kind == Kind.NUP || it.kind == Kind.DIRECT) && !res.problems.isEmpty()) { res.problems.add(it.file.getPath() + ": kept, because something before it could not be removed"); continue; }
                String why = refuse(r, fs, w, listed, it);
                if (why != null) { if (Files.exists(it.file.toPath(), java.nio.file.LinkOption.NOFOLLOW_LINKS)) res.problems.add(it.file + ": " + why); continue; }
                try {
                    // what makes the folder count as something goes first; when it cannot go, the folder stays whole
                    if (it.kind == Kind.PACK || it.kind == Kind.MOD_PACK) Files.deleteIfExists(new File(it.file, "pack.tsv").toPath());
                    if (it.kind == Kind.WORK) Files.deleteIfExists(new File(it.file, "job.json").toPath());
                    StorageScan.deleteTree(it.file.toPath());
                    if (it.kind == Kind.NUP || it.kind == Kind.DIRECT) res.gameGone = true;
                    if (it.kind == Kind.WORK || it.rel.endsWith("/pack")) dropEmpty(r, fs, it.file.getParentFile());
                } catch (IOException | SecurityException e) {
                    res.problems.add(it.file + ": " + e.getMessage());
                }
                res.freed += Math.max(0, it.bytes - (it.file.exists() ? StorageScan.size(it.file) : 0));
            }
        } finally { held.close(); }
        return res;
    }

    /** The &lt;title ID&gt;-work folder (or a build with mods' own) once it is empty; never a library or app folder */
    private static void dropEmpty(StorageScan.Roots r, GameFiles.Folders fs, File d) {
        String[] left = d.list();
        if (left == null || left.length > 0 || Files.isSymbolicLink(d.toPath())) return;
        List<File> keep = new ArrayList<>(fs.builds);
        keep.addAll(fs.library);
        keep.addAll(r.all());
        try { for (File k : keep) if (holds(d.getCanonicalPath(), k)) return; } catch (IOException e) { return; }
        d.delete();   // only an empty folder goes this way
    }
}
