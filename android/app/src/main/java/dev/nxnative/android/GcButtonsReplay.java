package dev.nxnative.android;

import java.util.Map;
import java.util.TreeMap;

/**
 * 3DECKER-NX, the test app only (GcButtonPlaces.replay): the touch buttons' file as 2.0.5 leaves it, for the first opening after an update once more. Plain Java (GcButtonsJvmTest).
 */
final class GcButtonsReplay {
    private GcButtonsReplay() {}

    /** A Fold 6's landscape GameCube buttons moved by hand in 2.0.5 on its open screen, read off a photo: name, x, y. X (3) was never moved: 2.0.5 has it at the open screen's edge */
    private static final String MOVED = "0 895 135 1 1438 927 2 899 1482 4 1488 436 5 84 321 6 -19 722 10 23 1140 15 1135 1201 20 -43 38 21 1639 220";

    /** As 2.0.5 writes it: Dolphin's own places (InputOverlay.defaultOverlay: every group, landscape and upright) for the closed screen it first opened on, then the moved ones */
    static Map<String, Float> like205() {
        Map<String, Float> m = new TreeMap<>();
        GcButtons.Screen closed = new GcButtons.Screen(2376, 968);
        for (int g = 0; g < GcButtons.GROUPS; g++) for (boolean upright : new boolean[] {false, true}) m.putAll(GcButtons.dolphin(g, closed, upright));
        String[] f = MOVED.split(" ");
        for (int i = 0; i < f.length; i += 3) { m.put(f[i] + "-X", Float.parseFloat(f[i + 1])); m.put(f[i] + "-Y", Float.parseFloat(f[i + 2])); }
        return m;
    }

    /** The kept set that is the layout from before the update: BEFORE's first, else (the first 2.0.6 test app kept it as a screen's) one with moved GameCube buttons; null: none */
    static String before(Map<String, Map<String, Float>> kept) {
        if (kept.containsKey(GcButtons.BEFORE + 1)) return GcButtons.BEFORE + 1;
        for (String k : new java.util.TreeSet<>(kept.keySet())) {
            Map<String, Float> set = kept.get(k);
            GcButtons.Screen from = GcButtons.madeOn(GcButtons.GC, set);
            if (from != null && !GcButtons.moved(GcButtons.GC, set, from, false).isEmpty()) return k;
        }
        return null;
    }
}
