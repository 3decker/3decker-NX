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

    private static List<String> names(File zip) throws IOException {
        List<String> l = new ArrayList<>();
        try (ZipFile z = new ZipFile(zip)) { z.stream().filter(e -> !e.isDirectory()).forEach(e -> l.add(e.getName())); }
        return l;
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
        File same = new File(t, "one-version");
        check(same.mkdir(), "made");
        for (String s : new String[] {"2.1.7-20270101-100000", "2.1.8-20270102-100000", "2.1.8-20270103-100000", "2.1.8-20270104-100000", "2.1.8-20270105-100000"}) Files.write(new File(same, "saves-" + s + ".zip").toPath(), new byte[1]);
        List<File> past = UpdateSaves.extra(same, 3, 3);
        check(past.size() == 2 && past.stream().noneMatch(f -> f.getName().contains("2.1.7") || f.getName().contains("0105") || f.getName().contains("0104")), "the copy from before this version stays: " + past);
        check(UpdateSaves.extra(dir, 3, 3).size() == 1 && UpdateSaves.extra(dir, 3, 2).size() == 2 && UpdateSaves.extra(dir, 3, 0).size() == 3, "large ones: fewer stay, the newest always");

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

        check(UpdateSaves.run(src, dir, "1.5.5", "20261220-101500", 4, null).outcome == UpdateSaves.Outcome.TOO_BIG, "over the cap");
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

        // a save's working folders are left out, of the size as of the .zip; but .new where a journal says part of the save is in it, or where there is no save beside it
        File many = new File(t, "many");
        String id = "0100000000010000", two = "0100000000020000", lone = "0100000000030000";
        for (String n : new String[] {"", ".work", ".new", ".work.re", ".restore", ".stale-0", ".new.stale-1", "_device", "_device.new"}) write(new File(many, id + n + "/a"), "12345");
        write(new File(many, id + "/" + id + ".new/b"), "the game's own");
        write(new File(many, id + ".new.txt"), "a file");
        for (String n : new String[] {"", ".work", ".new", ".pend2/"}) write(new File(many, two + (n.endsWith("/") ? n.substring(0, n.length() - 1) : n + "/a")), "123");
        write(new File(many, lone + ".new/a"), "1");
        src = Arrays.asList(new UpdateSaves.Source("s/", many));
        sz = UpdateSaves.size(src);
        r = UpdateSaves.run(src, dir, "1.5.6", "20261221-101500", sz[0], null);   // exactly the cap
        check(r.outcome == UpdateSaves.Outcome.DONE && r.files == sz[1] && r.bytes == sz[0], "the cap counts what is zipped: " + r.outcome + " " + r.files + "/" + sz[1]);
        List<String> in = new ArrayList<>();
        try (ZipFile z = new ZipFile(r.zip)) { z.stream().filter(e -> !e.isDirectory()).forEach(e -> in.add(e.getName())); }
        check(in.equals(Arrays.asList("s/" + id + "/" + id + ".new/b", "s/" + id + "/a", "s/" + id + ".new.txt", "s/" + id + "_device/a", "s/" + two + "/a", "s/" + two + ".new/a", "s/" + two + ".pend2",
                "s/" + lone + ".new/a")), "the saves and nothing twice: " + in);

        // a restore left half way: the device save's copy is told by the main save's set file
        File half = new File(t, "half");
        for (String n : new String[] {"/a", "_device/d", ".restore/a", "_device.restore/d", ".restore-set"}) write(new File(half, id + n), "1");
        check(UpdateSaves.size(Arrays.asList(new UpdateSaves.Source("s/", half)))[1] == 5, "all of it goes in");

        // a folder the player picked, whatever its name: with the other users' and the device save beside it, and nothing else of that folder; its journal when one stands
        File at = new File(t, "card");
        String user = "_user_0123456789abcdef0123456789abcdef";
        for (String n : new String[] {"My save/a", "My save.new/a", "My save.work/a", "My save.lock", "My save_device/d", "My save" + user + "/u", "My save" + user + ".new/u", "My save" + user + ".pend2", "My save 2/x", "other.txt"}) write(new File(at, n), "1");
        List<UpdateSaves.Source> own = new ArrayList<>();
        check(UpdateSaves.add(own, "f/", new File(at, "My save")), "listed");
        r = UpdateSaves.run(own, dir, "1.5.7", "20261222-101500", UpdateSaves.CAP, null);
        List<String> got = new ArrayList<>();
        try (ZipFile z = new ZipFile(r.zip)) { z.stream().filter(e -> !e.isDirectory()).forEach(e -> got.add(e.getName())); }
        check(got.equals(Arrays.asList("f/My save/a", "f/My save_device/d", "f/My save" + user + "/u", "f/My save" + user + ".new/u", "f/My save" + user + ".pend2")) && r.files == 5, "the picked folder: " + got);

        // that folder renamed or deleted while the one it was in is still there: nothing goes in, and it is said when a save was in it; a game without one yet is no news
        for (String n : new String[] {"Gone save", "My"}) {
            List<UpdateSaves.Source> gone = new ArrayList<>();
            check(!UpdateSaves.add(gone, "f/", new File(at, n), true) && gone.isEmpty(), "said: " + n);
            check(UpdateSaves.add(gone, "f/", new File(at, n), false) && gone.isEmpty(), "no news: " + n);
        }
        check(UpdateSaves.add(new ArrayList<>(), "f/", new File(at, "My save"), true), "there: nothing to say");
        write(new File(at, "Half save.restore/a"), "1");
        write(new File(at, "Half save.restore-set"), "1");
        List<UpdateSaves.Source> part = new ArrayList<>();
        check(UpdateSaves.add(part, "f/", new File(at, "Half save"), true) && !part.isEmpty(), "what a journal says goes in: " + part.size());

        // one console over the limit does not keep the others' saves out of the copy (Xbox 360's add-ons, a PlayStation 2 with many states)
        File big = new File(t, "big");
        for (String n : new String[] {"ps1/saves/a", "ps2/system/pcsx2/memcards/Mcd001.ps2", "ps2/states/g/1", "ps2/states/g/2", "x360/c/E0/4D5307E6/00000001/save/a", "x360/c/E0/4D5307E6/Headers/00000002/h",
                "x360/c/00/4D5307E6/00000002/dlc/a", "x360/c/00/4D5307E6/000b0000/tu/a", "x360/c/00/4D5307E6/00007000/game/a", "x360/c/E0/FFFE07D1/00010000/E0/Account"}) write(new File(big, n), "12345");
        List<UpdateSaves.Source> all = new ArrayList<>();
        for (String n : new String[] {"ps1/saves/", "ps2/states/", "ps2/system/pcsx2/memcards/"}) all.add(new UpdateSaves.Source(n, new File(big, n)));
        all.add(new UpdateSaves.Source("x360/c/", new File(big, "x360/c"), UpdateSaves.X360_DOWNLOADS));
        check(UpdateSaves.size(all.subList(3, 4))[1] == 3, "Xbox 360: saves, profile and the small headers, no downloads");
        r = UpdateSaves.run(all, dir, "1.5.8", "20261223-101500", 9, Long.MAX_VALUE, null);
        List<String> kept = names(r.zip);
        check(r.outcome == UpdateSaves.Outcome.DONE && kept.equals(Arrays.asList("ps1/saves/a", "ps2/system/pcsx2/memcards/Mcd001.ps2")), "the others go in: " + kept);
        check(r.left.size() == 2 && r.left.get(0).console.equals("x360") && !r.left.get(0).states && r.left.get(1).console.equals("ps2") && r.left.get(1).states && !r.left.get(1).room && r.left.get(1).bytes == 10, "and what is left out is said");
        r = UpdateSaves.run(all, dir, "1.5.8", "20261223-101501", 100, 26, null);   // room for the saves of all, not for the states
        check(r.files == 5 && r.left.size() == 1 && r.left.get(0).states && r.left.get(0).room, "the states are the first to give way: " + r.files);
        r = UpdateSaves.run(all, dir, "1.5.8", "20261223-101502", 100, 30 + 5, null);
        check(r.files == 7 && r.left.isEmpty(), "all of it: " + r.files);
        r = UpdateSaves.run(all, dir, "1.5.8", "20261223-101503", 100, 0, null);
        check(r.outcome == UpdateSaves.Outcome.FAILED && r.zip == null && r.left.size() == 4, "no room at all");

        // the room the copy may take: what the update does not need, and a small copy also on a phone too full for both
        long mb = 1 << 20;
        check(UpdateSaves.room(5000 * mb, 435 * mb) == (5000 - 435 - 64) * mb, "much room: all but the update's");
        check(UpdateSaves.room(450 * mb, 435 * mb) == 64 * mb, "too full for both: a small copy still goes in");
        check(UpdateSaves.room(100 * mb, 435 * mb) == 36 * mb, "never the last 64 MB");
        check(UpdateSaves.room(50 * mb, 435 * mb) == 0, "full");
        r = UpdateSaves.run(all, dir, "1.5.8", "20261223-101504", 100, UpdateSaves.room(450 * mb, 435 * mb), null);
        check(r.outcome == UpdateSaves.Outcome.DONE && r.left.isEmpty(), "a few saves with under 1 GB free are copied");
        // the arcade (Triforce) cards beside the other consoles' saves: a copy made before they went in and one made after differ in those files alone, and the older one stays as it was
        File home = new File(t, "home"), copies = new File(t, "copies");
        for (String n : new String[] {"GC/USA/Card A/01-GZLE-gczelda.gci", "Wii/title/00010000/524d4745/data/save.bin", "StateSaves/GZLE01.s01"}) write(new File(home, "dolphin/" + n), "of " + n);
        write(new File(home, "cemu/mlc01/usr/save/00050000/101c9500/user/80000001/a.dat"), "zelda");
        List<UpdateSaves.Source> before = new ArrayList<>();
        for (String n : new String[] {"dolphin/GC/", "dolphin/Wii/title/", "dolphin/StateSaves/", "cemu/mlc01/usr/save/"}) before.add(new UpdateSaves.Source(n, new File(home, n)));
        File old = UpdateSaves.run(before, copies, "2.1.7", "20270101-101500", UpdateSaves.CAP, null).zip;
        byte[] oldBytes = Files.readAllBytes(old.toPath());
        List<UpdateSaves.Source> after = new ArrayList<>(before);
        UpdateSaves.triforce(after, new File(home, "dolphin/Triforce"));
        r = UpdateSaves.run(after, copies, "2.1.8", "20270102-101500", UpdateSaves.CAP, null);
        check(names(r.zip).equals(names(old)) && r.left.isEmpty(), "no arcade game played: the same copy as before");
        byte[] card = new byte[207];   // a magnetic card's bytes, not text
        for (int i = 0; i < card.length; i++) card[i] = (byte) (i * 37);
        String one = "dolphin/Triforce/tricard_SBKJ.bin";
        new File(home, "dolphin/Triforce").mkdirs();
        Files.write(new File(home, one).toPath(), card);
        write(new File(home, "dolphin/Triforce/backup_SBKJ.bin"), "records");
        write(new File(home, "dolphin/Triforce/segaboot.gcm"), "a system disc");
        after = new ArrayList<>(before);
        UpdateSaves.triforce(after, new File(home, "dolphin/Triforce"));
        r = UpdateSaves.run(after, copies, "2.1.8", "20270103-101500", UpdateSaves.CAP, null);
        List<String> now = names(r.zip);
        check(now.remove(one) && now.remove("dolphin/Triforce/backup_SBKJ.bin") && now.equals(names(old)), "the card and the records go in, the system disc does not, and the rest is where it was: " + now);
        try (ZipFile a = new ZipFile(old); ZipFile b = new ZipFile(r.zip)) {
            check(Arrays.equals(b.getInputStream(b.getEntry(one)).readAllBytes(), card), "the card as it is, byte for byte");
            for (String n : now) check(Arrays.equals(a.getInputStream(a.getEntry(n)).readAllBytes(), b.getInputStream(b.getEntry(n)).readAllBytes()), "the same save: " + n);
        }
        check(Arrays.equals(Files.readAllBytes(old.toPath()), oldBytes) && UpdateSaves.list(copies).contains(old), "the older copy is listed and untouched");
        check(Arrays.equals(Files.readAllBytes(new File(home, one).toPath()), card), "the card on the phone is only read");

        // the last copy of saves that later ones leave out stays, until a copy has them again; and a copy cut off goes before the room is measured, also when nothing fits
        File keep = new File(t, "keep");
        r = UpdateSaves.run(all, keep, "2.1.7", "20270101-100000", 100, Long.MAX_VALUE, null);
        File whole = r.zip;
        for (int i = 1; i < 6; i++) r = UpdateSaves.run(all, keep, "2.1." + (7 + i), "2027010" + (1 + i) + "-100000", 9, Long.MAX_VALUE, null);
        check(whole.isFile() && UpdateSaves.list(keep).size() == 4, "the only copy of the saves left out stays: " + UpdateSaves.list(keep));
        r = UpdateSaves.run(all, keep, "2.1.13", "20270108-100000", 100, Long.MAX_VALUE, null);
        check(!whole.isFile() && UpdateSaves.list(keep).size() == 3, "and goes once a copy has them again: " + UpdateSaves.list(keep));
        write(new File(keep, "saves-2.1.13-20270109-100000.zip.part"), "cut off");
        UpdateSaves.update(all, keep, "2.1.14", "20270110-100000", 1, 0, new ArrayList<>(), null);
        check(!new File(keep, "saves-2.1.13-20270109-100000.zip.part").exists(), "a cut copy goes though nothing is written");

        // the same for a folder the player picked that is out of reach (its card is out), though the console's other saves go in each time
        File away = new File(t, "away"), card1 = new File(t, "card1/My save");
        write(new File(card1, "a"), "1");
        List<UpdateSaves.Source> home1 = new ArrayList<>(all.subList(0, 1));
        List<UpdateSaves.Source> with = new ArrayList<>(home1);
        check(UpdateSaves.add(with, "ps1/folders/1/", card1, true), "the card is in");
        File has = UpdateSaves.run(with, away, "2.1.7", "20270101-100000", UpdateSaves.CAP, null).zip;
        List<String> gone = Arrays.asList("ps1/folders/1/My save");
        for (int i = 1; i < 6; i++) UpdateSaves.update(home1, away, "2.1." + (7 + i), "2027010" + (1 + i) + "-100000", UpdateSaves.CAP, 0, gone, null);
        check(has.isFile() && UpdateSaves.list(away).size() == 4, "the last copy of the folder out of reach stays: " + UpdateSaves.list(away));
        UpdateSaves.update(with, away, "2.1.13", "20270108-100000", UpdateSaves.CAP, 0, new ArrayList<>(), null);
        check(!has.isFile() && UpdateSaves.list(away).size() == 3, "and goes once the card is back: " + UpdateSaves.list(away));

        // a console left out whole, after a copy that had its saves but not its picked folder (the card was out): each of its folders counts on its own, so the only copy with that folder stays
        File parts = new File(t, "parts"), mine = new File(t, "mine"), card2 = new File(t, "card2/My save"), other = new File(t, "other");
        write(new File(mine, "a"), "twenty bytes of save");
        write(new File(card2, "b"), "1");
        write(new File(other, "c"), "1");
        List<UpdateSaves.Source> out1 = new ArrayList<>(Arrays.asList(new UpdateSaves.Source("switch/saves/", mine), new UpdateSaves.Source("wiiu/saves/", other))), in1 = new ArrayList<>(out1);
        check(UpdateSaves.add(in1, "switch/folders/1/", card2, true), "the card is in");
        File only = UpdateSaves.run(in1, parts, "2.1.7", "20270101-100000", UpdateSaves.CAP, null).zip;
        UpdateSaves.update(out1, parts, "2.1.8", "20270102-100000", UpdateSaves.CAP, 0, Arrays.asList("switch/folders/1/My save"), null);
        for (int i = 3; i < 9; i++) r = UpdateSaves.run(in1, parts, "2.1." + (6 + i), "2027010" + i + "-100000", 10, null);
        check(r.left.size() == 1 && names(r.zip).equals(Arrays.asList("wiiu/saves/c")), "the console is left out whole: " + names(r.zip));
        check(only.isFile(), "the only copy with the picked folder stays: " + UpdateSaves.list(parts));
        UpdateSaves.run(in1, parts, "2.1.15", "20270109-100000", UpdateSaves.CAP, null);
        check(!only.isFile() && UpdateSaves.list(parts).size() == 3, "and goes once a copy has it again: " + UpdateSaves.list(parts));

        // a game start leaves an empty <save>.lock beside the save: no save. With nothing else there is no .zip, however many updates follow, so the last copies with saves stay
        File app = new File(t, "app"), empties = new File(t, "empties"), game = new File(app, "saves/0100F43008C44000");
        write(new File(game, "main"), "progress");
        write(new File(app, "saves/0100F43008C44000.lock"), "");
        write(new File(app, "s2/saves/0400000000010000.lock"), "");
        write(new File(app, "ps1/saves/g.srm"), "card");
        write(new File(app, "ps1/states/g.state"), "state");
        List<UpdateSaves.Source> sw = Arrays.asList(new UpdateSaves.Source("switch/saves/", new File(app, "saves")), new UpdateSaves.Source("switch2/saves/", new File(app, "s2/saves")));
        List<UpdateSaves.Source> two1 = new ArrayList<>(sw);
        for (String n : new String[] {"ps1/saves/", "ps1/states/"}) two1.add(new UpdateSaves.Source(n, new File(app, n)));
        File good = UpdateSaves.run(sw, empties, "2.1.4", "20270101-100000", UpdateSaves.CAP, null).zip;
        check(names(good).equals(Arrays.asList("switch/saves/0100F43008C44000/main")), "the locks do not go in: " + names(good));
        check(new File(game, "main").delete() && new File(game, "a/b").mkdirs(), "lost");
        for (int i = 2; i < 7; i++) check(UpdateSaves.run(sw, empties, "2.1." + (3 + i), "2027010" + i + "-100000", UpdateSaves.CAP, null).outcome == UpdateSaves.Outcome.EMPTY, "no saves");
        check(UpdateSaves.list(empties).equals(Arrays.asList(good)), "the copy with saves stays: " + UpdateSaves.list(empties));
        // another console still has saves: the last copy of the lost ones stays besides the newest three, and only that one, until a copy has them again
        for (int i = 2; i < 8; i++) r = UpdateSaves.run(two1, empties, "2.1." + (3 + i), "2027010" + i + "-100000", UpdateSaves.CAP, null);
        check(good.isFile() && UpdateSaves.list(empties).size() == 4 && names(r.zip).equals(Arrays.asList("ps1/saves/g.srm", "ps1/states/g.state")), "the only copy of the lost ones stays: " + UpdateSaves.list(empties));
        write(new File(game, "main"), "again");
        UpdateSaves.run(two1, empties, "2.1.12", "20270109-100000", UpdateSaves.CAP, null);
        check(!good.isFile() && UpdateSaves.list(empties).size() == 3, "and goes once a copy has them again: " + UpdateSaves.list(empties));
        // save states alone are no reason to keep one: they can be made again
        check(new File(app, "ps1/states/g.state").delete(), "no states");
        for (int i = 0; i < 4; i++) UpdateSaves.run(two1, empties, "2.1." + (13 + i), "2027011" + i + "-100000", UpdateSaves.CAP, null);
        check(UpdateSaves.list(empties).size() == 3, "three: " + UpdateSaves.list(empties));
        // the .zips with only locks that earlier versions made: they take no place, are not taken for a copy of the saves, and are not deleted
        File mixed = new File(t, "mixed");
        File real = UpdateSaves.run(sw, mixed, "2.1.4", "20270101-100000", UpdateSaves.CAP, null).zip;
        for (int i = 2; i < 6; i++) try (java.util.zip.ZipOutputStream z = new java.util.zip.ZipOutputStream(new FileOutputStream(new File(mixed, "saves-2.1." + (3 + i) + "-2027010" + i + "-100000.zip")))) {
            z.putNextEntry(new ZipEntry("switch/saves/"));
            z.closeEntry();
            z.putNextEntry(new ZipEntry("switch/saves/0100F43008C44000.lock"));
            z.closeEntry();
        }
        check(UpdateSaves.extra(mixed, 3).isEmpty() && UpdateSaves.extra(mixed, 3, UpdateSaves.ALL).isEmpty(), "nothing goes for them");
        write(new File(game, "main"), "new game");
        UpdateSaves.run(sw, mixed, "2.1.9", "20270106-100000", UpdateSaves.CAP, null);
        check(real.isFile(), "a save started again after the loss: the old one's copy is the second of three, not the sixth");
        check(new File(game, "main").delete(), "lost again");
        for (int i = 1; i < 5; i++) UpdateSaves.run(two1, mixed, "2.2." + i, "2027011" + i + "-100000", UpdateSaves.CAP, null);
        check(UpdateSaves.list(mixed).size() == 8 && UpdateSaves.list(mixed).stream().anyMatch(f -> f.getName().contains("-2.1.9-")), "the newest with the lost saves, the four empty ones and the newest three: " + UpdateSaves.list(mixed));
        System.out.println("ok");
    }
}
