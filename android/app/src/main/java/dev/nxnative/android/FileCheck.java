package dev.nxnative.android;

import java.io.IOException;
import java.io.InputStream;
import java.io.RandomAccessFile;
import java.util.Locale;

/**
 * 3DECKER-NX: whether a game file arrived whole. A copy in text mode (an FTP client's ASCII or Auto mode, some transfer apps) writes a 0x0D before every
 * 0x0A byte: the file's header and data no longer read. In a game's own data about one 0x0A byte in 256 is not after a 0x0D; in such a copy none is.
 * Also the header each format starts with, a 3DS .cia with a part still encrypted (Azahar refuses to install it: "Blocked unauthorized encrypted CIA
 * installation"; a player's Super Mario 3D Land, its manual encrypted, 2026-12-19), and Nintendo DS files, which no console here runs.
 * And a .nup whose copy was cut: it keeps its size and its list of files, and the ones it did not get are zeros (Nup.blank); the game starts and then stops.
 * Pure Java (no Android): reads at most three 1 MB pieces. (Read a phone's file with adb exec-out, never adb shell: its terminal adds the 0x0D itself.)
 */
public final class FileCheck {
    private FileCheck() {}

    public static final int OK = 0, TEXT_MODE = 1, BAD_HEADER = 2, UNREADABLE = 3, ENCRYPTED_CIA = 4, DS_GAME = 5, BLANK = 6;

    private static final int PIECE = 1 << 20;

    /** What is wrong with a file, as OK, TEXT_MODE, BAD_HEADER or UNREADABLE; OK too for a format it knows no header of */
    public static int check(java.io.File f) {
        try (RandomAccessFile r = new RandomAccessFile(f, "r")) {
            long len = r.length();
            if (len < 0x400) return UNREADABLE;
            byte[] head = new byte[0x400];
            r.readFully(head);
            int lf = 0, crlf = 0;
            long[] at = {0, len / 2, Math.max(0, len - PIECE - 4096)};
            byte[] buf = new byte[PIECE];
            for (long p : at) {
                r.seek(p);
                int n = r.read(buf, 0, (int) Math.min(PIECE, len - p));
                for (int i = 1; i < n; i++) if (buf[i] == 0x0A) { lf++; if (buf[i - 1] == 0x0D) crlf++; }
            }
            int v = verdict(head, ext(f.getName()), lf, crlf);
            if (v == OK && "nup".equals(ext(f.getName())) && blankNup(f)) return BLANK;
            if (v == OK && "cia".equals(ext(f.getName())) && ciaEncrypted(r)) return ENCRYPTED_CIA;
            return v;
        } catch (IOException | RuntimeException e) {
            return UNREADABLE;
        }
    }

    /** Whether a .nup has a stretch of files that are only zeros. One that does not open is not judged here: starting it says why */
    private static boolean blankNup(java.io.File f) {
        try { return Nup.open(f).blank(() -> false) != null; } catch (IOException | RuntimeException e) { return false; }
    }

    /** Whether a CIA has a content whose NCCH is still encrypted (its flags lack NoCrypto): the TMD's content sizes say where each starts */
    static boolean ciaEncrypted(RandomAccessFile r) throws IOException {
        byte[] h = new byte[0x20];
        r.seek(0); r.readFully(h);
        long hs = le32(h, 0), cs = le32(h, 8), ts = le32(h, 12), tm = le32(h, 16);
        long tmd = al(hs) + al(cs) + al(ts);
        byte[] t = new byte[(int) Math.min(tm, 0x10000)];
        r.seek(tmd); r.readFully(t);
        long st = be32(t, 0);
        int sig = st == 0x10003 ? 0x23C : st == 0x10004 ? 0x13C : st == 0x10005 ? 0x7C : -1;
        if (sig < 0) return false;
        int b = 4 + sig, n = (t[b + 0x9E] & 0xFF) << 8 | (t[b + 0x9F] & 0xFF), rec = b + 0xC4 + 64 * 0x24;
        long at = tmd + al(tm);
        byte[] nc = new byte[0x200];
        for (int i = 0; i < n && rec + i * 0x30 + 0x10 <= t.length; i++) {
            int o = rec + i * 0x30;
            long size = be32(t, o + 8) << 32 | be32(t, o + 12);
            if (at + 0x200 <= r.length()) {
                r.seek(at); r.readFully(nc);
                if (at(nc, 0x100, "NCCH") && (nc[0x18F] & 4) == 0) return true;   // flags[7] bit 2: NoCrypto
            }
            at += al(size);
        }
        return false;
    }

    private static long al(long x) { return (x + 63) / 64 * 64; }

    /** The same for a stream (a picked file without a path): the header and the first pieces only */
    public static int check(InputStream in, String name) {
        try (InputStream s = in) {
            byte[] buf = new byte[3 * PIECE];
            int n = 0, k;
            while (n < buf.length && (k = s.read(buf, n, buf.length - n)) > 0) n += k;
            if (n < 0x400) return UNREADABLE;
            int lf = 0, crlf = 0;
            for (int i = 1; i < n; i++) if (buf[i] == 0x0A) { lf++; if (buf[i - 1] == 0x0D) crlf++; }
            return verdict(java.util.Arrays.copyOf(buf, 0x400), ext(name), lf, crlf);
        } catch (IOException | RuntimeException e) {
            return UNREADABLE;
        }
    }

    /** Pure: the verdict from the file's first 0x400 bytes, its extension and the 0x0A count in its pieces (how many after a 0x0D) */
    static int verdict(byte[] head, String ext, int lf, int crlf) {
        if ("nds".equals(ext) || "dsi".equals(ext)) return DS_GAME;
        if (lf >= 64 && crlf == lf) return TEXT_MODE;   // random data has ~1 in 256 bytes 0x0A, ~1 in 65536 after a 0x0D: 64 all after one is no chance
        return header(head, ext) ? OK : BAD_HEADER;
    }

    /** Whether the header is the format's (true for a format without a known header) */
    static boolean header(byte[] h, String ext) {
        switch (ext) {
            case "nsp": case "nsz": return at(h, 0, "PFS0");
            case "xci": case "xcz": return at(h, 0x100, "HEAD");
            case "3ds": case "cci": return at(h, 0x100, "NCSD");
            case "cxi": return at(h, 0x100, "NCCH");
            case "cia": return le32(h, 0) == 0x2020 && le32(h, 8) == 0xA00;   // header size, certificate chain size: the same in every CIA
            case "rvz": return at(h, 0, "RVZ\u0001");
            case "wia": return at(h, 0, "WIA\u0001");
            case "wbfs": return at(h, 0, "WBFS");
            case "gcz": return le32(h, 0) == 0xB10BC001;
            case "iso": case "gcm": return be32(h, 0x1C) == 0xC2339F3D || be32(h, 0x18) == 0x5D1C9EA3;   // GameCube, Wii
            default: return true;
        }
    }

    static String ext(String name) {
        int d = name == null ? -1 : name.lastIndexOf('.');
        return d < 0 ? "" : name.substring(d + 1).toLowerCase(Locale.ROOT);
    }

    private static boolean at(byte[] h, int o, String magic) {
        if (h.length < o + magic.length()) return false;
        for (int i = 0; i < magic.length(); i++) if (h[o + i] != (byte) magic.charAt(i)) return false;
        return true;
    }

    private static long le32(byte[] h, int o) { return (h[o] & 0xFFL) | (h[o + 1] & 0xFFL) << 8 | (h[o + 2] & 0xFFL) << 16 | (h[o + 3] & 0xFFL) << 24; }
    private static long be32(byte[] h, int o) { return (h[o] & 0xFFL) << 24 | (h[o + 1] & 0xFFL) << 16 | (h[o + 2] & 0xFFL) << 8 | (h[o + 3] & 0xFFL); }

    /** What a player reads for a verdict (null for OK) */
    public static String words(int v, String name, boolean es) {
        switch (v) {
            case TEXT_MODE: return es
                    ? name + " está dañado: se copió en modo texto (por ejemplo un FTP en modo ASCII o Auto), que mete un byte de más en cada salto de línea y corta el final. Cópialo otra vez desde el original por cable USB, o con el FTP en modo binario."
                    : name + " is damaged: it was copied in text mode (such as an FTP client in ASCII or Auto mode), which adds a byte at every line break and cuts the end. Copy it again from the original over USB, or with FTP in binary mode.";
            case BAD_HEADER: return es
                    ? name + " no empieza como un archivo de ese tipo: puede estar dañado, cifrado o incompleto, o tener la extensión equivocada. Cópialo otra vez desde el original."
                    : name + " does not start as a file of its kind: it may be damaged, encrypted or incomplete, or have the wrong extension. Copy it again from the original.";
            case ENCRYPTED_CIA: return es
                    ? name + " tiene una parte todavía cifrada (a menudo el manual digital). El 3DS lo instala solo con las claves de tu propia 3DS: pon tu aes_keys.txt en la carpeta sysdata de Azahar. Si no, hace falta un .cia descifrado por completo."
                    : name + " has a part still encrypted (often the digital manual). The 3DS installs it only with your own 3DS's keys: put your aes_keys.txt in Azahar's sysdata folder. Otherwise it needs a fully decrypted .cia.";
            case DS_GAME: return es
                    ? name + " es un juego de Nintendo DS, no de 3DS. El 3DS de esta app (Azahar) no corre juegos de DS, y ninguna otra consola de la app tampoco."
                    : name + " is a Nintendo DS game, not a 3DS one. This app's 3DS (Azahar) does not run DS games, and no other console in the app does.";
            case BLANK: return es
                    ? name + " está dañado: varios archivos del juego son solo ceros, porque la copia se cortó. El juego puede abrir y cerrarse después. Cópialo otra vez desde el original."
                    : name + " is damaged: several of the game's files are only zeros, because the copy was cut. The game may open and close later. Copy it again from the original.";
            case UNREADABLE: return es ? name + " no se pudo leer: puede estar incompleto." : name + " could not be read: it may be incomplete.";
            default: return null;
        }
    }
}
