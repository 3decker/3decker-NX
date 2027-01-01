package dev.nxnative.android;

/** SaturnFiles on the JVM: dm/tools/tests/test_android_saturn.py. The images are made here: eight bytes and nothing else */
public final class SaturnFilesJvmTest {
    private static void eq(boolean want, boolean got, String what) { if (want != got) throw new AssertionError(what); }

    private static byte[] image(int size, int start, int stack) {
        byte[] b = new byte[size];
        for (int i = 0; i < 4; i++) { b[i] = (byte) (start >>> 24 - 8 * i); b[4 + i] = (byte) (stack >>> 24 - 8 * i); }
        return b;
    }

    public static void main(String[] a) {
        int kb = 1 << 10;
        eq(true, SaturnFiles.bios(image(512 * kb, 0x20000200, 0x06002000)), "a BIOS");
        eq(true, SaturnFiles.bios(image(512 * kb, 0x200, 0x26002000)), "the same places, the other way to them");
        eq(false, SaturnFiles.bios(null), "nothing");
        eq(false, SaturnFiles.bios(new byte[0]), "empty");
        eq(false, SaturnFiles.bios(new byte[512 * kb]), "zeros");
        eq(false, SaturnFiles.bios(image(1024 * kb, 0x20000200, 0x06002000)), "too large");
        eq(false, SaturnFiles.bios(image(512 * kb, 0x20100200, 0x06002000)), "starts outside it");
        eq(false, SaturnFiles.bios(image(512 * kb, 0x20000200, 0x00002000)), "a stack in the BIOS");
        System.out.println("ok");
    }
}
