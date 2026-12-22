package dev.nxnative.android;

import java.io.File;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.FileAlreadyExistsException;
import java.nio.file.Files;

/** CopyTree's choices, each as its callers use it (dm/tools/tests/test_android_copytree.py); prints "ok" */
public class CopyTreeJvmTest {
    static void check(boolean c, String what) { if (!c) throw new AssertionError(what); }
    static void put(File f, String s) throws IOException { f.getParentFile().mkdirs(); Files.write(f.toPath(), s.getBytes(StandardCharsets.UTF_8)); }
    static String get(File f) throws IOException { return new String(Files.readAllBytes(f.toPath()), StandardCharsets.UTF_8); }

    public static void main(String[] args) throws Exception {
        File root = Files.createTempDirectory("copytree").toFile();
        try {
            File src = new File(root, "src");
            put(new File(src, "a.txt"), "new a");
            put(new File(src, "sub/b.bin"), "bee");
            put(new File(src, "sub/deep/c"), "");
            new File(src, "empty").mkdirs();
            new File(src, "a.txt").setLastModified(1_000_000_000_000L);

            // the default: everything copied, a file already there replaced (GameActivity)
            File d1 = new File(root, "d1");
            put(new File(d1, "a.txt"), "old a, longer than the new");
            new CopyTree().copy(src, d1);
            check(get(new File(d1, "a.txt")).equals("new a"), "replaced");
            check(get(new File(d1, "sub/b.bin")).equals("bee"), "nested file");
            check(new File(d1, "sub/deep/c").isFile() && new File(d1, "sub/deep/c").length() == 0, "empty file");
            check(new File(d1, "empty").isDirectory(), "empty folder");

            // kept (Folders: never overwrites)
            File d2 = new File(root, "d2");
            put(new File(d2, "a.txt"), "mine");
            new CopyTree().keepExisting().copy(src, d2);
            check(get(new File(d2, "a.txt")).equals("mine"), "kept");
            check(get(new File(d2, "sub/b.bin")).equals("bee"), "kept: the rest copied");

            // refused (SavesFolder: Files.copy without REPLACE_EXISTING)
            File d3 = new File(root, "d3");
            put(new File(d3, "a.txt"), "mine");
            boolean threw = false;
            try { new CopyTree().failExisting().copy(src, d3); } catch (FileAlreadyExistsException e) { threw = true; }
            check(threw, "refused");
            check(get(new File(d3, "a.txt")).equals("mine"), "refused: untouched");

            // counting, time kept (SavesFolder), synced (SaveStore)
            File d4 = new File(root, "d4");
            long[] n = new long[2];
            new CopyTree().failExisting().keepTime().sync().each((f, t, bytes) -> { n[0]++; n[1] += bytes; }).copy(src, d4);
            check(n[0] == 3 && n[1] == 8, "count " + n[0] + " " + n[1]);
            check(Math.abs(new File(d4, "a.txt").lastModified() - 1_000_000_000_000L) < 2000, "time kept");

            // one file as the source
            File one = new File(root, "one.txt");
            new CopyTree().copy(new File(src, "sub/b.bin"), one);
            check(get(one).equals("bee"), "single file");

            // links: followed by default, skipped, refused (SaveStore)
            File link = new File(src, "link");
            boolean links;
            try { Files.createSymbolicLink(link.toPath(), new File(src, "sub").toPath()); links = true; } catch (IOException | UnsupportedOperationException e) { links = false; }
            if (links) {
                File d5 = new File(root, "d5");
                new CopyTree().copy(src, d5);
                check(get(new File(d5, "link/b.bin")).equals("bee"), "link followed");
                File d6 = new File(root, "d6");
                new CopyTree().skipLinks().copy(src, d6);
                check(!new File(d6, "link").exists() && new File(d6, "sub/b.bin").isFile(), "link skipped");
                threw = false;
                try { new CopyTree().refuseLinks().copy(src, new File(root, "d7")); } catch (IOException e) { threw = e.getMessage().endsWith("is a link"); }
                check(threw, "link refused");
            }
            System.out.println("ok");
        } finally {
            deleteTree(root);
        }
    }

    static void deleteTree(File f) {
        if (f.isDirectory() && !Files.isSymbolicLink(f.toPath())) { File[] l = f.listFiles(); if (l != null) for (File x : l) deleteTree(x); }
        f.delete();
    }
}
