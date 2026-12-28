package dev.nxnative.android;

import java.util.List;

/**
 * 3DECKER-NX: where a controller's motion sensors are when its own device has none. On AYN handhelds a system service puts a copy of a connected controller in its
 * place, with the same name and without sensors; the real ones stay behind as "<its name> Motion Sensors" (Peanuts Native issue #1516; the idea of its fork by
 * Tangado-Haid, GPL-3.0). Only that name counts, and only one device of it: a second controller, or the handheld's own buttons, never take another's motion.
 * Pure Java, tested on the JVM (PadSiblingJvmTest).
 */
final class PadSibling {
    private static final String END = " Motion Sensors";

    /** The place in names of the device with the sensors of the controller named pad; -1: none, or it is not clear which */
    static int of(String pad, List<String> names) {
        if (pad == null || pad.isEmpty()) return -1;
        int at = -1;
        for (int i = 0; i < names.size(); i++) {
            if (!(pad + END).equals(names.get(i))) continue;
            if (at >= 0) return -1;
            at = i;
        }
        return at;
    }

    private PadSibling() { }
}
