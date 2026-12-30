package dev.nxnative.android;

import java.io.File;
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.util.Arrays;
import java.util.Locale;

/**
 * 3DECKER-NX: whether a file picked as a game, an update or a DLC is a compressed archive (.rar, .zip, .7z), which has to be extracted first: a player who picked a
 * .rar was told to check the console keys. By its first bytes, as a file picker may give a name without the ending, then by its name. The same file in both
 * launchers (peanuts/tests/test_compressed_pick.py). Pure Java.
 */
public final class CompressedPick {
    private CompressedPick() {}

    static final int HEAD = 8;

    /** ".rar", ".zip" or ".7z"; null when it is none. head: the file's first bytes, null when they could not be read (then only the name counts) */
    public static String kind(String name, byte[] head) {
        if (starts(head, 'R', 'a', 'r', '!', 0x1a, 7)) return ".rar";
        if (starts(head, '7', 'z', 0xbc, 0xaf, 0x27, 0x1c)) return ".7z";
        if (starts(head, 'P', 'K', 3, 4) || starts(head, 'P', 'K', 5, 6) || starts(head, 'P', 'K', 7, 8)) return ".zip";
        if (starts(head, 'P', 'F', 'S', '0') || starts(head, 'N', 'U', 'P', 0)) return null;   // a package, whatever its name says
        String n = name == null ? "" : name.toLowerCase(Locale.ROOT);
        for (String e : new String[] {".rar", ".zip", ".7z"}) if (n.endsWith(e) || n.matches(".*\\" + e + "\\.\\d+")) return e;   // game.7z.001: a part
        return null;
    }

    /** The same for a file on the phone's storage; null for a folder or a file that is not there */
    public static String kind(File f) {
        if (f == null || !f.isFile()) return null;
        try (InputStream in = Files.newInputStream(f.toPath())) { return kind(f.getName(), head(in)); }
        catch (IOException | RuntimeException e) { return kind(f.getName(), null); }
    }

    /** The first bytes of an open file, fewer when it is shorter */
    static byte[] head(InputStream in) throws IOException {
        byte[] b = new byte[HEAD];
        int n = 0;
        for (int r; n < HEAD && (r = in.read(b, n, HEAD - n)) > 0;) n += r;
        return Arrays.copyOf(b, n);
    }

    private static boolean starts(byte[] head, int... magic) {
        if (head == null || head.length < magic.length) return false;
        for (int i = 0; i < magic.length; i++) if ((head[i] & 0xff) != magic[i]) return false;
        return true;
    }
}
