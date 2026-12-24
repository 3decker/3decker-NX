package dev.nxnative.android;

import java.util.Objects;

/** SnesCart (which Super Nintendo cartridges the core cannot run) and GbaFiles' NES and Super Nintendo rules, on made-up headers; run by dm/tools/tests/test_android_nes_snes.py */
public final class SnesCartJvmTest {
    private static void eq(Object want, Object got) { if (!Objects.equals(want, got)) throw new AssertionError("want " + want + " got " + got); }

    /** An empty cartridge with a header at h: map, chipset, ROM size, RAM size, maker, custom chip */
    private static byte[] rom(int size, int h, int map, int chipset, int rom, int ram, int maker, int custom) {
        byte[] b = new byte[size];
        b[h - 1] = (byte) custom;
        b[h + 0x15] = (byte) map;
        b[h + 0x16] = (byte) chipset;
        b[h + 0x17] = (byte) rom;
        b[h + 0x18] = (byte) ram;
        b[h + 0x1A] = (byte) maker;
        b[h + 0x1C] = (byte) 0xCB; b[h + 0x1D] = (byte) 0xED;   // the complement of
        b[h + 0x1E] = 0x34; b[h + 0x1F] = 0x12;                 // the checksum
        b[h + 0x3D] = (byte) 0x80;                              // the reset address's high byte
        return b;
    }

    public static void main(String[] a) {
        int lo = 0x7FC0, hi = 0xFFC0;
        eq(null, SnesCart.missingChip(rom(0x8000, lo, 0x20, 0x00, 5, 0, 1, 0)));            // no chip
        eq(null, SnesCart.missingChip(rom(0x8000, lo, 0x20, 0x02, 0xA, 3, 0xB2, 0)));       // battery memory only
        eq(null, SnesCart.missingChip(rom(0x8000, lo, 0x20, 0x03, 9, 0, 1, 0)));            // DSP-1
        eq(null, SnesCart.missingChip(rom(0x8000, lo, 0x20, 0x05, 0xA, 5, 0x33, 0)));       // DSP-2
        eq("DSP-3", SnesCart.missingChip(rom(0x8000, lo, 0x30, 0x05, 0xA, 3, 0xB2, 0)));
        eq("DSP-4", SnesCart.missingChip(rom(0x8000, lo, 0x30, 0x03, 0xA, 0, 0x33, 0)));
        eq(null, SnesCart.missingChip(rom(0x8000, lo, 0x20, 0x13, 0xA, 0, 1, 0)));          // Super FX
        eq("OBC1", SnesCart.missingChip(rom(0x8000, lo, 0x30, 0x25, 0xA, 3, 0x33, 0)));
        eq(null, SnesCart.missingChip(rom(0x8000, lo, 0x23, 0x35, 0xA, 3, 1, 0)));          // SA-1
        eq(null, SnesCart.missingChip(rom(0x8000, lo, 0x32, 0x43, 0xC, 0, 1, 0)));          // S-DD1
        eq("S-RTC", SnesCart.missingChip(rom(0x10000, hi, 0x35, 0x55, 0xC, 5, 0x33, 0)));
        eq("Super Game Boy", SnesCart.missingChip(rom(0x8000, lo, 0x20, 0xE3, 8, 0, 1, 0)));
        eq("SPC7110", SnesCart.missingChip(rom(0x10000, hi, 0x3A, 0xF5, 0xC, 3, 0x33, 0)));
        eq("ST010 / ST011", SnesCart.missingChip(rom(0x8000, lo, 0x30, 0xF6, 0xA, 1, 0x33, 1)));
        eq("ST018", SnesCart.missingChip(rom(0x8000, lo, 0x30, 0xF5, 0xA, 5, 0x33, 2)));
        eq(null, SnesCart.missingChip(rom(0x8000, lo, 0x20, 0xF3, 0xB, 0, 0x33, 0x10)));    // Cx4
        // a copier's 512 bytes first; a checksum that is not right says nothing
        byte[] plain = rom(0x8000, lo, 0x30, 0x25, 0xA, 3, 0x33, 0), copier = new byte[0x8000 + 512];
        System.arraycopy(plain, 0, copier, 512, plain.length);
        eq("OBC1", SnesCart.missingChip(copier));
        plain[lo + 0x1E] = 0;
        eq(null, SnesCart.missingChip(plain));
        eq(null, SnesCart.missingChip(new byte[0]));
        // sizes
        eq(false, SnesCart.size(0));
        eq(false, SnesCart.size(0x7FFF));
        eq(true, SnesCart.size(0x8000));
        eq(true, SnesCart.size(0x8000 + 512));
        eq(true, SnesCart.size(8 << 20));
        eq(true, SnesCart.size((8 << 20) + 512));
        eq(false, SnesCart.size((8 << 20) + 0x8000));
        // files
        eq(true, GbaFiles.nesGame("Game (USA).NES"));
        eq(true, GbaFiles.nesGame("a.unif"));
        eq(false, GbaFiles.nesGame("a.fds"));
        eq(false, GbaFiles.nesGame(null));
        for (String s : new String[] {"a.sfc", "a.SMC", "a.swc", "a.fig"}) eq(true, GbaFiles.snesGame(s));
        eq(false, GbaFiles.snesGame("a.nes"));
        byte[] ines = new byte[17];
        ines[0] = 'N'; ines[1] = 'E'; ines[2] = 'S'; ines[3] = 0x1A;
        eq(true, GbaFiles.nesImage(ines));
        ines[3] = 0;
        eq(false, GbaFiles.nesImage(ines));
        eq(false, GbaFiles.nesImage(new byte[4]));
        System.out.println("ok");
    }
}
