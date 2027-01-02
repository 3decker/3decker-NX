package dev.nxnative.android;

/** 3DECKER-NX: PcGuide, run by peanuts/tests/test_pc_guide.py: when the app speaks of the Windows program, and the page it opens */
public final class PcGuideJvmTest {
    private static void is(Object want, Object have, String what) { if (!want.equals(have)) throw new AssertionError(what + ": " + have); }

    public static void main(String[] args) {
        int windows = 0, lines = 0;
        for (int bits = 0; bits < 32; bits++) {
            boolean announced = (bits & 1) != 0, setup = (bits & 2) != 0, keys = (bits & 4) != 0, tutorial = (bits & 8) != 0, seen = (bits & 16) != 0;
            boolean w = PcGuide.window(announced, setup, keys, tutorial, seen);
            if (w) windows++;
            if (w && (!announced || seen)) throw new AssertionError("a window before the program is announced, or twice: " + bits);
        }
        is(1, windows, "one case shows the window");
        is(true, PcGuide.window(true, true, true, true, false), "the window: set up, with keys, after the tutorial's, not seen");
        for (int bits = 0; bits < 8; bits++) {
            boolean announced = (bits & 1) != 0, ready = (bits & 2) != 0, building = (bits & 4) != 0;
            boolean l = PcGuide.line(announced, ready, building);
            if (l) lines++;
            if (l && !announced) throw new AssertionError("a line before the program is announced: " + bits);
        }
        is(3, lines, "the line's cases");
        is(true, PcGuide.line(true, false, false), "a game still to be prepared");
        is(true, PcGuide.line(true, false, true), "one that is being prepared");
        is(true, PcGuide.line(true, true, true), "one prepared again");
        is(false, PcGuide.line(true, true, false), "a ready game");
        // a build with the switch off shows nothing, whatever the player did
        if (!PcGuide.ANNOUNCED) is(false, PcGuide.window(PcGuide.ANNOUNCED, true, true, true, false) || PcGuide.line(PcGuide.ANNOUNCED, false, true), "switched off");
        is("https://3decker.github.io/3decker-NX/pc/?lang=es", PcGuide.url("es"), "Spanish");
        for (String l : new String[] {"", "pt", "id", "ko", "th", "fr", "ar", "vi", "ru"}) is("https://3decker.github.io/3decker-NX/pc/?lang=en", PcGuide.url(l), l);
        if (!PcGuide.WHY.endsWith(PcGuide.ADDRESS)) throw new AssertionError("the line says the address to type on the PC");
        System.out.println("ok PcGuide");
    }
}
