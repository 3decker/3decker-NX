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
        eq(0, SmallFiles.held("ws", b));
        b[b.length - 4] = 1;
        eq(1, SmallFiles.held("ws", b));
        byte[] small = new byte[1 << 15];
        small[small.length - 16] = (byte) 0xEA;
        eq(false, SmallFiles.image("ws", small));
    }

    private static void neoGeoPocket() {
        eq("NGP", SmallFiles.kind("ngp", "a.ngp"));
        eq("NGC", SmallFiles.kind("ngp", "a.NGC"));
        eq(null, SmallFiles.kind("ngp", "a.ws"));
        eq(null, SmallFiles.kind("ws", "a.ngc"));
        eq("a [NGC]", SmallFiles.saveName("a.ngc"));
        for (String line : new String[] {"COPYRIGHT BY SNK CORPORATION", " LICENSED BY SNK CORPORATION"}) {
            byte[] b = java.util.Arrays.copyOf(line.getBytes(java.nio.charset.StandardCharsets.US_ASCII), 0x8000);
            eq(true, SmallFiles.image("ngp", b));
            eq(0, SmallFiles.held("ngp", b));
            eq(false, SmallFiles.image("ws", b));
            eq(false, SmallFiles.image("ngp", java.util.Arrays.copyOf(b, 64)));
            eq(false, SmallFiles.image("ngp", java.util.Arrays.copyOf(b, (4 << 20) + 1)));
            b[3] = 0;
            eq(false, SmallFiles.image("ngp", b));
        }
    }

    private static void lynx() {
        eq("LYNX", SmallFiles.kind("lynx", "a.LNX"));
        eq("LYNX", SmallFiles.kind("lynx", "a.lyx"));
        eq("a", SmallFiles.saveName("a.lnx"));
        byte[] b = new byte[5000];   // a .lnx may be shorter than its chips
        b[0] = 'L'; b[1] = 'Y'; b[2] = 'N'; b[3] = 'X'; b[5] = 4; b[8] = 1; b[64] = (byte) 0xFF;
        eq(true, SmallFiles.image("lynx", b));
        eq(false, SmallFiles.unsaid("lynx", b));
        for (int way = 0; way < 4; way++) { b[58] = (byte) way; eq(way == 3 ? 0 : way, SmallFiles.held("lynx", b)); }
        for (int[] wrong : new int[][] {{5, 3}, {5, 0}, {7, 9}, {8, 2}, {64, 0}, {64, 0xFA}, {0, 'l'}}) {
            byte[] c = b.clone();
            c[wrong[0]] = (byte) wrong[1];
            eq(false, SmallFiles.image("lynx", c));
        }
        byte[] raw = new byte[256 << 10];
        eq(false, SmallFiles.image("lynx", raw));
        raw[0] = (byte) 0xFD;
        eq(true, SmallFiles.image("lynx", raw));
        eq(true, SmallFiles.unsaid("lynx", raw));
        eq(0, SmallFiles.held("lynx", raw));
        eq(false, SmallFiles.image("lynx", java.util.Arrays.copyOf(raw, 200 << 10)));
    }

    private static void pcEngine() {
        eq("PCE", SmallFiles.kind("pce", "a.PCE"));
        eq(null, SmallFiles.kind("pce", "a.cue"));
        for (int size : new int[] {0x2000, 0x60000, 0x280000}) for (int head : new int[] {0, 512}) {
            byte[] b = new byte[head + size];
            eq(false, SmallFiles.image("pce", b));
            b[head + 0x1FFF] = (byte) 0xE0;
            b[head] = 0x12;
            eq(true, SmallFiles.image("pce", b));
            eq(true, b == SmallFiles.ready("pce", b));
            byte[] back = b.clone();   // its bits the other way round
            back[head + 0x1FFF] = 0x07;
            back[head] = 0x48;
            eq(true, SmallFiles.image("pce", back));
            eq(true, java.util.Arrays.equals(b, SmallFiles.ready("pce", back)));
            eq(0x48, (int) back[head]);
            eq(true, back == SmallFiles.ready("ws", back));
            eq(false, SmallFiles.image("pce", java.util.Arrays.copyOf(b, b.length + 1)));
        }
        byte[] large = new byte[0x282000];
        large[0x1FFF] = (byte) 0xE0;
        eq(false, SmallFiles.image("pce", large));
        eq(null, SmallFiles.ready("pce", null));
        byte[] memory = new byte[2048];
        System.arraycopy(new byte[] {'H', 'U', 'B', 'M', 0, (byte) 0x88, 0x10, (byte) 0x80}, 0, memory, 0, 8);
        eq(true, SmallFiles.blank("pce", memory));
        memory[9] = 1;
        eq(false, SmallFiles.blank("pce", memory));
        byte[] own = new byte[32 << 10];
        java.util.Arrays.fill(own, (byte) 0xFF);
        eq(true, SmallFiles.blank("pce", own));
        own[7] = 1;
        eq(false, SmallFiles.blank("pce", own));
    }

    private static void blank() {
        byte[] none = new byte[128], full = new byte[128];
        java.util.Arrays.fill(full, (byte) 0xFF);
        eq(true, SmallFiles.blank("ws", null));
        for (String c : new String[] {"ws", "ngp", "lynx", "pce"}) {
            eq(true, SmallFiles.blank(c, none));
            eq(c.equals("lynx"), SmallFiles.blank(c, full));
            full[5] = 1;
            eq(false, SmallFiles.blank(c, full));
            full[5] = (byte) 0xFF;
        }
    }

    public static void main(String[] a) {
        wonderSwan();
        neoGeoPocket();
        lynx();
        pcEngine();
        blank();
        for (String c : new String[] {"ws", "ngp", "lynx", "pce", "gba", null})
            for (byte[] b : new byte[][] {null, {}, new byte[1], new byte[16], new byte[64], new byte[511]}) { eq(false, SmallFiles.image(c, b)); eq(0, SmallFiles.held(c, b)); }
        eq(null, SmallFiles.console("a.zip"));
        eq("a", SmallFiles.saveName("a.zip"));
        System.out.println("ok");
    }
}
