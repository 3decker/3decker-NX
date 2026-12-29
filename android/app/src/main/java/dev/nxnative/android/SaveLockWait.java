package dev.nxnative.android;

import java.io.File;
import java.io.IOException;

/**
 * 3DECKER-NX: a game start that finds its save's lock held waits a little for it (GameActivity.waitForSave, off the screen's thread) instead of refusing at once.
 * The usual holder is the launcher's automatic backup of the session that just ended (AutoBackup), which a program switch (oe::ExecuteProgram,
 * ProgramSwitchActivity: Super Mario 3D All-Stars' menu → Sunshine) or a Play right after a game ends can meet: it stops for the start. The lock is still the
 * one rule: it is taken here, never bypassed, so two writers never meet; a holder that keeps it past the wait (a restore of a big save) still refuses the start.
 * No Android classes: SaveLockWaitJvmTest (dm/tools/tests/test_android_save_lock_wait.py) runs it against a lock another process holds
 */
final class SaveLockWait {
    private SaveLockWait() {}

    /** How long a start waits for the save's lock, and how often it asks again */
    static final long WAIT_MS = 15_000, STEP_MS = 25;

    /**
     * The save's lock, taken as soon as whoever holds it lets go, within waitMs; null when it is still held then. An automatic copy is told that the save is wanted
     * (stop, null for none) and lets go at once; a restore, an import and a copy the player asked for do not look at it, and are waited for
     */
    static SaveStore.Lock await(File save, long waitMs, long stepMs, SaveStore.Stop stop) throws IOException, InterruptedException {
        long end = System.nanoTime() + waitMs * 1_000_000L;
        try {
            while (true) {
                SaveStore.Lock l = SaveStore.tryLock(save);
                if (l != null) return l;
                long left = end - System.nanoTime();
                if (left <= 0) return null;
                if (stop != null) stop.ask();
                Thread.sleep(Math.max(1, Math.min(stepMs, left / 1_000_000L)));
            }
        } finally { if (stop != null) stop.clear(); }
    }
}
