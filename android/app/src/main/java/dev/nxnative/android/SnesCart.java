package dev.nxnative.android;

/**
 * 3DECKER-NX: what a Super Nintendo cartridge's header says about its extra chip, so a game the core cannot run says why instead of showing a black screen. The
 * Supafaust core (android/neslib) has DSP-1, DSP-2, Cx4, Super FX, SA-1 and S-DD1; it knows the others below only by name (its cart.cpp, whose rules these
 * are). Pure, for the JVM test (dm/tools/tests/test_android_nes_snes.py).
 */
final class SnesCart {
    private SnesCart() {}

    /** The largest cartridge the core takes, without a copier's 512 bytes */
    static final int MAX = 8 << 20;

    /** Whether the file can be a cartridge at all, by its size (one bank to MAX) */
    static boolean size(int length) { return length >= 0x8000 && length - copier(length) <= MAX; }

    /** The 512 bytes some copiers put before the cartridge */
    private static int copier(int length) { return (length & 0x7FFF) == 512 ? 512 : 0; }

    /** The chip the core does not have, by name; null when it has it, there is none, or no header with a right checksum is found */
    static String missingChip(byte[] rom) {
        int from = copier(rom.length);
        for (int bank : new int[] {0x7FC0, 0xFFC0, 0x407FC0, 0x40FFC0}) {
            int h = from + bank;
            if (h + 0x40 > rom.length) continue;
            int sum = at(rom, h + 0x1E) | at(rom, h + 0x1F) << 8, not = at(rom, h + 0x1C) | at(rom, h + 0x1D) << 8;
            if ((sum ^ not) != 0xFFFF || at(rom, h + 0x3C + 1) < 0x80) continue;   // the checksum and its complement; a reset address in the cartridge
            return chip(at(rom, h + 0x15), at(rom, h + 0x16), at(rom, h + 0x17), at(rom, h + 0x18), at(rom, h + 0x1A), at(rom, h - 1));
        }
        return null;
    }

    /** By the header's map, chipset, ROM size, RAM size, maker and, for a custom chip, the byte before it */
    static String chip(int map, int chipset, int romSize, int ramSize, int maker, int custom) {
        int kind = chipset >> 4, parts = chipset & 0xF;
        if (parts < 3 || parts > 0xA || parts == 7 || parts == 8) return null;
        boolean lo = (map & 0xF) == 0;
        switch (kind) {
            case 0x0:   // the DSP family: the header does not tell them apart, each one's few games do
                if (lo && ramSize == 3 && romSize == 0xA && maker == 0xB2) return "DSP-3";
                if (lo && ramSize == 0 && romSize == 0xA && maker == 0x33) return "DSP-4";
                return null;
            case 0x2: return "OBC1";
            case 0x5: return "S-RTC";
            case 0xE: return "Super Game Boy";
            case 0xF: return custom == 0 ? "SPC7110" : custom == 1 ? "ST010 / ST011" : custom == 2 ? "ST018" : null;
            default: return null;   // Super FX, SA-1, S-DD1
        }
    }

    private static int at(byte[] b, int i) { return b[i] & 0xFF; }
}
