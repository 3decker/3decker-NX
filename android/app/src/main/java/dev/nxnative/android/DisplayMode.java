package dev.nxnative.android;

import java.util.Arrays;
import java.util.Collections;
import java.util.List;

/**
 * 3DECKER-NX: Game settings › Display, once: which choice a game's stored keys mean, and what a choice stores. The launcher file keeps it per game as
 * stretch@id (a switch), zoompct@id (0 off, else Zoom to fill's strength 1..100 %), zoom@id (the first Zoom build's plain switch, read as 100 % while no
 * zoompct is stored) and, for Fill, the aspect choice (Prefs.aspect, ScreenShape.CHOICE) the profile fills with. Game settings' list, its row's value,
 * the game's start (DM_VK_STRETCH, DM_VK_ZOOM) and adb's set / get display all go through here, so a stored combination means the same choice
 * everywhere. No key or value on disk changes. No Android class here: the JVM tests drive it.
 */
public final class DisplayMode {
    private DisplayMode() {}

    /** The choices, in the order Game settings lists them (the index is the choice) */
    public static final int FIT = 0, STRETCH = 1, FILL = 2, ZOOM = 3;
    /** adb's names of the choices, index for index (set display, and what get answers) */
    public static final List<String> NAMES = Collections.unmodifiableList(Arrays.asList("fit", "stretch", "fill", "zoom"));

    /** Zoom to fill's strength from what is stored: zoompct when there is one (clamped to 0..100), else 100 for the first build's zoom switch, else 0 */
    public static int zoomPct(Integer storedPct, boolean legacyZoom) {
        if (storedPct != null) return Math.max(0, Math.min(100, storedPct));
        return legacyZoom ? 100 : 0;
    }

    /** The choice the stored keys mean: Fill when the game fills, then Stretch, then Zoom to fill (any strength above 0), else Fit */
    public static int of(boolean filling, boolean stretch, int zoomPct) {
        return filling ? FILL : stretch ? STRETCH : zoomPct > 0 ? ZOOM : FIT;
    }

    /** What the game is started with (DM_VK_STRETCH, DM_VK_ZOOM): the same order without Fill, which the aspect choice carries */
    public static int atStart(boolean stretch, int zoomPct) { return of(false, stretch, zoomPct); }

    /** stretch@id for a choice: on for Stretch only */
    public static boolean stretchFor(int choice) { return choice == STRETCH; }

    /** zoompct@id for a choice: Zoom keeps a strength chosen before (100 % the first time); every other choice turns it off (0) */
    public static int zoomPctFor(int choice, int currentPct) { return choice == ZOOM ? (currentPct > 0 ? currentPct : 100) : 0; }
}
