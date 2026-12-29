package dev.nxnative.android;

import dev.peanuts.build.Reimport;

import java.io.File;
import java.io.IOException;
import java.io.RandomAccessFile;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

/** BuildClean on the JVM (dm/tools/tests/test_android_storage.py): what Clear this build deletes, what it keeps and what it refuses. Prints "ok" last or throws */
public final class BuildCleanJvmTest {
    private static final String A = "01000EA014150000", B = "0100AA201415C000";

    private static void check(boolean c, String what) { if (!c) throw new AssertionError(what); }

    private static File put(File f) throws IOException {
        f.getParentFile().mkdirs();
        Files.write(f.toPath(), "0123456789".getBytes(StandardCharsets.UTF_8));
        return f;
    }

    private static boolean has(BuildClean.Plan p, File f) {
        for (BuildClean.Item i : p.items) if (i.file.equals(f)) return true;
        return false;
    }

    public static void main(String[] args) throws IOException {
        File base = new File(args[0]).getCanonicalFile();
        File ext = new File(base, "ext"), files = new File(base, "files"), cache = new File(base, "cache"), nb = new File(base, "nobackup");
        File lib = new File(base, "sd/Games"), builds = new File(base, "sd/Builds"), home = new File(lib, "Game A"), bg = new File(builds, A);
        for (File f : new File[] {ext, files, cache, nb, lib, builds}) f.mkdirs();
        // what the builds of A left
        File pack = new File(ext, "packs/" + A), work = new File(home, A + "-work/ondevice"), nup = put(new File(home, "Game A.nup"));
        List<File> goes = new ArrayList<>(Arrays.asList(put(new File(pack, "pack.tsv")), put(new File(pack, "shaders/v-1/x.lib")), put(new File(ext, "packs/" + A + ".replaced/pack.tsv")),
                put(new File(ext, "packs/" + A + ".partial/x")), put(new File(ext, "packs/" + A + ".3.replaced/x")), put(new File(ext, "packs/" + A + "-mod-abc123/pack.tsv")), put(new File(bg, "pack/pack.tsv")), put(new File(bg, "mod-abc123/pack/pack.tsv")),
                put(new File(work, "job.json")), put(new File(work, "split/s")), put(new File(home, A + "-mod-abc123-work/ondevice/job.json")), put(new File(nb, "reuse/" + A + "/r")),
                put(new File(nb, "split.scan/" + A + "/s")), put(new File(nb, "ue/" + A + "/u")), put(new File(nb, "xlate/" + A + "/x")), put(new File(ext, "temp/" + A + "/t")),
                put(new File(ext, "build-logs/" + A + ".log")), put(new File(ext, "build-logs/" + A + ".1.log")), put(new File(home, "Game A.nup.part")), put(new File(home, ".Game A.nup.part.unpack/1.body")), nup));
        File part = new File(ext, "packs/" + A + ".partial");   // an old one: one written in the last minutes is a copy from a PC that goes on (StorageScan.copying)
        check(StorageScan.copying(part) && new File(part, "x").setLastModified(1_700_000_000_000L) && part.setLastModified(1_700_000_000_000L) && !StorageScan.copying(part), "a stopped copy");
        File copy = put(new File(nb, "build-jobs/0a0a0a0a-0a0a-3a0a-8a0a-0a0a0a0a0a0a.json"));
        goes.add(copy);
        // what is the player's, or another game's
        File save = put(new File(ext, "saves/" + A + "/s")), backup = put(new File(ext, "save-backups/" + A + "/s")), nsp = put(new File(lib, "a.nsp"));
        List<File> stays = new ArrayList<>(Arrays.asList(save, backup, nsp, put(new File(lib, "a update.nsp")), put(new File(home, "dlc.nsp")), put(new File(files, "keys/prod.keys")),
                put(new File(ext, "mods/" + A + "/m/exefs/main")), put(new File(ext, "cheats/" + A + "/c.txt")), put(new File(ext, "logs/" + A + "-1.log")), put(new File(ext, "temp/" + A + "_cache/c")),
                put(new File(home, A + "-work/peanuts/Companion/p")), put(new File(home, A + "-work/android-pack/pack.tsv")), put(new File(bg, "Other.nup")), put(new File(bg, "notes.txt")),
                put(new File(ext, "packs/" + B + "/pack.tsv")), put(new File(nb, "reuse/" + B + "/r")), put(new File(ext, "build-logs/" + B + ".log")), put(new File(lib, "Game B/" + B + "-work/ondevice/job.json"))));

        StorageScan.Roots r = new StorageScan.Roots(ext, files, cache, nb).save(new File(ext, "saves/" + A));
        GameFiles.Folders fs = new GameFiles.Folders(Arrays.asList(builds), Arrays.asList(lib, builds));
        BuildClean.Where w = new BuildClean.Where(A);
        w.homes.addAll(Arrays.asList(home, lib, bg));
        w.buildGames.add(bg);
        w.imports.addAll(Arrays.asList(nup, new File(bg, "Game A.nup")));
        w.jobCopies.add(copy);
        w.players.add(nsp);
        List<StorageScan.Listed> list = new ArrayList<>(Arrays.asList(new StorageScan.Listed(A, nup.getPath(), pack.getPath()), new StorageScan.Listed(B, lib.getPath() + "/b.nsp", ext + "/packs/" + B)));

        // a .nup nobody knows to be the app's stays
        check(!has(BuildClean.plan(r, fs, w, list), nup), "an unknown .nup is not listed");
        w.nup = nup;
        BuildClean.Plan p = BuildClean.plan(r, fs, w, list);
        check(has(p, nup) && p.has(BuildClean.Kind.NUP) && p.items.get(p.items.size() - 1).file.equals(nup), "the app's .nup, last");
        check(p.items.get(0).file.getName().equals(A + ".replaced"), "the pack that would be put back goes before the pack");
        check(p.total() > 0, "a size");

        // refused: the .nup of a collection another listed game plays from, one the library names as a player's file, a library folder, a wrong name
        list.add(new StorageScan.Listed(B, nup.getPath(), ""));
        check(!has(BuildClean.plan(r, fs, w, list), nup), "a .nup another game uses");
        list.remove(2);
        w.players.add(nup);
        check(!has(BuildClean.plan(r, fs, w, list), nup), "a player's .nup");
        w.players.remove(nup);
        for (Object[] x : new Object[][] {{BuildClean.Kind.PACK, new File(ext, "packs"), B}, {BuildClean.Kind.PACK, ext, "saves"}, {BuildClean.Kind.PACK, new File(ext, "packs"), "../saves/" + A},
                {BuildClean.Kind.WORK, home, A + "-work"}, {BuildClean.Kind.WORK, home, A + "-work/peanuts"}, {BuildClean.Kind.TEMP, ext, "temp/" + A + "_cache"}, {BuildClean.Kind.TEMP, ext, "temp"},
                {BuildClean.Kind.RESULTS, nb, "reuse/" + B}, {BuildClean.Kind.NUP, lib, "a.nsp"}, {BuildClean.Kind.NUP, bg, "Other.nup"}, {BuildClean.Kind.PART, lib, "a.nsp"},
                {BuildClean.Kind.PACK, new File(ext, "saves"), A}, {BuildClean.Kind.DIRECT, home, "direct"}})
            check(BuildClean.refuse(r, fs, w, list, new BuildClean.Item((BuildClean.Kind) x[0], (File) x[1], (String) x[2])) != null, "refused: " + x[0] + " " + x[2]);
        // a pack folder a save folder was picked in, or a game file was put in, stays whole
        StorageScan.Roots rs = new StorageScan.Roots(ext, files, cache, nb).save(new File(pack, "shaders"));
        check(!has(BuildClean.plan(rs, fs, w, list), pack), "a pack that holds a save folder");
        File put = put(new File(pack, "my game.xci"));
        check(!has(BuildClean.plan(r, fs, w, list), pack), "a pack that holds a game file");
        // ... also when it was put there after the question showed: nothing before the .nup may fail, so the .nup stays
        BuildClean.Result bad = BuildClean.delete(r, fs, w, list, only(p, pack, nup));
        check(bad.problems.size() == 2 && put.isFile() && nup.isFile() && new File(pack, "pack.tsv").isFile() && !bad.gameGone, "checked again before the deletion: " + bad.problems);
        put.delete();

        // refused while a build holds the game's lock
        try (StorageScan.ReuseLock l = StorageScan.reuseLock(nb, A, false)) {
            check(l != null, "the lock");
            BuildClean.Result b = BuildClean.delete(r, fs, w, list, p);
            check(!b.problems.isEmpty() && b.freed == 0, "a build holds the lock");
            for (File f : goes) check(f.isFile(), "kept under the lock: " + f);
        }

        // links: never followed (where this machine lets the test make one)
        File out = put(new File(base, "outside/pack.tsv")).getParentFile();
        try {
            File link = new File(ext, "packs/" + B + "x");
            Files.createSymbolicLink(link.toPath(), out.toPath());
            link.delete();
            File other = new File(base, "ext2/packs");
            other.mkdirs();
            Files.createSymbolicLink(new File(other, A).toPath(), out.toPath());
            BuildClean.Where l = new BuildClean.Where(A);
            check(BuildClean.plan(new StorageScan.Roots(new File(base, "ext2"), files, cache, nb), fs, l, list).items.stream().noneMatch(i -> i.kind == BuildClean.Kind.PACK), "a linked pack folder");
            Files.createSymbolicLink(new File(pack, "shaders/link").toPath(), out.toPath());   // inside a folder that goes: the link goes, what it names stays
        } catch (IOException | UnsupportedOperationException e) { System.out.println("links not tested: " + e); }

        // a deletion that stops part way (a file that cannot go): the pack counts as ready no more, the .nup stays, the words say so
        if (File.separatorChar == '\\') {
            try (RandomAccessFile open = new RandomAccessFile(new File(pack, "shaders/v-1/x.lib"), "r")) {
                BuildClean.Result h = BuildClean.delete(r, fs, w, list, only(p, pack, nup));
                check(open.length() > 0 && h.problems.size() == 2 && !new File(pack, "pack.tsv").exists() && nup.isFile() && !h.gameGone, "half way: " + h.problems);
            }
            p = BuildClean.plan(r, fs, w, list);   // and the next try takes what is left
            check(has(p, pack), "the rest is offered again");
        }

        BuildClean.Result res = BuildClean.delete(r, fs, w, list, p);
        check(res.problems.isEmpty() && res.gameGone && res.freed > 0, "cleared: " + res.problems);
        for (File f : goes) check(!f.exists(), "still there: " + f);
        for (File f : stays) check(f.isFile(), "gone: " + f);
        check(new File(out, "pack.tsv").isFile(), "what a link named");
        check(!new File(home, A + "-mod-abc123-work").exists() && !new File(bg, "mod-abc123").exists(), "emptied work folders go");
        check(lib.isDirectory() && builds.isDirectory(), "the library folders");
        check(BuildClean.plan(r, fs, w, list).items.isEmpty(), "nothing left to clear");

        // a game played from its NSP in place: the folder with the app's manifest goes, one without it stays
        w.nup = null;
        w.direct = put(new File(home, "direct/base/exefs/main")).getParentFile().getParentFile().getParentFile();
        check(BuildClean.plan(r, fs, w, list).items.isEmpty(), "a direct folder without the manifest");
        put(new File(w.direct, BuildClean.DIRECT_MANIFEST));
        check(BuildClean.delete(r, fs, w, list, BuildClean.plan(r, fs, w, list)).gameGone && !w.direct.exists() && nsp.isFile(), "the direct folder goes, the NSP stays");

        // the .nup may only go when the player's own files make it again
        Reimport.Part b = new Reimport.Part(Reimport.BASE, A, 0, null), u = new Reimport.Part(Reimport.UPDATE, A, 2, null), d = new Reimport.Part(Reimport.DLC, B, 0, null);
        Reimport.Part fb = new Reimport.Part(Reimport.BASE, A, 0, nsp), fu = new Reimport.Part(Reimport.UPDATE, A, 2, nsp), old = new Reimport.Part(Reimport.UPDATE, A, 1, nsp), fd = new Reimport.Part(Reimport.DLC, B, 0, nsp);
        check(Reimport.canMakeAgain(nup, Arrays.asList(b, u, d), Arrays.asList(fb, fu, fd)), "all found");
        check(!Reimport.canMakeAgain(nup, Arrays.asList(b, u, d), Arrays.asList(fb, fu)), "a DLC missing");
        check(!Reimport.canMakeAgain(nup, Arrays.asList(b, u), Arrays.asList(fb, old)), "an older update");
        check(!Reimport.canMakeAgain(nup, Arrays.asList(b), Arrays.asList(fu)), "no base");
        check(!Reimport.canMakeAgain(nup, new ArrayList<>(), Arrays.asList(fb)), "a .nup that cannot be read");
        System.out.println("ok");
    }

    private static BuildClean.Plan only(BuildClean.Plan p, File... files) {
        BuildClean.Plan q = new BuildClean.Plan();
        for (BuildClean.Item i : p.items) if (Arrays.asList(files).contains(i.file)) q.items.add(i);
        return q;
    }
}
