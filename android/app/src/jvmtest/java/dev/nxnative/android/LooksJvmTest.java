package dev.nxnative.android;

import java.util.Arrays;
import java.util.List;

/** Looks (dm/tools/tests/test_android_looks.py): a file is read once while its size and date stay */
public final class LooksJvmTest {
    private static int reads;
    private static String read(String v) { reads++; return v; }
    private static void eq(Object want, Object got, String what) { if (!String.valueOf(want).equals(String.valueOf(got))) throw new AssertionError(what + ": want " + want + ", got " + got); }

    public static void main(String[] a) throws Exception {
        eq("x", Looks.of("/g/a.zip", "zip", () -> read("x")), "a file no scan saw"); eq("x", Looks.of("/g/a.zip", "zip", () -> read("x")), "again"); eq(2, reads, "it is read each time");
        reads = 0;
        for (int scan = 0; scan < 5; scan++) { Looks.seen("/g/a.zip", 100, 7); eq("Game.gba", Looks.of("/g/a.zip", "zip", () -> read("Game.gba")), "scan " + scan); }
        eq(1, reads, "five returns to Home, one read");
        eq("PSP", Looks.of("/g/a.zip", "pbp", () -> read("PSP")), "another question of the same file"); eq(2, reads, "has its own answer");
        Looks.seen("/g/a.zip", 101, 7); eq("New.gba", Looks.of("/g/a.zip", "zip", () -> read("New.gba")), "another size");
        Looks.seen("/g/a.zip", 101, 8); eq("Newer.gba", Looks.of("/g/a.zip", "zip", () -> read("Newer.gba")), "another date");
        eq(4, reads, "read again after each change");
        reads = 0;
        for (long[] s : new long[][] {{0, 8}, {101, 0}, {-1, -1}}) { Looks.seen("/g/a.zip", s[0], s[1]); Looks.of("/g/a.zip", "zip", () -> read("y")); Looks.of("/g/a.zip", "zip", () -> read("y")); }
        eq(6, reads, "a size or a date that is not known keeps nothing");
        reads = 0;
        Looks.seen("/g/b.zip", 5, 5); eq(null, Looks.of("/g/b.zip", "zip", () -> read(null)), "the card is out"); eq("B.nes", Looks.of("/g/b.zip", "zip", () -> read("B.nes")), "and back"); eq(2, reads, "a failed read is not kept");
        // a file that changes while it is read: what was read is of the older one, and the next scan's has nothing kept
        Looks.seen("/g/c.zip", 5, 5); Looks.of("/g/c.zip", "zip", () -> { Looks.seen("/g/c.zip", 6, 6); return "old"; }); eq("new", Looks.of("/g/c.zip", "zip", () -> "new"), "changed during the read");
        List<String> none = Looks.of("/g/c.zip", "discs", () -> Arrays.asList()); eq("[]", none, "an empty answer");
        reads = 0; Looks.of("/g/c.zip", "discs", () -> { reads++; return Arrays.asList("z"); }); eq(0, reads, "is an answer");
        for (int i = 0; i < 20_100; i++) Looks.seen("/many/" + i, 1, 1);   // no growth without end
        java.lang.reflect.Field f = Looks.class.getDeclaredField("FILES"); f.setAccessible(true);
        if (((java.util.Map<?, ?>) f.get(null)).size() > 20_000) throw new AssertionError("too many kept");
        System.out.println("ok");
    }
}
