package dev.nxnative.android;

import android.content.Context;
import android.database.Cursor;
import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.net.Uri;
import android.os.ParcelFileDescriptor;
import android.provider.DocumentsContract;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.RandomAccessFile;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.Locale;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * The picture of a GameCube, Wii, Wii U or 3DS game for the All consoles page (AllGamesActivity): its box from GameTDB (the database Dolphin itself takes
 * covers from) by the game's ID, else the icon inside the game's own files (a 3DS SMDH, a Wii U iconTex.tga), else none (the page draws the name's letter).
 * <p>
 * The ID comes from the game file's own header, read in place: a disc's first six bytes (ISO, GCM, WBFS, RVZ/WIA, CISO, GCZ), a 3DS NCCH's product code
 * (CCI, CXI, CIA), a Wii U title's meta/meta.xml. Only that ID goes to GameTDB, and only while the page's "Download covers" is on. Pictures are kept in
 * files/covers; a cover GameTDB does not have is asked again a week later. The parsing is pure (no Android) where it can be, for the JVM test.
 */
final class GameArt {
    private GameArt() {}

    static final String PREF = "all_games", DOWNLOAD = "download_covers";
    private static final long RETRY_MS = 7L * 24 * 3600 * 1000;

    /** Random access to a game file, a plain path or a document */
    interface Source extends AutoCloseable {
        /** Up to len bytes at off (fewer at the end of the file) */
        byte[] read(long off, int len) throws IOException;
        @Override void close();
    }

    // ---- IDs (pure) ----

    private static final Pattern ID6 = Pattern.compile("[A-Z0-9]{6}");

    /** A disc's six-character ID at the start of these bytes, else null */
    static String discId(byte[] b, int at) {
        if (b == null || b.length < at + 6) return null;
        String s = new String(b, at, 6, StandardCharsets.US_ASCII);
        return ID6.matcher(s).matches() ? s : null;
    }

    /** Where a GameCube or Wii image of this extension keeps its disc header (the ID's six bytes), or -1 when it must be found another way (WBFS, GCZ) */
    static long discHeaderAt(String ext) {
        switch (ext) {
            case ".iso": case ".gcm": return 0;
            case ".rvz": case ".wia": return 0x58;   // WIA/RVZ header 1 (0x48) then header 2: four u32, then the disc's first 0x80 bytes
            case ".ciso": return 0x8000;   // CISO: a 0x8000 header and block map, then the blocks
            default: return -1;
        }
    }

    /** A 3DS NCCH's product code ("CTR-P-AMKE") at off in these bytes, as GameTDB's four characters ("AMKE"); null when it is not an NCCH */
    static String ncchId(byte[] h) {
        if (h == null || h.length < 0x160 || !"NCCH".equals(new String(h, 0x100, 4, StandardCharsets.US_ASCII))) return null;
        String pc = new String(h, 0x150, 16, StandardCharsets.US_ASCII).replace("\0", "").trim();
        int dash = pc.lastIndexOf('-');
        String id = dash >= 0 ? pc.substring(dash + 1) : pc;
        return id.matches("[A-Z0-9]{4}") ? id : null;
    }

    /** A 3DS NCCH's whole product code ("CTR-P-AMKE"); null when it is not an NCCH */
    static String ncchProduct(byte[] h) {
        if (h == null || h.length < 0x160 || !"NCCH".equals(new String(h, 0x100, 4, StandardCharsets.US_ASCII))) return null;
        String pc = new String(h, 0x150, 16, StandardCharsets.US_ASCII).replace("\0", "").trim();
        return pc.isEmpty() ? null : pc;
    }

    /** What facts() found, by path: the page's tiles and a shortcut read it off the main thread, so the start (on it) does not open the file */
    private static final Map<String, Boolean> GBA_VC = new java.util.concurrent.ConcurrentHashMap<>();

    /** A 3DS GBA Virtual Console title (its product code starts "GBA-"): the 3DS emulator refuses those ("a GBA title"), so the page says so instead of starting it */
    static boolean gbaVirtualConsole(Context c, OtherGames.Game g) {
        if (!OtherGames.N3DS.equals(g.console)) return false;
        Boolean known = GBA_VC.get(g.path);
        if (known != null) return known;
        facts(c, g);   // not looked at yet: its header read now
        return Boolean.TRUE.equals(GBA_VC.get(g.path));
    }

    /** A Wii U meta.xml's ID as GameTDB names it: product code's last four characters and the company code's last two ("ARPE" + "01") */
    static String wiiuId(String metaXml) {
        if (metaXml == null) return null;
        Matcher p = Pattern.compile("<product_code[^>]*>\\s*WUP-[A-Z]-([A-Z0-9]{4})\\s*<").matcher(metaXml);
        Matcher c = Pattern.compile("<company_code[^>]*>\\s*([0-9A-Z]{4})\\s*<").matcher(metaXml);
        if (!p.find()) return null;
        String company = c.find() ? c.group(1).substring(2) : "01";
        return p.group(1) + company;
    }

    /** An ID in a file or folder name ("Mario Party 10 [ABAE01]", "MarioParty10-ABAE01"), else null */
    static String idInName(String name) {
        if (name == null) return null;
        Matcher m = Pattern.compile("(?:^|[\\[\\-_ (])([A-Z][A-Z0-9]{3}[0-9A-Z]{2})(?:[\\])]|$|[ ._])").matcher(name);
        String found = null;
        while (m.find()) found = m.group(1);
        return found;
    }

    /** GameTDB's regions to try for an ID, by its region letter (the fourth character), the most likely first */
    static List<String> regions(String id) {
        LinkedHashSet<String> out = new LinkedHashSet<>();
        char r = id != null && id.length() >= 4 ? id.charAt(3) : 'E';
        switch (r) {
            case 'E': case 'N': out.add("US"); break;
            case 'J': out.add("JA"); break;
            case 'K': case 'Q': case 'T': out.add("KO"); break;
            case 'W': out.add("ZH"); break;
            case 'D': out.add("DE"); break;
            case 'F': out.add("FR"); break;
            case 'I': out.add("IT"); break;
            case 'S': out.add("ES"); break;
            default: break;
        }
        out.add("EN");
        out.add("US");
        out.add("JA");
        return new ArrayList<>(out);
    }

    /** GameTDB's cover of an ID in a region: wii covers PNG, wiiu and 3ds JPEG */
    static String url(String console, String id, String region) {
        if (OtherGames.WIIU.equals(console)) return "https://art.gametdb.com/wiiu/cover/" + region + "/" + id + ".jpg";
        if (OtherGames.N3DS.equals(console)) return "https://art.gametdb.com/3ds/cover/" + region + "/" + id + ".jpg";
        return "https://art.gametdb.com/wii/cover/" + region + "/" + id + ".png";   // GameTDB keeps GameCube covers under wii too
    }

    /** GameCube or Wii by a disc ID's first letter (G, D, P, U: GameCube); null for anything else */
    static String discKind(String id) {
        if (id == null || id.isEmpty()) return null;
        char c = id.charAt(0);
        return c == 'G' || c == 'D' || c == 'P' || c == 'U' ? "GameCube" : c == 'R' || c == 'S' || c == 'H' || c == 'W' || c == 'C' ? "Wii" : null;
    }

    // ---- icons (pure) ----

    /** A 3DS SMDH's large icon (48×48, RGB565 in 8×8 tiles, each in Z order) as ARGB pixels; null when these bytes are not an SMDH */
    static int[] smdhIcon(byte[] s) {
        if (s == null || s.length < 0x24C0 + 48 * 48 * 2 || !"SMDH".equals(new String(s, 0, 4, StandardCharsets.US_ASCII))) return null;
        int[] px = new int[48 * 48];
        int i = 0x24C0;
        for (int ty = 0; ty < 48; ty += 8) {
            for (int tx = 0; tx < 48; tx += 8) {
                for (int k = 0; k < 64; k++) {
                    int x = (k & 1) | ((k >> 1) & 2) | ((k >> 2) & 4);
                    int y = ((k >> 1) & 1) | ((k >> 2) & 2) | ((k >> 3) & 4);
                    int v = (s[i] & 0xFF) | (s[i + 1] & 0xFF) << 8;
                    i += 2;
                    int r = (v >> 11) & 0x1F, g = (v >> 5) & 0x3F, b = v & 0x1F;
                    px[(ty + y) * 48 + tx + x] = 0xFF000000 | (r << 3 | r >> 2) << 16 | (g << 2 | g >> 4) << 8 | (b << 3 | b >> 2);
                }
            }
        }
        return px;
    }

    /** An SMDH's English short title (its second language slot), else null */
    static String smdhTitle(byte[] s) {
        if (s == null || s.length < 0x8 + 2 * 0x200 || !"SMDH".equals(new String(s, 0, 4, StandardCharsets.US_ASCII))) return null;
        String t = new String(s, 0x8 + 0x200, 0x80, StandardCharsets.UTF_16LE);
        int z = t.indexOf('\0');
        t = (z >= 0 ? t.substring(0, z) : t).trim();
        return t.isEmpty() ? null : t;
    }

    /** An uncompressed true-colour TGA (24 or 32 bits, as a Wii U iconTex.tga is) as {width, height, ARGB...}; null for any other kind */
    static int[] tga(byte[] t) {
        if (t == null || t.length < 18 || t[2] != 2) return null;
        int idLen = t[0] & 0xFF, w = (t[12] & 0xFF) | (t[13] & 0xFF) << 8, h = (t[14] & 0xFF) | (t[15] & 0xFF) << 8, bpp = t[16] & 0xFF;
        boolean top = (t[17] & 0x20) != 0;
        int bytes = bpp / 8, at = 18 + idLen + ((t[1] & 0xFF) != 0 ? ((t[5] & 0xFF) | (t[6] & 0xFF) << 8) * ((t[7] & 0xFF) / 8) : 0);
        if ((bpp != 24 && bpp != 32) || w <= 0 || h <= 0 || w > 4096 || h > 4096 || t.length < at + (long) w * h * bytes) return null;
        int[] out = new int[2 + w * h];
        out[0] = w;
        out[1] = h;
        for (int y = 0; y < h; y++) {
            int row = top ? y : h - 1 - y;
            for (int x = 0; x < w; x++) {
                int p = at + (y * w + x) * bytes;
                int b = t[p] & 0xFF, g = t[p + 1] & 0xFF, r = t[p + 2] & 0xFF, a = bytes == 4 ? t[p + 3] & 0xFF : 0xFF;
                out[2 + row * w + x] = a << 24 | r << 16 | g << 8 | b;
            }
        }
        return out;
    }

    static int u32(byte[] b, int o) { return (b[o] & 0xFF) | (b[o + 1] & 0xFF) << 8 | (b[o + 2] & 0xFF) << 16 | (b[o + 3] & 0xFF) << 24; }

    static long u64(byte[] b, int o) { return (u32(b, o) & 0xFFFFFFFFL) | (u32(b, o + 4) & 0xFFFFFFFFL) << 32; }

    private static long align64(long v) { return (v + 63) & ~63L; }

    // ---- what a game file holds ----

    /** What a game's files say about it: its ID for GameTDB, and its own icon and title when it has them */
    static final class Facts {
        String id, title;
        String product;   // a 3DS NCCH's whole product code ("CTR-P-AREE", "GBA-P-DAAX" for a GBA Virtual Console title)
        Bitmap icon;
    }

    static Facts facts(Context c, OtherGames.Game g) {
        Facts f = new Facts();
        if (OtherGames.GBA.equals(g.console) || OtherGames.NDS.equals(g.console)) return f;   // 3DECKER-NX: a Game Boy or DS game's box is found by its file's name (gbaPicture), not an ID in it
        if (OtherGames.NES.equals(g.console) || OtherGames.SNES.equals(g.console)) return f;   // 3DECKER-NX: by its file's name too
        if (OtherGames.SEGA.equals(g.console) || OtherGames.PS1.equals(g.console) || OtherGames.DC.equals(g.console)) return f;
        if (Small.of(g.console) != null) return f;   // 3DECKER-NX: by its file's name too
        if (OtherGames.PSP.equals(g.console)) {   // 3DECKER-NX: its title and picture are in the game itself (PspDisc); nothing is asked for on the network
            PspDisc d = Psp.about(c, g.path);
            if (d != null) { f.title = d.title; f.icon = d.icon == null ? null : BitmapFactory.decodeByteArray(d.icon, 0, d.icon.length); }
            return f;
        }
        if (OtherGames.N64K.equals(g.console)) return f;   // 3DECKER-NX: the Nintendo 64 prototype: its box is found by its file's name too
        try {
            if (OtherGames.WIIU.equals(g.console)) wiiu(c, g, f);
            else {
                String ext = extOf(g);
                try (Source s = open(c, g.path)) {
                    if (s == null) return f;
                    if (OtherGames.GC.equals(g.console)) f.id = disc(s, ext);
                    else n3ds(s, ext, f);
                }
            }
        } catch (IOException | RuntimeException e) {
            // unreadable or of another layout: the page falls back to the name's letter
        }
        if (OtherGames.N3DS.equals(g.console)) GBA_VC.put(g.path, f.product != null && f.product.startsWith("GBA-"));
        if (f.id == null) android.util.Log.i("GameArt", g.console + " " + g.name + ": no ID in its file (" + extOf(g) + ")");
        if (f.id == null) f.id = idInName(g.name);
        if (f.id == null) f.id = idInName(Uri.decode(g.path));   // a folder named for its ID ("MarioParty10-ABAE01")
        return f;
    }

    private static String extOf(OtherGames.Game g) {
        String n = g.path;
        int q = n.lastIndexOf('/');
        String tail = Uri.decode(q >= 0 ? n.substring(q + 1) : n).toLowerCase(Locale.ROOT);
        int dot = tail.lastIndexOf('.');
        return dot >= 0 ? tail.substring(dot) : "";
    }

    private static String disc(Source s, String ext) throws IOException {
        long at = discHeaderAt(ext);
        if (at >= 0) return discId(s.read(at, 6), 0);
        if (ext.equals(".wbfs")) {   // "WBFS", sector count, then the size of a sector as a power of two: the first disc's header is one sector in
            byte[] h = s.read(0, 16);
            if (h.length < 16 || !"WBFS".equals(new String(h, 0, 4, StandardCharsets.US_ASCII))) return null;
            int shift = h[8] & 0xFF;
            return shift >= 9 && shift <= 16 ? discId(s.read(1L << shift, 6), 0) : null;
        }
        if (ext.equals(".gcz")) {   // a 32-byte header, then each block's offset (u64; the top bit: stored as it is) and hash: block 0 holds the disc header
            byte[] h = s.read(0, 48);
            if (h.length < 48 || u32(h, 0) != 0xB10BC001) return null;
            int blocks = u32(h, 28);
            if (blocks <= 0) return null;
            long b0 = u64(h, 32), data = 32 + (long) blocks * 12;
            boolean raw = (b0 & 0x8000000000000000L) != 0;
            b0 &= 0x7FFFFFFFFFFFFFFFL;
            byte[] blk = s.read(data + b0, raw ? 6 : 4096);
            if (raw) return discId(blk, 0);
            java.util.zip.Inflater in = new java.util.zip.Inflater();
            try {
                in.setInput(blk);
                byte[] out = new byte[64];
                in.inflate(out);
                return discId(out, 0);
            } catch (java.util.zip.DataFormatException e) {
                return null;
            } finally {
                in.end();
            }
        }
        return null;
    }

    private static void n3ds(Source s, String ext, Facts f) throws IOException {
        switch (ext) {
            case ".3dsx": {   // the extended header names the SMDH inside the file
                byte[] h = s.read(0, 0x2C);
                if (h.length < 0x2C || !"3DSX".equals(new String(h, 0, 4, StandardCharsets.US_ASCII))) return;
                if (((h[4] & 0xFF) | (h[5] & 0xFF) << 8) <= 0x20) return;
                smdh(s.read(u32(h, 0x20) & 0xFFFFFFFFL, 0x36C0), f);
                return;
            }
            case ".cia": {   // header, certificates, ticket, TMD, then the contents and the meta (its SMDH at 0x400), each 64-byte aligned
                byte[] h = s.read(0, 0x20);
                if (h.length < 0x20) return;
                long content = align64(u32(h, 0) & 0xFFFFFFFFL) + align64(u32(h, 8) & 0xFFFFFFFFL) + align64(u32(h, 0xC) & 0xFFFFFFFFL) + align64(u32(h, 0x10) & 0xFFFFFFFFL);
                byte[] nh = s.read(content, 0x200);
                f.id = ncchId(nh);
                f.product = ncchProduct(nh);
                long meta = u32(h, 0x14) & 0xFFFFFFFFL;
                if (meta >= 0x400 + 0x36C0) smdh(s.read(content + align64(u64(h, 0x18)) + 0x400, 0x36C0), f);
                return;
            }
            case ".3ds": case ".cci": {   // NCSD: the first partition's NCCH
                byte[] h = s.read(0, 0x200);
                if (h.length < 0x200 || !"NCSD".equals(new String(h, 0x100, 4, StandardCharsets.US_ASCII))) return;
                ncch(s, (u32(h, 0x120) & 0xFFFFFFFFL) * 0x200, f);
                return;
            }
            case ".cxi": case ".app":
                ncch(s, 0, f);
                return;
            default:
        }
    }

    /** An NCCH's product code; its ExeFS "icon" when the NCCH is not encrypted (flag NoCrypto) */
    private static void ncch(Source s, long at, Facts f) throws IOException {
        byte[] h = s.read(at, 0x200);
        f.id = ncchId(h);
        f.product = ncchProduct(h);
        if (f.id == null || h.length < 0x1A8 || (h[0x188 + 7] & 0x04) == 0) return;
        long exefs = at + (u32(h, 0x1A0) & 0xFFFFFFFFL) * 0x200;
        byte[] eh = s.read(exefs, 0xA0);
        for (int i = 0; i + 16 <= eh.length && i < 0xA0; i += 16) {
            String name = new String(eh, i, 8, StandardCharsets.US_ASCII).replace("\0", "");
            if (name.equals("icon")) { smdh(s.read(exefs + 0x200 + (u32(eh, i + 8) & 0xFFFFFFFFL), 0x36C0), f); return; }
        }
    }

    private static void smdh(byte[] b, Facts f) {
        int[] px = smdhIcon(b);
        if (px != null) f.icon = Bitmap.createBitmap(px, 48, 48, Bitmap.Config.ARGB_8888);
        String t = smdhTitle(b);
        if (t != null) f.title = t;
    }

    /** A Wii U title's folder (Cemu's list names it): meta/meta.xml for the ID, meta/iconTex.tga for the icon */
    private static void wiiu(Context c, OtherGames.Game g, Facts f) throws IOException {
        if (".wuhb".equals(extOf(g))) {   // a homebrew bundle: its icon and name are files inside it
            Uri doc = g.path.startsWith("content://") ? document(g.path) : null;
            try (Source src = open(c, doc != null ? doc.toString() : g.path)) { if (src != null) wuhb(src, f); }
            return;
        }
        if (!g.path.startsWith("content://")) {
            File meta = new File(g.path, "meta");
            f.id = wiiuId(text(readAll(new File(meta, "meta.xml"), 64 * 1024)));
            icon(readAll(new File(meta, "iconTex.tga"), 1 << 20), f);
            return;
        }
        Uri doc = document(g.path);
        if (doc == null) return;
        String meta = child(c, doc, "meta");
        if (meta == null) return;
        Uri metaDir = DocumentsContract.buildDocumentUriUsingTree(doc, meta);
        String xml = child(c, metaDir, "meta.xml"), tga = child(c, metaDir, "iconTex.tga");
        if (xml != null) f.id = wiiuId(text(readAll(c, DocumentsContract.buildDocumentUriUsingTree(doc, xml), 64 * 1024)));
        if (tga != null) icon(readAll(c, DocumentsContract.buildDocumentUriUsingTree(doc, tga), 1 << 20), f);
    }

    /** The big-endian number of n bytes at o */
    static long be(byte[] b, int o, int n) { long v = 0; for (int i = 0; i < n; i++) v = v << 8 | (b[o + i] & 0xFF); return v; }

    /**
     * A file in a WUHB's file table (Wii U homebrew bundles, wut's RomFS: 32-byte entries of parent, sibling, data offset and size as u64, hash sibling, name
     * length, then the name, padded to 4): {data offset, size} relative to the data area, or null when it has no file of that name
     */
    static long[] wuhbFile(byte[] table, String name) {
        int o = 0;
        while (o + 32 <= table.length) {
            int len = (int) be(table, o + 28, 4);
            if (len < 0 || o + 32 + len > table.length) return null;
            if (new String(table, o + 32, len, StandardCharsets.UTF_8).equalsIgnoreCase(name)) return new long[] {be(table, o + 8, 8), be(table, o + 16, 8)};
            o += 32 + ((len + 3) & ~3);
        }
        return null;
    }

    /** meta.ini's longname (else shortname) */
    static String iniName(String ini) {
        if (ini == null) return null;
        String shortName = null;
        for (String line : ini.split("\n")) {
            int eq = line.indexOf('=');
            if (eq < 0) continue;
            String k = line.substring(0, eq).trim().toLowerCase(Locale.ROOT), v = line.substring(eq + 1).trim();
            if (v.isEmpty()) continue;
            if (k.equals("longname")) return v;
            if (k.equals("shortname")) shortName = v;
        }
        return shortName;
    }

    private static void wuhb(Source src, Facts f) throws IOException {
        byte[] h = src.read(0, 0x50);
        if (h.length < 0x50 || h[0] != 'W' || h[1] != 'U' || h[2] != 'H' || h[3] != 'B') return;
        long metaAt = be(h, 0x38, 8), metaSize = be(h, 0x40, 8), dataAt = be(h, 0x48, 8);
        if (metaSize <= 0 || metaSize > 1 << 20) return;
        byte[] table = src.read(metaAt, (int) metaSize);
        long[] ini = wuhbFile(table, "meta.ini");
        if (ini != null && ini[1] < 64 * 1024) f.title = iniName(text(src.read(dataAt + ini[0], (int) ini[1])));
        long[] tga = wuhbFile(table, "iconTex.tga.gz");
        boolean gz = tga != null;
        if (tga == null) tga = wuhbFile(table, "iconTex.tga");
        if (tga == null || tga[1] > 1 << 20) return;
        byte[] b = src.read(dataAt + tga[0], (int) tga[1]);
        if (gz) try (InputStream in = new java.util.zip.GZIPInputStream(new java.io.ByteArrayInputStream(b))) { b = all(in, 1 << 20); }
        icon(b, f);
    }

    /**
     * A document in a tree, its ID taken whole: Cemu's list writes the ID after /document/ with its slashes as they are ("primary%3ADownload/Juegos-WiiU/Game"),
     * which Uri's own reading cuts at the first slash
     */
    static Uri document(String path) {
        int t = path.indexOf("/tree/"), d = path.indexOf("/document/");
        if (t < 0 || d < t) return null;
        Uri u = Uri.parse(path);
        String tree = Uri.decode(path.substring(t + 6, d)), doc = Uri.decode(path.substring(d + 10));
        return DocumentsContract.buildDocumentUriUsingTree(DocumentsContract.buildTreeDocumentUri(u.getAuthority(), tree), doc);
    }

    private static void icon(byte[] b, Facts f) {
        int[] t = tga(b);
        if (t != null) f.icon = Bitmap.createBitmap(t, 2, t[0], t[0], t[1], Bitmap.Config.ARGB_8888);
    }

    /** A child's document ID by its name (case ignored), in a document tree's folder; null when it has none */
    private static String child(Context c, Uri dir, String name) {
        String parent = DocumentsContract.getDocumentId(dir);
        Uri kids = DocumentsContract.buildChildDocumentsUriUsingTree(dir, parent);
        try (Cursor q = c.getContentResolver().query(kids, new String[] {DocumentsContract.Document.COLUMN_DOCUMENT_ID, DocumentsContract.Document.COLUMN_DISPLAY_NAME}, null, null, null)) {
            while (q != null && q.moveToNext()) if (name.equalsIgnoreCase(q.getString(1))) return q.getString(0);
        } catch (RuntimeException e) { /* not granted or gone */ }
        return null;
    }

    private static String text(byte[] b) { return b == null ? null : new String(b, StandardCharsets.UTF_8); }

    private static byte[] readAll(File f, int max) {
        if (!f.isFile() || f.length() > max) return null;
        try (InputStream in = new FileInputStream(f)) { return all(in, max); } catch (IOException e) { return null; }
    }

    private static byte[] readAll(Context c, Uri u, int max) {
        try (InputStream in = c.getContentResolver().openInputStream(u)) { return in == null ? null : all(in, max); } catch (IOException | RuntimeException e) { return null; }
    }

    private static byte[] all(InputStream in, int max) throws IOException {
        ByteArrayOutputStream o = new ByteArrayOutputStream();
        byte[] buf = new byte[16384];
        for (int n; (n = in.read(buf)) > 0; ) { o.write(buf, 0, n); if (o.size() > max) return null; }
        return o.toByteArray();
    }

    /** A game file opened for reading at any offset; null when it cannot be opened */
    static Source open(Context c, String path) {
        try {
            if (path.startsWith("content://")) {
                ParcelFileDescriptor pfd = c.getContentResolver().openFileDescriptor(Uri.parse(path), "r");
                if (pfd == null) return null;
                FileInputStream in = new FileInputStream(pfd.getFileDescriptor());
                FileChannel ch = in.getChannel();
                return new Source() {
                    @Override public byte[] read(long off, int len) throws IOException { return readAt(ch, off, len); }
                    @Override public void close() { try { in.close(); pfd.close(); } catch (IOException ignored) { } }
                };
            }
            RandomAccessFile f = new RandomAccessFile(path, "r");
            FileChannel ch = f.getChannel();
            return new Source() {
                @Override public byte[] read(long off, int len) throws IOException { return readAt(ch, off, len); }
                @Override public void close() { try { f.close(); } catch (IOException ignored) { } }
            };
        } catch (IOException | RuntimeException e) {
            android.util.Log.w("GameArt", "cannot open " + (path.length() > 120 ? path.substring(0, 120) + "…" : path) + ": " + e);
            return null;
        }
    }

    private static byte[] readAt(FileChannel ch, long off, int len) throws IOException {
        if (off < 0 || len <= 0) return new byte[0];
        ByteBuffer b = ByteBuffer.allocate(len);
        while (b.hasRemaining()) { int n = ch.read(b, off + b.position()); if (n <= 0) break; }
        byte[] out = new byte[b.position()];
        b.flip();
        b.get(out);
        return out;
    }

    // ---- the picture ----

    static boolean downloads(Context c) { return c.getSharedPreferences(PREF, Context.MODE_PRIVATE).getBoolean(DOWNLOAD, true); }

    static void downloads(Context c, boolean on) { c.getSharedPreferences(PREF, Context.MODE_PRIVATE).edit().putBoolean(DOWNLOAD, on).apply(); }

    /** A downloaded file kept whole or not at all: written beside it, then renamed over it (the app closed half way left half a picture, shown cut short from
     *  then on). Two threads may keep the same cover, so each writes its own file */
    static boolean keep(File f, byte[] b) {
        File part = new File(f.getPath() + "." + Thread.currentThread().getId() + ".part");
        try {
            try (FileOutputStream o = new FileOutputStream(part)) { o.write(b); }
            java.nio.file.Files.move(part.toPath(), f.toPath(), java.nio.file.StandardCopyOption.REPLACE_EXISTING, java.nio.file.StandardCopyOption.ATOMIC_MOVE);
            return true;
        } catch (IOException | RuntimeException e) {
            part.delete();
            return false;
        }
    }

    private static File dir(Context c) { File d = new File(c.getFilesDir(), "covers"); d.mkdirs(); return d; }

    /**
     * The game's picture: GameTDB's box (kept), else its own icon, else null. Network and files: never on the main thread. 3DECKER-NX: decoded no larger
     * than maxPx on its short side needs (sampled(): All consoles' tile, not the box's full size)
     */
    static Bitmap picture(Context c, OtherGames.Game g, Facts f, int maxPx) {
        File own = OwnCover.file(c.getFilesDir(), ShortcutKeys.otherKey(g.console, g.path));   // 3DECKER-NX: the cover the player chose (issue #123) before any other
        if (own != null && own.isFile()) { Bitmap b = sampled(own, null, maxPx); if (b != null) return b; }
        if (OtherGames.GBA.equals(g.console) || OtherGames.NDS.equals(g.console) || OtherGames.N64K.equals(g.console)
                || OtherGames.NES.equals(g.console) || OtherGames.SNES.equals(g.console) || OtherGames.SEGA.equals(g.console) || OtherGames.PS1.equals(g.console) || OtherGames.DC.equals(g.console)) return gbaPicture(c, g, maxPx);
        if (Small.of(g.console) != null) return gbaPicture(c, g, maxPx);
        if (f.id != null) {
            String key = g.console + "-" + f.id;
            File have = new File(dir(c), key + ".img"), none = new File(dir(c), key + ".none");
            if (have.isFile()) { Bitmap b = sampled(have, null, maxPx); if (b != null) return b; }
            boolean recent = none.isFile() && System.currentTimeMillis() - none.lastModified() < RETRY_MS;
            if (!recent && downloads(c)) {
                byte[] img = fetch(g.console, f.id);
                if (img != null) {
                    keep(have, img);
                    none.delete();
                    Bitmap b = sampled(null, img, maxPx);
                    if (b != null) return b;
                } else if (online) {
                    try { new FileOutputStream(none).close(); } catch (IOException ignored) { }
                }
            }
        }
        return f.icon;
    }

    /**
     * 3DECKER-NX: a Game Boy, Game Boy Color, Game Boy Advance, Nintendo DS or Nintendo 64 game's box from the libretro-thumbnails collection (GitHub), found
     * by the game file's own name (No-Intro names, as those sets are named), kept in files/covers like GameTDB's; a miss is asked again after a week. Only the
     * file's name is sent
     */
    static String gbaCoverUrl(String sub, String file) {
        if (sub == null || file == null) return null;
        String n = file;
        int dot = n.lastIndexOf('.');
        if (dot > 0) n = n.substring(0, dot);
        return boxUrl(boxSystem(sub), n);
    }

    /** The collection's repository for a sub (GB, GBC, GBA, NDS, N64, NES, SNES, GEN, SMS, GG, SCD, 32X, PS1, DC) */
    static String boxSystem(String sub) {
        return "GBA".equals(sub) ? "Nintendo_-_Game_Boy_Advance" : "GBC".equals(sub) ? "Nintendo_-_Game_Boy_Color" : "NDS".equals(sub) ? "Nintendo_-_Nintendo_DS"
                : "N64".equals(sub) ? "Nintendo_-_Nintendo_64" : "NES".equals(sub) ? "Nintendo_-_Nintendo_Entertainment_System"
                : "SNES".equals(sub) ? "Nintendo_-_Super_Nintendo_Entertainment_System"
                : "GEN".equals(sub) ? "Sega_-_Mega_Drive_-_Genesis" : "SMS".equals(sub) ? "Sega_-_Master_System_-_Mark_III" : "GG".equals(sub) ? "Sega_-_Game_Gear"
                : "SCD".equals(sub) ? "Sega_-_Mega-CD_-_Sega_CD" : "32X".equals(sub) ? "Sega_-_32X" : "PS1".equals(sub) ? "Sony_-_PlayStation" : "PS2".equals(sub) ? "Sony_-_PlayStation_2" : "X360".equals(sub) ? "Microsoft_-_Xbox_360" : "SAT".equals(sub) ? "Sega_-_Saturn"
                : "WS".equals(sub) ? "Bandai_-_WonderSwan" : "WSC".equals(sub) ? "Bandai_-_WonderSwan_Color"
                : "NGP".equals(sub) ? "SNK_-_Neo_Geo_Pocket" : "NGC".equals(sub) ? "SNK_-_Neo_Geo_Pocket_Color"
                : "LYNX".equals(sub) ? "Atari_-_Lynx"
                : "PCE".equals(sub) ? "NEC_-_PC_Engine_-_TurboGrafx_16"
                : "DC".equals(sub) ? "Sega_-_Dreamcast" : "Nintendo_-_Game_Boy";
    }

    /** A box's address by its name in the collection (without ".png") */
    static String boxUrl(String system, String name) {
        String n = name.replaceAll("[&*/:`<>?\\\\|\"]", "_");   // the collection's own rule for characters a file name cannot hold
        if (n.trim().isEmpty()) return null;
        return "https://raw.githubusercontent.com/libretro-thumbnails/" + system + "/master/Named_Boxarts/" + Uri.encode(n) + ".png";
    }

    /**
     * The box by the file's exact name; else, 3DECKER-NX 1.7.0, by the collection's list of names (CoverMatch: "Paper Mario 64.z64" finds "Paper Mario (USA)"),
     * then by the title in the game's own header; a Game Boy or Game Boy Color game is looked for in the other's list too
     */
    private static Bitmap gbaPicture(Context c, OtherGames.Game g, int maxPx) {
        String url = gbaCoverUrl(g.sub, g.file);
        if (url == null) return null;
        Bitmap b = box(c, url, maxPx);
        if (b != null) return b;
        List<String> systems = new ArrayList<>();
        systems.add(boxSystem(g.sub));
        if ("GB".equals(g.sub)) systems.add(boxSystem("GBC"));
        else if ("GBC".equals(g.sub)) systems.add(boxSystem("GB"));
        else if ("WS".equals(g.sub)) systems.add(boxSystem("WSC"));   // 3DECKER-NX: the same for a small console's two models
        else if ("WSC".equals(g.sub)) systems.add(boxSystem("WS"));
        else if ("NGP".equals(g.sub)) systems.add(boxSystem("NGC"));
        else if ("NGC".equals(g.sub)) systems.add(boxSystem("NGP"));
        String[] header = null;
        for (String system : systems) {
            CoverMatch.Index ix = boxNames(c, system);
            if (ix == null) continue;
            String name = CoverMatch.best(ix, g.file, g.sub);
            if (name == null) {
                if (header == null) header = headerTitle(c, g);
                if (header[0] != null) name = CoverMatch.byTitle(ix, header[0], header[1] != null);
            }
            if (name == null) continue;
            String u = boxUrl(system, name);
            if (u == null || u.equals(url)) continue;
            android.util.Log.i("GameArt", g.sub + " " + g.file + ": box " + name);
            return box(c, u, maxPx);
        }
        return null;
    }

    /** A box kept in files/covers, else downloaded (with Download covers on); a miss (or a reply that is not a picture) is asked again after a week */
    private static Bitmap box(Context c, String url, int maxPx) {
        String key = "gba-" + Integer.toHexString(url.hashCode());
        File have = new File(dir(c), key + ".img"), none = new File(dir(c), key + ".none");
        if (have.isFile()) { Bitmap b = sampled(have, null, maxPx); if (b != null) return b; have.delete(); }
        if (!downloads(c) || none.isFile() && System.currentTimeMillis() - none.lastModified() < RETRY_MS) return null;
        HttpURLConnection h = null;
        try {
            h = (HttpURLConnection) new URL(url).openConnection();
            h.setConnectTimeout(8000);
            h.setReadTimeout(10000);
            h.setRequestProperty("User-Agent", "3decker-NX");
            if (h.getResponseCode() != 200) { new FileOutputStream(none).close(); return null; }
            byte[] img;
            try (InputStream in = h.getInputStream()) { img = all(in, 4 << 20); }
            if (img == null || img.length == 0) return null;
            Bitmap b = sampled(null, img, maxPx);
            if (b == null) { new FileOutputStream(none).close(); return null; }   // a link's text, not a picture
            keep(have, img);
            return b;
        } catch (IOException | RuntimeException e) {
            return null;   // offline: tried again next time
        } finally {
            if (h != null) h.disconnect();
        }
    }

    /** The title in the game file's own header and, when it fills its field (maybe cut short), a second non-null; {null, null} for a .zip or none */
    private static String[] headerTitle(Context c, OtherGames.Game g) {
        String[] out = new String[2];
        if (g.path == null || g.path.toLowerCase(Locale.ROOT).endsWith(".zip") || g.file != null && g.file.toLowerCase(Locale.ROOT).endsWith(".zip")) return out;
        try (Source s = open(c, g.path)) {
            if (s == null) return out;
            String t = CoverMatch.headerTitle(g.sub, s.read(0, CoverMatch.HEADER));
            out[0] = t;
            if (CoverMatch.cut(g.sub, t)) out[1] = "cut";
        } catch (IOException | RuntimeException e) {
            // unreadable: the file's name only
        }
        return out;
    }

    private static final long NAMES_RETRY_MS = 3600L * 1000;
    private static final Map<String, CoverMatch.Index> NAMES = new HashMap<>();
    private static final Set<String> NAMES_ASKED = new HashSet<>();

    /**
     * 3DECKER-NX 1.7.0: the collection's box names for a system, from GitHub's git trees API (two public requests: master's tree, then its Named_Boxarts
     * folder; nothing about the player is sent), kept in files/covers/names-&lt;system&gt;.txt and asked again at most once a week. Offline, refused (GitHub's
     * hourly limit) or cut short: the kept list stays, or none (the tile keeps its letter) and it is asked again an hour later. Never on the main thread
     */
    private static synchronized CoverMatch.Index boxNames(Context c, String system) {
        File f = new File(dir(c), "names-" + system + ".txt"), fail = new File(dir(c), "names-" + system + ".fail");
        long now = System.currentTimeMillis();
        CoverMatch.Index ix = NAMES.get(system);
        boolean fresh = f.isFile() && now - f.lastModified() < RETRY_MS;
        boolean waiting = fail.isFile() && now - fail.lastModified() < NAMES_RETRY_MS;
        if (!fresh && !waiting && downloads(c) && NAMES_ASKED.add(system)) {
            List<String> got = null;
            try {
                String root = github("https://api.github.com/repos/libretro-thumbnails/" + system + "/git/trees/master");
                String sha = CoverMatch.treeSha(root, "Named_Boxarts");
                String tree = sha == null ? null : github("https://api.github.com/repos/libretro-thumbnails/" + system + "/git/trees/" + sha);
                if (tree != null && !CoverMatch.truncated(tree)) got = CoverMatch.treePngs(tree);
                if (got == null || got.isEmpty()) { got = null; new FileOutputStream(fail).close(); }
            } catch (IOException | RuntimeException e) {
                got = null;   // offline: asked again when the app starts next
            }
            if (got != null) {
                if (keep(f, String.join("\n", got).getBytes(StandardCharsets.UTF_8))) fail.delete();
                ix = new CoverMatch.Index(got);
                NAMES.put(system, ix);
                android.util.Log.i("GameArt", system + ": " + got.size() + " box names");
            }
        }
        if (ix == null && f.isFile()) {
            byte[] b = readAll(f, 8 << 20);
            if (b != null) {
                List<String> list = new ArrayList<>();
                for (String line : new String(b, StandardCharsets.UTF_8).split("\n")) if (!line.isEmpty()) list.add(line);
                ix = new CoverMatch.Index(list);
                NAMES.put(system, ix);
            }
        }
        return ix;
    }

    /** A GitHub API answer's text; null when it is refused (403 over the hourly limit, 404); IOException offline */
    private static String github(String url) throws IOException {
        HttpURLConnection h = (HttpURLConnection) new URL(url).openConnection();
        try {
            h.setConnectTimeout(8000);
            h.setReadTimeout(20000);
            h.setRequestProperty("User-Agent", "3decker-NX");
            h.setRequestProperty("Accept", "application/vnd.github+json");
            if (h.getResponseCode() != 200) return null;
            try (InputStream in = h.getInputStream()) { byte[] b = all(in, 16 << 20); return b == null ? null : new String(b, StandardCharsets.UTF_8); }
        } finally {
            h.disconnect();
        }
    }

    /**
     * A Switch 2 game's icon kept in files/covers by an earlier version (which fetched it from an online icon service); null when there is none. 3DECKER-NX:
     * nothing is downloaded any more (that service is no longer used): a game without one shows its own icon or its first letter
     */
    static Bitmap switchIcon(Context c, String titleId, int maxPx) {
        if (titleId == null || !titleId.matches("[0-9A-F]{16}")) return null;
        File have = new File(dir(c), "switch-" + titleId + ".img");
        if (!have.isFile()) return null;
        return sampled(have, null, maxPx);
    }

    /** 3DECKER-NX: a picture (a file, else bytes) decoded with the largest inSampleSize that keeps its short side at least maxPx (dev.peanuts.ui.IconSize) */
    static Bitmap sampled(File f, byte[] b, int maxPx) {
        BitmapFactory.Options o = new BitmapFactory.Options();
        o.inJustDecodeBounds = true;
        if (f != null) BitmapFactory.decodeFile(f.getPath(), o); else BitmapFactory.decodeByteArray(b, 0, b.length, o);
        BitmapFactory.Options d = new BitmapFactory.Options();
        d.inSampleSize = dev.peanuts.ui.IconSize.sample(o.outWidth, o.outHeight, maxPx);
        return f != null ? BitmapFactory.decodeFile(f.getPath(), d) : BitmapFactory.decodeByteArray(b, 0, b.length, d);
    }

    /** 3DECKER-NX: a picture the player picked, kept as the game's cover (OwnCover) no larger than a cover needs; IOException when it is not one. Off the main thread */
    static void keepOwn(Context c, String key, InputStream in) throws IOException {
        File f = OwnCover.file(c.getFilesDir(), key);
        if (f == null) throw new IOException("no game");
        Bitmap b = sampled(null, OwnCover.read(in), OwnCover.PX);
        if (b == null) throw new IOException("not a picture");
        ByteArrayOutputStream out = new ByteArrayOutputStream();
        if (!b.compress(b.hasAlpha() ? Bitmap.CompressFormat.PNG : Bitmap.CompressFormat.JPEG, 92, out)) throw new IOException("the picture could not be made");
        f.getParentFile().mkdirs();
        if (!keep(f, out.toByteArray())) throw new IOException("the picture could not be kept");
    }

    /** Whether the last fetch reached GameTDB: a miss is remembered only then, never for a phone that is offline */
    private static volatile boolean online;

    private static byte[] fetch(String console, String id) {
        online = false;
        for (String r : regions(id)) {
            HttpURLConnection h = null;
            try {
                h = (HttpURLConnection) new URL(url(console, id, r)).openConnection();
                h.setConnectTimeout(8000);
                h.setReadTimeout(10000);
                h.setRequestProperty("User-Agent", "3decker-NX");
                int code = h.getResponseCode();
                online = true;
                if (code != 200) continue;
                try (InputStream in = h.getInputStream()) { byte[] b = all(in, 4 << 20); if (b != null && b.length > 0) return b; }
            } catch (IOException | RuntimeException e) {
                return null;   // offline or refused: tried again next time
            } finally {
                if (h != null) h.disconnect();
            }
        }
        return null;
    }
}
