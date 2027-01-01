package dev.nxnative.android;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.IOException;
import java.io.InputStream;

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
