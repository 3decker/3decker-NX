package dev.nxnative.android;

/** 3DECKER-NX: which phones are shown Xbox 360 (X360Phone), on the JVM (dm/tools/tests/test_android_x360.py) */
public final class X360PhoneJvmTest {
    private static void check(boolean ok, String what) { if (!ok) throw new AssertionError(what); }

    public static void main(String[] a) {
        long gb8 = X360Phone.memory("MemTotal:        7654321 kB"), gb6 = X360Phone.memory("MemTotal:        5765432 kB");
        check(gb8 == 7654321L << 10, "memory");
        check(X360Phone.memory("MemFree: 12 kB") == 0 && X360Phone.memory(null) == 0 && X360Phone.memory("") == 0, "not memory");
        check(X360Phone.adreno("Adreno740v2") == 740 && X360Phone.adreno("Adreno (TM) 830") == 830, "adreno");
        check(X360Phone.adreno("Mali-G715") == 0 && X360Phone.adreno("") == 0 && X360Phone.adreno(null) == 0, "not adreno");
        check(X360Phone.adreno("AdrenoX1-85") == 0 && X360Phone.adreno("Adreno7400") == 0, "another row");
        check(X360Phone.fits(33, gb8, "Adreno740v2", "SM8550"), "8 Gen 2");
        check(X360Phone.fits(35, gb8, "Adreno (TM) 750", ""), "8 Gen 3");
        check(!X360Phone.fits(33, gb6, "Adreno740v2", "SM8550"), "6 GB");
        check(!X360Phone.fits(28, gb8, "Adreno740v2", "SM8550"), "Android 9");
        check(!X360Phone.fits(33, gb8, "Adreno730v2", "SM8475"), "8+ Gen 1");
        check(!X360Phone.fits(33, gb8, "Adreno660v2", "SM8350"), "888");
        check(X360Phone.fits(34, gb8, "", "SM8750-AB"), "the chip, when the GPU is not said");
        check(!X360Phone.fits(34, gb8, "", "MT6989") && !X360Phone.fits(34, gb8, null, null), "not known");
        check(!X360Phone.fits(34, gb8, "Adreno730", "SM8550"), "the GPU's own word first");
        System.out.println("ok");
    }
}
