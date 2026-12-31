package dev.nxnative.android;

import java.io.File;
import java.io.IOException;
import java.nio.file.Files;

/** CopyPlan on the JVM (dm/tools/tests/test_android_copyplan.py): where copies go, safe names, the space check. Prints "ok" or throws */
public final class CopyPlanJvmTest {
    private static void check(boolean c, String what) { if (!c) throw new AssertionError(what); }

    public static void main(String[] args) throws IOException {
        File root = new File("/storage/emulated/0/Android/data/dev.nxnative.android/files");
        check(CopyPlan.games(root).getPath().equals(root.getPath() + "/games"), "games folder");
        check(CopyPlan.isCopy(root, root + "/games/DKB"), "a copy");
        check(CopyPlan.isCopy(root, root + "/games/game.nup"), "a copied .nup");
        check(!CopyPlan.isCopy(root, root + "/games"), "the games folder itself is no copy");
        check(!CopyPlan.isCopy(root, root + "/gamesX/a"), "a sibling with the same prefix is no copy");
        check(!CopyPlan.isCopy(root, "/storage/emulated/0/Switch2/DKB"), "shared storage is no copy");
        check(!CopyPlan.isCopy(root, null), "null");
        check(CopyPlan.inApp(root, root + "/packs/x") && !CopyPlan.inApp(root, root + "x/y") && !CopyPlan.inApp(root, "/sdcard/x"), "inApp");
        check("base".equals(CopyPlan.safeName(" base ")) && "a b.nup".equals(CopyPlan.safeName("a b.nup")), "plain names");
        for (String bad : new String[] {null, "", " ", ".", "..", "a/b", "a\\b", "a\0b"}) check(CopyPlan.safeName(bad) == null, "refused: " + bad);
        check(CopyPlan.partOf(new File("/x/games/DKB")).getPath().equals("/x/games/DKB.part"), "part");
        long g = 1L << 30;
        check(CopyPlan.fits(10 * g, 13 * g) == null, "fits");
        check(CopyPlan.fits(10 * g, 11 * g) != null && CopyPlan.fits(10 * g, 11 * g).contains("10.0 GiB"), "does not fit with the reserve: " + CopyPlan.fits(10 * g, 11 * g));
        again();
        System.out.println("ok");
    }

    private static void put(File f, String text) throws IOException {
        File d = f.getParentFile();
        check(d.isDirectory() || d.mkdirs(), "folder " + d);
        Files.write(f.toPath(), text.getBytes("UTF-8"));
    }

    /** A game removed with its copy leaves its work folder where the copy was: the same game can be copied again, and nothing else is ever written over */
    private static void again() throws IOException {
        File t = Files.createTempDirectory("copyplan").toFile(), dest = new File(t, "Game"), part = CopyPlan.partOf(dest);
        put(new File(part, "game.xci"), "one");
        check(!CopyPlan.leftover(dest) && CopyPlan.place(part, dest) && new File(dest, "game.xci").isFile() && !part.exists(), "a first copy");
        put(new File(dest, "game-work/pack.tsv"), "pack");
        check(!CopyPlan.leftover(dest), "a game with its work folder is no leftover");
        put(new File(part, "game.xci"), "two");
        check(!CopyPlan.place(part, dest) && new String(Files.readAllBytes(new File(dest, "game.xci").toPath()), "UTF-8").equals("one"), "a game there is not written over");
        check(new File(dest, "game.xci").delete() && CopyPlan.leftover(dest), "only the work folder stayed");
        put(new File(part, "sub/a.bin"), "a");
        check(CopyPlan.place(part, dest) && new String(Files.readAllBytes(new File(dest, "game.xci").toPath()), "UTF-8").equals("two")
                && new File(dest, "sub/a.bin").isFile() && new File(dest, "game-work/pack.tsv").isFile() && !part.exists(), "copied again beside the work folder");
        check(new File(dest, "game.xci").delete() && new File(dest, "sub/a.bin").delete() && new File(dest, "sub").delete(), "removed again");
        put(new File(part, "game-work/pack.tsv"), "other"); put(new File(part, "game.xci"), "three");
        check(!CopyPlan.place(part, dest) && new File(part, "game.xci").isFile() && !new File(dest, "game.xci").exists(), "a name taken: nothing is moved");
        check(!CopyPlan.leftover(new File(dest, "game-work/pack.tsv")) && !CopyPlan.leftover(new File(t, "none")), "a file, and nothing there");
    }
}
