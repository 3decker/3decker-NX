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

    private static File cover(File files, String console, String place) throws IOException {
        File f = OwnCover.file(files, ShortcutKeys.otherKey(console, place));
        f.getParentFile().mkdirs();
        try (java.io.FileOutputStream o = new java.io.FileOutputStream(f)) { o.write(1); }
        return f;
    }

    /** A game off the list leaves no cover; a card that is out, or a list that may not be whole, takes none away */
    private static void tidy() throws IOException {
        File files = java.nio.file.Files.createTempDirectory("covers").toFile();
        long now = 1_800_000_000_000L, day = 24L * 60 * 60 * 1000;
        OwnCover.tidy(files, java.util.Set.of(), k -> false, k -> true, now);   // no folder yet
        File stays = cover(files, "sega", "a"), gone = cover(files, "sega", "b"), out = cover(files, "nes", "c"), wiiu = cover(files, "wiiu", "d"), back = cover(files, "wiiu", "e");
        java.util.Set<String> listed = java.util.Set.of(ShortcutKeys.otherKey("sega", "a")), again = java.util.Set.of(ShortcutKeys.otherKey("sega", "a"), ShortcutKeys.otherKey("wiiu", "e"));
        java.util.function.Predicate<String> skip = "nes"::equals, whole = k -> !k.equals("wiiu");
        OwnCover.tidy(files, listed, skip, whole, now);
        yes(stays.isFile() && !gone.exists(), "the game taken out: its cover goes, the others' stay");
        yes(out.isFile(), "a folder that could not be read: kept");
        yes(wiiu.isFile() && back.isFile(), "a list that may not be whole: kept at first");
        OwnCover.tidy(files, again, skip, whole, now + day);   // e is back
        OwnCover.tidy(files, listed, skip, whole, now + 8 * day);
        yes(!wiiu.exists() && back.isFile() && out.isFile(), "missing for a week: gone; one that came back counts from anew");
        OwnCover.tidy(files, listed, k -> false, whole, now + 16 * day);
        yes(stays.isFile() && stays.getParentFile().list().length == 1, "only the listed game's cover is left, and no mark");
    }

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
        tidy();
        System.out.println("ok");
    }
}
