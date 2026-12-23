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
        // unknown on either side: no warning
        eq(null, DriverGpu.wrong(null, "Mali-G715"));
        eq(null, DriverGpu.wrong("Adreno", null));
        eq(null, DriverGpu.wrong("Adreno", "SwiftShader"));
        System.out.println("ok");
    }
}
