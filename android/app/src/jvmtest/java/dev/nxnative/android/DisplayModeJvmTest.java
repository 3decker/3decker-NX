package dev.nxnative.android;

/**
 * DisplayMode against what the launcher did before it (test_android_display_mode.py): for every combination a player's launcher file can hold (stretch@id,
 * zoompct@id absent or any number, the first build's zoom@id, and whether the game fills), the choice Game settings checks and labels, and what the game is
 * started with, are what the hand-written readers made of it; and a choice stored then read back is that choice.
 */
public final class DisplayModeJvmTest {
    static int cases;
    static void check(boolean ok, String what) { cases++; if (!ok) throw new AssertionError(what); }

    /** Prefs.zoomPct before DisplayMode */
    static int oldZoomPct(Integer stored, boolean legacy) { return stored != null ? Math.max(0, Math.min(100, stored)) : legacy ? 100 : 0; }
    /** GameSettings.displayLabel's and the dialog's checked item before DisplayMode: filling, then zoomed (zoom and not stretch), then stretch, else fit */
    static int oldChoice(boolean filling, boolean stretch, int zoomPct) { return filling ? 2 : zoomPct > 0 && !stretch ? 3 : stretch ? 1 : 0; }
    /** GameActivity's start before DisplayMode: DM_VK_STRETCH=1 when stretch, else DM_VK_ZOOM when zoom, else neither */
    static String oldStart(boolean stretch, int zoomPct) { return stretch ? "stretch" : zoomPct > 0 ? "zoom " + zoomPct : "none"; }
    static String newStart(boolean stretch, int zoomPct) {
        int s = DisplayMode.atStart(stretch, zoomPct);
        return s == DisplayMode.STRETCH ? "stretch" : s == DisplayMode.ZOOM ? "zoom " + zoomPct : "none";
    }

    public static void main(String[] a) {
        Integer[] pcts = {null, -5, 0, 1, 50, 100, 150};
        for (boolean filling : new boolean[] {false, true})
            for (boolean stretch : new boolean[] {false, true})
                for (Integer pct : pcts)
                    for (boolean legacy : new boolean[] {false, true}) {
                        int z = DisplayMode.zoomPct(pct, legacy);
                        String what = "filling " + filling + " stretch " + stretch + " zoompct " + pct + " zoom " + legacy;
                        check(z == oldZoomPct(pct, legacy), what + ": zoom strength");
                        check(DisplayMode.of(filling, stretch, z) == oldChoice(filling, stretch, z), what + ": the choice shown");
                        check(newStart(stretch, z).equals(oldStart(stretch, z)), what + ": the game's start");
                    }
        // a choice stored the way GameSettings.storeDisplay stores it reads back as that choice (Fill: the aspect choice, which filling stands for)
        for (int before : new int[] {0, 40, 100})
            for (int w = 0; w < DisplayMode.NAMES.size(); w++) {
                boolean stretch = DisplayMode.stretchFor(w);
                int z = DisplayMode.zoomPctFor(w, before);
                check(DisplayMode.of(w == DisplayMode.FILL, stretch, z) == w, "store " + w + " then read, zoom before " + before);
                // before DisplayMode: Prefs.stretch(w == 1), Prefs.zoom(w == 3), which kept an earlier strength
                check(stretch == (w == 1) && z == (w == 3 ? (before > 0 ? before : 100) : 0), "store " + w + " as before");
            }
        check(DisplayMode.NAMES.indexOf("fit") == DisplayMode.FIT && DisplayMode.NAMES.indexOf("stretch") == DisplayMode.STRETCH
              && DisplayMode.NAMES.indexOf("fill") == DisplayMode.FILL && DisplayMode.NAMES.indexOf("zoom") == DisplayMode.ZOOM, "adb's names, index for index");
        System.out.println("names\t" + DisplayMode.NAMES);
        System.out.println("cases\t" + cases);
    }
}
