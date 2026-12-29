package dev.nxnative.android;

import java.util.Arrays;
import java.util.Collections;

/** 3DECKER-NX: DcDisc: the tracks of a .gdi, whole and damaged, a game's name and the words when one does not start. Run by dm/tools/tests/test_android_dc.py */
public final class DcDiscJvmTest {
    private static void eq(Object want, Object got) { if (want == null ? got != null : !want.equals(got)) throw new AssertionError("want " + want + ", got " + got); }

    public static void main(String[] a) {
        String gdi = "3\r\n1 0 4 2352 track01.bin 0\r\n2 600 0 2352 track02.raw 0\r\n 3 45000 4 2352 \"track 03.bin\" 0\r\n";
        eq(Arrays.asList("track01.bin", "track02.raw", "track 03.bin"), DcDisc.gdiFiles(gdi));
        eq("track 03.bin", DcDisc.gdiGame(gdi));   // not track 1, which is much alike on every disc
        eq("a.bin", DcDisc.gdiGame("1\n1 0 4 2352 a.bin 0"));
        eq(Arrays.asList("a.bin"), DcDisc.gdiFiles("2\n1 0 4 2352 a.bin 0\n2 600 0 2352 a.bin 0\n"));   // each once
        eq(Arrays.asList("a.bin"), DcDisc.gdiFiles("1\n1 0 4 2352 a.bin"));
        // damaged, or no .gdi at all
        for (String s : new String[] {null, "", "3", "3\n1 0 4", "3\n1 0 4 2352 \"track01", "FILE \"a.bin\" BINARY", "\0\1\2\n\n\n"}) {
            eq(Collections.emptyList(), DcDisc.gdiFiles(s));
            eq(null, DcDisc.gdiGame(s));
        }
        eq("x.bin", DcDisc.gdiGame("1\n1 99999999999999999999 4 2352 x.bin 0"));   // a number no int holds

        eq("My Game.gdi", DcDisc.fileName("disc.gdi", "/storage/emulated/0/Dreamcast/My Game/disc.gdi"));
        eq("My Game.gdi", DcDisc.fileName("disc.gdi", "content://x/tree/primary%3ADC/document/primary%3ADC%2FMy%20Game%2Fdisc.gdi"));
        eq("A+B.cue", DcDisc.fileName("GAME.CUE", "content://x/document/primary%3AA+B%2FGAME.CUE"));
        eq("Two (Disc 2).gdi", DcDisc.fileName("disc2.gdi", "/x/Two/disc2.gdi"));   // two discs in one folder stay two
        eq("Real Name.gdi", DcDisc.fileName("Real Name.gdi", "/x/y/Real Name.gdi"));
        eq("disc.gdi", DcDisc.fileName("disc.gdi", null));
        eq("disc.gdi", DcDisc.fileName("disc.gdi", "disc.gdi"));
        eq("disc.gdi", DcDisc.fileName("disc.gdi", "content://x/document/%zz%2Fdisc.gdi"));
        eq(null, DcDisc.fileName(null, "/x"));

        String wrong = "This disc is not a Dreamcast game.", bad = "This file could not be read as a Dreamcast game. It may be damaged or incomplete.";
        eq(wrong, DcDisc.why("Not a Dreamcast disc", false));
        eq(bad, DcDisc.why("Invalid GDI file", false));
        eq(bad, DcDisc.why(null, false));
        eq(bad, DcDisc.why("Failed to locate bootfile 1ST_READ.BIN", true));   // found out once the game had begun, but it is the file
        eq("The game stopped with an error. Your saved games are kept.", DcDisc.why("anything", true));

        eq("Spanish", DcDisc.language("es"));
        eq("English", DcDisc.language("pt"));
        eq("English", DcDisc.language(null));
        System.out.println("ok");
    }
}
