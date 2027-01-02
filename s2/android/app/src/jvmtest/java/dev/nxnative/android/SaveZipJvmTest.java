package dev.nxnative.android;

import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.ArrayList;
import java.util.List;
import java.util.zip.ZipEntry;
import java.util.zip.ZipInputStream;
import java.util.zip.ZipOutputStream;

/**
 * Saves without All files access (SaveZip) and a game whose file is gone (GameFile), on the JVM: where a backup goes, a backup written as a zip and read back, a
 * changed zip caught, Import's unpacking (zip slip and limits refused) and what it restores from, then a restore from an imported zip through SaveStore. Compiled
 * with SaveZip, SaveStore, PackZip, CopyPlan, GameFile, GameList and their dependencies. Argument: a scratch folder. Prints "ok &lt;n&gt;".
 */
public final class SaveZipJvmTest {
    private static int n;

    static void check(boolean ok, String what) {
        if (!ok) throw new AssertionError(what);
        n++;
    }

    static void write(File f, String s) throws IOException {
        f.getParentFile().mkdirs();
        Files.write(f.toPath(), s.getBytes(StandardCharsets.UTF_8));
    }

    static String read(File f) throws IOException { return new String(Files.readAllBytes(f.toPath()), StandardCharsets.UTF_8); }

    static byte[] zip(String[][] entries) throws IOException {
        ByteArrayOutputStream b = new ByteArrayOutputStream();
        try (ZipOutputStream z = new ZipOutputStream(b)) {
            for (String[] e : entries) {
                z.putNextEntry(new ZipEntry(e[0]));
                if (e.length > 1) z.write(e[1].getBytes(StandardCharsets.UTF_8));
                z.closeEntry();
            }
        }
        return b.toByteArray();
    }

    static String refused(byte[] zip, File stage) {
        try {
            SaveZip.unpack(new ByteArrayInputStream(zip), stage);
            return null;
        } catch (IOException e) {
            return String.valueOf(e.getMessage());   // an EOFException has none
        }
    }

    public static void main(String[] args) throws Exception {
        File t = new File(args[0]);
        where(t);
        roundTrip(t);
        unpacking(t);
        wholeCopies(t);
        ownBackups(t);
        gone();
        System.out.println("ok " + n);
    }

    static void where(File t) {
        File app = new File(t, "Android/data/dev.nxnative.android/files"), shared = new File(t, "Switch2/save-backups/040074A01BF12000");
        check(SaveZip.appBackups(app, "040074A01BF12000").equals(new File(app, "save-backups/040074A01BF12000")), "the app's own backups folder");
        check(!SaveZip.export(shared, app, true), "a writable shared folder: backups go there");
        check(SaveZip.export(shared, app, false), "not writable (no All files access): export a zip");
        check(SaveZip.export(new File(app, "picked/0123456789abcdef/save-backups/040074A01BF12000"), app, true), "a folder inside app storage: export (it goes with the app)");
        new File(t, "Switch2").mkdirs();
        check(SaveZip.writable(shared) && (File.separatorChar == '\\' || !SaveZip.writable(new File("/nonexistent-root-xyz/a")))   /* (a Windows drive's root can be written) */, "writable: the nearest existing folder decides");
        check(SaveZip.zipName("040074A01BF12000", "20261108-101010").equals("save-040074A01BF12000-20261108-101010.zip"), "zip name");
    }

    static void roundTrip(File t) throws IOException {
        File save = new File(t, "rt/saves/040074A01BF12000"), backups = new File(t, "rt/backups");
        write(new File(save, "user/slot0.bin"), "slot zero");
        write(new File(save, "system.dat"), "system");
        new File(save, "empty").mkdirs();
        write(new File(SaveStore.device(save), "device.bin"), "device");
        SaveStore.Backup b = SaveStore.backup(save, backups, "20261108-101010");
        ByteArrayOutputStream out = new ByteArrayOutputStream();
        SaveZip.write(b.dir, out);
        byte[] zip = out.toByteArray();
        check(SaveZip.check(new ByteArrayInputStream(zip), b.dir) == null, "the zip reads back as the backup: " + SaveZip.check(new ByteArrayInputStream(zip), b.dir));
        // the zip's entries: the manifest and the backup folder
        List<String> names = new ArrayList<>();
        try (ZipInputStream z = new ZipInputStream(new ByteArrayInputStream(zip))) { for (ZipEntry e; (e = z.getNextEntry()) != null; ) names.add(e.getName()); }
        check(names.contains("20261108-101010.manifest.tsv") && names.contains("20261108-101010/main/user/slot0.bin") && names.contains("20261108-101010/device/device.bin")
                && names.contains("20261108-101010/main/empty/"), "zip entries " + names);
        // a changed byte, a missing file
        byte[] bad = zip(new String[][] {{"20261108-101010.manifest.tsv", read(new File(backups, "20261108-101010.manifest.tsv"))}, {"20261108-101010/main/user/slot0.bin", "slot zerO"}});
        String d = SaveZip.check(new ByteArrayInputStream(bad), b.dir);
        check(d != null, "a changed zip is caught: " + d);
        check(SaveZip.check(new ByteArrayInputStream(zip(new String[][] {{"x/y", "z"}})), b.dir).contains("manifest"), "a zip without the manifest is caught");
        // import it into another save: unpacked, its manifest checked by SaveStore.source, restored
        File stage = new File(t, "rt/stage");
        SaveZip.unpack(new ByteArrayInputStream(zip), stage);
        File from = SaveZip.importRoot(stage);
        check(from.equals(new File(stage, "20261108-101010")), "a backup zip: its folder, beside its manifest " + from);
        File other = new File(t, "rt/other/040074A01BF12000");
        write(new File(other, "old.bin"), "old");
        SaveStore.Restored r = SaveStore.restore(from, other, new File(t, "rt/other-backups"), "20261108-111111");
        check(read(new File(other, "user/slot0.bin")).equals("slot zero") && !new File(other, "old.bin").exists() && read(new File(SaveStore.device(other), "device.bin")).equals("device"),
                "restored from the imported zip, with the device save");
        check(r.before != null && new File(r.before.dir, "main/old.bin").isFile(), "the save it replaced was backed up first");
        // a damaged backup zip (the file changed, the manifest not): unpacked, then refused by SaveStore.source
        File stage2 = new File(t, "rt/stage2");
        SaveZip.unpack(new ByteArrayInputStream(bad), stage2);
        try {
            SaveStore.restore(SaveZip.importRoot(stage2), other, new File(t, "rt/other-backups"), "20261108-121212");
            check(false, "a damaged backup is restored");
        } catch (IOException e) {
            check(e.getMessage().contains("does not match its manifest") && read(new File(other, "user/slot0.bin")).equals("slot zero"), "a damaged backup is refused, the save unchanged: " + e.getMessage());
        }
    }

    static void unpacking(File t) throws IOException {
        int k = 0;
        for (String bad : new String[] {"../evil", "a/../../evil", "/abs", "a\\b", "C:/x", "a//b", "./a"}) {
            File st = new File(t, "slip" + k++);
            String why = refused(zip(new String[][] {{"ok.txt", "1"}, {bad, "x"}}), st);
            check(why != null && why.contains("outside"), "zip slip refused: " + bad + " → " + why);
            check(!new File(t, "evil").exists(), "nothing written outside");
        }
        check(refused(zip(new String[][] {}), new File(t, "empty")) != null, "an empty zip is refused");
        // 3DECKER-NX: a zip cut short anywhere after its first file (a download that stopped) is refused, and a comment, bytes after the end or zip64 counts are not
        byte[] all = zip(new String[][] {{"s/slot0.bin", "a"}, {"s/sub/"}, {"s/sub/x", "b"}, {"s/y", "c"}});
        int whole = 0;
        for (int c = 0; c < all.length; c++) if (refused(java.util.Arrays.copyOf(all, c), new File(t, "cut" + c)) == null) whole++;
        check(whole == 0, "a cut zip is refused at every length: " + whole + " accepted");
        check(refused(all, new File(t, "uncut")) == null, "the whole zip is not");
        check(refused(java.util.Arrays.copyOf(all, all.length + 70), new File(t, "tail")) == null, "bytes after its end are let be");
        byte[] c64 = all.clone();
        c64[c64.length - 12] = c64[c64.length - 11] = (byte) 0xff;
        check(refused(c64, new File(t, "zip64")) == null, "a zip64 count is let be");
        ByteArrayOutputStream cb = new ByteArrayOutputStream();
        try (ZipOutputStream z = new ZipOutputStream(cb)) {
            z.setComment("k".repeat(65535));
            z.putNextEntry(new ZipEntry("big"));
            byte[] noise = new byte[300_000];
            new java.util.Random(1).nextBytes(noise);
            z.write(noise);
            z.closeEntry();
        }
        check(refused(cb.toByteArray(), new File(t, "comment")) == null, "the longest comment");
        check(refused(java.util.Arrays.copyOf(cb.toByteArray(), cb.size() - 1), new File(t, "comment1")).contains("incomplete"), "and one byte of it missing");
        // plain save zips
        File s1 = new File(t, "plain1");
        SaveZip.unpack(new ByteArrayInputStream(zip(new String[][] {{"slot0.bin", "a"}, {"sub/x", "b"}})), s1);
        check(SaveZip.importRoot(s1).equals(s1), "files at the top: the zip is the save");
        File s2 = new File(t, "plain2");
        SaveZip.unpack(new ByteArrayInputStream(zip(new String[][] {{"040074A01BF12000/slot0.bin", "a"}})), s2);
        check(SaveZip.importRoot(s2).equals(new File(s2, "040074A01BF12000")), "one top folder: that folder");
        File s3 = new File(t, "plain3");
        SaveZip.unpack(new ByteArrayInputStream(zip(new String[][] {{"040074A01BF12000/slot0.bin", "a"}, {"040074A01BF12000_device/d.bin", "d"}})), s3);
        File r3 = SaveZip.importRoot(s3);
        check(r3.equals(new File(s3, "040074A01BF12000")) && SaveStore.device(r3).isDirectory(), "a save and its device save: the save, the device save beside it");
        File s4 = new File(t, "plain4");
        SaveZip.unpack(new ByteArrayInputStream(zip(new String[][] {{"b/main/slot0.bin", "a"}, {"b/device/d.bin", "d"}})), s4);
        File r4 = SaveZip.importRoot(s4);
        check(read(new File(r4, "slot0.bin")).equals("a") && read(new File(SaveStore.device(r4), "d.bin")).equals("d"), "a backup folder without its manifest: main/ and device/ laid out as a save " + r4);
        // 3DECKER-NX: a folder of several backups, as on the Switch 1 side
        String id = "0100ECD018EBE000";
        String[][] many = {{id + "/20261216-163200/main/data00_0.bin", "new"}, {id + "/20261216-163200.manifest.tsv", "m"},
                           {id + "/20261215-090000/main/data00_0.bin", "old"}, {id + "/20261215-090000.manifest.tsv", "m"},
                           {id + "/20261216-170000-before-restore/main/data00_0.bin", "b"}, {id + "/20261216-170000-before-restore.manifest.tsv", "m"}};
        File s5 = new File(t, "many");
        SaveZip.unpack(new ByteArrayInputStream(zip(many)), s5);
        java.util.List<File> b5 = SaveZip.backups(s5, id);
        check(b5.size() == 3 && b5.get(0).getName().equals("20261216-170000-before-restore") && b5.get(1).getName().equals("20261216-163200") && b5.get(2).getName().equals("20261215-090000"),
                "several backups: each one, newest first " + b5);
        check(SaveZip.backupLabel(b5.get(1)).equals("2026-12-16 16:32") && SaveZip.backupLabel(b5.get(0)).equals("2026-12-16 17:00 (before a restore)"), "backup labels");
        // save-backups picked: another game's folder with backups too, so the one named for this game
        String[][] two = new String[many.length + 4][];
        for (int i = 0; i < many.length; i++) two[i] = new String[] {"save-backups/" + many[i][0], many[i][1]};
        two[many.length] = new String[] {"save-backups/0100FD8022DAA000/20261201-000000/main/x", "x"};
        two[many.length + 1] = new String[] {"save-backups/0100FD8022DAA000/20261201-000000.manifest.tsv", "m"};
        two[many.length + 2] = new String[] {"save-backups/0100FD8022DAA000/20261202-000000/main/x", "x"};
        two[many.length + 3] = new String[] {"save-backups/0100FD8022DAA000/20261202-000000.manifest.tsv", "m"};
        File s6 = new File(t, "savebackups");
        SaveZip.unpack(new ByteArrayInputStream(zip(two)), s6);
        java.util.List<File> b6 = SaveZip.backups(s6, id);
        check(b6.size() == 3 && b6.get(1).getParentFile().getName().equals(id), "save-backups: this game's folder " + b6);
        check(SaveZip.backups(s4, id).isEmpty() && SaveZip.backups(s1, id).isEmpty(), "no folder of backups: importRoot as before");
        // a folder of backups is never the save: copied without manifests the player picks too; of other games, or of none named, it is refused; one alone is that backup
        File s8 = new File(t, "bare");
        SaveZip.unpack(new ByteArrayInputStream(zip(new String[][] {{"b/20261216-163200/main/x", "new"}, {"b/20261215-090000/main/x", "old"}, {"b/notes.txt", "n"}})), s8);
        check(SaveZip.backups(s8, id).size() == 2 && SaveZip.backups(s8, id).get(0).getName().equals("20261216-163200"), "backups without their manifests");
        check(refused(s8) && refused(s5) && refused(s6), "a folder of backups is no save");
        java.util.List<File> r8 = SaveZip.ready(SaveZip.backups(s8, id)), r5 = SaveZip.ready(b5);
        check(read(new File(r8.get(1), "x")).equals("old") && SaveZip.backupLabel(r8.get(1)).equals("2026-12-15 09:00"), "ready: laid out as a save, with its date " + r8);
        check(r5.equals(b5), "ready: beside its manifest it stays");
        File s9 = new File(t, "others");
        SaveZip.unpack(new ByteArrayInputStream(zip(new String[][] {{"save-backups/A/20261216-163200/main/x", "a"}, {"save-backups/A/20261215-163200/main/x", "a"}, {"save-backups/B/20261215-090000/main/x", "b"}, {"save-backups/B/20261214-090000/main/x", "b"}})), s9);
        check(SaveZip.backups(s9, id).isEmpty() && refused(s9), "backups of other games: not guessed, not imported whole");
        File s10 = new File(t, "one");
        SaveZip.unpack(new ByteArrayInputStream(zip(new String[][] {{"save-backups/" + id + "/20261216-163200/main/x", "one"}, {"save-backups/" + id + "/20261216-163200.manifest.tsv", "m"}})), s10);
        check(SaveZip.importRoot(s10).getName().equals("20261216-163200"), "one backup, folders above it: that backup");
        File s11 = new File(t, "onebare");
        SaveZip.unpack(new ByteArrayInputStream(zip(new String[][] {{"save-backups/" + id + "/20261216-163200/main/x", "one"}})), s11);
        check(read(new File(SaveZip.importRoot(s11), "x")).equals("one"), "the same without its manifest");
    }

    /** The copy of every save made before an update (UpdateSaves), and a .zip of several games' saves: never one game's save */
    static void wholeCopies(File t) throws IOException {
        String id = "0100ECD018EBE000", other = "0100FD8022DAA000";
        String[][] entries = {{"SIDE/saves/" + id + "/slot0.bin", "mine"}, {"SIDE/saves/" + other + "/slot0.bin", "theirs"}, {"dolphin/GC/USA/Card A/01-GZLE-gczelda.gci", "gc"}, {"gba/saves/a.srm", "gba"}};
        File save = new File(t, "now/" + id);
        write(new File(save, "slot0.bin"), "playing");
        String left = "";
        int k = 0;
        for (String side : new String[] {"switch", "switch2"}) for (String top : new String[] {"", "saves-2.1.7-20270101-101500/"}) for (int from = 0; from < 3; from++) {   // as it is, or in a folder; with both games, or the second alone, or none of this console
            String[][] z = new String[entries.length - from][];
            for (int i = 0; i < z.length; i++) z[i] = new String[] {top + entries[i + from][0].replace("SIDE", side), entries[i + from][1]};
            File st = new File(t, "whole" + k++);
            SaveZip.unpack(new ByteArrayInputStream(zip(z)), st);
            try {
                check(SaveZip.backups(st, id).isEmpty(), "the whole copy is no folder of backups");
                SaveStore.restore(SaveZip.importRoot(st), save, new File(t, "now-backups"), "20270102-10150" + k % 10 + "-" + k);
                left += " [" + side + " " + top + " from " + from + ": the save is now " + java.util.Arrays.toString(save.list()) + "]";
            } catch (IOException e) { if (!SaveZip.UPDATE_COPY.equals(e.getMessage())) throw e; }
        }
        check(left.isEmpty(), "the copy made before an update took the save's place:" + left);
        check(read(new File(save, "slot0.bin")).equals("playing") && save.list().length == 1, "the save stays as it was");
        // picked as the message says, this game's folder out of it is taken as before; so is a save with folders of those names further in
        check(!SaveZip.updateCopy(new File(t, "whole0/switch/saves/" + id)) && SaveZip.importRoot(new File(t, "whole0/switch/saves/" + id)).getName().equals(id), "one game's folder out of the copy");
        File own = new File(t, "own");
        SaveZip.unpack(new ByteArrayInputStream(zip(new String[][] {{id + "/slot0.bin", "a"}, {id + "/switch/saves.bin", "b"}, {id + "/system/x", "c"}})), own);
        check(SaveZip.importRoot(own).equals(new File(own, id)) && SaveZip.games(own, id, id) == 1, "a save of its own");
        // several games' folders: counted wherever they are, a game's device save and other users' with it
        File games = new File(t, "games");
        SaveZip.unpack(new ByteArrayInputStream(zip(new String[][] {{"notes.txt", "n"}, {"My saves/" + id + "/slot0.bin", "a"}, {"My saves/" + id + "_device/d", "d"}, {"My saves/" + other.toLowerCase(java.util.Locale.ROOT) + "/slot0.bin", "b"}})), games);
        check(SaveZip.games(games, id, id) == 2, "two games: " + SaveZip.games(games, id, id));
        File alone = new File(t, "alone");
        SaveZip.unpack(new ByteArrayInputStream(zip(new String[][] {{id + "/slot0.bin", "a"}, {id + "/" + other + "/x", "x"}, {id + "_device/d", "d"}, {id + "_user_F255133E7DABC494CD4B3089D53DB2DB/slot0.bin", "u"}})), alone);
        check(SaveZip.games(alone, id, id) == 1, "one game, its device save and another user's");
        // what was picked is this game's own folder: one game, whatever folders it holds. Another game's is counted by what it holds, so it is refused as any folder with several games
        String third = "0100F2C0115B6000", program = id.substring(0, 15) + "1";
        for (String own2 : new String[] {id, id.toLowerCase(java.util.Locale.ROOT), id + "_user_F255133E7DABC494CD4B3089D53DB2DB", other, id + "_device", "0100ECD018EBE00", id + " copy"}) {
            File st = new File(t, "picked-" + own2.replace(' ', '-') + (own2.equals(id) ? "" : "-2"));
            SaveZip.unpack(new ByteArrayInputStream(zip(new String[][] {{own2 + "/slot0.bin", "s"}, {own2 + "/" + other + "/x", "x"}, {own2 + "/" + third + "/y", "y"}})), st);
            File from = SaveZip.importRoot(st);
            boolean mine = own2.equalsIgnoreCase(id) || own2.startsWith(id + "_user_");
            check(from.getName().equals(own2) && SaveZip.games(from, id, id) == (mine ? 1 : 2), "picked itself, " + own2 + ": " + SaveZip.games(from, id, id) + " games");
            if (own2.equals(id)) check(SaveZip.games(from, id, program) == 1 && SaveZip.games(from, other, id) == 1 && SaveZip.games(from, other, third) == 2, "a game of a collection: its application's folder or its own, no other");
        }
    }

    /** A backup the app made of a game's save: known for that game's by what the app wrote in it, imported byte for byte, and never taken for another game's */
    static void ownBackups(File t) throws IOException {
        String id = "0100ECD018EBE000", other = "0100FD8022DAA000", third = "0100F2C0115B6000", program = id.substring(0, 15) + "1", user = "_user_f255133e7dabc494cd4b3089d53db2db";
        File now = new File(t, "ob/phone/saves/" + id);   // the save in place
        String[] names = {id, id + user, other, "My save"};
        for (int i = 0; i < names.length; i++) {
            File save = new File(t, "ob/old" + i + "/" + names[i]);
            for (String d : new String[] {id, other, third}) write(new File(save, d + "/slot.bin"), "in " + d);
            byte[] raw = new byte[70000];
            new java.util.Random(7).nextBytes(raw);
            Files.write(new File(save, "ra\u00f1 w.bin").toPath(), raw);
            write(new File(save, "none.bin"), "");
            check(new File(save, "empty/in").mkdirs(), "an empty folder");
            boolean device = !names[i].contains("_user_");
            if (device) write(new File(SaveStore.device(save), other + "/d.bin"), "device");
            SaveStore.Backup b = SaveStore.backup(save, new File(t, "ob/backups" + i), "20270101-101500");
            ByteArrayOutputStream out = new ByteArrayOutputStream();
            SaveZip.write(b.dir, out);
            File st = new File(t, "ob/stage" + i);
            SaveZip.unpack(new ByteArrayInputStream(out.toByteArray()), st);
            File from = SaveZip.importRoot(st);
            check(SaveZip.games(from, id, id) > 1, "the folders in it are counted");
            check(SaveZip.backupOf(from, now, id, id) == i < 2, "a backup of " + names[i] + ", for " + id);
            check(SaveZip.backupOf(from, now, id, program) == i < 2 && SaveZip.backupOf(from, now, program, id) == i < 2 && !SaveZip.backupOf(from, now, third, third), "its application's or its own, no other game's");
            check(SaveZip.backupOf(from, save, third, third) && !SaveZip.backupOf(from, new File(save.getPath() + "x"), third, third) && !SaveZip.backupOf(from, null, third, third), "made from the very folder this game's save is in");
            if (i == 1) check(SaveZip.backupOf(from, new File(save.getParentFile(), id), third, third), "another user's, beside the folder this game's save is in");
            if (i >= 2) continue;
            File to = new File(t, "ob/new" + i + "/saves/" + id), aside = new File(t, "ob/aside" + i);
            write(new File(to, "played.bin"), "since then");
            if (File.separatorChar == '/') write(new File(to, "none.bin"), "was not empty");   // Windows does not rename a file over another (SaveStore.stage2)
            SaveStore.Manifest before = SaveStore.scan(to);
            SaveStore.Restored r = SaveStore.restore(from, to, aside, "20270102-101500");
            same(save, to);
            if (device) same(SaveStore.device(save), SaveStore.device(to));
            check(r.before != null && before.diff(SaveStore.scan(new File(r.before.dir, "main"))) == null, "the save in place was copied aside first");
        }
        // the first backups: no main/ in them, the save's own files beside the manifest
        File save = new File(t, "ob/old0/" + id), one = new File(t, "ob/first/20261101-090000");
        SaveStore.copyTree(save, one);
        SaveStore.Manifest m = SaveStore.scan(one);
        m.layout = 1;
        m.source = save.getAbsolutePath();
        SaveStore.writeManifest(m, new File(one.getPath() + SaveStore.MANIFEST));
        File from = SaveZip.importRoot(new File(t, "ob/first")), to = new File(t, "ob/new-first/" + id);
        check(from.equals(one) && SaveZip.backupOf(from, now, id, id) && !SaveZip.backupOf(from, now, other, other), "a backup of the first shape");
        SaveStore.restore(from, to, new File(t, "ob/aside-first"), "20270102-101500");
        same(save, to);
        // copied without its manifest: known by the folder the app keeps a game's backups in, or the save's own; alone it says nothing of its game
        for (String top : new String[] {id + "/20270101-101500", other + "/20270101-101500", "20270101-101500", id, other}) {
            File st = new File(t, "ob/bare-" + top.replace('/', '-') + "/st");
            SaveStore.copyTree(new File(t, "ob/backups0/20270101-101500"), new File(mk(st), top));
            from = SaveZip.importRoot(st);
            check(from.getName().endsWith(".save") && SaveZip.backupOf(from, now, id, id) == top.startsWith(id), "without its manifest, in " + top);
            same(save, from);
        }
        // what the manifest says goes before the folder it is in; one that cannot be read says nothing; a folder only named so is no backup
        File in = new File(t, "ob/mixed/" + id);
        SaveStore.copyTree(new File(t, "ob/backups2"), mk(in));
        check(!SaveZip.backupOf(new File(in, "20270101-101500"), now, id, id), "another game's backup in this game's folder");
        write(new File(in, "20270101-101500" + SaveStore.MANIFEST), "no manifest");
        check(!SaveZip.backupOf(new File(in, "20270101-101500"), now, id, id), "a manifest that cannot be read");
        check(!SaveZip.backupOf(mk(new File(t, "ob/named/" + id + ".save")), now, id, id) && !SaveZip.backupOf(save, now, id, id), "no backup");
    }

    static File mk(File d) { if (!d.isDirectory() && !d.mkdirs()) throw new AssertionError("cannot make " + d); return d; }

    /** Two folders with the same files and folders, byte for byte (read here, not by SaveStore) */
    static void same(File a, File b) throws IOException {
        String[] x = a.list(), y = b.list();
        java.util.Arrays.sort(x);
        java.util.Arrays.sort(y);
        check(java.util.Arrays.equals(x, y), a + " " + java.util.Arrays.toString(x) + " / " + java.util.Arrays.toString(y));
        for (String n : x) {
            File f = new File(a, n), g = new File(b, n);
            if (f.isDirectory()) same(f, g);
            else check(java.util.Arrays.equals(Files.readAllBytes(f.toPath()), Files.readAllBytes(g.toPath())), f + " differs");
        }
    }

    static boolean refused(File stage) {
        try { SaveZip.importRoot(stage); return false; } catch (IOException e) { return SaveZip.SEVERAL.equals(e.getMessage()); }
    }

    static final class G implements GameList.View {
        final String id, dir;
        G(String id, String dir) { this.id = id; this.dir = dir; }
        public String titleId() { return id; }
        public String gameDir() { return dir; }
        public long used() { return 0; }
    }

    static void gone() {
        check(GameFile.goneText("Game.nup").equals("The game file is gone: Game.nup. Pick it again, or remove the game."), "the gone sentence");
        check(GameFile.gone(false, true) && !GameFile.gone(true, true) && !GameFile.gone(false, false), "gone: not there where the app may read; unknown without access");
        check(GameFile.relinkProblem("040074A01BF12000", "DKB", "040074A01BF12000", "New.nup") == null, "the same title: relinked");
        check(GameFile.relinkProblem("040074A01BF12000", "DKB", "040074a01bf12000", "New.nup") == null, "title IDs in either case");
        check(GameFile.relinkProblem("040074A01BF12000", "DKB", "0400C3F00006E000", "Other.nup").contains("another game"), "another title: refused");
        check(GameFile.relinkProblem("040074A01BF12000", "DKB", null, "x").contains("not a game"), "no title: refused");
        List<G> l = List.of(new G("A", "/a/one.nup"), new G("A", "/a/two.nup"));
        check(GameFile.index(l, "/a/two.nup") == 1 && GameFile.index(l, "/a/three.nup") == -1, "the card to relink");
        // a remembered pack folder that is gone: the search's pack, else the app's packs/<id>; never the gone one
        String app = "/data/files/packs/A";
        check(GameFile.packFix("/sd/old-pack", true, null, app) == null, "a pack that is there: unchanged");
        check(GameFile.packFix("/sd/old-pack", false, app, app).equals(app), "gone: the app's pack the search found");
        check(GameFile.packFix("/sd/old-pack", false, "/sd/A-work/android-pack", app).equals("/sd/A-work/android-pack"), "gone: another pack the search found");
        check(GameFile.packFix("/sd/old-pack", false, null, app).equals(app), "gone, none found: the app's packs/<id>, where Prepare puts one");
        check(GameFile.packFix(app, false, null, app) == null && GameFile.packFix("/sd/old-pack", false, "/sd/old-pack", app).equals(app), "never the gone folder itself");
        // a picked save folder that is gone
        check(GameFile.saveGone("/sd/saves/A", false, true), "picked, not there: gone");
        check(!GameFile.saveGone("/sd/saves/A", true, true) && !GameFile.saveGone(null, false, true) && !GameFile.saveGone("/sd/saves/A", false, false),
                "there, not picked, or not to be told without access: not gone");
        check(GameFile.saveGoneText("A").equals("The save folder A is gone. Use the app's save, or pick the folder again."), "the save sentence");
        // a save folder the app cannot use (made or replaced outside it): the start stops instead of playing an empty folder of its own
        check(GameFile.saveLocked(true, false, true) && GameFile.saveLocked(true, true, false) && GameFile.saveLocked(true, false, false), "there, not listable or not writable: locked");
        check(!GameFile.saveLocked(true, true, true) && !GameFile.saveLocked(false, false, false), "usable, or not there (made by the start): not locked");
        check(GameFile.saveLockedText("/sd/saves/A").startsWith("The save folder /sd/saves/A is there, but this app cannot read or write it") && GameFile.saveLockedText("A").contains("Import save"), "the locked sentence");
    }
}
