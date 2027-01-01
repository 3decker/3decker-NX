package dev.nxnative.android;
// 3DECKER-NX: new file. OpenGame without Android: which console's game is open, and the mark (a locked file) a game's screen holds. OpenGameJvmTest checks it

import java.io.File;
import java.io.IOException;
import java.io.RandomAccessFile;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.channels.OverlappingFileLockException;
import java.util.ArrayList;
import java.util.List;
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

    /** The name Dolphin and Azahar give the thread that runs a game: it ends after the memory card and the saves are written (MainAndroid.cpp, native.cpp: Run) */
    static final String GAME_THREAD = "NativeEmulation";
    /** How long a game whose screen is gone may take to write. By then Android has frozen a process without a screen, which would hold its mark for good */
    static final long ENDING_MS = 30_000;

    /** Whether another process holds the mark. No file is made */
    static boolean held(File f) {
        if (!f.isFile()) return false;
        try (RandomAccessFile r = new RandomAccessFile(f, "rw"); FileChannel c = r.getChannel()) { return c.tryLock() == null && !late(f); }   // taken: let go with the channel
        catch (OverlappingFileLockException e) { return true; }
        catch (IOException e) { return false; }
    }

    /** Ending (the file has its byte) for longer than it may */
    private static boolean late(File f) {
        long ms = System.currentTimeMillis() - f.lastModified();
        return f.length() > 0 && (ms < 0 || ms >= ENDING_MS);
    }

    private final File file;
    private final boolean endsWithGame;
    private int screens;
    private FileChannel channel;

    OpenGameMark(File folder, String suffix) {
        file = file(folder, suffix);
        // these end their process with the game: the Game Boy's and the N64's once the last state is written, after their screen is destroyed; Cemu's as it quits, and until
        // then its game runs on, also without a screen. The mark goes with the process
        endsWithGame = suffix.equals(ShortcutKeys.processOf(ShortcutKeys.GBA)) || suffix.equals(ShortcutKeys.processOf(ShortcutKeys.N64)) || suffix.equals(ShortcutKeys.processOf(ShortcutKeys.WIIU));
    }

    /** A game's screen was made; why there is no mark, or null */
    synchronized String created() {
        screens++;
        if (channel != null) { ending(false); return null; }
        FileChannel c = null;
        try {
            File d = file.getParentFile();
            if (!d.isDirectory() && !d.mkdirs() && !d.isDirectory()) throw new IOException("cannot create " + d);
            c = new RandomAccessFile(file, "rw").getChannel();
            c.lock();   // (the check in another process has it for a moment at most)
            channel = c;
            ending(false);
            return null;
        } catch (IOException | RuntimeException e) {
            if (c != null) try { c.close(); } catch (IOException ignored) { }
            return e.toString();
        }
    }

    /** A game's screen ended; finishing: for good, not to be made again. A game that still runs or is being closed keeps the mark until its thread ends */
    synchronized void destroyed(boolean finishing) {
        if (screens > 0) screens--;
        if (screens > 0 || channel == null) return;
        if (finishing && endsWithGame) { ending(true); return; }
        List<Thread> game = gameThreads();
        if (game.isEmpty()) { letGo(); return; }
        ending(true);
        Thread t = new Thread(() -> {
            try { for (Thread g : game) g.join(); } catch (InterruptedException e) { return; }
            synchronized (this) { if (screens == 0 && gameThreads().isEmpty()) letGo(); }   // (a game opened and closed meanwhile has its own wait)
        }, "open-game");
        t.setDaemon(true);
        t.start();
    }

    private void letGo() {
        if (channel == null) return;
        try { channel.close(); } catch (IOException ignored) { }
        channel = null;
    }

    /** A byte in the file, and its time: from when the game is ending. Empty: it is open */
    private void ending(boolean is) {
        try {
            channel.truncate(0);
            if (is) channel.write(ByteBuffer.wrap(new byte[] {1}), 0);
        } catch (IOException ignored) { }   // then the mark has no limit
        if (is) file.setLastModified(System.currentTimeMillis());
    }

    private static List<Thread> gameThreads() {
        ThreadGroup g = Thread.currentThread().getThreadGroup();
        Thread[] all = new Thread[g.activeCount() + 64];
        int n = g.enumerate(all);
        List<Thread> out = new ArrayList<>();
        for (int i = 0; i < n; i++) if (GAME_THREAD.equals(all[i].getName())) out.add(all[i]);
        return out;
    }
}
