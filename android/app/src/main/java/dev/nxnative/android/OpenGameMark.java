package dev.nxnative.android;
// 3DECKER-NX: new file. OpenGame without Android: which console's game is open, and the mark (a locked file) a game's screen holds. OpenGameJvmTest checks it

import java.io.File;
import java.io.IOException;
import java.io.RandomAccessFile;
import java.nio.channels.FileChannel;
import java.nio.channels.OverlappingFileLockException;
import java.util.Set;

final class OpenGameMark {
    /** One console of each process that runs games */
    static final String[] CONSOLES = {ShortcutKeys.SWITCH, ShortcutKeys.SWITCH2, ShortcutKeys.GC, ShortcutKeys.WIIU, ShortcutKeys.N3DS, ShortcutKeys.N64, ShortcutKeys.GBA};

    /** Whether the process (":gc") runs games and may also be there without one */
    static boolean byScreen(String suffix) {
        if (suffix == null || suffix.equals(ShortcutKeys.processOf(ShortcutKeys.SWITCH)) || suffix.equals(ShortcutKeys.processOf(ShortcutKeys.SWITCH2))) return false;
        for (String k : CONSOLES) if (suffix.equals(ShortcutKeys.processOf(k))) return true;
        return false;
    }

    /** alive: the app's processes by their whole name; screens: the classes at the top and the bottom of its running tasks; folder: the marks' */
    static String open(String pkg, Set<String> alive, Set<String> screens, File folder) {
        for (String k : CONSOLES) {
            String p = ShortcutKeys.processOf(k);
            if (!alive.contains(pkg + p)) continue;
            if (!byScreen(p) || held(file(folder, p))) return k;
            for (String s : screens) if (k.equals(ShortcutKeys.consoleOfScreen(s))) return k;
        }
        return null;
    }

    static File file(File folder, String suffix) { return new File(folder, suffix.substring(1) + ".lock"); }

    /** Whether another process holds the mark. No file is made */
    static boolean held(File f) {
        if (!f.isFile()) return false;
        try (RandomAccessFile r = new RandomAccessFile(f, "rw"); FileChannel c = r.getChannel()) { return c.tryLock() == null; }   // taken: let go with the channel
        catch (OverlappingFileLockException e) { return true; }
        catch (IOException e) { return false; }
    }

    private final File file;
    private final boolean endsWithGame;
    private int screens;
    private FileChannel channel;

    OpenGameMark(File folder, String suffix) {
        file = file(folder, suffix);
        // these end their process once the game's last state is written, after their screen is destroyed: the mark goes with the process
        endsWithGame = suffix.equals(ShortcutKeys.processOf(ShortcutKeys.GBA)) || suffix.equals(ShortcutKeys.processOf(ShortcutKeys.N64));
    }

    /** A game's screen was made; why there is no mark, or null */
    synchronized String created() {
        screens++;
        if (channel != null) return null;
        FileChannel c = null;
        try {
            File d = file.getParentFile();
            if (!d.isDirectory() && !d.mkdirs() && !d.isDirectory()) throw new IOException("cannot create " + d);
            c = new RandomAccessFile(file, "rw").getChannel();
            c.lock();   // (the check in another process has it for a moment at most)
            channel = c;
            return null;
        } catch (IOException | RuntimeException e) {
            if (c != null) try { c.close(); } catch (IOException ignored) { }
            return e.toString();
        }
    }

    /** A game's screen ended; finishing: for good, not to be made again */
    synchronized void destroyed(boolean finishing) {
        if (screens > 0) screens--;
        if (screens > 0 || finishing && endsWithGame || channel == null) return;
        try { channel.close(); } catch (IOException ignored) { }
        channel = null;
    }
}
