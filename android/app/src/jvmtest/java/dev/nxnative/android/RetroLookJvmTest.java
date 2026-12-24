package dev.nxnative.android;

/** 3DECKER-NX: RetroLook, run by dm/tools/tests/test_android_usability.py */
public final class RetroLookJvmTest {
    private static void yes(boolean v, String why) { if (!v) throw new AssertionError(why); }

    public static void main(String[] a) {
        RetroLook u = RetroLook.usual();
        yes(u.screen == 0 && u.filter == 0 && u.scale == 0 && u.colors == 0, "usual");
        yes(RetroLook.parse(null).text().equals(u.text()) && RetroLook.parse("").text().equals(u.text()), "empty");
        for (int s = 0; s < 3; s++) for (int f = 0; f < 4; f++) for (int r = 0; r < RetroLook.SCALES.length; r++) for (int c = 0; c < RetroLook.COLORS.length; c++) {
            RetroLook l = RetroLook.parse(new RetroLook(s, f, r, c).text());
            yes(l.screen == s && l.filter == f && l.scale == r && l.colors == c, "round trip");
        }
        RetroLook odd = RetroLook.parse("screen=9\nfilter=x\n=3\nscale=-1\r\ncolors= 2 \nnew=1");   // a damaged file, or a later version's
        yes(odd.screen == 0 && odd.filter == 0 && odd.scale == 0 && odd.colors == 2, "odd");
        yes(RetroLook.height(1080, 2400, 500, 40, true) > 0.77f && RetroLook.height(1080, 2400, 500, 40, true) < 0.78f, "above the buttons");
        yes(RetroLook.height(1080, 2400, 500, 40, false) == 1 && RetroLook.height(2400, 1080, 500, 40, true) == 1, "whole");
        yes(RetroLook.height(1080, 2400, 540, 1800, true) == 0.4f && RetroLook.height(0, 0, 0, 0, true) == 1, "limits");
        System.out.println("ok");
    }
}
