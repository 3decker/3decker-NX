package dev.nxnative.android;

/** 3DECKER-NX: DriverGpu, run by dm/tools/tests/test_android_usability.py */
public final class DriverGpuJvmTest {
    private static void eq(Object want, Object got) { if (!java.util.Objects.equals(want, got)) throw new AssertionError("want " + want + ", got " + got); }

    public static void main(String[] a) {
        // what installed packages say of themselves
        eq("Adreno", DriverGpu.madeFor("turnip mrpurple T30", "", "Mesa", "vulkan.purple.so"));
        eq("Adreno", DriverGpu.madeFor("Mesa 26.1", "", "Mesa", "libvulkan_freedreno.so"));
        eq("Adreno", DriverGpu.madeFor("Qualcomm 840", null, "Qualcomm", "vulkan.adreno.so"));
        eq("Adreno", DriverGpu.madeFor("v26", "for a7xx", "Mesa", "vulkan.ad07XX.so"));
        eq("Adreno", DriverGpu.madeFor("Turnip 25", "Not for Mali phones", "Mesa", "libdriver.so"));
        eq("Mali", DriverGpu.madeFor("Mesa PanVK", "", "Mesa", "libvulkan_panfrost.so"));
        eq("Mali", DriverGpu.madeFor("panvk_faux123", "", "", "vulkan.so"));
        eq(null, DriverGpu.madeFor("My driver", "", "Mesa", "vulkan.so"));
        eq(null, DriverGpu.madeFor(null, null, null, null));
        // report #352: a Turnip on a Mali; the other way round; Samsung's and Google's GPUs take neither
        eq("Adreno", DriverGpu.wrong("Adreno", "Mali-G715"));
        eq("Mali", DriverGpu.wrong("Mali", "Adreno 740"));
        eq("Adreno", DriverGpu.wrong("Adreno", "Xclipse 940"));
        eq("Adreno", DriverGpu.wrong("Adreno", "PowerVR D-Series"));
        eq(null, DriverGpu.wrong("Adreno", "Adreno 830"));
        eq(null, DriverGpu.wrong("Mali", "Immortalis-G925"));
        // RADV is for Samsung's Xclipse only (its library vulkan.radeon.so; its name when the library says nothing)
        eq("Samsung Xclipse", DriverGpu.madeFor("RADV Xclipse (Mesa 27.0.0-devel-1fb017b)", "RADV for Samsung Xclipse GPUs", "Mesa", "vulkan.radeon.so"));
        eq("Samsung Xclipse", DriverGpu.madeFor("RADV", "", "Mesa", "libvulkan_freedreno_radv.so"));
        eq("Samsung Xclipse", DriverGpu.madeFor("Xclipse Hybrid v1.0.0", "", "", "driver.so"));
        eq(null, DriverGpu.wrong("Samsung Xclipse", "ANGLE ((Samsung Xclipse 940) on Vulkan 1.3.304)"));
        eq("Samsung Xclipse", DriverGpu.wrong("Samsung Xclipse", "Adreno 740"));
        eq("Samsung Xclipse", DriverGpu.wrong("Samsung Xclipse", "PowerVR D-Series"));
        eq("Mali", DriverGpu.wrong("Mali", "Xclipse 940"));
        // unknown on either side: no warning
        eq(null, DriverGpu.wrong(null, "Mali-G715"));
        eq(null, DriverGpu.wrong("Adreno", null));
        eq(null, DriverGpu.wrong("Adreno", "SwiftShader"));
        // another Adreno family: said in the lists (report #539)
        eq("Made for Adreno 7xx, this phone has Adreno 619: it can crash or look wrong. Pick one for your GPU.",
                DriverGpu.familyLine("Turnip Adreno 740 Mesa 26.1.6 SD8Gen2 Turbo", "26.1.6-kgsl-a7xx", "Adreno 619"));
        eq(null, DriverGpu.familyLine("Turnip Adreno 740 Mesa 26.1.6", "26.1.6-kgsl-a7xx", "Adreno 740"));
        eq(null, DriverGpu.familyLine("Turnip Adreno Driver T31v2", "27.0.0-T31v2-1.4.368", "Adreno 650"));   // names no family
        eq(null, DriverGpu.familyLine("Balemuni Apex v2 (Universal · Adreno 6xx/7xx/8xx)", "26.3.0", "Adreno 619"));
        eq(null, DriverGpu.familyLine("710 720 & 722 v4.8-sw", "27.0.0", "Adreno 810"));
        eq(null, DriverGpu.familyLine("Turnip a7xx", "1", null));
        // ... and asked about before it is used; an ignored warning is kept for that driver on that GPU and said in a report
        eq("Adreno 7xx", DriverGpu.family("Turnip Adreno 740 Mesa 26.1.6", "26.1.6-kgsl-a7xx", "Adreno 619"));
        eq(null, DriverGpu.family("Turnip Adreno 740 Mesa 26.1.6", "26.1.6-kgsl-a7xx", "Adreno 740"));
        eq(null, DriverGpu.family("Turnip a7xx", "1", "Mali-G715"));   // another maker's: its own question
        eq("T is made for Adreno 7xx and this phone has Adreno 619. Games can close or look wrong with it. If you ignore this warning, your reports will say so.",
                DriverGpu.familyNotice("T", "Adreno 7xx", "Adreno 619"));
        eq("Installed T, but not picked: it is made for Adreno 7xx. To use it anyway, pick it in the driver list.", DriverGpu.familyNotPicked("T", "Adreno 7xx"));
        eq(false, DriverGpu.ignoreKey("t1", "Adreno 619").equals(DriverGpu.ignoreKey("t2", "Adreno 619")));
        eq(false, DriverGpu.ignoreKey("t1", "Adreno 619").equals(DriverGpu.ignoreKey("t1", "Adreno 830")));
        eq("driver warning ignored by the player: made for Adreno 7xx, phone has Adreno 619", DriverGpu.ignoredLine("Adreno 7xx", "Adreno 619"));
        System.out.println("ok");
    }
}
