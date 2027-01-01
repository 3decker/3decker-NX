package dev.nxnative.android;

import java.nio.charset.StandardCharsets;

/** 3DECKER-NX: whether a file the player picked is a PlayStation 2's BIOS, before it is kept (Ps2). Pure, for the JVM test (dm/tools/tests/test_android_ps2.py) */
final class Ps2Files {
    private Ps2Files() {}

    static final int BIOS_MIN = 4 << 20, BIOS_MAX = 8 << 20;   // the core's own limits

    /**
     * The image holds a list of its files, 16 bytes each (a name of 10, the sizes), which starts with RESET and has the version, ROMVER. Only that is looked at: which
     * console it is from is for the core to say
     */
    static boolean bios(byte[] b) {
        if (b == null || b.length < BIOS_MIN || b.length > BIOS_MAX) return false;
        int at = 0;
        while (at + 16 <= b.length && !named(b, at, "RESET")) at += 16;
        for (at += 16; at + 16 <= b.length && b[at] != 0; at += 16) if (named(b, at, "ROMVER")) return true;
        return false;
    }

    private static boolean named(byte[] b, int at, String name) {
        byte[] n = name.getBytes(StandardCharsets.US_ASCII);
        for (int i = 0; i < 10; i++) if (b[at + i] != (i < n.length ? n[i] : 0)) return false;
        return true;
    }
}
