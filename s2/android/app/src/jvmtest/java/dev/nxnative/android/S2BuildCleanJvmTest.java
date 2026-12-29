package dev.nxnative.android;

import java.io.File;
import java.io.IOException;
import java.io.RandomAccessFile;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

/** The Switch 2 side's BuildClean on the JVM (dm/tools/tests/test_android_storage.py): what Clear this build deletes, keeps and refuses. Prints "ok" last or throws */
public final class S2BuildCleanJvmTest {
    private static final String A = "040074A01BF12000", B = "0400C3F00006E000", E = "040074A01BF12001";
    private static final String K1 = "65536-" + "a".repeat(64), K2 = "131072-" + "b".repeat(64), STAMP = "c".repeat(64);

    private static void check(boolean c, String what) { if (!c) throw new AssertionError(what); }

    private static File put(File f) throws IOException {
        f.getParentFile().mkdirs();
        Files.write(f.toPath(), "0123456789".getBytes(StandardCharsets.UTF_8));
        return f;
    }

    private static Map<String, Boolean> procs(Object... x) {
        Map<String, Boolean> m = new HashMap<>();
        m.put("dev.app", false);
        for (int i = 0; i < x.length; i += 2) m.put("dev.app" + x[i], (Boolean) x[i + 1]);
        return m;
    }

    private static StorageScan.Listed listed(String id, File game, File pack) { return new StorageScan.Listed(id, game.getPath(), pack.getPath()); }

    private static void busy() {
        List<String> job = Arrays.asList("/g/job.json"), none = Collections.emptyList();
        check(BuildClean.busy(procs(), job, null, none) == null, "nothing runs");
        check(BuildClean.busy(procs(":game_s2", false), job, null, none).equals(BuildClean.PLAYING), "a game in :game_s2");
        check(BuildClean.busy(procs(":game_s2", true), job, null, none).equals(BuildClean.PLAYING), "a game kept behind Home");
        check(BuildClean.busy(procs(":pack_s2", false), job, "/g/job.json", none).equals(BuildClean.BUILDING), "this game builds");
        check(BuildClean.busy(procs(":pack_s2", false), job, "/h/job.json", none).equals(BuildClean.OTHER), "another game builds");
        check(BuildClean.busy(procs(":gpu_prepare_s2", false), job, null, none).equals(BuildClean.OTHER), "a helper of the packer runs");
        check(BuildClean.busy(procs(), job, null, job).equals(BuildClean.QUEUED), "this game waits in the queue");
        check(BuildClean.busy(procs(":pack_s2", true), job, "/g/job.json", none) == null, "an idle packer, a job Android ended");
        check(BuildClean.busy(procs(), job, null, Arrays.asList("/h/job.json")) == null, "another game waits");
    }

    public static void main(String[] args) throws IOException {
        busy();
        File base = new File(args[0]).getCanonicalFile();
        File ext = new File(base, "ext/s2"), files = new File(base, "files/s2"), cache = new File(base, "cache/s2"), nb = new File(base, "nobackup/s2"), sd = new File(base, "sd/Switch2");
        for (File f : new File[] {ext, files, cache, nb, sd}) f.mkdirs();
        File game = put(new File(sd, "a.nup")), pack = new File(ext, "packs/" + A), work = new File(sd, A + "-work/ondevice");
        List<File> goes = Arrays.asList(put(new File(pack, "pack.tsv")), put(new File(pack, "shaders/v-1/dmsh_vk.lib")), put(new File(pack, "shaders/layer/built.tsv")), put(new File(ext, "packs/" + A + ".replaced/pack.tsv")),
                put(new File(ext, "packs/" + A + ".partial/x")), put(new File(ext, "packs/" + A + ".3.replaced/x")), put(new File(nb, "code-packs/" + STAMP + "/pack/pack.tsv")), put(new File(work, "job.json")), put(new File(work, "logs/split.log")),
                put(new File(nb, "split.scan/" + A + "/s")), put(new File(nb, "xlate/" + A + "/x")), put(new File(nb, "shader-index/" + A + "/" + A + ".tsv")), put(new File(nb, "glslc/" + A + "/1/glslc_capture/x")),
                put(new File(cache, "prepare/" + A + "/shaders/x")), put(new File(ext, "temp/" + A + "/shader_layer/req/x")), put(new File(ext, "readiness-" + A + ".txt")));
        File part = new File(ext, "packs/" + A + ".partial");   // an old one: one written in the last minutes is a copy from a PC that goes on (StorageScan.copying)
        check(StorageScan.copying(part) && new File(part, "x").setLastModified(1_700_000_000_000L) && part.setLastModified(1_700_000_000_000L) && !StorageScan.copying(part), "a stopped copy");
        List<File> stays = new ArrayList<>(Arrays.asList(game, put(new File(ext, "saves/" + A + "/s")), put(new File(ext, "saves/" + A + "_device/s")), put(new File(ext, "save/" + A + "/s")), put(new File(ext, "save-backups/" + A + "/s")),
                put(new File(files, "saves/" + A + "/s")), put(new File(ext, "games/copy.nup")), put(new File(ext, "converted-nx/x")), put(new File(ext, "temp/" + A + "_cache0/c")), put(new File(ext, "logs/" + A + "-1.log")),
                put(new File(files, "mods/" + A + "/m")), put(new File(files, "cheats/" + A + "/c.txt")), put(new File(files, "aoc/" + A + "/l")), put(new File(nb, "prod.keys")), put(new File(nb, "generated-profiles/" + A + "/x")),
                put(new File(sd, A + "-work/android-pack/pack.tsv")), put(new File(sd, "update.nsp")), put(new File(ext, "packs/" + B + "/pack.tsv")), put(new File(ext, "packs/" + A + "-" + K1 + "/pack.tsv")),
                put(new File(ext, "temp/" + B + "/t")), put(new File(ext, "readiness-" + B + ".txt")), put(new File(nb, "code-packs/" + "d".repeat(64) + "/pack/pack.tsv")), put(new File(sd, B + "-work/ondevice/job.json"))));
        StorageScan.Roots r = new StorageScan.Roots(ext, files, cache, nb).save(new File(ext, "saves/" + A)).save(new File(sd, "saves/" + A));
        BuildClean.Where w = new BuildClean.Where(A, game, null);
        w.modded = STAMP;
        List<BuildClean.Where> ws = Arrays.asList(w);
        List<StorageScan.Listed> list = new ArrayList<>(Arrays.asList(listed(A, game, pack), listed(B, new File(sd, "b.nup"), new File(ext, "packs/" + B))));

        // refused by name, place and content
        BuildClean.Kind[] ks = BuildClean.Kind.values();
        for (String s : new String[] {"saves/" + A, "saves", "save/" + A, "save-backups/" + A, "games", "packs", "packs/" + B, "packs/" + A + "/../../saves/" + A, "temp/" + A + "_cache0", "temp", "logs", ".", "readiness-" + B + ".txt"})
            for (BuildClean.Kind k : ks) check(BuildClean.refuse(r, w, list, new BuildClean.Item(k, ext, s)) != null, k + " " + s);
        for (BuildClean.Kind k : ks) {
            check(BuildClean.refuse(r, w, list, new BuildClean.Item(k, sd, "a.nup")) != null, "the player's .nup as " + k);
            check(BuildClean.refuse(r, w, list, new BuildClean.Item(k, sd, A + "-work/android-pack")) != null, "a pack nobody knows to be the app's as " + k);
            check(BuildClean.refuse(r, w, list, new BuildClean.Item(k, nb, "prod.keys")) != null, "keys as " + k);
        }
        File inner = put(new File(ext, "temp/" + A + "/dump.nsp"));
        check(BuildClean.refuse(r, w, list, new BuildClean.Item(BuildClean.Kind.TEMP, ext, "temp/" + A)) != null, "a folder with a game file");
        Files.delete(inner.toPath());
        StorageScan.Roots picked = new StorageScan.Roots(ext, files, cache, nb).save(new File(ext, "temp/" + A + "/mysave"));
        check(BuildClean.refuse(picked, w, list, new BuildClean.Item(BuildClean.Kind.TEMP, ext, "temp/" + A)) != null, "a folder with a picked save");
        File real = put(new File(base, "elsewhere/pack.tsv")).getParentFile();
        try {
            Files.createSymbolicLink(new File(ext, "packs/" + E).toPath(), real.toPath());
            check(BuildClean.refuse(r, new BuildClean.Where(E, game, null), list, new BuildClean.Item(BuildClean.Kind.PACK, ext, "packs/" + E)) != null, "a link");
        } catch (IOException | UnsupportedOperationException e) { System.out.println("no links here: that case was not run"); }

        // two files of one title that play the same pack: nothing goes
        List<StorageScan.Listed> two = new ArrayList<>(list);
        two.add(listed(A, new File(sd, "a2.nup"), pack));
        BuildClean.Plan none = BuildClean.plan(r, ws, two);
        check(none.items.isEmpty() && none.shared, "a pack two entries play");

        BuildClean.Plan p = BuildClean.plan(r, ws, list);
        check(p.items.size() == 13 && p.total() == 10L * goes.size(), "the plan: " + p.items + " " + p.skipped);
        check(p.items.get(0).file.getName().equals(A + ".replaced"), "the pack that would be put back goes before the pack");
        for (File f : stays) for (BuildClean.Item i : p.items) check(!f.toPath().startsWith(i.file.toPath()), "listed: " + f);

        // the game holds its lease: nothing goes
        File lock = SaveStore.lockFile(GpuCacheLease.scope(nb, A, null));
        lock.getParentFile().mkdirs();
        try (RandomAccessFile f = new RandomAccessFile(lock, "rw"); java.nio.channels.FileLock l = f.getChannel().lock()) {
            BuildClean.Result res = BuildClean.delete(r, ws, list, p);
            check(res.freed == 0 && !res.problems.isEmpty() && goes.get(0).isFile(), "a running game's lease");
        }

        // the list changed while the question showed: the pack is another game's now
        List<StorageScan.Listed> later = new ArrayList<>(list);
        later.add(listed(B, new File(sd, "x.nup"), pack));
        BuildClean.Plan one = new BuildClean.Plan();
        for (BuildClean.Item i : p.items) if (i.file.equals(pack)) one.items.add(i);
        check(one.items.size() == 1 && !BuildClean.delete(r, ws, later, one).problems.isEmpty() && goes.get(0).isFile(), "checked again before it is deleted");

        BuildClean.Result res = BuildClean.delete(r, ws, list, p);
        check(res.problems.isEmpty() && res.freed == p.total(), "deleted: " + res.problems);
        for (File f : goes) check(!f.exists(), "still there: " + f);
        for (File f : stays) check(f.isFile(), "gone: " + f);
        check(!work.exists() && work.getParentFile().isDirectory(), "the work folder with another pack stays");
        check(BuildClean.plan(r, ws, list).items.isEmpty(), "nothing left");

        // the app's own older pack, and a generated profile's build beside another build of the title
        w.oldPack = true;
        put(new File(work, "job.json"));
        check(BuildClean.delete(r, ws, list, BuildClean.plan(r, ws, list)).problems.isEmpty() && !work.getParentFile().exists(), "an older job's own pack, and the empty work folder");
        BuildClean.Where g = new BuildClean.Where(A, game, K1);
        List<File> mine = Arrays.asList(new File(ext, "packs/" + A + "-" + K1 + "/pack.tsv"), put(new File(ext, "temp/" + A + "/" + K1 + "/t")), put(new File(nb, "xlate/" + A + "-" + K1 + "/x")), put(new File(sd, A + "-work/" + K1 + "/ondevice/job.json")));
        List<File> others = Arrays.asList(put(new File(ext, "packs/" + A + "-" + K2 + "/pack.tsv")), put(new File(ext, "temp/" + A + "/" + K2 + "/t")), put(new File(nb, "xlate/" + A + "-" + K2 + "/x")), put(new File(sd, A + "-work/" + K2 + "/ondevice/job.json")),
                put(new File(ext, "readiness-" + A + ".txt")), put(new File(nb, "glslc/" + A + "/2/x")));
        List<StorageScan.Listed> builds = Arrays.asList(listed(A, game, mine.get(0).getParentFile()), listed(A, new File(sd, "a2.nup"), others.get(0).getParentFile()));
        BuildClean.Result b = BuildClean.delete(r, Arrays.asList(g), builds, BuildClean.plan(r, Arrays.asList(g), builds));
        check(b.problems.isEmpty(), "a build: " + b.problems);
        for (File f : mine) check(!f.exists(), "still there: " + f);
        for (File f : others) check(f.isFile(), "another build's: " + f);
        System.out.println("ok");
    }
}
