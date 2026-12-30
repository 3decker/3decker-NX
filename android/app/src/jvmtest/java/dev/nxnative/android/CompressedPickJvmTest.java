// 3DECKER-NX: CompressedPick on the JVM (peanuts/tests/test_compressed_pick.py); prints "ok <n>" or throws. args[0]: an empty folder for its made-up files
package dev.nxnative.android;

import java.io.ByteArrayInputStream;
import java.io.File;
import java.nio.file.Files;

public final class CompressedPickJvmTest {
    private static int n;

    private static void is(String want, String got, String what) {
        if (want == null ? got != null : !want.equals(got)) throw new AssertionError(what + ": " + got + ", not " + want);
        n++;
    }

    private static byte[] b(int... v) {
        byte[] out = new byte[v.length];
        for (int i = 0; i < v.length; i++) out[i] = (byte) v[i];
        return out;
    }

    public static void main(String[] args) throws Exception {
        byte[] rar4 = b('R', 'a', 'r', '!', 0x1a, 7, 0, 1), rar5 = b('R', 'a', 'r', '!', 0x1a, 7, 1, 0), seven = b('7', 'z', 0xbc, 0xaf, 0x27, 0x1c, 0, 4), zip = b('P', 'K', 3, 4, 20, 0, 0, 0);
        byte[] nsp = b('P', 'F', 'S', '0', 2, 0, 0, 0), nup = b('N', 'U', 'P', 0, 1, 0, 0, 0), xci = b(0x51, 0x8a, 0xb2, 3, 4, 5, 6, 7);
        // the first bytes, whatever the name (a document picker may hide or change it)
        is(".rar", CompressedPick.kind("Update.rar", rar4), "RAR 4");
        is(".rar", CompressedPick.kind("Update", rar5), "RAR 5 with no ending");
        is(".rar", CompressedPick.kind(null, rar5), "no name at all");
        is(".rar", CompressedPick.kind("Update [v65536].nsp", rar5), "a .rar called .nsp");
        is(".7z", CompressedPick.kind("msf:1234", seven), "7-Zip");
        is(".zip", CompressedPick.kind("game.nsp", zip), "zip");
        is(".zip", CompressedPick.kind("x", b('P', 'K', 5, 6, 0, 0, 0, 0)), "an empty zip");
        // the name, when the bytes do not say
        is(".rar", CompressedPick.kind("GAME.RAR", null), "not read");
        is(".7z", CompressedPick.kind("game.7z.002", b(1, 2, 3, 4, 5, 6, 7, 8)), "a later part");
        is(".zip", CompressedPick.kind("game.zip.001", b(1)), "a part of a zip, a short file");
        // game files stay what they are
        is(null, CompressedPick.kind("game.nsp", nsp), "an NSP");
        is(null, CompressedPick.kind("game.zip", nsp), "an NSP with another name");
        is(null, CompressedPick.kind("game.nup", nup), "a .nup");
        for (String s : new String[] {"game.xci", "game.nsz", "game.xcz", "game.nsp", "game.nup"}) {
            is(null, CompressedPick.kind(s, xci), s);
            is(null, CompressedPick.kind(s, null), s + " not read");
        }
        is(null, CompressedPick.kind("rar", b()), "a name that is only the word");
        // files on the storage
        File dir = new File(args[0]), f = new File(dir, "Update.nsp");
        Files.write(f.toPath(), rar5);
        is(".rar", CompressedPick.kind(f), "a file");
        Files.write(f.toPath(), nsp);
        is(null, CompressedPick.kind(f), "an NSP file");
        File d = new File(dir, "game.zip");
        if (!d.mkdir()) throw new AssertionError("mkdir");
        is(null, CompressedPick.kind(d), "a folder called .zip");
        is(null, CompressedPick.kind(new File(dir, "gone.rar")), "not there");
        is(null, CompressedPick.kind((File) null), "none");
        if (CompressedPick.head(new ByteArrayInputStream(new byte[100])).length != CompressedPick.HEAD || CompressedPick.head(new ByteArrayInputStream(b(1, 2))).length != 2) throw new AssertionError("head");
        System.out.println("ok " + ++n);
    }
}
