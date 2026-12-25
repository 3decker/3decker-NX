package dev.nxnative.android;

import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.zip.ZipEntry;
import java.util.zip.ZipFile;

/** UpdateSaves on the JVM (dm/tools/tests/test_android_updatesaves.py): the backup's name, which ones stay, the cap, the .zip. Prints "ok" or throws */
public final class UpdateSavesJvmTest {
    private static void check(boolean c, String what) { if (!c) throw new AssertionError(what); }

    private static void write(File f, String s) throws IOException {
        if (!f.getParentFile().isDirectory() && !f.getParentFile().mkdirs()) throw new IOException("mkdirs " + f);
        try (FileOutputStream o = new FileOutputStream(f)) { o.write(s.getBytes(StandardCharsets.UTF_8)); }
    }

    public static void main(String[] args) throws IOException {
        check("saves-1.5.5-20261220-101500.zip".equals(UpdateSaves.name("1.5.5", "20261220-101500")), "name");
        check("saves-1.5_5_beta_-20261220-101500.zip".equals(UpdateSaves.name("1.5 5/beta?", "20261220-101500")), "odd version: " + UpdateSaves.name("1.5 5/beta?", "20261220-101500"));
        check("saves-unknown-20261220-101500.zip".equals(UpdateSaves.name(null, "20261220-101500")), "no version");
        check("20261220-101500".equals(UpdateSaves.stamp("saves-1.5.5-20261220-101500.zip")), "stamp");
        for (String bad : new String[] {null, "saves-1.5.5.zip", "other-1-20261220-101500.zip", "saves-1-20261220-101500.zip.part", "saves-x-2026122-101500.zip"})
            check(UpdateSaves.stamp(bad) == null, "not a backup: " + bad);

        File t = Files.createTempDirectory("updatesaves").toFile();
        File dir = new File(t, "backups");
        List<String> made = Arrays.asList("saves-1.5.1-20261201-100000.zip", "saves-1.5.3-20261215-100000.zip", "saves-1.5.2-20261210-100000.zip", "saves-1.5.4-20261218-100000.zip");
        for (String n : made) write(new File(dir, n), "x");
        write(new File(dir, "notes.txt"), "keep me");
        List<File> l = UpdateSaves.list(dir);
        check(l.size() == 4 && l.get(0).getName().contains("1.5.4") && l.get(3).getName().contains("1.5.1"), "newest first");
        List<File> extra = UpdateSaves.extra(dir, 3);
        check(extra.size() == 1 && extra.get(0).getName().contains("1.5.1"), "the oldest goes");
        check(UpdateSaves.extra(dir, 5).isEmpty(), "few enough");

        File root = new File(t, "files");
        write(new File(root, "saves/0100000000010000/save.bin"), "mario");
        write(new File(root, "cemu/mlc01/usr/save/00050000/101c9500/user/80000001/a.dat"), "zelda");
        new File(root, "dolphin/GC").mkdirs();
        List<UpdateSaves.Source> src = new ArrayList<>();
        src.add(new UpdateSaves.Source("switch/saves/", new File(root, "saves")));
        src.add(new UpdateSaves.Source("cemu/mlc01/usr/save/", new File(root, "cemu/mlc01/usr/save")));
        src.add(new UpdateSaves.Source("dolphin/GC/", new File(root, "dolphin/GC")));
        src.add(new UpdateSaves.Source("switch2/saves/", new File(root, "s2/saves")));   // not there
        long[] sz = UpdateSaves.size(src);
        check(sz[0] == 10 && sz[1] == 2, "size " + sz[0] + "/" + sz[1]);

        check(UpdateSaves.run(src, dir, "1.5.5", "20261220-101500", 9, null).outcome == UpdateSaves.Outcome.TOO_BIG, "over the cap");
        check(UpdateSaves.list(dir).size() == 4, "nothing written over the cap");
        List<UpdateSaves.Source> none = new ArrayList<>();
        none.add(new UpdateSaves.Source("dolphin/GC/", new File(root, "dolphin/GC")));
        check(UpdateSaves.run(none, dir, "1.5.5", "20261220-101500", UpdateSaves.CAP, null).outcome == UpdateSaves.Outcome.EMPTY, "empty");

        write(new File(dir, "saves-1.5.4-20261219-101500.zip.part"), "cut off when Android ended the app");
        write(new File(dir, "mine.zip.part"), "keep me");
        long[] seen = {0};
        UpdateSaves.Result r = UpdateSaves.run(src, dir, "1.5.5", "20261220-101500", UpdateSaves.CAP, (n, all) -> seen[0] = n);
        check(r.outcome == UpdateSaves.Outcome.DONE && r.files == 2 && seen[0] == 10, "done: " + r.outcome + " " + r.detail);
        check(r.zip.getName().equals("saves-1.5.5-20261220-101500.zip"), "zip name");
        try (ZipFile z = new ZipFile(r.zip)) {
            ZipEntry e = z.getEntry("switch/saves/0100000000010000/save.bin");
            check(e != null && z.getEntry("cemu/mlc01/usr/save/00050000/101c9500/user/80000001/a.dat") != null, "entries");
            check(new String(z.getInputStream(e).readAllBytes(), StandardCharsets.UTF_8).equals("mario"), "content");
        }
        l = UpdateSaves.list(dir);
        check(l.size() == 3 && l.get(0).equals(r.zip) && l.get(2).getName().contains("1.5.3"), "the newest 3 stay: " + l);
        check(new File(dir, "notes.txt").isFile(), "other files stay");
        check(!new File(dir, r.zip.getName() + ".part").exists(), "no .part left");
        check(!new File(dir, "saves-1.5.4-20261219-101500.zip.part").exists(), "a copy cut off in an earlier session goes");
        check(new File(dir, "mine.zip.part").isFile(), "and nothing else does");
        System.out.println("ok");
    }
}
