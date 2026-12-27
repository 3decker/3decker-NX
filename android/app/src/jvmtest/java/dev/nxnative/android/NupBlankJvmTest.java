package dev.nxnative.android;

import java.io.File;
import java.io.IOException;
import java.io.RandomAccessFile;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;

/** 3DECKER-NX: a .nup whose copy was cut (Nup.blank, FileCheck.BLANK): whole, one blank file alone, a run of them, two large ones. Args: repo, an empty folder, python with zstd */
public final class NupBlankJvmTest {
    private static int n;
    private static void check(boolean ok, String what) { n++; if (!ok) throw new AssertionError(what); }

    /** The stored places of the files whose names start with prefix: {offset, size} */
    private static List<long[]> places(Nup nup, String prefix) throws IOException {
        List<long[]> out = new ArrayList<>();
        Nup.Pkg p = nup.newest();
        for (int i = 0; i < 200; i++) { Nup.Node f = nup.lookup(p, "romfs/" + prefix + i + ".txt"); if (f != null) out.add(new long[] {f.extentOffset, f.extentSize}); }
        return out;
    }

    private static void zero(File f, long[] at) throws IOException {
        try (RandomAccessFile r = new RandomAccessFile(f, "rw")) { r.seek(at[0]); r.write(new byte[(int) at[1]]); }
    }

    public static void main(String[] args) throws Exception {
        File repo = new File(args[0]), t = new File(args[1]), d = new File(t, "dump");
        NupJvmTest.dump(d);
        for (int i = 0; i < 40; i++) NupJvmTest.write(new File(d, "updates/458752/romfs/s" + i + ".txt"), ("small " + i + " file\n").repeat(400 + i).getBytes(StandardCharsets.UTF_8));
        for (int i = 0; i < 2; i++) { byte[] b = new byte[9_000_000]; NupJvmTest.fill(b, 0, 70 + i); NupJvmTest.write(new File(d, "updates/458752/romfs/big" + i + ".txt"), b); }
        File f = NupJvmTest.pack(repo, d, new File(t, "game.nup"), args[2], false);
        check(Nup.open(f).blank(() -> false) == null && FileCheck.check(f) == FileCheck.OK, "a whole copy");
        List<long[]> small = places(Nup.open(f), "s"), big = places(Nup.open(f), "big");
        check(small.size() == 40 && big.size() == 2 && big.get(0)[1] > Nup.BLANK_BIG, "the test's own files: " + small.size() + ", " + big.size());
        File one = NupJvmTest.pack(repo, d, new File(t, "one.nup"), args[2], false), two = NupJvmTest.pack(repo, d, new File(t, "two.nup"), args[2], false);
        zero(one, small.get(0));
        check(FileCheck.check(one) == FileCheck.OK, "one blank file alone is a dump's own");
        for (long[] p : small) zero(f, p);
        check(Nup.open(f).blank(() -> false) != null && FileCheck.check(f) == FileCheck.BLANK, "a run of blank files");
        for (long[] p : big) zero(two, p);
        check(FileCheck.check(two) == FileCheck.BLANK, "two large blank files");
        boolean stopped = false;
        try { Nup.open(f).blank(() -> true); } catch (IOException e) { stopped = true; }
        check(stopped, "stopped when asked");
        check(FileCheck.words(FileCheck.BLANK, "game.nup", true).contains("ceros") && FileCheck.words(FileCheck.BLANK, "game.nup", false).contains("zeros"), "its words");
        System.out.println("ok " + n);
    }
}
