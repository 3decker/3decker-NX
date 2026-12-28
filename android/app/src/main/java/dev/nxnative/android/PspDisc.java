package dev.nxnative.android;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import java.util.zip.DataFormatException;
import java.util.zip.Inflater;

/**
 * 3DECKER-NX: what a PSP game's file says of itself: its code, title and picture, from PARAM.SFO and ICON0.PNG in an .iso, a .cso or a .pbp. A .chd is packed in ways
 * only the core reads: its game goes by its file's name. Pure, for the JVM test (dm/tools/tests/test_android_psp.py).
 */
final class PspDisc {
    /** Up to len bytes at off (fewer at the end of the file) */
    interface Reader { byte[] read(long off, int len) throws IOException; }

    private static final int SECTOR = 2048, MAX_SFO = 1 << 16, MAX_ICON = 1 << 20, MAX_DIR = 1 << 18;

    String id, title, category;   // "ULUS10000", the title on one line, "UG" (a disc), "MG", "EG" (from a memory stick), "ME" (a PlayStation game)
    byte[] icon;                  // a PNG, usually 144 x 80; null when there is none

    /** A PlayStation game packed for the PSP: that console's emulator plays it, not this one */
    boolean ps1() { return "ME".equals(category); }

    /** The name a game's file goes by: EBOOT.PBP says nothing, so the name of its folder with .pbp (path: a file's, or a document's URI with its slashes as %2F) */
    static String fileName(String name, String path) {
        if (!"EBOOT.PBP".equalsIgnoreCase(name) || path == null) return name;
        String p;
        try { p = path.startsWith("content://") ? java.net.URLDecoder.decode(path.substring(path.lastIndexOf('/') + 1).replace("+", "%2B"), "UTF-8") : path; }
        catch (java.io.UnsupportedEncodingException | IllegalArgumentException e) { return name; }
        int end = p.lastIndexOf('/');
        if (end < 0) return name;
        String dir = p.substring(Math.max(p.lastIndexOf('/', end - 1), p.lastIndexOf(':', end - 1)) + 1, end);
        return dir.trim().isEmpty() ? name : dir + ".pbp";
    }

    /** Null when the file is not one of the three formats or holds no PSP game */
    static PspDisc of(Reader r) throws IOException {
        byte[] h = r.read(0, 0x28);
        if (h.length < 0x28) return null;
        if (h[0] == 0 && h[1] == 'P' && h[2] == 'B' && h[3] == 'P') {   // eight offsets: PARAM.SFO, ICON0.PNG, ICON1.PMF…, each up to the next
            long sfo = u32(h, 8), icon = u32(h, 12), end = u32(h, 16);
            if (sfo < 0x28 || icon < sfo || icon - sfo > MAX_SFO) return null;
            return sfo(exact(r, sfo, icon - sfo), end > icon && end - icon <= MAX_ICON ? exact(r, icon, end - icon) : null);
        }
        if (h[0] == 'C' && h[1] == 'I' && h[2] == 'S' && h[3] == 'O') {
            Cso c = Cso.of(r, h);
            return c == null ? null : iso(c);
        }
        return iso(r);
    }

    // ---- ISO 9660 ----

    private static PspDisc iso(Reader r) throws IOException {
        byte[] v = r.read(16L * SECTOR, SECTOR);
        if (v.length < SECTOR || v[0] != 1 || !"CD001".equals(new String(v, 1, 5, StandardCharsets.US_ASCII))) return null;
        long[] game = find(r, u32(v, 156 + 2), u32(v, 156 + 10), "PSP_GAME", true);
        if (game == null) return null;
        long[] sfo = find(r, game[0], game[1], "PARAM.SFO", false), icon = find(r, game[0], game[1], "ICON0.PNG", false);
        if (sfo == null || sfo[1] > MAX_SFO) return null;
        return sfo(exact(r, sfo[0] * SECTOR, sfo[1]), icon == null || icon[1] > MAX_ICON ? null : exact(r, icon[0] * SECTOR, icon[1]));
    }

    /** {first sector, bytes} of a name in the folder at that sector */
    private static long[] find(Reader r, long sector, long size, String name, boolean folder) throws IOException {
        byte[] d = r.read(sector * SECTOR, (int) Math.min(size, MAX_DIR));
        for (int at = 0; at + 33 < d.length; ) {
            int len = d[at] & 0xFF;
            if (len == 0) { at = (at / SECTOR + 1) * SECTOR; continue; }   // an entry does not cross a sector's end
            int n = d[at + 32] & 0xFF;
            if (len < 34 || at + 33 + n > d.length) return null;
            String s = new String(d, at + 33, n, StandardCharsets.US_ASCII);
            int version = s.indexOf(';');
            if (version >= 0) s = s.substring(0, version);
            if (s.equalsIgnoreCase(name) && ((d[at + 25] & 2) != 0) == folder) return new long[] {u32(d, at + 2), u32(d, at + 10)};
            at += len;
        }
        return null;
    }

    // ---- CSO ----

    /** The image inside a .cso of version 0 or 1: blocks packed with deflate, found by a table of their places */
    private static final class Cso implements Reader {
        final Reader r;
        final long total;
        final int block, align;
        private long kept = -1;
        private byte[] last;

        private Cso(Reader r, long total, int block, int align) { this.r = r; this.total = total; this.block = block; this.align = align; }

        static Cso of(Reader r, byte[] h) {
            long total = u32(h, 8) | u32(h, 12) << 32, block = u32(h, 16);
            if (h[20] > 1 || h[20] < 0 || total <= 0 || block < SECTOR || block > 1 << 20 || Long.bitCount(block) != 1 || h[21] < 0 || h[21] > 16) return null;
            return new Cso(r, total, (int) block, h[21]);
        }

        private byte[] block(long n) throws IOException {
            if (n == kept) return last;
            byte[] at = exact(r, 0x18 + n * 4, 8);
            long a = u32(at, 0), b = u32(at, 4), from = (a & 0x7FFFFFFFL) << align, to = (b & 0x7FFFFFFFL) << align;
            byte[] out = new byte[(int) Math.min(block, total - n * block)];
            if ((a & 0x80000000L) != 0) out = exact(r, from, out.length);
            else {
                if (to <= from || to - from > 2L * block + (1L << align)) throw new IOException("a broken table");
                Inflater z = new Inflater(true);
                try {
                    z.setInput(exact(r, from, to - from));
                    for (int got = 0, k; got < out.length; got += k) if ((k = z.inflate(out, got, out.length - got)) == 0) throw new IOException("a short block");
                } catch (DataFormatException e) {
                    throw new IOException("a broken block", e);
                } finally {
                    z.end();
                }
            }
            kept = n;
            return last = out;
        }

        @Override public byte[] read(long off, int len) throws IOException {
            if (off < 0 || off >= total) return new byte[0];
            byte[] out = new byte[(int) Math.min(len, total - off)];
            for (int got = 0; got < out.length; ) {
                long at = off + got;
                byte[] b = block(at / block);
                int in = (int) (at % block), n = Math.min(out.length - got, b.length - in);
                System.arraycopy(b, in, out, got, n);
                got += n;
            }
            return out;
        }
    }

    // ---- PARAM.SFO ----

    private static PspDisc sfo(byte[] b, byte[] icon) {
        if (b.length < 20 || b[0] != 0 || b[1] != 'P' || b[2] != 'S' || b[3] != 'F') return null;
        PspDisc d = new PspDisc();
        long keys = u32(b, 8), data = u32(b, 12), count = u32(b, 16);
        for (int i = 0; i < Math.min(count, 256); i++) {
            int at = 20 + i * 16;
            if (at + 16 > b.length) break;
            String key = text(b, keys + u16(b, at), 64), value = (b[at + 3] & 0xFF) == 2 ? text(b, data + u32(b, at + 12), (int) Math.min(u32(b, at + 4), 512)) : null;
            if (value == null || value.isEmpty()) continue;
            if (key.equals("DISC_ID")) d.id = value;
            else if (key.equals("CATEGORY")) d.category = value;
            else if (key.equals("TITLE")) d.title = value;
        }
        if (d.category == null && d.title == null) return null;
        if (icon != null && icon.length > 8 && (icon[0] & 0xFF) == 0x89 && icon[1] == 'P' && icon[2] == 'N' && icon[3] == 'G') d.icon = icon;
        return d;
    }

    /** Up to the zero that ends it; line breaks as spaces */
    private static String text(byte[] b, long at, int max) {
        if (at < 0 || at >= b.length) return "";
        int from = (int) at, to = from;
        while (to < b.length && to - from < max && b[to] != 0) to++;
        return new String(b, from, to - from, StandardCharsets.UTF_8).replaceAll("\\s+", " ").trim();
    }

    private static byte[] exact(Reader r, long off, long len) throws IOException {
        byte[] b = r.read(off, (int) len);
        if (b.length < len) throw new IOException("the file ends early");
        return b.length == len ? b : Arrays.copyOf(b, (int) len);
    }

    private static int u16(byte[] b, int o) { return b[o] & 0xFF | (b[o + 1] & 0xFF) << 8; }

    private static long u32(byte[] b, int o) { return (u16(b, o) | (long) u16(b, o + 2) << 16) & 0xFFFFFFFFL; }
}
