"""vka_grow.h: a table whose realloc fails keeps its entries and its size, and no table of the Vulkan hosts grows without a look at the answer."""
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest

import hostcc

VK = Path(__file__).resolve().parents[2] / 'gfx/vk_android'
TREES = [VK] + [d for d in (VK.parents[3] / 'dm/gfx/vk_android', VK.parents[3] / 'dm/gfx/vk_android_mali') if (d / 'vka_tex.c').exists()]

SOURCE = r'''
#include <assert.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
static int fail, calls, red;
static void *some(void *p, size_t n) { calls++; return fail ? NULL : realloc(p, n); }
#define VKA_GROW_REALLOC some
#define VKA_GROW_RED(what, n, size) red++
#define die(...) do { printf("stopped: " __VA_ARGS__); exit(7); } while (0)
#include "vka_grow.h"
typedef struct { int a; char pad[20]; } ent;
int main(int argc, char **argv) {
    (void)argv; ent *t = NULL; int cap = 0;
    for (int i = 0; i < 1000; i++) { assert(vka_grow(&t, &cap, i + 1, 16, sizeof *t, "t")); t[i].a = i; }
    assert(cap == 1024 && calls == 7);
    ent *was = t; fail = 1;
    assert(vka_grow(&t, &cap, 1024, 16, sizeof *t, "t") && !red);   // room already: memory is not asked for
    assert(!vka_grow(&t, &cap, 1025, 16, sizeof *t, "t") && red == 1 && t == was && cap == 1024);
    for (int i = 0; i < 1000; i++) assert(t[i].a == i);
    int64_t *r = NULL; int n = 0; fail = 0;
    assert(vka_grow0(&r, &n, 40, 16, sizeof *r, "r") && n == 64); for (int i = 0; i < 64; i++) { assert(!r[i]); r[i] = i; }
    fail = 1; assert(!vka_grow0(&r, &n, 65, 16, sizeof *r, "r") && n == 64 && r[63] == 63);
    fail = 0; assert(vka_grow0(&r, &n, 300, 16, sizeof *r, "r") && n == 512); for (int i = 0; i < 512; i++) assert(r[i] == (i < 64 ? i : 0));
    if (argc > 1) { fail = 1; vka_grow_must(&t, &cap, 5000, 16, sizeof *t, "x"); return 1; }
    free(t); free(r); return 0;
}
'''


class Grow(unittest.TestCase):
    @unittest.skipUnless(shutil.which('cc'), 'needs a C compiler')
    def test_a_failed_realloc_keeps_the_table(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / 'g.c').write_text(SOURCE)
            hostcc.run(['cc', '-std=gnu11', '-O1', '-g', '-fsanitize=address,undefined', '-Wall', '-Werror', '-I', VK, 'g.c', '-o', 'g'], cwd=tmp, check=True)
            subprocess.run([Path(tmp) / 'g'], check=True, timeout=30)
            out = subprocess.run([Path(tmp) / 'g', 'must'], capture_output=True, text=True, timeout=30)
            self.assertEqual((7, 'stopped: no memory for the table of x'), (out.returncode, out.stdout))

    def test_no_table_loses_its_old_memory(self):   # p = realloc(p, ...) with nothing that looks at p
        for d in TREES:
            for name in ('vka_tex.c', 'vka_exec.c', 'vka_draw.c', 'vka_mem.c', 'vka_worker.c'):
                for i, line in enumerate((d / name).read_text(encoding='utf-8').splitlines(), 1):
                    for m in re.finditer(r'(?<!\()([*\w.>\[\]-]+) = realloc\(([^,]+),', line):
                        self.assertNotEqual(m[1].lstrip('*'), m[2].lstrip('*'), f'{d.name}/{name}:{i}')

    def test_the_trees_have_the_same_file(self):
        self.assertEqual(1, len({(d / 'vka_grow.h').read_text(encoding='utf-8') for d in TREES}))


if __name__ == '__main__':
    unittest.main()
