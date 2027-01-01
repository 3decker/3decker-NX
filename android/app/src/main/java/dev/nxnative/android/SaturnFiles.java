package dev.nxnative.android;

/** 3DECKER-NX: whether a file the player picked can be a Saturn's BIOS, before it is kept (Saturn). Pure, for the JVM test (dm/tools/tests/test_android_saturn.py) */
final class SaturnFiles {
    private SaturnFiles() {}

    static boolean biosSize(long n) { return n == 512 << 10; }

    /** The console's 512 KB, which begin with where its processor starts and its stack: an address in the BIOS, and one in the memory at 0x06000000 */
    static boolean bios(byte[] b) {
        if (b == null || !biosSize(b.length)) return false;
        int start = word(b, 0) & 0x1FFFFFFF, stack = word(b, 4) & 0x1FFFFFFF;
        return start > 0 && start < b.length && stack >= 0x06000000 && stack <= 0x06100000;
    }

    private static int word(byte[] b, int at) { return (b[at] & 255) << 24 | (b[at + 1] & 255) << 16 | (b[at + 2] & 255) << 8 | b[at + 3] & 255; }
}
