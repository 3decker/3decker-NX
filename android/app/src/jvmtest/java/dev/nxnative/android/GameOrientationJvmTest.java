package dev.nxnative.android;

/** GameOrientation (the pure rule); prints "ok" */
public final class GameOrientationJvmTest {
    static void check(boolean c, String what) { if (!c) { System.err.println("FAIL: " + what); System.exit(1); } }

    public static void main(String[] a) {
        // Honor PNM-N49: outer screen is a phone, inner screen (2172x2352, 480 dpi = 3.0 density) a large screen, in either reading of width and height
        check(GameOrientation.fixedLandscape(1080, 2448, 2.8f), "phone keeps sensorLandscape");
        check(!GameOrientation.fixedLandscape(2172, 2352, 3.0f), "inner screen: no request (724 dp)");
        check(!GameOrientation.fixedLandscape(2352, 2172, 3.0f), "inner screen turned");
        check(GameOrientation.fixedLandscape(1600, 2560, 2.0f), "tablet 16:10 keeps sensorLandscape");
        check(!GameOrientation.fixedLandscape(1840, 2208, 3.0f), "near-square large screen (613 dp, 1.2:1): no request");
        check(GameOrientation.fixedLandscape(1536, 2048, 2.0f), "tablet 4:3 keeps sensorLandscape");
        check(GameOrientation.fixedLandscape(1198, 2400, 2.0f), "599 dp is a phone");
        check(GameOrientation.fixedLandscape(0, 0, 0f), "unknown size keeps the manifest");

        // Settings > Screen rotation: 0 Landscape, 1 and 2 one fixed side, 3 Automatic (Prefs.ROTATION_). GameCube and Wii: both landscape sides, never upright
        check(GameOrientation.landscape(0) == GameOrientation.SENSOR_LANDSCAPE, "GameCube: Landscape turns to both sides");
        check(GameOrientation.landscape(1) == GameOrientation.LANDSCAPE && GameOrientation.landscape(2) == GameOrientation.REVERSE_LANDSCAPE, "GameCube: each fixed side");
        check(GameOrientation.landscape(3) == GameOrientation.SENSOR_LANDSCAPE, "GameCube: Automatic is never upright");
        // The retro screens (Nintendo 64, Game Boy...): as before until a choice, then as a Switch game
        for (int r = 0; r < 4; r++) {
            check(GameOrientation.retro(r, false, true, 1080, 2448, 2.8f) == GameOrientation.UNSPECIFIED, "retro: nothing picked, nothing asked " + r);
            check(GameOrientation.retro(r, true, false, 1080, 2448, 2.8f) == GameOrientation.UNSPECIFIED, "retro: a TV decides itself " + r);
            check(GameOrientation.retro(r, true, true, 2172, 2352, 3.0f) == GameOrientation.UNSPECIFIED, "retro: the inner screen follows the display " + r);
        }
        check(GameOrientation.retro(0, true, true, 1080, 2448, 2.8f) == GameOrientation.SENSOR_LANDSCAPE, "retro: Landscape picked, on a phone");
        check(GameOrientation.retro(1, true, true, 1080, 2448, 2.8f) == GameOrientation.LANDSCAPE, "retro: fixed side");
        check(GameOrientation.retro(2, true, true, 1600, 2560, 2.0f) == GameOrientation.REVERSE_LANDSCAPE, "retro: the other side, on a tablet");
        check(GameOrientation.retro(3, true, true, 1080, 2448, 2.8f) == GameOrientation.UNSPECIFIED, "retro: Automatic as before");

        System.out.println("ok");
    }
}
