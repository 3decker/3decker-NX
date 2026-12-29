package dev.nxnative.android;

import java.io.File;
import java.io.IOException;
import java.nio.file.FileVisitResult;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.SimpleFileVisitor;
import java.nio.file.attribute.BasicFileAttributes;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.Map;

/**
 * 3DECKER-NX (public issue 28): "Clear this build" for a Switch 2 game: what its Prepare left, and its deletion, so that the next one starts from nothing. The
 * app's own BuildClean does the same for a Switch 1 game (this side is a module of its own and cannot see it).
 * <ul>
 * <li>Goes: the pack in the app's packs/ (with a cut import's .partial and .replaced), an older job's pack beside the dump when the app made it, the pack with
 *     mods, the job's folder &lt;title ID&gt;-work/ondevice, the results and caches of its steps in the app's own folders, temp/&lt;title ID&gt;, the start-up check.</li>
 * <li>Stays: everything else. Saves (saves/, save/, save-backups/, picked ones), the game's cache storage (temp/&lt;id&gt;_cache*), the player's files, the .nup, an
 *     NX copy, mods, cheats, settings, DLC links, the run logs.</li>
 * </ul>
 * Every item is a known folder and a name of an exact shape under it ({@link #refuse}), checked when it is listed and again right before it is deleted. A pack
 * loses its pack.tsv first, so a deletion that stops part way never leaves one that counts as ready. No Android classes: S2BuildCleanJvmTest runs it.
 */
final class BuildClean {
    private BuildClean() {}

    /** What an item is, in the order they are deleted: the packs first (nothing counts as ready any more) */
    enum Kind {
        PACK("Prepared game (pack)"), MOD_PACK("Prepared game with mods"), WORK("Working files"), RESULTS("Working files"), TEMP("Temporary files");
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

    /** One program of the game's file: the game itself, or its Switch 2 Edition */
    static final class Where {
        final String titleId;
        /** The game's file or folder: its &lt;title ID&gt;-work is beside it */
        final File game;
        /** A generated profile's build of this file (Profile.dumpKey), else null: its folders are named after it */
        final String build;
        /** The folder name of its pack with mods (Verdict.stamp), else null */
        String modded;
        /** &lt;work&gt;/android-pack is an older job's own pack (its job.json says so): it goes */
        boolean oldPack;
        Where(String titleId, File game, String build) { this.titleId = titleId; this.game = game.getAbsoluteFile(); this.build = build; }
        String cacheKey() { return build == null ? titleId : titleId + "-" + build; }
        String work() { return titleId + "-work" + (build == null ? "" : "/" + build); }
    }

    static final class Plan {
        final List<Item> items = new ArrayList<>();
        /** What was there and stays, with why (logged) */
        final List<String> skipped = new ArrayList<>();
        /** Another entry of the list plays the same prepared game: nothing goes */
        boolean shared;
        long total() { long n = 0; for (Item i : items) n += i.bytes; return n; }
    }

    static final class Result {
        long freed;
        final List<String> problems = new ArrayList<>();
    }

    // ---- When it may run ----

    static final String BUILDING = "This game is being prepared now. Stop it first, then clear its build.", QUEUED = "This game waits in the queue. Remove it from the queue first, then clear it.",
            PLAYING = "A game is running. Close it first, then clear the build.", OTHER = "A game is being prepared now. Wait until it ends, then clear this one.";

    /**
     * Why the build cannot be cleared now, or null. processes: the app's processes by name, true for one Android only keeps cached (a packer with nothing to do
     * stays so after a job ends); jobs: this game's job files; active, queued: the Prepare service's job and its waiting ones
     */
    static String busy(Map<String, Boolean> processes, List<String> jobs, String active, List<String> queued) {
        for (String p : processes.keySet())
            if (p.endsWith(":game") || p.endsWith(":game_s2")) return PLAYING;   // import_s2.py renames the first where this launcher is a module
        for (Map.Entry<String, Boolean> p : processes.entrySet()) {
            String n = p.getKey();
            boolean packer = n.endsWith(":pack") || n.endsWith(":pack_s2"), helper = n.endsWith(":gpu_prepare") || n.endsWith(":gpu_prepare_s2") || n.endsWith(":nx_convert") || n.endsWith(":nx_convert_s2");
            if ((packer || helper) && !p.getValue()) return active != null && jobs.contains(active) ? BUILDING : OTHER;
        }
        for (String j : jobs) if (queued.contains(j)) return QUEUED;
        return null;
    }

    // ---- What goes ----

    private static final String ID = StorageScan.TITLE, BUILD = "[0-9]+-[0-9a-f]{64}";

    static Plan plan(StorageScan.Roots r, List<Where> ws, List<StorageScan.Listed> listed) {
        Plan p = new Plan();
        for (Where w : ws) {
            if (!w.titleId.matches(ID) || w.build != null && !w.build.matches(BUILD)) continue;
            boolean other = false;   // another file of the same title on the list: what is kept a title, not a build, is its too
            for (StorageScan.Listed o : listed) other |= o.titleId.equalsIgnoreCase(w.titleId) && !same(w.game, o.gameDir);
            if (other && w.build == null) { p.shared = true; continue; }
            String id = w.titleId, key = w.cacheKey();
            // .replaced before the pack: AppStorage.pack puts it back as soon as the pack is gone (PackZip.recover)
            if (r.ext != null) for (String s : new String[] {StorageScan.PACK_REPLACED, StorageScan.PACK_PARTIAL, ""}) add(r, w, listed, p, Kind.PACK, r.ext, "packs/" + key + s);
            if (r.ext != null) for (int n = 1; n <= 9; n++) add(r, w, listed, p, Kind.PACK, r.ext, "packs/" + key + "." + n + StorageScan.PACK_REPLACED);   // the PC program's (StorageScan)
            File home = w.game.getParentFile();
            if (w.oldPack) add(r, w, listed, p, Kind.PACK, home, w.work() + "/android-pack");
            if (r.noBackup != null && w.modded != null) add(r, w, listed, p, Kind.MOD_PACK, r.noBackup, "code-packs/" + w.modded);
            add(r, w, listed, p, Kind.WORK, home, w.work() + "/ondevice");
            if (r.noBackup != null) {
                for (String d : new String[] {"split.scan", "xlate"}) add(r, w, listed, p, Kind.RESULTS, r.noBackup, d + "/" + key);
                add(r, w, listed, p, Kind.RESULTS, r.noBackup, "shader-index/" + id + "/" + key + ".tsv");
                if (!other) add(r, w, listed, p, Kind.RESULTS, r.noBackup, "glslc/" + id);
            }
            if (r.cache != null) add(r, w, listed, p, Kind.RESULTS, r.cache, "prepare/" + key);
            if (r.ext != null) {
                add(r, w, listed, p, Kind.TEMP, r.ext, "temp/" + id + (other ? "/" + w.build : ""));
                if (!other) add(r, w, listed, p, Kind.TEMP, r.ext, "readiness-" + id + ".txt");
            }
        }
        p.items.sort((a, b) -> a.kind.compareTo(b.kind));   // stable: .replaced stays before its pack
        return p;
    }

    private static void add(StorageScan.Roots r, Where w, List<StorageScan.Listed> listed, Plan p, Kind k, File root, String rel) {
        if (root == null || !Files.exists(new File(root, rel).toPath(), LinkOption.NOFOLLOW_LINKS)) return;
        Item it = new Item(k, root, rel);
        for (Item x : p.items) if (x.file.equals(it.file)) return;
        String why = refuse(r, w, listed, it);
        if (why == null) p.items.add(it); else p.skipped.add(it.file + ": " + why);
    }

    /** Whether rel is a name this kind has for this game */
    private static boolean shape(Kind k, Where w, String rel) {
        String i = "(?i:" + w.titleId + ")", b = w.build == null ? "" : w.build, key = i + (w.build == null ? "" : "-" + b), work = i + "-work" + (w.build == null ? "" : "/" + b);
        switch (k) {
            case PACK: return rel.matches("packs/" + key + "(\\.partial|(\\.[1-9])?\\.replaced)?") || w.oldPack && rel.matches(work + "/android-pack");
            case MOD_PACK: return w.modded != null && rel.matches("code-packs/[0-9a-f]{64}") && rel.endsWith("/" + w.modded);
            case WORK: return rel.matches(work + "/ondevice");
            case RESULTS: return rel.matches("(split\\.scan|xlate|prepare)/" + key + "|shader-index/" + i + "/" + key + "\\.tsv|glslc/" + i);
            case TEMP: return rel.matches("temp/" + i + (w.build == null ? "" : "(/" + b + ")?") + "|readiness-" + i + "\\.txt");
            default: return false;
        }
    }

    /** null when the item may be deleted, else why not */
    static String refuse(StorageScan.Roots r, Where w, List<StorageScan.Listed> listed, Item it) {
        if (!w.titleId.matches(ID) || !shape(it.kind, w, it.rel)) return "not a build's file of this game";
        String c, want;
        try {
            c = it.file.getCanonicalPath();
            want = new File(it.root.getCanonicalFile(), it.rel).getPath();
        } catch (IOException e) { return "cannot resolve it"; }
        if (!c.equals(want) || Files.isSymbolicLink(it.file.toPath())) return "a link, or below one";
        if (StorageScan.copying(it.file)) return "a copy that is being written now";
        for (File k : r.all()) if (holds(c, k)) return "an app folder, or holds one";
        for (File s : r.saves) {
            if (holds(c, s)) return "holds a save";
            try {
                String sc = s.getCanonicalPath();
                if (c.startsWith(sc + File.separator)) return "a save";
                File sf = new File(sc), f = new File(c);
                if (sf.getParent() != null && sf.getParent().equals(f.getParent()) && f.getName().startsWith(sf.getName())) return "beside a save, named after it";
            } catch (IOException e) { return "a save folder cannot be resolved"; }
        }
        if (holds(c, w.game)) return "holds the game's file";
        try { if (c.startsWith(w.game.getCanonicalPath() + File.separator)) return "inside the game's folder"; } catch (IOException e) { return "the game's file cannot be resolved"; }
        for (StorageScan.Listed o : listed) {
            if (o.gameDir != null && holds(c, new File(o.gameDir))) return "holds a game's file";
            if (!same(w.game, o.gameDir) && o.packDir != null && !o.packDir.isEmpty() && holds(c, new File(o.packDir))) return "game " + o.titleId + " on your list uses it too";
        }
        String g = gameFileIn(it.file);
        return g != null ? "holds a game or key file (" + g + ")" : null;
    }

    private static boolean same(File a, String b) {
        if (b == null) return false;
        try { return a.getCanonicalFile().equals(new File(b).getCanonicalFile()); } catch (IOException e) { return a.equals(new File(b).getAbsoluteFile()); }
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

    // ---- The deletion ----

    /**
     * Deletes the plan's items in its order, each checked again first. The game's GPU cache lease (GpuCacheLease, which a start of the game takes before it writes) is
     * held meanwhile: without it nothing is deleted
     */
    static Result delete(StorageScan.Roots r, List<Where> ws, List<StorageScan.Listed> listed, Plan p) {
        Result res = new Result();
        List<SaveStore.Lock> held = new ArrayList<>();
        try {
            for (Where w : ws) {
                SaveStore.Lock l = GpuCacheLease.tryCompiler(GpuCacheLease.scope(r.noBackup, w.titleId, w.build));
                if (l == null) { res.problems.add("the game is using its files. Nothing was removed"); return res; }
                held.add(l);
            }
            for (Item it : p.items) {
                String why = "not a build's file of this game";
                for (Where w : ws) if (shape(it.kind, w, it.rel)) { why = refuse(r, w, listed, it); if (why == null) break; }
                if (why != null) { if (Files.exists(it.file.toPath(), LinkOption.NOFOLLOW_LINKS)) res.problems.add(it.file + ": " + why); continue; }
                try {
                    // what makes the folder count as something goes first; when it cannot go, the folder stays whole
                    if (it.kind == Kind.PACK) Files.deleteIfExists(new File(it.file, "pack.tsv").toPath());
                    if (it.kind == Kind.MOD_PACK) Files.deleteIfExists(new File(it.file, "pack/pack.tsv").toPath());
                    if (it.kind == Kind.WORK) Files.deleteIfExists(new File(it.file, "job.json").toPath());
                    deleteTree(it.file.toPath());
                    if (it.rel.contains("-work/")) {   // <title ID>-work, and a build's folder in it, once they are empty
                        File d = it.file.getParentFile();
                        for (int n = it.rel.split("/").length - 1; n > 0; n--, d = d.getParentFile()) if (Files.isSymbolicLink(d.toPath()) || !d.delete()) break;   // File.delete takes only an empty folder
                    }
                } catch (IOException | SecurityException e) {
                    res.problems.add(it.file + ": " + e.getMessage());
                }
                res.freed += Math.max(0, it.bytes - (it.file.exists() ? StorageScan.size(it.file) : 0));
            }
        } catch (IOException e) {
            res.problems.add("the game's lock could not be taken: " + e.getMessage());
        } finally { for (SaveStore.Lock l : held) l.close(); }
        return res;
    }

    /** Does not follow links: one is removed, never what it names */
    private static void deleteTree(Path p) throws IOException {
        Files.walkFileTree(p, new SimpleFileVisitor<Path>() {
            @Override public FileVisitResult visitFile(Path x, BasicFileAttributes a) throws IOException { Files.deleteIfExists(x); return FileVisitResult.CONTINUE; }
            @Override public FileVisitResult postVisitDirectory(Path d, IOException e) throws IOException { if (e != null) throw e; Files.deleteIfExists(d); return FileVisitResult.CONTINUE; }
        });
    }
}
