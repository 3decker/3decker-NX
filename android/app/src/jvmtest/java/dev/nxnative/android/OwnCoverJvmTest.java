package dev.nxnative.android;

import java.io.ByteArrayInputStream;
import java.io.File;
import java.io.IOException;
import java.io.InputStream;

/** 3DECKER-NX: OwnCover (where a player's own cover of another console's game is kept, and how much of a picked file is read) on a plain JVM */
public final class OwnCoverJvmTest {
    private static void yes(boolean b, String what) { if (!b) throw new AssertionError(what); }

    /** n bytes, made as they are read */
    private static InputStream bytes(long n) {
        return new InputStream() {
            long left = n;
            @Override public int read() { return left-- > 0 ? 1 : -1; }
            @Override public int read(byte[] b, int off, int len) { if (left <= 0) return -1; int k = (int) Math.min(len, left); left -= k; return k; }
        };
    }

    private static boolean refused(InputStream in) { try { OwnCover.read(in); return false; } catch (IOException e) { return true; } }

    public static void main(String[] a) throws Exception {
        File files = new File("files");
        String place = "content://tree/Sega/Some Game.md", key = ShortcutKeys.otherKey("sega", place);
        File f = OwnCover.file(files, key);
        yes(f != null && f.getParentFile().equals(new File(files, "own-covers")), "its own folder, not the downloaded covers'");
        yes(!f.getName().contains("Game") && f.getName().startsWith("sega-"), "no name or path in it: " + f.getName());
        yes(f.equals(OwnCover.file(files, ShortcutKeys.otherKey("sega", place))), "the same game, the same file");
        yes(!f.equals(OwnCover.file(files, ShortcutKeys.otherKey("nes", place))) && !f.equals(OwnCover.file(files, ShortcutKeys.otherKey("sega", place + "2"))), "another game, another file");
        yes(OwnCover.file(files, null) == null && OwnCover.file(files, "../../keys/prod") == null, "no key, no file");
        yes(OwnCover.file(files, ShortcutKeys.switchKey("0100000000010000")) == null && OwnCover.file(files, ShortcutKeys.switch2Key("0400000000010000")) == null, "a Switch game has its own covers");
        yes(OwnCover.read(new ByteArrayInputStream(new byte[] {1, 2, 3})).length == 3, "read whole");
        yes(refused(bytes(0)) && refused(bytes(OwnCover.MAX_BYTES + 1L)) && !refused(bytes(OwnCover.MAX_BYTES)), "empty or larger than the most");
        System.out.println("ok");
    }
}
