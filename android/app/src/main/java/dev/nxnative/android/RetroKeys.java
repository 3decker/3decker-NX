package dev.nxnative.android;

import java.util.LinkedHashSet;
import java.util.function.IntConsumer;

/**
 * 3DECKER-NX: the controller buttons a retro game holds now (GbaActivity, N64Activity). While the pause menu, another window or another app is in front, a button let go
 * is told to that window and not to the game, which then went on with it held: walking on its own after the menu, until the same button was pressed again. So the game
 * screen gives all of them up when its window loses the focus. No Android classes: RetroKeysJvmTest runs it.
 */
final class RetroKeys {
    private final LinkedHashSet<Integer> down = new LinkedHashSet<>();

    /** A button went to the core: pressed or let go, by the core's key code */
    void sent(boolean pressed, int key) { if (pressed) down.add(key); else down.remove(key); }

    /** Every button still held goes up, once */
    void letGo(IntConsumer up) {
        Integer[] all = down.toArray(new Integer[0]);
        down.clear();
        for (int key : all) up.accept(key);
    }

    private boolean axes;   // a controller's stick or trigger was sent to the game since the last axesLetGo

    /** A controller's axes were sent to the game: with the on-screen buttons shown or hidden, by a button before it or not */
    void axesSent() { axes = true; }

    /** Whether the game may still have a controller's stick or trigger held, to be put at rest now; once */
    boolean axesLetGo() { boolean b = axes; axes = false; return b; }
}
