"""3DECKER-NX: vka_shader_by_key (the prewarm lists' shaders) and a key the game's library lacks: NULL with no "its draws are skipped" line, since no draw asked for it (reports
#2093 and #2103: 64 such lines for a list's records of another version of the game). The function as it is in both Vulkan hosts, compiled with stand-ins for what it calls."""
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
CC = shutil.which('clang') or shutil.which('gcc') or shutil.which('cc')
STUBS = r'''
#include <stdint.h>
#include <stdio.h>
#include <stddef.h>
typedef struct { int id; } vka_shader; typedef struct { uint64_t key; } vka_shlib; typedef int dmsh_vk_entry;
static struct { int memu; } V; static vka_shlib g_lib = {1}, g_mod = {2}; static int g_state = 1, g_made; static const vka_shlib *g_from;
static int g_mu; static void pthread_mutex_lock(int *m) { (void)m; } static void pthread_mutex_unlock(int *m) { (void)m; }
static int lib_load(void) { return g_state; }
static const dmsh_vk_entry *vka_shlib_find(const vka_shlib *L, uint64_t key) { static const dmsh_vk_entry e; return L->key == key ? &e : NULL; }
static const dmsh_vk_entry *lib_find(uint64_t key, const vka_shlib **L) { const dmsh_vk_entry *e = vka_shlib_find(*L = &g_lib, key); if (!e && (e = vka_shlib_find(&g_mod, key))) *L = &g_mod; return e; }
static vka_shader *vka_memu_by_key(uint64_t key) { static vka_shader d; return key == 3 ? &d : NULL; }
static vka_shader *vka_shader_make(const vka_shlib *L, uint64_t key) { static vka_shader s; (void)key; g_made++; g_from = L; return &s; }
'''
MAIN = r'''
int main(void) {
    if (!vka_shader_by_key(1) || g_made != 1 || g_from != &g_lib) return 1;     // the game's library
    if (!vka_shader_by_key(2) || g_made != 2 || g_from != &g_mod) return 2;     // a mod's
    if (vka_shader_by_key(9) || g_made != 2) return 3;                          // in neither: not made, so nothing is logged for it
    V.memu = 1; if (!vka_shader_by_key(3) || g_made != 2) return 4;             // a mesh shader's form
    g_state = 0; if (vka_shader_by_key(1) || g_made != 2) return 5;             // no library
    return 0;
}
'''


@unittest.skipUnless(CC, 'no C compiler')
class ByKey(unittest.TestCase):
    def test_a_key_the_library_lacks_is_not_made(self):
        for host in ('vk_android', 'vk_android_mali'):
            with self.subTest(host=host), tempfile.TemporaryDirectory() as t:
                src = (REPO / 'dm/gfx' / host / 'vka_shader.c').read_text(encoding='utf-8')
                fn = re.search(r'^vka_shader \*vka_shader_by_key\(uint64_t key\) \{.*?^\}', src, re.M | re.S)
                assert fn
                c, exe = Path(t) / 't.c', Path(t) / 't.exe'
                c.write_text(STUBS + fn[0] + MAIN, encoding='utf-8', newline='')
                subprocess.run([str(CC), '-std=gnu11', '-o', str(exe), str(c)], check=True, capture_output=True, text=True, timeout=120)
                self.assertEqual(subprocess.run([str(exe)], timeout=60).returncode, 0)


if __name__ == '__main__': unittest.main()
