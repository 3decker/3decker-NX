"""3DECKER-NX: frame generation in the Legacy flavor (experimental). Legacy builds LSFG in (Mali still does not), and on a Vulkan 1.1 / 1.2 driver the host holds the
Lossless.dll modules' SPIR-V version and capabilities against the device before the chain is made (lsfg_modules_need, dm/gfx/vk_android/lsfg/lsfg_dll.c): what is
missing turns frame generation off for the run with a [RED] line and the "the GPU lacks ..." status the launcher shows the player. The C part runs where a host
compiler (cc) is; the rest reads the sources."""
import pathlib
import shutil
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[3]
VKA = ROOT / 'dm/gfx/vk_android'
APP = ROOT / 'android/app'

# Hand-made modules: the header (magic, version, generator, bound, schema), OpCapability rows (opcode 17, two words), then OpFunction (54) to end the scan
C = r'''
#include "lsfg.h"
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
static lsfg_module mod(uint32_t version, const uint32_t *caps, int n) {
    uint32_t *w = calloc(5 + 2u * n + 1, 4);
    w[0] = 0x07230203u; w[1] = version; w[3] = 10;
    for (int i = 0; i < n; i++) { w[5 + 2 * i] = 2u << 16 | 17u; w[6 + 2 * i] = caps[i]; }
    w[5 + 2 * n] = 1u << 16 | 54u;
    return (lsfg_module){280, (uint32_t)(6 + 2 * n), w};
}
int main(void) {
    char why[160], unk[160];
    const uint32_t a[] = {1, 9, 56, 49, 50}, b[] = {1, 9, 61, 64, 4433, 4242};
    lsfg_modules m = {2, {mod(0x10300, a, 5), mod(0x10000, b, 6)}};
    uint32_t ver, caps[16]; int nc;
    assert(lsfg_modules_scan(&m, &ver, caps, 16, &nc) && ver == 0x10300);
    assert(nc == 9 && caps[0] == 1 && caps[1] == 9 && caps[7] == 4242 && caps[8] == 4433);   /* sorted, each once: 1 9 49 50 56 61 64 4242 4433 */
    lsfg_devcaps full = {.spirv_max = 0x10600, .fp16 = 1, .ext_formats = 1, .write_no_fmt = 1, .sb16 = 1, .subgroup_ops = 0xff};
    assert(lsfg_modules_need(&m, &full, why, sizeof why, unk, sizeof unk) == 0);
    assert(!strcmp(unk, "4242"));   /* a capability the table does not know: reported, not held against the device */
    lsfg_devcaps d = full; d.spirv_max = 0x10000;   /* SPIR-V above what the device takes */
    assert(lsfg_modules_need(&m, &d, why, sizeof why, NULL, 0) == 1 && !strcmp(why, "SPIR-V 1.3 (the device takes up to 1.0)"));
    d = full; d.fp16 = 0;
    assert(lsfg_modules_need(&m, &d, why, sizeof why, NULL, 0) == 1 && !strcmp(why, "shaderFloat16 (SPIR-V capability Float16)"));
    d = full; d.subgroup_ops = 1;   /* basic only: no ballot */
    assert(lsfg_modules_need(&m, &d, why, sizeof why, NULL, 0) == 1 && strstr(why, "GroupNonUniformBallot"));
    d = full; d.sb16 = 0;
    assert(lsfg_modules_need(&m, &d, why, sizeof why, NULL, 0) == 1 && strstr(why, "storageBuffer16BitAccess"));
    d = full; d.write_no_fmt = 0;
    assert(lsfg_modules_need(&m, &d, why, sizeof why, NULL, 0) == 1 && strstr(why, "StorageImageWriteWithoutFormat"));
    m.m[1].words[0] = 0;   /* not SPIR-V */
    assert(lsfg_modules_need(&m, &full, why, sizeof why, NULL, 0) == 1 && !strcmp(why, "a shader that is not SPIR-V"));
    lsfg_modules_free(&m);
    puts("ok");
    return 0;
}
'''


class LegacyFrameGeneration(unittest.TestCase):
    @unittest.skipUnless(shutil.which('cc'), 'no host C compiler')
    def test_needs_of_the_modules(self):
        with tempfile.TemporaryDirectory() as d:
            src = pathlib.Path(d) / 't.c'
            src.write_text(C, encoding='utf-8', newline='')
            exe = pathlib.Path(d) / 't'
            subprocess.run(['cc', '-std=c11', '-D_GNU_SOURCE', '-Wall', '-Werror', '-I', str(VKA / 'lsfg'), str(src), str(VKA / 'lsfg/lsfg_dll.c'), '-o', str(exe)], check=True)
            self.assertEqual(subprocess.run([str(exe)], check=True, capture_output=True, text=True).stdout.strip(), 'ok')

    def test_legacy_builds_it_mali_does_not(self):
        g = (APP / 'build.gradle').read_text(encoding='utf-8')
        self.assertIn("def nxLsfg = !nxMali && providers.gradleProperty('nxLsfg')", g)
        self.assertNotIn('def nxLsfg = !nxOldAndroid', g)
        cm = (ROOT / 'android/host/CMakeLists.txt').read_text(encoding='utf-8')
        self.assertIn('if(NX_LSFG AND NOT NX_VK_MALI)', cm, 'ZeroFG comes with LSFG outside Mali')

    def test_legacy_device_check(self):
        fg = (VKA / 'vka_framegen.c').read_text(encoding='utf-8')
        legacy = fg.split('#ifdef NX_VK_LEGACY', 1)[1].split('#else', 1)[0]
        # a 1.1 device is never handed the 1.2 structure; it is asked through the structures of its own version
        self.assertNotIn('VkPhysicalDeviceVulkan12Features f12', legacy)
        for s in ('VkPhysicalDeviceShaderFloat16Int8Features', 'VkPhysicalDevice16BitStorageFeatures', 'VkPhysicalDeviceSubgroupProperties',
                  '.spirv_max = api >= VK_API_VERSION_1_3 ? 0x10600u : v12 ? 0x10500u : 0x10300u', 'lsfg_modules_need(&F.mods, &legacy_caps'):
            self.assertIn(s, legacy)
        self.assertIn('unavailable("the GPU lacks %s", why)', legacy, 'the status the launcher words for the player')
        self.assertIn('#ifdef NX_VK_LEGACY\n    if (!legacy_modules_ok()) return 0;\n#endif', fg)
        # the standard build keeps its own check as it was
        std = fg.split('#ifdef NX_VK_LEGACY', 1)[1].split('#else', 1)[1].split('#endif', 1)[0]
        self.assertIn('VkPhysicalDeviceVulkan12Features f12', std)
        dev = (VKA / 'vka_dev.c').read_text(encoding='utf-8')
        self.assertIn('int x_f16 = !dev_v12 && has_ext(de, nde, VK_KHR_SHADER_FLOAT16_INT8_EXTENSION_NAME);', dev)
        self.assertIn('x_eds2 = 0, x_f16 = 0 };', dev, 'never in the standard build')
        self.assertIn('const char *dext[35]', dev)

    def test_player_side(self):
        src = APP / 'src/main/java/dev/nxnative/android'
        lsfg = (src / 'Lsfg.java').read_text(encoding='utf-8')
        self.assertIn('static final boolean EXPERIMENTAL = "legacy".equals(BuildConfig.NX_FLAVOR);', lsfg)
        self.assertIn('return EXPERIMENTAL ? "Frame generation (experimental)" : "Frame generation";', lsfg)
        self.assertIn('static boolean on(Context c) { return prefs(c).getBoolean("lsfg", false); }', lsfg, 'off by default')
        game = (src / 'GameActivity.java').read_text(encoding='utf-8')
        self.assertIn('if (fgCannot < 0 || !Lsfg.EXPERIMENTAL || !BuildConfig.NX_LSFG', game)
        self.assertIn('Lsfg.title(), null).toggle(a, Lsfg.on(a, id)', (src / 'GameSettings.java').read_text(encoding='utf-8'))
        words = (APP / 'src/main/java/dev/peanuts/smooth/PlayerWords.java').read_text(encoding='utf-8')
        self.assertIn('if (why.startsWith("the GPU lacks")) return "Now: this phone\'s GPU cannot run it.";', words)
        for lang in ('es', 'pt'):
            t = (APP / f'src/main/assets/3decker-nx/i18n/{lang}.tsv').read_text(encoding='utf-8')
            self.assertIn('\nFrame generation (experimental)\t', t)
            self.assertIn("\nFrame generation is off for this game: this phone's GPU or driver lacks what it needs. Share log names what.\t", t)


if __name__ == '__main__':
    unittest.main()
