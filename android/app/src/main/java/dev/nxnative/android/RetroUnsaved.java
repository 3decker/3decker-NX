package dev.nxnative.android;

/**
 * 3DECKER-NX: when to say that a battery save could not be written (RetroPlay.battery): once a run, and only with the game in front. The save is written as the
 * game leaves the screen, where a notice may not be seen, so it waits for the player to come back; a later write that works takes it away. No Android classes (JVM test)
 */
final class RetroUnsaved {
    private String waiting;   // the notice not seen yet
    private boolean told;

    /** A write failed: the notice to show now, or null (the game is not in front, or it was told) */
    String failed(String text, boolean front) {
        if (told) return null;
        waiting = text;
        return front ? show() : null;
    }

    /** The save is on disk now: nothing to tell */
    void saved() { waiting = null; }

    /** The game is in front again, or ends: the notice that waited, or null */
    String show() {
        String t = waiting;
        waiting = null;
        if (t != null) told = true;
        return t;
    }
}
