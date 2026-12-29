"""vka_spv_widecb (vk_android/vka_spv_widecb.inc, DM_VK_WIDECB): neighbouring words of a constant buffer read through its handle, four at a time.

The reads of test_vk_buffer_loads.py after buffer_loads, here with offsets that are an index times 16 plus constants, patched by the C function: every word is the same, no read
leaves its pool, the joined words cost one read, and words at an index that is no multiple of 16, in another window or alone stay as they are."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

import test_vk_buffer_loads as B
from test_vk_buffer_loads import M, calls, pack, pool_table, run, spv, word_at

VKA = Path(__file__).resolve().parents[1] / 'vk_android'
TOOL = r'''
#include "vka_spvpatch.h"
#include <stdio.h>
#include <stdlib.h>
int main(int c, char **v) { (void)c; static uint32_t w[1 << 20]; FILE *f = fopen(v[1], "rb"); size_t n = fread(w, 4, 1 << 20, f), on; fclose(f); int r, k;
    uint32_t *e = malloc(n * 4); for (size_t i = 0; i < n; i++) e[i] = w[i];
    uint32_t *o = vka_spv_widecb(e, n, &on, &r, &k); printf("%d %d\n", r, k); if (!o) return 0; f = fopen(v[2], "wb"); fwrite(o, 4, on, f); fclose(f); free(o); free(e); return 0; }
'''
# (handle, index, offset): i is a multiple of 16, j any word
# windows: 0 i 0..12 (4 words), 1 i 4 12 (2), 0 i 16 24 (2), 0 at 0x20 (2); alone: j twice, i - 4, i + 64
READS = [(0, 'i', 0), (1, 'i', 4), (0, 'i', 12), (0, 'i', 16), (1, 'i', 12), (0, 'i', 4), (0, 'i', 8), (0, 'i', 24), (0, None, 0x24), (0, None, 0x20), (1, 'j', 0), (1, 'j', 4), (0, 'i', -4), (1, 'i', 64)]


@unittest.skipUnless(shutil.which('glslangValidator') and shutil.which('spirv-val') and shutil.which('cc'), 'needs glslang, SPIRV-Tools and a C compiler')
class WideCbuf(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as t:
            d = Path(t); main = B.MAIN
            try:
                B.MAIN = ('void main()\n{\nuint lo0 = io.w[0], hi0 = io.w[1], lo1 = io.w[2], hi1 = io.w[3], i = (io.w[4] << 4) & 0xfffffffcu, j = io.w[5];\n'
                          + ''.join(B.read(16 + k, *r) for k, r in enumerate(READS)) + '@MORE@}\n')
                m, tables = B.build(d)
            finally: B.MAIN = main
            spv.buffer_loads(m, tables)
            for c in [x for x in m.ins if x[0] & 0xffff == spv.OP_ACCESS_CHAIN]:   # each word through a pointer to the word itself, as the translator's, not to a block that holds it
                p = next((x for x in m.ins if x[0] & 0xffff == spv.OP_CONVERT_U_TO_PTR and x[2] == c[3]), None)
                if p: p[1], p[2] = c[1], c[2]; m.ins.remove(c)
            u32 = next(x[1] for x in m.ins if x[0] == 4 << 16 | 21 and x[2:] == [32, 0]); pt, var = m.header[3], m.header[3] + 1; ids = var + 1   # a load of its own at the start of every function, as vka_memu_pair.inc adds
            f0 = next(k for k, x in enumerate(m.ins) if x[0] & 0xffff == 54); out = m.ins[:f0] + [[4 << 16 | 32, pt, 6, u32], [4 << 16 | 59, pt, var, 6]]; new = False
            for x in m.ins[f0:]:
                op = x[0] & 0xffff; new |= op == 54
                if new and op not in (54, 55, 59, 248): out.append([4 << 16 | 61, u32, ids, var]); ids += 1; new = False
                out.append(x)
            for x in out:
                if x[0] & 0xffff == 15: x.append(var); x[0] += 1 << 16   # (the entry point lists it)
            m.ins[:] = out; m.header[3] = ids
            cls.before = spv.Module(m.data()); (d / 'b.spv').write_bytes(m.data()); (d / 't.c').write_text(TOOL)
            def do(*a):
                r = subprocess.run([str(x) for x in a], capture_output=True, text=True); assert r.returncode == 0, r.stdout + r.stderr
                return r.stdout
            do('cc', '-g', '-fsanitize=address,undefined', f'-I{VKA}', f'-I{VKA.parent}', '-o', d / 't', d / 't.c', VKA / 'vka_spvpatch.c', VKA / 'vka_spv_bcast.c')
            cls.n = tuple(map(int, do(d / 't', d / 'b.spv', d / 'a.spv').split()))
            do('spirv-val', '--target-env', 'vulkan1.2', d / 'a.spv')
            cls.after = spv.Module((d / 'a.spv').read_bytes())

    def test_joined(self):
        self.assertEqual(self.n, (4, 10))
        self.assertEqual(sorted(calls(self.after).values()), [2, 4, len(READS) - 10], 'two lookups, the wide reads, the words left alone')

    def test_same_words(self):
        table, pools, _ = pool_table(300); sink = table[6] | table[7] << 32
        s, _, dl = pools[150]; e = pools[151][0]
        table[151 * 8 + 2:151 * 8 + 4] = [e & M, e >> 32]; pools[150] = (s, e, dl)   # pool 151 ends where pool 152 starts
        s1, e1, _ = pools[0]; e99 = pools[98][1]
        H = [pack(s1, 0x10000), pack(e99 - 0x100, 0x100), pack(e99 - 0x100, 0x10000), pack(e - 0x20, 0x10000), pack(e - 0x30, 0x40), pack(e99 + 0x100, 0x100), pack(0, 0x100), pack(s1, 0), pack(s1, 0x10), pack(1 << 48, 0x1000)]
        for k, h0 in enumerate(H):
            for h1 in (H[(k * 3 + 1) % len(H)], h0):
                for i in (0, 1, 2, 3, 14, 15, 16, 0xfff, 0x1000, 0x0fffffff, 0x08000000):
                    io = {0: h0[0], 1: h0[1], 2: h1[0], 3: h1[1], 4: i, 5: i * 4 + 4}; seen = []
                    self.assertEqual(run(self.after, table, io, reads=seen), run(self.before, table, io), f'{h0} {h1} {i:#x}')
                    for at, n in seen:
                        self.assertEqual(at % n, 0); self.assertTrue(sink <= at and at + n <= sink + 8192 or any(a + x <= at and at + n <= b + x for a, b, x in pools), f'{n} bytes read outside every pool: {at:#x}')


if __name__ == '__main__': unittest.main()
