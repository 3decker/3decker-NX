package dev.nxnative.android;

import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.Arrays;
import java.util.zip.Deflater;
import java.util.zip.ZipEntry;
import java.util.zip.ZipOutputStream;

/** 3DECKER-NX: PspDisc (code, title and picture of an .iso, a .cso and a .pbp made here) and PspSystem (the core's files put in their folder). Run by dm/tools/tests/test_android_psp.py */
public final class PspDiscJvmTest {
    private static final byte[] ICON = {(byte) 0x89, 'P', 'N', 'G', 13, 10, 26, 10, 1, 2, 3};
    private static final int S = 2048;

    private static void eq(Object want, Object got) { if (!want.equals(got)) throw new AssertionError("want " + want + ", got " + got); }

    private static void yes(boolean ok, String what) { if (!ok) throw new AssertionError(what); }

    private static void u16(byte[] b, int o, int v) { b[o] = (byte) v; b[o + 1] = (byte) (v >> 8); }

    private static void u32(byte[] b, int o, long v) { u16(b, o, (int) v); u16(b, o + 2, (int) (v >> 16)); }

    private static byte[] sfo(String... kv) {
        int n = kv.length / 2, keys = 20 + n * 16;
        ByteArrayOutputStream k = new ByteArrayOutputStream(), d = new ByteArrayOutputStream();
        byte[] head = new byte[keys];
        head[1] = 'P'; head[2] = 'S'; head[3] = 'F';
        for (int i = 0; i < n; i++) {
            byte[] v = kv[2 * i + 1].getBytes(StandardCharsets.UTF_8), name = kv[2 * i].getBytes(StandardCharsets.UTF_8);
            int at = 20 + i * 16;
            u16(head, at, k.size()); head[at + 2] = 4; head[at + 3] = 2;
            u32(head, at + 4, v.length + 1); u32(head, at + 8, v.length + 1); u32(head, at + 12, d.size());
            k.write(name, 0, name.length); k.write(0);
            d.write(v, 0, v.length); d.write(0);
        }
        u32(head, 8, keys); u32(head, 12, keys + k.size()); u32(head, 16, n);
        byte[] out = Arrays.copyOf(head, keys + k.size() + d.size());
        System.arraycopy(k.toByteArray(), 0, out, keys, k.size());
        System.arraycopy(d.toByteArray(), 0, out, keys + k.size(), d.size());
        return out;
    }

    private static int entry(byte[] iso, int at, String name, int sector, int size, boolean folder) {
        int len = 33 + name.length() + (name.length() + 1) % 2;
        iso[at] = (byte) len; u32(iso, at + 2, sector); u32(iso, at + 10, size); iso[at + 25] = (byte) (folder ? 2 : 0); iso[at + 32] = (byte) name.length();
        System.arraycopy(name.getBytes(StandardCharsets.US_ASCII), 0, iso, at + 33, name.length());
        return at + len;
    }

    private static byte[] iso(byte[] sfo, byte[] icon) {
        byte[] b = new byte[40 * S];
        b[16 * S] = 1;
        System.arraycopy("CD001".getBytes(StandardCharsets.US_ASCII), 0, b, 16 * S + 1, 5);
        u32(b, 16 * S + 158, 20); u32(b, 16 * S + 166, S);
        int at = entry(b, 20 * S, "\0", 20, S, true);
        at = entry(b, at, "PSP_GAME", 22, 1, false);   // a file of that name is not the folder
        entry(b, at, "PSP_GAME", 21, 2 * S, true);
        entry(b, 21 * S, "EBOOT.BIN", 30, 5, false);
        at = entry(b, 22 * S, "ICON0.PNG;1", 32, icon.length, false);   // in the folder's second sector
        entry(b, at, "param.sfo", 33, sfo.length, false);
        System.arraycopy(icon, 0, b, 32 * S, icon.length);
        System.arraycopy(sfo, 0, b, 33 * S, sfo.length);
        return b;
    }

    /** Every third block kept as it is, the others packed */
    private static byte[] cso(byte[] iso, int align) {
        int n = iso.length / S;
        byte[] head = new byte[24 + 4 * (n + 1)];
        head[0] = 'C'; head[1] = 'I'; head[2] = 'S'; head[3] = 'O';
        u32(head, 4, 24); u32(head, 8, iso.length); u32(head, 16, S); head[20] = 1; head[21] = (byte) align;
        ByteArrayOutputStream o = new ByteArrayOutputStream();
        int base = head.length + (1 << align) - 1 >> align << align;
        for (int i = 0; i <= n; i++) {
            while ((o.size() & (1 << align) - 1) != 0) o.write(0);
            boolean plain = i % 3 == 0;
            u32(head, 24 + 4 * i, base + o.size() >> align | (plain && i < n ? 0x80000000L : 0));
            if (i == n) break;
            if (plain) { o.write(iso, i * S, S); continue; }
            Deflater z = new Deflater(9, true);
            z.setInput(iso, i * S, S); z.finish();
            byte[] t = new byte[2 * S];
            o.write(t, 0, z.deflate(t));
            z.end();
        }
        byte[] out = Arrays.copyOf(head, base + o.size());
        System.arraycopy(o.toByteArray(), 0, out, base, o.size());
        return out;
    }

    private static byte[] pbp(byte[] sfo, byte[] icon) {
        byte[] b = new byte[40 + sfo.length + icon.length + 9];
        b[1] = 'P'; b[2] = 'B'; b[3] = 'P';
        u32(b, 8, 40); u32(b, 12, 40 + sfo.length);
        for (int i = 2; i < 8; i++) u32(b, 8 + 4 * i, 40 + sfo.length + icon.length);
        System.arraycopy(sfo, 0, b, 40, sfo.length);
        System.arraycopy(icon, 0, b, 40 + sfo.length, icon.length);
        return b;
    }

    private static PspDisc of(byte[] f) throws IOException {
        return PspDisc.of((off, len) -> off < 0 || off >= f.length ? new byte[0] : Arrays.copyOfRange(f, (int) off, (int) Math.min(f.length, off + len)));
    }

    private static void game(PspDisc d) {
        eq("TEST00001", d.id);
        eq("Prueba ñ 日本 2", d.title);   // a two-line title on one line
        yes(Arrays.equals(ICON, d.icon), "icon");
        yes(!d.ps1(), "a PSP game");
    }

    /** Broken files answer null or an IOException, never another exception and never an endless loop */
    private static void broken(byte[] f) {
        java.util.Random r = new java.util.Random(7);
        for (int i = 0; i < 3000; i++) {
            byte[] b = i % 3 == 0 ? Arrays.copyOf(f, r.nextInt(f.length)) : f.clone();
            int[] spots = {0, 64, 16 * S, 200, 20 * S, 128, 22 * S, 128, 33 * S, 128};
            for (int k = 0; k < 4 && b.length > 0; k++) {
                int p = r.nextInt(5) * 2, at = spots[p] + r.nextInt(spots[p + 1]);
                if (at < b.length) b[at] = (byte) r.nextInt(256);
            }
            try { of(b); } catch (IOException expected) { }
        }
    }

    private static void system(File dir) throws IOException {
        ByteArrayOutputStream o = new ByteArrayOutputStream();
        try (ZipOutputStream z = new ZipOutputStream(o)) {
            for (String n : new String[] {"compat.ini", "flash0/font/ltn0.pgf", "../out.txt"}) { z.putNextEntry(new ZipEntry(n)); z.write(n.getBytes(StandardCharsets.UTF_8)); z.closeEntry(); }
        }
        PspSystem.Zip zip = () -> new ByteArrayInputStream(o.toByteArray());
        File to = new File(dir, "PPSSPP"), font = new File(to, "flash0/font/ltn0.pgf"), own = new File(to, "flash0/font/mine.pgf");
        yes(PspSystem.unpack(zip, "1", to), "first time");
        yes(font.isFile() && !new File(dir, "out.txt").exists(), "in its folder only");
        yes(own.createNewFile() && font.delete(), "ready");
        yes(!PspSystem.unpack(zip, "1", to) && !font.exists(), "the same version is not written twice");
        yes(PspSystem.unpack(zip, "2", to) && font.isFile() && own.isFile(), "a new version is, and the player's file stays");
        Files.delete(new File(to, PspSystem.STAMP).toPath());
        yes(PspSystem.unpack(zip, "2", to), "a copy cut short is made again");
    }

    public static void main(String[] a) throws IOException {
        byte[] sfo = sfo("CATEGORY", "UG", "DISC_ID", "TEST00001", "TITLE", "Prueba ñ\n日本 2"), iso = iso(sfo, ICON);
        game(of(iso));
        game(of(cso(iso, 0)));
        game(of(cso(iso, 4)));
        game(of(pbp(sfo, ICON)));
        yes(of(pbp(sfo("CATEGORY", "ME", "TITLE", "x"), ICON)).ps1(), "a PlayStation game in a .pbp");
        yes(of(iso(sfo, new byte[] {1, 2, 3, 4, 5, 6, 7, 8, 9})).icon == null, "not a PNG");
        yes(of(new byte[100]) == null && of(new byte[0]) == null && of(new byte[60 * S]) == null, "not a game");
        broken(iso);
        broken(cso(iso, 0));
        broken(pbp(sfo, ICON));
        system(new File(a[0]));
        String[][] names = {   // an EBOOT.PBP goes by its folder, from a file's path or a document's URI; any other file by its own name
            {"EBOOT.PBP", "/sdcard/PSP/GAME/Tux Racer/EBOOT.PBP", "Tux Racer.pbp"}, {"eboot.pbp", "/PSP/GAME/A+B/eboot.pbp", "A+B.pbp"},
            {"EBOOT.PBP", "content://x/tree/primary%3APSP/document/primary%3APSP%2FGAME%2FTux%20Racer%2FEBOOT.PBP", "Tux Racer.pbp"},
            {"EBOOT.PBP", "content://x/tree/primary%3ATux/document/primary%3ATux%2FEBOOT.PBP", "Tux.pbp"},
            {"EBOOT.PBP", "content://x/document/msf%3A12", "EBOOT.PBP"}, {"EBOOT.PBP", "/EBOOT.PBP", "EBOOT.PBP"}, {"Game.pbp", "/PSP/Game.pbp", "Game.pbp"}, {"a.iso", "/PSP/a.iso", "a.iso"}};
        for (String[] n : names) if (!n[2].equals(PspDisc.fileName(n[0], n[1]))) throw new AssertionError(n[1] + " -> " + PspDisc.fileName(n[0], n[1]));
        System.out.println("ok");
    }
}
