"""The submit's walk over a command list whose nested list (CallCommands) holds other data by then (vka_worker.c fence_syncs): it ends the nested list there and goes
on after the CALL. Without the check it added the data's "record size" to its pointer and read unmapped memory (Super Mario Party Jamboree, reports 746 and 747). The host's own
function, built for this computer."""
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
HARNESS = r"""
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "vka_cmdhandle.h"
#define die(...) abort()
#define VKA_GROW_RED(w, n, s) ((void)0)
#include "vka_grow.h"
uint64_t dm_guest_unmapped(uintptr_t a, size_t n) { (void)a; (void)n; return 0; }
static int reds;
#define VRED_ONCE(...) (reds++, printf(__VA_ARGS__), printf("\n"))
typedef struct { uint32_t op, size; } op_hdr;
%(ops)s
typedef struct { uint64_t fence; int fenced; } sync_t;
static void nvn_sync_submitted(sync_t *s, uint64_t f) { s->fence = f; s->fenced = 1; }
typedef struct { uint64_t val; uint32_t mode, value; } p_wait_event;
typedef struct { const uint8_t *p; uint64_t fence; } qs_wsnap;
typedef struct { int nwait, nws, w0done, w0kind; uint64_t w0fence, w0word; uint32_t w0mode, w0value; qs_wsnap *ws; int waited; } job_t;
typedef struct { int image; int64_t stride; } p_copy_stride; typedef struct { int unused; } p_copy_b2t;
static struct { int64_t row, img; } g_stg_q[1];
static void stg_copy(job_t *j, const p_copy_b2t *c, int64_t row, int64_t img) {}
static void vka_as_note(const void *a, uint64_t fence) {}
%(walk)s
static uint8_t *put(uint8_t *p, uint32_t op, uint32_t size, const void *v) { op_hdr h = {op, size}; memcpy(p, &h, 8); if (size > 8) memcpy(p + 8, &v, 8); return p + size; }
int main(void) {
    int sq = -1; static _Alignas(8) uint8_t outer[256], nested[256]; static sync_t in, after;
    uint8_t *p = put(outer, OP_CALL, 16, nested); p = put(p, OP_FENCE_SYNC, 16, &after); put(p, OP_END, 8, NULL);
    p = put(nested, OP_FENCE_SYNC, 16, &in); put(p, OP_END, 8, NULL);
    fence_syncs(outer, 5, 0, NULL, NULL, &sq);
    if (in.fence != 5 || after.fence != 5 || reds) { printf("a good list is not walked whole\n"); return 1; }
    static const uint32_t bad[][2] = {{0xffc16700u, 0xffc16700u}, {0xf0488edeu, 0x9031fu}, {0xb0268600u, 0x8b05b11au}, {OP_COUNT_, 16}, {OP_DRAW, 0}};
    for (unsigned i = 0; i < sizeof bad / sizeof *bad; i++) {
        memcpy(nested, bad[i], 8); in.fence = after.fence = 0; reds = 0; fence_syncs(outer, 6 + i, 0, NULL, NULL, &sq);
        if (in.fence || after.fence != 6 + i || reds != 1) { printf("other data %%u: in %%d after %%d lines %%d\n", i, (int)in.fence, (int)after.fence, reds); return 2; }
    }
    return 0;
}
"""


@unittest.skipUnless(shutil.which('cc'), 'no C compiler')
class RecordWalk(unittest.TestCase):
    def test_other_data_in_a_nested_list_ends_it(self):
        obj = (REPO / 'dm/gfx/nvn/nvn_obj.h').read_text(encoding='utf-8')
        ops = re.search(r'enum \{\s*OP_END,.*?OP_COUNT_\s*\};', obj, re.S).group(0)
        for v in ('vk_android',):
            with self.subTest(v), tempfile.TemporaryDirectory() as t:
                s = (REPO / 'dm/gfx' / v / 'vka_worker.c').read_text(encoding='utf-8')
                a = s.index('static void fence_syncs('); walk = s[a:s.index('\n}\n', a) + 3]
                src, exe = Path(t, 'w.c'), str(Path(t, 'w'))
                src.write_text(HARNESS % {'ops': ops, 'walk': walk}, encoding='utf-8', newline='')
                b = subprocess.run(['cc', '-std=gnu11', '-w', '-I', str(REPO / 'dm/gfx' / v), '-o', exe, str(src)], capture_output=True, text=True); self.assertEqual(b.returncode, 0, b.stderr)
                r = subprocess.run([exe], capture_output=True, text=True); self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_every_walk_checks_the_header_before_it_uses_it(self):
        for v in ('vk_android',):
            for f, n in (('vka_worker.c', 1), ('vka_exec.c', 5)):
                s = (REPO / 'dm/gfx' / v / f).read_text(encoding='utf-8')
                self.assertEqual((s.count('memcpy(&h, p, sizeof h)'), s.count('vka_rec_bad(h.op, h.size, OP_COUNT_)')), (n, n), f'{v}/{f}')


if __name__ == '__main__':
    unittest.main()
