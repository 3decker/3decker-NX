"""3DECKER-NX: a game whose Vulkan did not start ends with its reason, not in a null pointer (reports 756, 769, 771): vka_need.h, the same file in the three engines,
built for the PC with stand-ins for vka.h; and each engine's first memory pool and first submission go through it"""
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ENGINES = [ROOT / d for d in ('dm/gfx/vk_android', 'dm/gfx/vk_android_mali', 's2/dm/gfx/vk_android')]
CC = shutil.which('clang') or shutil.which('gcc') or shutil.which('cc')

PROGRAM = r'''
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#ifdef _WIN32
#include <process.h>
#else
#include <unistd.h>
#endif
#define LOG(fmt, ...) ((void)fprintf(stderr, "[dm] " fmt "\n", ##__VA_ARGS__))
#define VRED(...) LOG("[RED] vk: " __VA_ARGS__)
static int g_up;
static int vka_init(void) { return g_up; }
@TABLE@
#include "vka_need.h"
static int refuse(int minor) { VSTOP("Vulkan instance %d.%d: the replay needs 1.3", 1, minor); }
static void fill(void) { void **p = (void **)&vk; for (size_t i = 0; i < sizeof vk / sizeof *p; i++) p[i] = &g_up; }
int main(int argc, char **argv) {
    const char *m = argc > 1 ? argv[1] : "";
    if (!strcmp(m, "lists")) {
        fill(); if (need_global() || need_instance() || need_device() || need_later(1)) return 1;
        vk.vkGetPhysicalDeviceFormatProperties = NULL; if (!need_instance() || strcmp(need_instance(), "vkGetPhysicalDeviceFormatProperties")) return 2;
        vk.vkCmdBeginRendering = NULL; if (need_later(0) || !need_later(1)) return 3;
        vk.vkWaitSemaphores = NULL; if (!need_later(0)) return 4;
        return 0;
    }
    if (!strcmp(m, "up")) g_up = 1;
    if (!strcmp(m, "refused")) { if (refuse(1)) return 5; }
    /* "guest": no device and no reason (the game draws with its own) */
    vka_need_up();
    puts("went on");
    return 0;
}
'''

# The standard engine's two version checks, cut out of vka_dev.c: the loader's and the device's
VERSIONS = r'''
#include <stdio.h>
#include <vulkan/vulkan_core.h>
static char g_init_why[400];
#define VSTOP(...) do { snprintf(g_init_why, sizeof g_init_why, __VA_ARGS__); return 0; } while (0)
#define VLOG(...) (g_said++)
static int g_said; static struct { VkPhysicalDeviceProperties props; } V;
static int loader(uint32_t api) {
@LOADER@    return 1;
}
static int device(uint32_t api) {
    V.props.apiVersion = api;
@DEVICE@    return 1;
}
int main(void) {
    if (loader(VK_API_VERSION_1_0) || g_said) return 1;
    if (!loader(VK_API_VERSION_1_1) || g_said != 1) return 2;   // Android 12
    if (!loader(VK_API_VERSION_1_3) || !loader(VK_API_VERSION_1_4) || g_said != 1) return 3;
    if (device(VK_API_VERSION_1_1) || device(VK_MAKE_API_VERSION(0, 1, 2, 300)) || !device(VK_MAKE_API_VERSION(0, 1, 3, 128))) return 4;
    return 0;
}
'''


class Need(unittest.TestCase):
    @unittest.skipUnless(CC, 'no C compiler')
    def test_android_12_loader(self):
        """A 1.1 loader does not stop the standard engine; a driver below 1.3 still does"""
        dev = (ENGINES[0] / 'vka_dev.c').read_text(encoding='utf-8'); dev = dev[dev.index('static int init_once(void) {'):]

        def standard(after):   # the #else of the first NX_VK_LEGACY block after a line
            b = dev[dev.index(after):]; b = b[b.index('#ifdef NX_VK_LEGACY'):b.index('#endif')]
            return b[b.index('#else\n') + 6:]
        src = VERSIONS.replace('@LOADER@', standard('vk.vkEnumerateInstanceVersion(&api);')).replace('@DEVICE@', standard('vk.vkGetPhysicalDeviceProperties(V.pd, &V.props);'))
        with tempfile.TemporaryDirectory() as t:
            c, exe = Path(t) / 'ver.c', Path(t) / 'ver.exe'
            c.write_text(src, encoding='utf-8')
            r = subprocess.run([CC, '-std=gnu17', '-w', f"-I{ROOT / 'dm/third_party/vulkan-headers/include'}", str(c), '-o', str(exe)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(subprocess.run([str(exe)]).returncode, 0)

    def test_the_same_file(self):
        self.assertEqual(len({(e / 'vka_need.h').read_text(encoding='utf-8').replace('#undef VSTOP\n', '') for e in ENGINES}), 1)

    def test_used(self):
        for e in ENGINES:
            with self.subTest(engine=str(e.relative_to(ROOT))):
                mem, ex, dev = ((e / f).read_text(encoding='utf-8') for f in ('vka_mem.c', 'vka_exec.c', 'vka_dev.c'))
                self.assertRegex(mem, r'void mtl_pool_add\(const void \*mem, uint64_t size\) \{\n    vka_need_up\(\);')
                self.assertRegex(ex, r'void mtl_prepare\(void\) \{ vka_need_up\(\);')
                body = dev[dev.index('static int init_once(void) {'):dev.index('\nint vka_init(void) {')]
                self.assertNotIn('return 0;', body, 'every way out of init_once keeps its reason (VSTOP)')
                table = (e / 'vka.h').read_text(encoding='utf-8')
                for f in re.findall(r'X\((vk\w+)\)', (e / 'vka_need.h').read_text(encoding='utf-8')):
                    self.assertIn(f'X({f})', table)

    @unittest.skipUnless(CC, 'no C compiler')
    def test_runs(self):
        head = ENGINES[0] / 'vka_need.h'
        names = sorted(set(re.findall(r'X\((vk\w+)\)', head.read_text(encoding='utf-8'))))
        with tempfile.TemporaryDirectory() as t:
            c, exe = Path(t) / 'need.c', Path(t) / 'need.exe'
            c.write_text(PROGRAM.replace('@TABLE@', 'static struct { ' + ' '.join(f'void *{n};' for n in names) + ' } vk;'), encoding='utf-8')
            r = subprocess.run([CC, '-std=gnu17', '-Wall', '-Werror', '-Wno-unused-function', f'-I{head.parent}', str(c), '-o', str(exe)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)

            def run(mode, **env):
                import os
                e = {k: v for k, v in os.environ.items() if k != 'DM_GLSLC_CAPTURE'}
                return subprocess.run([str(exe), mode], capture_output=True, text=True, env={**e, **env})
            self.assertEqual(run('lists').returncode, 0)
            for mode, env in (('up', {}), ('guest', {}), ('refused', {'DM_GLSLC_CAPTURE': 'x'})):
                r = run(mode, **env)
                self.assertEqual((r.returncode, r.stdout.strip()), (0, 'went on'), mode)
                self.assertNotIn('FATAL', r.stderr)
            r = run('refused')
            self.assertEqual((r.returncode, r.stdout), (43, ''))
            self.assertIn('[dm] FATAL Vulkan did not start on this phone: Vulkan instance 1.1: the replay needs 1.3\n', r.stderr.replace('\r', ''))
            rule = next(x.split('\t') for x in (ROOT / 'dm/tools/log_rules.tsv').read_text(encoding='utf-8').splitlines() if x.startswith('vulkan-start\t'))
            self.assertRegex(r.stderr, rule[2])


if __name__ == '__main__':
    unittest.main()
