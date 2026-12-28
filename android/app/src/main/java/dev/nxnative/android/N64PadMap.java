package dev.nxnative.android;

import java.util.Arrays;

/**
 * 3DECKER-NX: which button of a controller presses which Nintendo 64 button (the Buttons screen, N64PadUi), kept per controller model (PadPrefs.n64). No Android
 * classes: N64PadMapJvmTest runs it.
 * <p>
 * A source is a button as Android names it (PadMap.SOURCES without Back, which opens the game's menu); an analog trigger is BUTTON_L2 / BUTTON_R2 and the hat DPAD_*.
 * Each Nintendo 64 button has one source or none, and a source presses one of them at most. The analog stick is always the left stick, and the right stick always
 * presses the C buttons, whatever buttons they are given besides it.
 * <p>
 * The core takes a RetroPad, on which A and B, and X and Y, sit the other way round than Android's (N64Activity.retroKey, "the label swap"). That swap belongs to the
 * default only: a map of the player's goes straight from the button pressed to the Nintendo 64 button, so it is never swapped a second time.
 */
final class N64PadMap {
    static final int A = 0, B = 1, Z = 2, START = 3, L = 4, R = 5, UP = 6, DOWN = 7, LEFT = 8, RIGHT = 9, C_UP = 10, C_DOWN = 11, C_LEFT = 12, C_RIGHT = 13;
    static final int NONE = -1;
    /** The Nintendo 64 buttons as a spec names them, and as the screen does (English; the language tables have the ones that are words) */
    static final String[] TARGETS = {"A", "B", "Z", "START", "L", "R", "UP", "DOWN", "LEFT", "RIGHT", "C_UP", "C_DOWN", "C_LEFT", "C_RIGHT"};
    static final String[] NAMES = {"A", "B", "Z", "Start", "L", "R", "D-pad up", "D-pad down", "D-pad left", "D-pad right", "C up", "C down", "C left", "C right"};
    /** PadMap.SOURCES that can press something: all but Back, its last */
    static final int SOURCES = PadMap.SOURCES.length - 1;

    /** Today's fixed buttons: the bottom face button is A, the left one B, the left trigger Z; the C buttons are the right stick alone */
    private static final int[] USUAL = {src("BUTTON_A"), src("BUTTON_X"), src("BUTTON_L2"), src("BUTTON_START"), src("BUTTON_L1"), src("BUTTON_R1"),
            src("DPAD_UP"), src("DPAD_DOWN"), src("DPAD_LEFT"), src("DPAD_RIGHT"), NONE, NONE, NONE, NONE};

    /** The source of each Nintendo 64 button, NONE for none */
    final int[] source = USUAL.clone();

    private static int src(String name) { return PadMap.source(name); }

    static boolean isC(int target) { return target >= C_UP; }

    /** A source of a key code, NONE for a key that cannot press anything (Back, Home, a keyboard's) */
    static int sourceOfKey(int keycode) { int s = PadMap.sourceOfKey(keycode); return s < SOURCES ? s : NONE; }

    /** A stored map over the usual one: what it cannot read is left out, and of two entries with one source the first keeps it */
    static N64PadMap parse(String spec) {
        N64PadMap m = new N64PadMap();
        if (spec == null || spec.trim().isEmpty()) return m;
        boolean[] named = new boolean[TARGETS.length];
        for (String e : spec.split(",")) {
            int eq = e.indexOf('=');
            int t = eq < 0 ? NONE : Arrays.asList(TARGETS).indexOf(e.substring(0, eq).trim());
            if (t < 0 || named[t]) continue;
            String name = e.substring(eq + 1).trim();
            int s = name.equals("NONE") ? NONE : src(name);
            if (s == NONE && !name.equals("NONE") || s >= SOURCES) continue;
            m.source[t] = s;
            named[t] = true;
        }
        for (int t = 0; t < TARGETS.length; t++)
            for (int o = 0; o < TARGETS.length; o++)
                if (o != t && m.source[t] != NONE && m.source[o] == m.source[t] && (named[t] == named[o] ? t < o : named[t])) m.source[o] = NONE;
        return m;
    }

    boolean usual() { return Arrays.equals(source, USUAL); }

    /** What is stored: "" for the usual buttons */
    String spec() {
        if (usual()) return "";
        StringBuilder b = new StringBuilder();
        for (int t = 0; t < TARGETS.length; t++)
            b.append(t > 0 ? "," : "").append(TARGETS[t]).append('=').append(source[t] == NONE ? "NONE" : PadMap.SOURCES[source[t]]);
        return b.toString();
    }

    /** The Nintendo 64 button a source presses, NONE for none */
    int target(int src) {
        if (src != NONE) for (int t = 0; t < TARGETS.length; t++) if (source[t] == src) return t;
        return NONE;
    }

    /**
     * src now presses target. The Nintendo 64 button src pressed before takes target's old button (a swap, as Button mapping's), or has none when target had none.
     * That other button, NONE when nothing else changed
     */
    int assign(int target, int src) {
        int other = target(src);
        if (other == target) return NONE;
        if (other != NONE) source[other] = source[target];
        source[target] = src;
        return other;
    }

    void clear(int target) { source[target] = NONE; }

    void reset() { System.arraycopy(USUAL, 0, source, 0, USUAL.length); }
}
