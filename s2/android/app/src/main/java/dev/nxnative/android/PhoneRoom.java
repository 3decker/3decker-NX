package dev.nxnative.android;

import java.io.BufferedReader;
import java.io.File;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;

/**
 * 3DECKER-NX: a phone whose storage is full (after Alpine 2.0.899, GPL-3.0). RAM saver keeps a game's memory in a file of the app's cache folder (the host's TMPDIR), and saves
 * and shader caches need room too: a full storage ends a game with a notice that speaks of memory. Two answers: before Play, little room left is said once a game and
 * day, and the player can always go on; after an unexpected end, the run's log says whether something found no room. No Android classes: PhoneRoomJvmTest runs it on the JVM
 */
final class PhoneRoom {
    private PhoneRoom() {}

    /** Less than this free: said before Play */
    static final long LOW = 3L << 30;
    static final String TITLE = "Little free storage",
            ASK = "This phone has {} free. With so little room a game can close or not save, and RAM saver cannot keep its files. Free at least 3 GB before you play.",
            FULL_SAVER = "The phone's storage was full, so RAM saver had no room for its files. Free at least 3 GB, then start the game again.",
            FULL = "The phone's storage was full while you played. Free at least 3 GB, then start the game again.";

    /** Free bytes where RAM saver writes, -1 when they cannot be read (a full storage answers 0 with a total size) */
    static long free(File cache) {
        try { long f = cache.getUsableSpace(); return f > 0 || cache.getTotalSpace() > 0 ? f : -1; } catch (RuntimeException e) { return -1; }
    }

    /** Whether Play says it: little room, and not said today for this game (days since 1970; saidDay -1: never) */
    static boolean says(long free, long saidDay, long today) { return free >= 0 && free < LOW && saidDay != today; }

    /** "1.4 GB", or "0.3 GB": what is left, never rounded up to the limit */
    static String amount(long free) { long t = free / (1L << 30) * 10 + (free % (1L << 30)) * 10 / (1L << 30); return t / 10 + "." + t % 10 + " GB"; }

    /** What a finished run's log says of the storage: FULL_SAVER, FULL, or null when nothing found it full (or the log cannot be read). Reads the whole log: not on the main thread */
    static String full(File log) {
        if (log == null || !log.isFile()) return null;
        String found = null;
        try (BufferedReader r = Files.newBufferedReader(log.toPath(), StandardCharsets.ISO_8859_1)) {
            for (String l; (l = r.readLine()) != null;) {
                if (l.contains("No space left on device")) {   // strerror(ENOSPC)
                    if (l.contains("file-backed pools")) return FULL_SAVER;   // vka_mem.c: "the file did not grow", "no unlinked file"
                    found = FULL;
                } else if (l.contains("[RED] save") && l.matches(".*\\berrno=28\\b.*")) found = FULL;   // hle_fs.c's commits
            }
        } catch (IOException e) { return found; }
        return found;
    }
}
