package dev.nxnative.android;

/**
 * 3DECKER-NX: the finger on the Wii U GamePad's picture (WiiUPad), as Cemu can use it. Cemu's own listener is made for its one split screen and loses touches here
 * (read in Cemu's source, MPL-2.0; no code of it): the game reads the touch once a picture and the lift erases it, so a quick tap is never seen; a cancelled gesture
 * is ignored and the finger stays down; and a finger left down on the main picture hides every touch on this one. So: the first finger only, a cancel lifts it,
 * a touch lasts at least HOLD_MS, and the main picture's finger is lifted before this one goes down.
 * <p>
 * Pure Java, tested on the JVM (PadTouchJvmTest). All calls on the main thread.
 */
final class PadTouch {
    /** Two pictures of a 30 fps game, and some room */
    static final long HOLD_MS = 80;

    /** Cemu's native touch calls, and a delay */
    interface Out {
        void down(int x, int y);
        void move(int x, int y);
        void up(int x, int y);
        void liftMain();
        void later(Runnable r, long ms);
    }

    private final Out out;
    private int finger = -1, turn;
    private boolean pressed;
    private long since;

    PadTouch(Out out) { this.out = out; }

    void down(int id, int x, int y, long now) {
        if (finger >= 0) return;   // the stylus is one
        finger = id;
        turn++;
        if (pressed) out.up(x, y);   // the last tap was still being held: the game must see two
        out.liftMain();
        out.down(x, y);
        pressed = true;
        since = now;
    }

    /** The first finger of a new gesture: whatever was down before is gone, also when Android never said so */
    void fresh() { if (finger >= 0) cancel(); }

    void move(int id, int x, int y) { if (id == finger) out.move(x, y); }

    void up(int id, int x, int y, long now) {
        if (id != finger) return;
        finger = -1;
        long left = HOLD_MS - (now - since);
        if (left <= 0) { lift(x, y); return; }
        int mine = turn;
        out.later(() -> { if (mine == turn) lift(x, y); }, left);
    }

    /** The window goes, or Android took the gesture away */
    void cancel() { finger = -1; turn++; lift(0, 0); }

    private void lift(int x, int y) {
        if (!pressed) return;
        pressed = false;
        out.up(x, y);
    }
}
