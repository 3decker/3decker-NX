// 3DECKER-NX: DriverAdvice on the JVM (peanuts/tests/test_driver_page.py); prints "ok <n>" or throws
package dev.peanuts.ui;

public final class DriverAdviceJvmTest {
    private static int n;
    private static final String R4 = "Turnip v27.0.0-R4-patched (StevenMXZ)", STEVEN = "StevenMXZ/Adreno-Tools-Drivers";

    private static void eq(Object want, Object got) {
        n++;
        if (!String.valueOf(want).equals(String.valueOf(got))) throw new AssertionError("\nwant: " + want + "\n got: " + got);
    }

    private static DriverAdvice.Advice of(String gpu) { return DriverAdvice.advise(gpu, 36, "standard"); }

    public static void main(String[] a) {
        // Adreno 825, 830 and 840: StevenMXZ's R4-patched, by the players' reports; how sure differs
        for (String gpu : new String[] {"Adreno 825", "Adreno (TM) 830", "Adreno 840"}) {
            DriverAdvice.Advice d = of(gpu);
            eq(false, d.system); eq(R4, d.en); eq(R4, d.es); eq(STEVEN, d.repo);
            String model = gpu.replaceAll("\\D", "");
            eq(true, d.whyEn.contains("Adreno " + model + " phones") && d.whyEs.contains("Adreno " + model));
            eq(true, d.altEn.contains("system driver") && d.altEs.contains("driver del sistema"));
            // that very build, not any Turnip
            eq(true, DriverAdvice.fits(d, "Turnip v27.0.0-R4-patched"));
            eq(false, DriverAdvice.fits(d, "Turnip Adreno Driver T31v2 (@Mr_Purple_666)"));
            eq(false, DriverAdvice.fits(d, "Turnip v27.0.0-R4"));
            eq(false, DriverAdvice.fits(d, null));
        }
        eq(DriverAdvice.LOW, of("Adreno 825").confidence);
        eq(DriverAdvice.MEDIUM, of("Adreno 840").confidence);
        // the other 8xx as before: the phone's own first
        for (String gpu : new String[] {"Adreno 810", "Adreno 829"}) { eq(true, of(gpu).system); eq(DriverAdvice.LOW, of(gpu).confidence); eq(STEVEN, of(gpu).repo); }
        // and the tested ones keep theirs
        eq("Turnip 27.0.0-R2 (StevenMXZ)", of("Adreno 650").en);
        eq("Turnip (27.0, such as Mr. Purple T31 or StevenMXZ 27.0.0)", of("Adreno 740").en);
        eq(of("Adreno 740").en, of("Adreno 750").en);

        // Samsung Xclipse: the phone's own stays the advice; RADV is only offered to test, where its zip can load (Android 14, its minApi 34), in every APK
        for (String flavor : new String[] {"standard", "legacy", "mali"}) {
            DriverAdvice.Advice x = DriverAdvice.advise("ANGLE ((Samsung Xclipse 940) on Vulkan 1.3.304)", 34, flavor);
            eq(true, x.system); eq("System driver", x.en); eq(DriverAdvice.LOW, x.confidence); eq("JimVulkan/radv-xclipse", x.repo);
            eq(true, x.altEn.startsWith("To test") && x.altEs.startsWith("Para probar"));
            eq(false, DriverAdvice.fits(x, "RADV Xclipse (Mesa 27.0.0-devel-1fb017b)"));
            DriverAdvice.Advice old = DriverAdvice.advise("Samsung Xclipse 920", 33, flavor);
            eq(true, old.system); eq(null, old.repo); eq(true, old.altEn.contains("Android 14") && old.altEs.contains("Android 14"));
        }
        eq(null, of("PowerVR D-Series DXT-48-1536").repo);
        eq(null, of(null)); eq(null, of(" "));
        System.out.println("ok " + n);
    }
}
