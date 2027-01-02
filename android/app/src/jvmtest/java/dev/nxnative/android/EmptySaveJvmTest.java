package dev.nxnative.android;

import java.io.File;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.ArrayList;
import java.util.List;

/** A save folder with only empty folders in it is no save: no copy of it, by hand or automatic, and none of earlier versions' empty copies takes the place of one with a save. Each
 *  side's own SaveStore (dm/tools/tests/test_android_empty_save.py runs it for both). argv[0] is an empty folder */
public final class EmptySaveJvmTest {
    private static void check(boolean b, String what) { if (!b) throw new AssertionError(what); }

    private static void write(File f, String s) throws IOException {
        Files.createDirectories(f.getParentFile().toPath());
        Files.write(f.toPath(), s.getBytes(StandardCharsets.UTF_8));
    }

    private static List<String> names(File backups) {
        List<String> l = new ArrayList<>();
        for (SaveStore.Backup b : SaveStore.list(backups)) l.add(b.name + "=" + b.files);
        return l;
    }

    /** What an earlier version made of a save with only empty folders */
    private static void empty(File backups, String name, File save) throws IOException {
        Files.createDirectories(new File(backups, name + "/main/a/b").toPath());
        SaveStore.Manifest m = SaveStore.scan(new File(backups, name));
        m.source = save.getAbsolutePath();
        SaveStore.writeManifest(m, new File(backups, name + SaveStore.MANIFEST));
    }

    private static SaveStore.Backup auto(File save, File backups, String stamp) throws IOException {   // AutoBackup.backup and its prune
        SaveStore.Backup b = SaveStore.autoBackup(save, backups, stamp, "-auto", null, null);
        if (b != null) for (SaveStore.Backup x : SaveStore.beyond(backups, "-auto", 5)) {
            SaveStore.deleteTree(x.dir);
            check(new File(backups, x.name + SaveStore.MANIFEST).delete(), "its manifest");
        }
        return b;
    }

    private static void refused(File save, File backups) {
        try { SaveStore.backup(save, backups, "20270106-090000"); }
        catch (IOException e) { check(e.getMessage().contains("no save folder"), "said as no save: " + e.getMessage()); return; }
        throw new AssertionError("an empty copy was made: " + names(backups));
    }

    public static void main(String[] a) throws Exception {
        File t = new File(a[0]), save = new File(t, "saves/0100F43008C44000"), b = new File(t, "b"), other = new File(t, "none");
        check(new File(save, "a/b").mkdirs(), "made");
        refused(save, other);
        check(SaveStore.autoBackup(save, other, "20270101-090000", "-auto", null, null) == null && !other.exists(), "nothing made, not even the folder");

        // five sessions with a save, then the save is gone and only folders are left: the five stay, whatever number of sessions follows
        for (int i = 1; i <= 5; i++) { write(new File(save, "main"), "n" + i); check(auto(save, b, "2027010" + i + "-100000") != null, "copied"); }
        List<String> five = names(b);
        check(five.size() == 5, "five: " + five);
        check(new File(save, "main").delete(), "lost");
        refused(save, b);
        for (int i = 6; i <= 9; i++) { check(new File(save, "other" + i).mkdirs(), "made"); check(auto(save, b, "2027010" + i + "-100000") == null, "none of empty folders"); }
        check(names(b).equals(five), "the five are as they were: " + names(b));

        // the empty ones of an earlier version: they stay, and count for nothing
        for (int i = 1; i <= 4; i++) empty(b, "2027011" + i + "-100000-auto", save);
        check(SaveStore.beyond(b, "-auto", 5).isEmpty(), "none of the five goes for them");
        write(new File(save, "main"), "new");
        check(auto(save, b, "20270120-100000") != null && names(b).size() == 9 && names(b).stream().filter(n -> n.endsWith("=0")).count() == 4, "a new one takes the oldest real one's place, and no empty one is deleted: " + names(b));
        empty(b, "20270121-100000-auto", save);
        check(auto(save, b, "20270122-100000") == null, "an empty one in between does not make the same copy again");

        // a save of the device alone is one; a file of no bytes too
        File dev = new File(t, "saves/0100000000010000");
        check(dev.mkdirs(), "made");
        write(new File(dev.getPath() + "_device/d"), "");
        check(SaveStore.backup(dev, new File(t, "d"), "20270101-100000").files == 1, "the device save");

        // restored over empty folders: no empty copy is made first; over a save, its copy is
        File to = new File(t, "saves/0100000000020000"), rb = new File(t, "r");
        check(new File(to, "x").mkdirs(), "made");
        File from = SaveStore.list(b).stream().filter(x -> x.files > 0).findFirst().get().dir;
        check(SaveStore.restore(from, to, rb, "20270101-100000").before == null && new File(to, "main").isFile() && names(rb).isEmpty(), "restored: " + names(rb));
        check(new File(to, "main").delete(), "the restored one");   // (the Switch 2 side's swap renames over no file on Windows)
        write(new File(to, "old"), "mine");
        SaveStore.Backup was = SaveStore.restore(from, to, rb, "20270102-100000").before;
        check(was != null && was.files == 1 && new String(Files.readAllBytes(new File(was.dir, "main/old").toPath()), StandardCharsets.UTF_8).equals("mine"), "what was there is copied first");
        System.out.println("ok");
    }
}
