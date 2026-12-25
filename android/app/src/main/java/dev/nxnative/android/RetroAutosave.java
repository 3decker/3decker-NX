package dev.nxnative.android;

import java.util.Arrays;

/**
 * 3DECKER-NX: when a classic console's battery save goes to disk while the game is played (RetroPlay.autosave), not only as the player leaves: what the core's
 * save memory holds is looked at every LOOK_MS, and is to be written when
 * <ul>
 * <li>it is not what the file holds, and has changed since the game started (a core that only arranges the save it was given writes nothing);</li>
 * <li>two looks with the game running between them saw the same bytes: a game that is in the middle of saving is left for the next look;</li>
 * <li>the last write is EVERY_MS ago, or the pause menu opens (then the look before it must be STILL_MS old);</li>
 * <li>it is not shorter than the file, nor blank (all 00 or all FF): what the player leaves with is written as ever, but nothing like that by itself.</li>
 * </ul>
 * A save state brings the save memory it was made with. That is not a save of the game: it is not written here, only once the game changes it, or as the player
 * leaves (which RetroSave backs up first, the first time in a session). No Android classes: RetroAutosaveJvmTest runs it. One thread, the screen's.
 */
final class RetroAutosave {
    static final long EVERY_MS = 30_000, LOOK_MS = 5_000, STILL_MS = 2_000;

    private byte[] seen;      // the last look with the game running, null when the game stood still since
    private long seenAt;
    private byte[] given;     // the memory as the game got it (its start, a save state): not to be written
    private boolean begun;
    private long wroteAt;
    private int longest;

    /** The game's screen came back, or a menu closed: what was seen before says nothing about a save going on now */
    void still() { seen = null; }

    /** A save state was loaded, and the save memory it brought (null or empty: it could not be read, so what the next look finds counts as brought by it) */
    void loaded(byte[] now) {
        given = now;
        begun = now != null && now.length > 0;
        seen = null;
    }

    /** A look: the core's save memory now, the file's bytes (null: none), the time, and whether the pause menu opens. True: write now to disk */
    boolean look(byte[] now, byte[] disk, long at, boolean menu) {
        if (now == null || now.length == 0) { seen = null; return false; }
        if (!begun) { begun = true; given = now; wroteAt = at; }
        boolean same = seen != null && at - seenAt >= STILL_MS && Arrays.equals(seen, now);
        if (menu) seen = null;   // the game stands still from here: the next look after it starts over
        else if (!same) { seen = now; seenAt = at; }
        if (given != null) {
            if (Arrays.equals(given, now)) return false;
            given = null;
        }
        longest = Math.max(longest, now.length);
        if (!same || disk != null && Arrays.equals(disk, now)) return false;
        if (now.length < longest || disk != null && now.length < disk.length || blank(now)) return false;
        if (!menu && at - wroteAt < EVERY_MS) return false;
        wroteAt = at;
        return true;
    }

    private static boolean blank(byte[] b) {
        byte first = b[0];
        if (first != 0 && first != (byte) 0xFF) return false;
        for (byte x : b) if (x != first) return false;
        return true;
    }
}
