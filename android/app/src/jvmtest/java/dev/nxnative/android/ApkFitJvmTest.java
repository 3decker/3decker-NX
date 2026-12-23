package dev.nxnative.android;

/** 3DECKER-NX: ApkFit, run by dm/tools/tests/test_android_usability.py */
public final class ApkFitJvmTest {
    private static void is(boolean want, String flavor, String gpu, int sdk) {
        if (ApkFit.standardFits(flavor, gpu, sdk) != want) throw new AssertionError(flavor + ", " + gpu + ", " + sdk);
    }

    public static void main(String[] a) {
        is(true, "legacy", "Adreno 740", 33);    // report #398
        is(true, "legacy", "Adreno (TM) 830", 37);   // report #377
        is(true, "mali", "Adreno 750", 34);
        is(false, "standard", "Adreno 740", 33);
        is(false, "legacy", "Adreno 650", 33);   // Vulkan 1.1 or 1.2 only with some makers' drivers
        is(false, "legacy", "Adreno 702", 34);
        is(false, "legacy", "Adreno 740", 32);   // Android 12: Legacy's
        is(false, "legacy", "Mali-G715", 35);
        is(false, "mali", "Immortalis-G925", 35);
        is(false, "legacy", null, 35);
        System.out.println("ok");
    }
}
