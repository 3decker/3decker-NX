"""Mali: what a GPU hang's lines say of a fault address (vk_android_mali vka_freed.h, vka_mem.c, vka_exec.c): whether it was in pool memory given back, and the last indirect arguments.
FIFA 23's reports end at a read of an address that no line named."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

MALI = Path(__file__).resolve().parents[3] / 'dm/gfx/vk_android_mali'

MAIN = r'''
#include "vka_freed.h"
#include <assert.h>
#include <stdio.h>
static vkfr_ring r;
int main(void) {
    assert(!vkfr_find(&r, 0x5000));
    uint64_t a = vkfr_add(&r, 0x10000, 0x1000, 0x7000, 5, 100), b = vkfr_add(&r, 0x20000, 0x1000, 0x8000, 6, 200);
    assert(vkfr_find(&r, 0x10000)->id == a && vkfr_find(&r, 0x10fff)->id == a && !vkfr_find(&r, 0x11000) && !vkfr_find(&r, 0xffff));
    vkfr_done(&r, a); assert(vkfr_find(&r, 0x10010)->freed && !vkfr_find(&r, 0x20010)->freed);
    uint64_t c = vkfr_add(&r, 0x10000, 0x800, 0x9000, 7, 300);   // the same address again: the latest answers, the older one past its end
    assert(vkfr_find(&r, 0x10010)->id == c && vkfr_find(&r, 0x10900)->id == a);
    vkfr_add(&r, 0, 0x100000, 0, 8, 400); assert(vkfr_find(&r, 0x20010)->id == b);   // no device address: never an answer
    for (int i = 0; i < VKFR_N; i++) vkfr_add(&r, 0x1000000 + (uint64_t)i * 0x1000, 0x1000, 0, 9, 500);
    assert(!vkfr_find(&r, 0x20010) && vkfr_find(&r, 0x1000000) && vkfr_find(&r, 0x1000000 + (VKFR_N - 1) * 0x1000));
    vkfr_done(&r, b); for (int i = 0; i < VKFR_N; i++) assert(!r.e[i].freed);   // an entry overwritten meanwhile is not marked
    puts("ok"); return 0;
}
'''


class MaliHangLines(unittest.TestCase):
    def test_the_ring(self):
        cc = shutil.which('clang') or shutil.which('gcc')
        if not cc:
            self.skipTest('no C compiler for this system')
        with tempfile.TemporaryDirectory() as td:
            c, exe = Path(td) / 't.c', str(Path(td) / 't.exe')
            c.write_text(MAIN, encoding='utf-8')
            p = subprocess.run([cc, '-std=gnu11', '-Wall', '-Werror', '-I', str(MALI), str(c), '-o', exe], capture_output=True, text=True)
            self.assertEqual(p.returncode, 0, p.stderr)
            p = subprocess.run([exe], capture_output=True, text=True)
        self.assertEqual((p.returncode, p.stdout.strip()), (0, 'ok'), p.stderr)

    def test_the_engine_says_it(self):
        mem, dev, ex = ((MALI / f).read_text(encoding='utf-8') for f in ('vka_mem.c', 'vka_dev.c', 'vka_exec.c'))
        gone = mem[mem.index('static void mali_seg_destroy('):]
        gone = gone[:gone.index('\n}\n')]
        self.assertLess(gone.index('vkfr_done('), gone.index('vkFreeMemory('))
        self.assertIn('copy->freed_id = freed_note(&s, vka_fence_last());', mem)
        self.assertIn('vka_mem_describe_fault(ai[i].reportedAddress', dev)
        rep = ex[ex.index('void vka_exec_hang_report('):]
        self.assertIn('hang_parts();', rep[:rep.index('\n}\n')])


if __name__ == '__main__':
    unittest.main()
