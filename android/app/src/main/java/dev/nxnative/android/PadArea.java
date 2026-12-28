package dev.nxnative.android;

/**
 * 3DECKER-NX: where the Wii U GamePad's picture is in its window (WiiUPad), so that a finger on the black bars beside it touches nothing. Cemu turns a place in the window
 * into one on the GamePad by the picture's area and pulls what is outside to its edge: without this, a tap on the bars of a nearly square screen (the AYN Thor's lower one)
 * pressed the edge of the GamePad. A window that turned has its own size and needs nothing more.
 * <p>
 * Pure Java, tested on the JVM (PadAreaJvmTest).
 */
final class PadArea {
    private static final int WIDE = 854, HIGH = 480;   // the GamePad's picture
    private static final int SLOP = 40;                // a finger beside the edge by less than 1/40 of the picture meant the edge

    final int left, top, wide, high;

    private PadArea(int left, int top, int wide, int high) { this.left = left; this.top = top; this.wide = wide; this.high = high; }

    /** In a window of w x h. engine: {x, y, width, height} as Cemu says, null or empty when it does not; stretched: Cemu's Stretch, the picture fills the window */
    static PadArea in(int w, int h, int[] engine, boolean stretched) {
        if (engine != null && engine.length == 4 && engine[2] > 0 && engine[3] > 0) return new PadArea(engine[0], engine[1], engine[2], engine[3]);
        if (stretched) return new PadArea(0, 0, w, h);
        int pw = w, ph = HIGH * w / WIDE;   // Cemu's own whole numbers
        if (ph > h) { pw = WIDE * h / HIGH; ph = h; }
        return new PadArea((w - pw) / 2, (h - ph) / 2, pw, ph);
    }

    /** Whether a finger that goes down here is on the picture. One that began there may slide off it: x() and y() keep it at the edge */
    boolean on(float x, float y) {
        int s = wide / SLOP;
        return x >= left - s && x <= left + wide + s && y >= top - s && y <= top + high + s;
    }

    int x(float x) { return Math.max(left, Math.min(left + wide, Math.round(x))); }

    int y(float y) { return Math.max(top, Math.min(top + high, Math.round(y))); }
}
