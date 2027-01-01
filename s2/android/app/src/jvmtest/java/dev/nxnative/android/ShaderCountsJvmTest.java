package dev.nxnative.android;

import java.io.File;
import java.nio.file.Files;
import java.util.Objects;

/** ShaderCounts reads the shader build's own lines (test_shader_counts.py checks that the build still prints them so) */
final class ShaderCountsJvmTest {
    private static int n;
    private static void eq(Object want, Object actual) {
        if (!Objects.equals(want, actual)) throw new AssertionError("expected " + want + ", got " + actual);
        n++;
    }

    private static String of(String... lines) {
        ShaderCounts c = new ShaderCounts();
        for (String l : lines) c.line(l.trim());
        return c.text();
    }

    public static void main(String[] args) throws Exception {
        eq("shaders refused in Prepare: 0 of 12", of("shaders 12: ok 12, resumed the written library and checked every entry"));
        eq(null, of("progress 5 10 translate"));
        eq("shaders refused in Prepare: 0 of 300; compute 0 of 40", of("shaders 300: ok 300, ", "  by stage: cs 40/40, ps 200/200, vs 60/60"));
        String all = of("shaders 30000: ok 18124, translation failed 11876", "  by stage: cs 1135/13011, ps 9000/9000, vs 7989/7989",
                "  [translation failed] 11876  Metal image atomics require a statically resolved image handle.",
                "shaders the translator left something out of, they may draw wrongly: 773",
                "    700  Failed to find handle source for bindless access of type \"image2D\" (0123456789abcdef, 0123456789abcdee)",
                "     73  Failed to find handle source for bindless access of type \"sampler2D\" (0123456789abcdef)",
                "[RED] 11876 of 30000 shaders did not build: no library written (too many to go on without them)");
        eq("shaders refused in Prepare: 11876 of 30000; compute 11876 of 13011; 11876 for an image whose place was not found; made without one they use (place not found): images 700, textures 73", all);
        eq("shaders refused in Prepare: 3 of 30; compute 1 of 1", of("shaders 30: ok 27, spirv-val failed 3", "  by stage: cs 0/1, ps 27/29"));
        eq("shaders refused in Prepare: 2 of 9", of("[RED] translation failed: 2 shaders, e.g. 0123456789abcdef: x", "[RED] 2 of 9 shaders did not build: no library written (DMSH_VK_REQUIRE_ALL)"));
        eq("shaders refused in Prepare: 0 of 9; 7 kept from before, not in the count of those made without one", of("kept from older libraries: 7 shaders (the counts below are of the 2 translated here)", "shaders 9: ok 9, "));
        File d = Files.createTempDirectory("counts").toFile();
        eq(null, ShaderCounts.read(d));
        ShaderCounts.write(d, all); eq(all, ShaderCounts.read(d));
        ShaderCounts.write(d, null); eq(null, ShaderCounts.read(d)); eq(0, d.list().length);
        d.delete();
        System.out.println("ok " + n);
    }
}
