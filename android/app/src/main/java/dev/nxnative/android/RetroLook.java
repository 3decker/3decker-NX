package dev.nxnative.android;

import java.util.Locale;

/**
 * 3DECKER-NX: the picture of a Game Boy, Nintendo DS or Nintendo 64 game as the player set it, each console its own: how it fills the screen, its filter, the
 * Nintendo 64's resolution and the colours of a black and white Game Boy game. Kept as KEY=VALUE lines (RetroPicture's file). No Android classes (JVM test).
 */
final class RetroLook {
    static final int ORIGINAL = 0, STRETCH = 1, FILL = 2;
    static final int PLAIN = 0, SHARP = 1, LCD = 2, CRT = 3, GRILLE = 4, SLOT = 5, COLOR_LCD = 6;   // kept as numbers: a new one goes at the end
    /** The looks of the filters LCD and CRT, each one's first its own from before */
    static final int[] LCDS = {LCD, COLOR_LCD}, CRTS = {CRT, GRILLE, SLOT};
    static final String[] SCALES = {"1x", "2x", "4x"};   // mupen64plus-parallel-rdp-upscaling
    /** mGBA's mgba_gb_colors values, the first its own default */
    static final String[] COLORS = {"Grayscale", "DMG Green", "GB Pocket", "GB Light", "GBC Brown \u2191", "GBC Blue \u2190", "GBC Green \u2192", "GBC Red \u2191A"};

    final int screen, filter, scale, colors;

    RetroLook(int screen, int filter, int scale, int colors) {
        this.screen = in(screen, FILL); this.filter = in(filter, COLOR_LCD); this.scale = in(scale, SCALES.length - 1); this.colors = in(colors, COLORS.length - 1);
    }

    static RetroLook usual() { return new RetroLook(ORIGINAL, PLAIN, 0, 0); }

    /** The filter a look belongs to: PLAIN, SHARP, LCD or CRT */
    static int family(int filter) { return filter == COLOR_LCD ? LCD : filter == GRILLE || filter == SLOT ? CRT : filter; }

    /** A filter's place in LCDS or CRTS, the first when it is of another */
    static int place(int[] looks, int filter) {
        for (int i = 0; i < looks.length; i++) if (looks[i] == filter) return i;
        return 0;
    }

    /** A value this version does not know is the usual one */
    private static int in(int v, int max) { return v < 0 || v > max ? 0 : v; }

    static RetroLook parse(String text) {
        int[] v = new int[4];
        String[] keys = {"screen", "filter", "scale", "colors"};
        for (String line : text == null ? new String[0] : text.split("\n")) {
            int eq = line.indexOf('=');
            if (eq <= 0) continue;
            for (int k = 0; k < keys.length; k++) if (keys[k].equals(line.substring(0, eq).trim())) {
                try { v[k] = Integer.parseInt(line.substring(eq + 1).trim()); } catch (NumberFormatException ignored) { }
            }
        }
        return new RetroLook(v[0], v[1], v[2], v[3]);
    }

    String text() { return String.format(Locale.ROOT, "screen=%d\nfilter=%d\nscale=%d\ncolors=%d\n", screen, filter, scale, colors); }

    /**
     * How much of the view's height a stretched or filling picture takes, from the top: all of it, but on a screen held upright with the buttons shown the part
     * above them (at least 40 %, as RetroPadLook.screens: the buttons may be moved up)
     */
    static float height(float w, float h, float pad, float bottom, boolean buttons) {
        if (h <= 0 || w >= h || !buttons) return 1;
        return Math.max(0.4f, Math.min(1, (h - pad - bottom) / h));
    }
}
