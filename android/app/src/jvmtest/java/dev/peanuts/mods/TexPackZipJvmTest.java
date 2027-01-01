package dev.peanuts.mods;

import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.TreeSet;
import java.util.zip.ZipEntry;
import java.util.zip.ZipOutputStream;

/** 3DECKER-NX: TexPackZip over zips made here. Run by dm/tools/tests/test_android_texpacks.py */
public final class TexPackZipJvmTest {
    private static int n;
    private static File dir, root, off;
    private static void eq(Object want, Object got) { n++; if (!String.valueOf(want).equals(String.valueOf(got))) throw new AssertionError("want " + want + ", got " + got); }

    private static byte[] zip(String... names) throws IOException {   // "name" or "name=text"
        ByteArrayOutputStream b = new ByteArrayOutputStream();
        try (ZipOutputStream z = new ZipOutputStream(b)) {
            for (String s : names) {
                int e = s.indexOf('=');
                z.putNextEntry(new ZipEntry(e < 0 ? s : s.substring(0, e)));
                if (!s.endsWith("/")) z.write((e < 0 ? "x" : s.substring(e + 1)).getBytes(StandardCharsets.UTF_8));
                z.closeEntry();
            }
        }
        return b.toByteArray();
    }

    private static String tree(File f) {
        TreeSet<String> out = new TreeSet<>();
        walk(f, "", out);
        return out.toString();
    }
    private static void walk(File f, String at, TreeSet<String> out) { File[] in = f.listFiles(); if (in != null) for (File x : in) if (x.isDirectory()) walk(x, at + x.getName() + "/", out); else out.add(at + x.getName()); }

    private static String add(TexPackZip.Kind k, String game, byte[] zip) throws IOException { return add(k, game, zip, new ModImporter.Budget(root)); }
    /** "id files", or the problem's text and what it names; whatever happens no work folder stays */
    private static String add(TexPackZip.Kind k, String game, byte[] zip, ModImporter.Budget b) throws IOException {
        try { TexPackZip.Result r = TexPackZip.add(new ByteArrayInputStream(zip), k, game, root, off, null, b); return r.id + " " + r.files; }
        catch (TexPackZip.Problem p) { return p.text + String.join("|", p.args); }
        finally { eq(false, new File(root.getPath() + ".new").exists()); }
    }
    private static void fresh() { ModImporter.deleteTree(dir); root = new File(dir, "T"); off = new File(dir, "T.off"); }

    public static void main(String[] a) throws IOException {
        dir = new File(a[0]);
        TexPackZip.Kind psp = TexPackZip.Kind.PSP, dc = TexPackZip.Kind.DC, gc = TexPackZip.Kind.GC;

        // PSP: with its folder, without one, deep inside; only what the core reads is kept
        for (String top : new String[] {"ULUS10000/", "", "My pack v2/textures/ULUS10000/"}) {
            fresh();
            eq("ULUS10000 2", add(psp, "ULUS-10000", zip(top + "textures.ini=[games]\nULUS10000 = textures.ini\n", top + "a/b.png", top + "c.ktx2", top + "readme.txt", top + "run.exe", top + "lib.so", "__MACOSX/a.png", top + ".hid/x.png")));
            eq("[ULUS10000/a/b.png, ULUS10000/c.ktx2, ULUS10000/textures.ini]", tree(root));
        }
        // the pack's own list says the game when the file could not
        fresh();
        eq("ULES00001 1", add(psp, null, zip("x/Textures.INI=[options]\nULUS99999 = no\n[games]\nULES-00001 = textures.ini\n", "x/a.png")));
        eq("[ULES00001/a.png, ULES00001/textures.ini]", tree(root));
        // another region: refused, both named, and nothing changes
        String before = tree(root);
        eq(TexPackZip.OTHER + "ULES00001|ULUS10000", add(psp, "ULUS10000", zip("ULES00001/a.png")));
        eq(TexPackZip.OTHER + "ULES00001|ULUS10000", add(psp, "ULUS10000", zip("textures.ini=[games]\nULES00001 = t.ini\n", "a.png")));
        eq(TexPackZip.WHICH + "ULUS10000", add(psp, null, zip("a.png")));
        // a pack for many regions, one of them this
        fresh();
        eq("ULUS10000 1", add(psp, "ULUS10000", zip("p/textures.ini=[games]\nULES00001=textures.ini\nULUS10000 = textures.ini\n", "p/a.png")));

        // GameCube and Wii: every region of the game; the folder is the game's own ID; gameids goes (the pack must not show when it is off)
        fresh();
        eq("GZLE01 1", add(gc, "GZLE01", zip("GZL/tex1_8x8_m_1_2_3.png", "GZL/gameids/GZL.txt")));
        eq("[GZLE01/tex1_8x8_m_1_2_3.png]", tree(root));
        fresh(); eq("GZLP01 1", add(gc, "GZLP01", zip("GZLE01/a.dds", "HUD/b.jpg")));
        fresh(); eq("GZLE01 2", add(gc, "GZLE01", zip("HUD/FONTS1/a.png", "MAP/b.png")));   // names that only look like an ID are none
        eq("[GZLE01/HUD/FONTS1/a.png, GZLE01/MAP/b.png]", tree(root));
        eq(TexPackZip.OTHER + "RMCE01|GZLE01", add(gc, "GZLE01", zip("RMCE01/a.png")));
        eq(TexPackZip.OTHER + "RMC|GZLE01", add(gc, "GZLE01", zip("pack/a.png", "pack/gameids/RMC.txt")));
        eq("RMCE01 1", add(gc, null, zip("RMCE01/a.png")));
        eq(TexPackZip.WHICH + "GZLE01", add(gc, null, zip("x/a.png")));

        // Dreamcast: pictures named with a number, all in one folder
        fresh();
        eq("MK-51000 2", add(dc, "MK-51000 ", zip("Sonic/MK-51000/hud/0a1b2c3d.png", "Sonic/MK-51000/ffee0011.JPG", "Sonic/MK-51000/preview.png")));
        eq("[MK-51000/0a1b2c3d.png, MK-51000/ffee0011.JPG]", tree(root));
        fresh(); eq("T-8106D_05 1", add(dc, "T-8106D 05", zip("T8106D-05/1.png")));
        eq("T-1401N 1", add(dc, null, zip("T-1401N/1.png")));

        // the new one takes the old one's place, on or off
        fresh();
        add(psp, "ULUS10000", zip("old.png")); add(psp, "ULUS10000", zip("new.png")); eq("[ULUS10000/new.png]", tree(root));
        off.mkdirs(); new File(root, "ULUS10000").renameTo(new File(off, "ULUS10000")); add(psp, "ULUS10000", zip("third.png"));
        eq("[ULUS10000/third.png] []", tree(root) + " " + tree(off));

        // what is no pack: a plain reason, and the one there stays
        eq(TexPackZip.NONE, add(psp, "ULUS10000", zip("readme.txt", "a.jpg")));
        eq(TexPackZip.NESTED, add(psp, "ULUS10000", zip("ULUS10000/textures.zip")));
        eq(TexPackZip.NOT_ZIP, add(psp, "ULUS10000", new byte[] {'7', 'z', (byte) 0xBC, (byte) 0xAF, 0x27, 0x1C, 0, 0}));
        eq(TexPackZip.NOT_ZIP, add(psp, "ULUS10000", new byte[0]));
        eq(TexPackZip.DAMAGED, add(psp, "ULUS10000", zip("../../evil.png", "a.png")));
        eq(TexPackZip.DAMAGED, add(psp, "ULUS10000", java.util.Arrays.copyOf(zip("a.png=" + new String(new char[9000]).replace('\0', 'q') + Math.PI, "b.png"), 60)));
        eq(TexPackZip.BIG, add(psp, "ULUS10000", zip("a.png", "b.png", "c.png"), new ModImporter.Budget(root, 2, 1000)));
        eq(TexPackZip.BIG, add(psp, "ULUS10000", zip("a.png=0123456789"), new ModImporter.Budget(root, 10, 5)));
        eq(TexPackZip.BIG, add(psp, "ULUS10000", zip("a.png"), new ModImporter.Budget(root) { @Override long free() { return 1; } }));
        eq("[ULUS10000/third.png] []", tree(root) + " " + tree(off));
        eq(false, new File(dir.getParentFile(), "evil.png").exists());

        // an ID that could leave the folder is none
        for (String s : new String[] {"../x", "a/b", "", "..", "ABCDEFGHIJKLMNOPQ"}) eq(null, TexPackZip.id(psp, s));
        System.out.println("ok " + n);
    }
}
