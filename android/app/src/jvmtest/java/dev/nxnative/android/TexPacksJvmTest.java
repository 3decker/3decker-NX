package dev.nxnative.android;

import java.io.File;
import java.io.IOException;
import java.nio.file.Files;

/** 3DECKER-NX: TexPacks, over folders made here. Run by dm/tools/tests/test_android_texpacks.py */
public final class TexPacksJvmTest {
    private static void is(boolean want, File root, String what) {
        if (TexPacks.any(root) != want || !TexPacks.word(root).equals(want ? "enabled" : "disabled")) throw new AssertionError(what);
    }

    private static void put(File f) throws IOException {
        Files.createDirectories(f.getParentFile().toPath());
        Files.write(f.toPath(), new byte[] {1});
    }

    public static void main(String[] a) throws IOException {
        for (File root : new File[] {TexPacks.psp(new File(a[0], "psp")), TexPacks.dc(new File(a[0], "dc"))}) {
            is(false, root, "no folder");
            put(new File(root, ".nomedia"));
            is(false, root, "the core's own folder, empty");
            put(new File(root, "textures.zip"));
            is(false, root, "a file outside a game's folder");
            Files.createDirectories(new File(root, "ULUS10000").toPath());
            is(false, root, "a game's folder, empty");
            put(new File(root, "ULUS10000/.nomedia"));
            put(new File(root, ".trash/a.png"));
            is(false, root, "hidden names");
            put(new File(root, "MK-51000/textures.zip"));
            is(true, root, "a pack");
        }
        System.out.println("ok");
    }
}
