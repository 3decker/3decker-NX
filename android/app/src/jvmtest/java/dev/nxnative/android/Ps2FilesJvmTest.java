package dev.nxnative.android;

/** Ps2Files on the JVM: dm/tools/tests/test_android_ps2.py. The images are made here: a list of names and nothing else */
public final class Ps2FilesJvmTest {
    private static void eq(boolean want, boolean got, String what) { if (want != got) throw new AssertionError(what); }

    private static byte[] image(int size, int at, String... names) {
        byte[] b = new byte[size];
        for (String n : names) {
            for (int i = 0; i < n.length(); i++) b[at + i] = (byte) n.charAt(i);
            at += 16;
        }
        return b;
    }

    public static void main(String[] a) {
        int mb = 1 << 20;
        eq(true, Ps2Files.bios(image(4 * mb, 0x2700, "RESET", "ROMDIR", "EXTINFO", "ROMVER")), "a BIOS");
        eq(true, Ps2Files.bios(image(8 * mb, 0, "RESET", "ROMVER")), "the largest");
        eq(false, Ps2Files.bios(null), "nothing");
        eq(false, Ps2Files.bios(new byte[0]), "empty");
        eq(false, Ps2Files.bios(new byte[4 * mb]), "zeros");
        eq(false, Ps2Files.bios(image(512 << 10, 0, "RESET", "ROMVER")), "a PlayStation's size");
        eq(false, Ps2Files.bios(image(9 * mb, 0, "RESET", "ROMVER")), "too large");
        eq(false, Ps2Files.bios(image(4 * mb, 0, "RESET", "ROMDIR")), "no version");
        eq(false, Ps2Files.bios(image(4 * mb, 0, "RESETS", "ROMVER")), "another name");
        eq(false, Ps2Files.bios(image(4 * mb, 8, "RESET", "ROMVER")), "out of place");
        eq(false, Ps2Files.bios(image(4 * mb, 4 * mb - 16, "RESET")), "cut short");
        System.out.println("ok");
    }
}
