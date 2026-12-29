package dev.nxnative.android;

import java.util.Objects;

/** 3DECKER-NX: SmallFiles: which small console a file is for, its save's name, and whether bytes can be its cartridge. The files are made here. Run by dm/tools/tests/test_android_small.py */
public final class SmallFilesJvmTest {
    private static void eq(Object want, Object got) { if (!Objects.equals(want, got)) throw new AssertionError("want " + want + ", got " + got); }

    private static void wonderSwan() {
        eq("WS", SmallFiles.kind("ws", "A game (Japan).WS"));
        eq("WSC", SmallFiles.kind("ws", "a.wsc"));
        for (String no : new String[] {"a.zip", "a.gb", "ws", "a.ws.txt", "", null}) eq(null, SmallFiles.kind("ws", no));
        eq("ws", SmallFiles.console("a.wsc"));
        eq("A game", SmallFiles.saveName("A game.ws"));
        eq("A game [WSC]", SmallFiles.saveName("A game.wsc"));
        byte[] b = new byte[1 << 16];
        eq(false, SmallFiles.image("ws", b));   // the core itself would take it, and show nothing
        b[b.length - 16] = (byte) 0xEA;
        eq(true, SmallFiles.image("ws", b));
        eq(false, SmallFiles.upright("ws", b));
        b[b.length - 4] = 1;
        eq(true, SmallFiles.upright("ws", b));
        byte[] small = new byte[1 << 15];
        small[small.length - 16] = (byte) 0xEA;
        eq(false, SmallFiles.image("ws", small));
    }

    public static void main(String[] a) {
        wonderSwan();
        for (String c : new String[] {"ws", "gba", null})
            for (byte[] b : new byte[][] {null, {}, new byte[1], new byte[16], new byte[64], new byte[511]}) { eq(false, SmallFiles.image(c, b)); eq(false, SmallFiles.upright(c, b)); }
        eq(null, SmallFiles.console("a.zip"));
        eq("a", SmallFiles.saveName("a.zip"));
        System.out.println("ok");
    }
}
