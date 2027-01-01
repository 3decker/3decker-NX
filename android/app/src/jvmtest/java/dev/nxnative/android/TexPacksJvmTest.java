package dev.nxnative.android;

import java.io.File;
import java.io.IOException;
import java.nio.file.Files;

/** 3DECKER-NX: TexPacks, over folders made here. Run by dm/tools/tests/test_android_texpacks.py */
public final class TexPacksJvmTest {
    private static void is(boolean want, File root, String what) {
        if (TexPacks.any(root) != want || !TexPacks.word(root).equals(want ? "enabled" : "disabled")) throw new AssertionError(what);
    }

    private static void same(Object want, Object got) { if (!String.valueOf(want).equals(String.valueOf(got))) throw new AssertionError("want " + want + ", got " + got); }
    private static void text(File f, String s) throws IOException { Files.write(f.toPath(), s.getBytes("UTF-8")); }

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

        // on and off: moved beside, whole, and back; a folder the core made meanwhile is no obstacle
        File root = TexPacks.gc(new File(a[0], "dolphin"));
        String id = "GZLE01";
        same(TexPacks.NONE, TexPacks.state(root, id)); same(TexPacks.NONE, TexPacks.state(root, null));
        put(new File(root, id + "/a/b.png")); put(new File(root, id + "/c.png"));
        same(TexPacks.ON, TexPacks.state(root, id)); same(2L, TexPacks.size(TexPacks.folder(root, id)));
        same(true, TexPacks.turn(root, id, false));
        same(TexPacks.OFF, TexPacks.state(root, id)); is(false, root, "a pack that is off"); same(2L, TexPacks.size(TexPacks.folder(root, id)));
        same(false, TexPacks.off(root).getPath().startsWith(root.getPath() + File.separator));
        put(new File(root, id + "/.nomedia"));
        same(true, TexPacks.turn(root, id, false));
        same(true, TexPacks.turn(root, id, true));
        same(TexPacks.ON, TexPacks.state(root, id)); same(true, new File(root, id + "/a/b.png").isFile()); is(true, root, "on again");
        same(false, TexPacks.turn(root, "GALE01", true));

        // Dolphin's file for the game: our line goes, the rest stays as it was
        same("", TexPacks.without("[Video_Settings]\nHiresTextures = True\n"));
        for (String t : new String[] {"", "[Core]\nCPUThread = False\n", "[Core]\r\nA = 1\r\n\r\n[Video_Hacks]\r\nB = 2\r\n", "[Video_Settings]\nMSAA = 1\n[Core]\nA = 1\n"})
            same(t, TexPacks.without(DriverStore.iniSet(t, TexPacks.SECTION, TexPacks.HIRES, "True")));
        same("[Other]\nHiresTextures = True\n", TexPacks.without("[Other]\nHiresTextures = True\n"));

        // the Dreamcast's number, from the tracks beside the .gdi or .cue
        File d = new File(a[0], "discs");
        byte[] raw = new byte[200], data = new byte[200];
        byte[] h = "SEGA SEGAKATANA SEGA ENTERPRISES".getBytes("US-ASCII"), num = "MK-51000  V1.005".getBytes("US-ASCII");
        System.arraycopy(h, 0, raw, 16, h.length); System.arraycopy(num, 0, raw, 16 + 0x40, num.length);
        System.arraycopy(h, 0, data, 0, h.length); System.arraycopy(num, 0, data, 0x40, num.length);
        put(new File(d, "x")); Files.write(new File(d, "track01.bin").toPath(), new byte[200]); Files.write(new File(d, "track 03.bin").toPath(), raw); Files.write(new File(d, "t3.iso").toPath(), data);
        text(new File(d, "a.gdi"), "3\r\n1 0 4 2352 track01.bin 0\r\n2 756 0 2352 track02.raw 0\r\n3 45000 4 2352 \"track 03.bin\" 0\r\n");
        text(new File(d, "b.cue"), "FILE \"track01.bin\" BINARY\n  TRACK 01 MODE1/2352\nFILE t3.iso BINARY\n");
        text(new File(d, "c.gdi"), "1\n1 0 4 2352 gone.bin 0\n"); text(new File(d, "d.chd"), "x");
        same("MK-51000", DcNumber.of(new File(d, "a.gdi"))); same("MK-51000", DcNumber.of(new File(d, "b.cue")));
        same(null, DcNumber.of(new File(d, "c.gdi"))); same(null, DcNumber.of(new File(d, "d.chd"))); same(null, DcNumber.of(new File(d, "none.gdi")));
        System.out.println("ok");
    }
}
