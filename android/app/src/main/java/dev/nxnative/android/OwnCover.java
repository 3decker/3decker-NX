package dev.nxnative.android;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.IOException;
import java.io.InputStream;
import java.util.Set;
import java.util.function.Predicate;

/**
 * 3DECKER-NX: the cover the player chose for a game of another console (All consoles, a game's page; issue #123), as GamePictures keeps a Switch game's: one
 * picture per game in files/own-covers, named by the game's shortcut key (ShortcutKeys.otherKey: the console and a hash of the game's place, never its name or
 * path). GameArt.picture takes it before anything else, so All consoles, Home, the game's page and a new home-screen icon show it. Nothing is sent anywhere.
 * No Android classes: OwnCoverJvmTest.
 */
final class OwnCover {
    private OwnCover() {}

    static final int MAX_BYTES = 40 << 20;   // as GamePictures: a larger file is no cover
    static final int PX = 1024;              // kept with a short side of at least this, and less than twice it

    /** The game's own cover file, there or not; null for a key that is not another console's */
    static File file(File filesDir, String key) {
        String console = ShortcutKeys.console(key);
        if (console == null || ShortcutKeys.SWITCH.equals(console) || ShortcutKeys.SWITCH2.equals(console)) return null;
        return new File(new File(filesDir, "own-covers"), key + ".img");
    }

    static final long WAIT_MS = 7L * 24 * 60 * 60 * 1000;   // a game gone from a list that may not be whole: its cover goes this long after it was first missed

    /**
     * The covers of games no list has any more, deleted. listed: the keys of every game listed now; skip: a console that could not be read now (its covers stay);
     * whole: a console whose list is known to be whole (a missing game was taken out: its cover goes at once). For the others a mark beside the cover (.gone) says
     * when the game was first missed, and the game's return takes the mark away
     */
    static synchronized void tidy(File filesDir, Set<String> listed, Predicate<String> skip, Predicate<String> whole, long now) {
        File[] l = new File(filesDir, "own-covers").listFiles();
        if (l == null) return;
        for (File f : l) {
            String n = f.getName();
            if (!n.endsWith(".img")) continue;
            String key = n.substring(0, n.length() - 4), console = ShortcutKeys.console(key);
            if (console == null || !f.equals(file(filesDir, key)) || skip.test(console)) continue;
            File mark = new File(f.getParentFile(), key + ".gone");
            if (listed.contains(key)) { if (mark.exists()) drop(mark); continue; }
            if (!whole.test(console)) {
                if (!mark.exists()) { try { if (mark.createNewFile()) mark.setLastModified(now); } catch (IOException e) { /* the next time */ } continue; }
                if (now - mark.lastModified() < WAIT_MS) continue;
            }
            drop(f);
            if (mark.exists()) drop(mark);
        }
    }

    /** One that cannot be deleted now is tried again at the next scan */
    private static void drop(File f) { //noinspection ResultOfMethodCallIgnored
        f.delete();
    }

    /** The picked picture's bytes, at most MAX_BYTES */
    static byte[] read(InputStream in) throws IOException {
        ByteArrayOutputStream out = new ByteArrayOutputStream();
        byte[] buf = new byte[65536];
        for (int n; (n = in.read(buf)) > 0; ) {
            if (out.size() + n > MAX_BYTES) throw new IOException("larger than " + (MAX_BYTES >> 20) + " MB");
            out.write(buf, 0, n);
        }
        if (out.size() == 0) throw new IOException("an empty file");
        return out.toByteArray();
    }
}
