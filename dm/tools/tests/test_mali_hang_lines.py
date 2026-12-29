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


PARTS = r'''
#include <stdint.h>
#include <stdio.h>
#include <string.h>
typedef int VkResult; enum { NCHUNK = 80, NSLOT = 8, QPS = 2 * (NCHUNK + 1), VK_QUERY_RESULT_64_BIT = 1 };
typedef struct { uint64_t draws, dispatches, copies, ind_draws, ind_dispatches, last_vs, last_fs, last_cs, last_ind; } part_info; typedef part_info m5b_part_t;
static part_info g_part_info[NSLOT][NCHUNK + 1]; static struct { uint64_t fence; } g_slot[NSLOT]; static uint8_t g_slot_ts[NSLOT]; static uint32_t g_slot_parts[NSLOT], g_slot_i, g_cur_slot, g_cur_part; static int g_nx;
static unsigned vka_slots(void) { return NSLOT; }
static uint64_t g_slot_frame[NSLOT]; static struct { int dev; } V; static int g_qp = 1, g_ready, g_asked;
static VkResult get(int d, int q, uint32_t at, uint32_t n, size_t sz, void *p, uint64_t st, int f) { (void)d; (void)q; (void)n; (void)sz; (void)p; (void)st; (void)f; g_asked++; return (int)(at % QPS / 2) < g_ready ? 0 : 1; }
static struct { VkResult (*get)(int, int, uint32_t, uint32_t, size_t, void *, uint64_t, int); } qf = {get};
static int words(uint64_t a, uint32_t *w) { if (a != 0x1000) return 0; for (int i = 0; i < 5; i++) w[i] = 0x30u + (uint32_t)i; return 1; }
static int plat_mem_read(uint64_t a, void *o, size_t n) { (void)n; return !words(a, o); }
static int vka_mem_gpu_words(uint64_t a, uint32_t *w, int n) { (void)n; return words(a, w); }
#define VRED(...) (printf(__VA_ARGS__), puts(""))
@LINE@
@PARTS@
int main(void) {
    (void)plat_mem_read; (void)vka_mem_gpu_words; g_slot_i = 4; g_cur_slot = 3; g_nx = (int)(g_cur_part = 5);   // slot 3 is being recorded; slot 2 holds fence 77, in 3 parts
    for (uint32_t p = 0; p < 6; p++) g_part_info[3][p] = (part_info){.draws = 100 + p};
    for (uint32_t p = 0; p < 3; p++) g_part_info[2][p] = (part_info){.draws = 10 + p, .ind_draws = 1, .last_ind = p == 1 ? 0x1000 : 0x2000};
    g_slot[2].fence = 77; g_slot_ts[2] = 1; g_slot_parts[2] = 3; g_ready = 1;
    puts("stalled"); hang_parts(77, 0); puts("lost"); g_asked = 0; hang_parts(77, 1); printf("asked %d\n", g_asked); return 0;
}
'''


def cut(text, start, end='\n}\n'):
    i = text.index(start)
    return text[i:text.index(end, i) + len(end)]


class MaliHangLines(unittest.TestCase):
    def test_which_parts_are_named(self):
        """No progress: the part of the stuck submission without a result, not the ones being recorded; a lost device is not asked. Both engines' own code"""
        cc = shutil.which('clang') or shutil.which('gcc')
        if not cc:
            self.skipTest('no C compiler for this system')
        for d in (MALI, MALI.with_name('vk_android')):
            ex = (d / 'vka_exec.c').read_text(encoding='utf-8')
            src = PARTS.replace('@LINE@', cut(ex, 'static void hang_part_line(')).replace('@PARTS@', cut(ex, 'static void hang_parts('))
            with tempfile.TemporaryDirectory() as td:
                c, exe = Path(td) / 't.c', str(Path(td) / 't.exe')
                c.write_text(src, encoding='utf-8')
                p = subprocess.run([cc, '-std=gnu11', '-Wall', '-Werror', '-Wno-unused-variable', '-Wno-unused-but-set-variable', '-Wno-sign-compare', str(c), '-o', exe], capture_output=True, text=True)
                self.assertEqual(p.returncode, 0, p.stderr)
                out = subprocess.run([exe], capture_output=True, text=True).stdout
            stalled, lost = out.split('lost\n')
            self.assertIn('the part without a result: frame 0 part 2: 11 draws (1 indirect)', stalled, d.name)
            self.assertIn('0x1000 holds 0x30 0x31 0x32 0x33 0x34', stalled)
            self.assertIn('the part before it, finished: frame 0 part 1: 10 draws', stalled)
            self.assertIn('0x2000, not readable', stalled)
            self.assertEqual(stalled.count('GPU hang:'), 2)
            self.assertEqual(lost.count('GPU hang:'), 4)
            self.assertIn('being recorded: frame 0 part 6: 105 draws', lost)
            self.assertIn('asked 0', lost)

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
        std = MALI.with_name('vk_android')
        self.assertEqual((MALI / 'vka_freed.h').read_bytes(), (std / 'vka_freed.h').read_bytes())
        self.assertIn('vka_mem_describe_fault(ai[i].reportedAddress', (std / 'vka_dev.c').read_text(encoding='utf-8'))
        mem, dev, ex = ((MALI / f).read_text(encoding='utf-8') for f in ('vka_mem.c', 'vka_dev.c', 'vka_exec.c'))
        gone = mem[mem.index('static void mali_seg_destroy('):]
        gone = gone[:gone.index('\n}\n')]
        self.assertLess(gone.index('vkfr_done('), gone.index('vkFreeMemory('))
        self.assertIn('copy->freed_id = freed_note(&s, vka_fence_last());', mem)
        self.assertIn('vka_mem_describe_fault(ai[i].reportedAddress', dev)
        rep = ex[ex.index('void vka_exec_hang_report('):]
        self.assertIn('hang_parts(fence, lost);', rep[:rep.index('\n}\n')])


if __name__ == '__main__':
    unittest.main()
