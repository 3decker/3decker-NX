package dev.nxnative.android;

import java.util.HashSet;
import java.util.Set;

/**
 * 3DECKER-NX: a controller's L and R in a Dreamcast game, which reads how far they are pressed (the brake and the gas of a racing game). A controller whose triggers
 * have an axis also presses a button on the way, and that one would press the game's trigger whole: from the first time a controller's axis moves its button is not
 * used. A controller with buttons only presses them whole. No Android classes: DcTriggersJvmTest runs it.
 */
final class DcTriggers {
    private final Set<Integer> axes = new HashSet<>();

    /** A trigger's axis for the core: 0 at rest and 1 pressed whole, with a little left out at both ends, which few controllers reach (pure) */
    static float travel(float v) { return v <= 0.04f ? 0 : v >= 0.96f ? 1 : (v - 0.04f) / 0.92f; }

    /** A controller's two axes moved: true the first time one of them is pressed, when its buttons' presses are to be taken back */
    boolean first(int device, float l, float r) { return (travel(l) > 0 || travel(r) > 0) && axes.add(device); }

    /** Whether this controller's trigger buttons are the only thing it has */
    boolean buttons(int device) { return !axes.contains(device); }
}
