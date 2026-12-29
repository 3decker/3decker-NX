"""The Android renderer's vka_spv_rawflat (dm/gfx/vk_android/vka_spv_rawflat.inc, DM_VK_RAWFLAT): raw loads that each stand behind an if of their own, made one straight block.

The fixture is test_vk_gmem_direct's main as a fragment shader with two runs of ifs behind it, "long enough? load the word, else 0" (one-word loads over two addresses, then wide
loads whose other words are read too), as the library hands it over, then vka_spv_rawload, vka_spv_rawflat and vka_spv_rawgroup as csm_rl runs them. test_vk_gmem_cache's
interpreter runs it before and after: no load of the run made, some, all; addresses in one pool, in two, in none. The outputs are the same every time, and nothing is
read but a pool's bytes or the sink's."""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
VKA = HERE.parents[0] / 'vk_android'
sys.path.insert(0, str(HERE.parents[0] / 'tools'))
sys.path.insert(0, str(HERE))
import vk_android_spv as spv  # noqa: E402
from test_vk_gmem_direct import SHADER, outputs  # noqa: E402
from test_vk_gmem_helpers import pool_table  # noqa: E402

M = 0xffffffff
WORDS, WIDES = 11, 3
RUN = '    uint n = io.w[5], u = 7u;\n' + ''.join(f'''    uint l{k} = {"ab"[k % 3 == 2]}lo + {4 * k + 16}u, h{k} = {"ab"[k % 3 == 2]}hi + (l{k} < {4 * k + 16}u ? 1u : 0u), z{k} = {k % 2 * 9}u;
    if (n > {k}u) z{k} = gload(l{k}, h{k});
    u = u * 31u + z{k};
''' for k in range(WORDS)) + ''.join(f'''    uint wl{k} = blo + {16 * k + 64}u, wh{k} = bhi + (wl{k} < {16 * k + 64}u ? 1u : 0u), y{k} = 3u;
    if ((n & {1 << k}u) != 0u) {{ uint f = gwide(wl{k}, wh{k}); y{k} = f ^ g_w[1] * 5u ^ g_w[2]; }}
    u = u * 31u + y{k};
''' for k in range(WIDES)) + '    o3 ^= u;\n'
TOOL = '''#include <stdio.h>
#include <stdlib.h>
#include "vka_spvpatch.h"
static void out(const char *p, const uint32_t *w, size_t n) { FILE *f = fopen(p, "wb"); fwrite(w, 4, n, f); fclose(f); }
int main(int c, char **v) {   // <in.spv> <flat.spv> <grouped.spv>: ifs gone, calls grouped without and with it
    static uint32_t w[1 << 18]; FILE *f = fopen(v[1], "rb"); size_t n = fread(w, 4, 1 << 18, f), on = 0, tn = 0, gn = 0; fclose(f);
    char e[200] = ""; int k = 0, g = 0, a = 0, b = 0, i = 0; uint32_t *o = vka_spv_rawload(w, n, 1, &on, &k, e, sizeof e); if (!o) return puts(e), 1;
    free(vka_spv_rawgroup(o, on, 1, &gn, &g, &a));
    uint32_t *t = vka_spv_rawflat(o, on, &tn, &i); if (!t) return puts("no run"), 1;
    out(v[2], t, tn); uint32_t *z = vka_spv_rawgroup(t, tn, 1, &gn, &g, &b); if (!z) return puts("nothing grouped"), 1;
    out(v[3], z, gn); size_t x; int j; uint32_t *again = vka_spv_rawflat(t, tn, &x, &j);
    printf("%d %d %d %d", i, a, b, again != NULL); free(o); free(t); free(z); free(again); return 0;
}
'''


@unittest.skipUnless(shutil.which('glslangValidator') and shutil.which('spirv-val') and shutil.which('cc'), 'needs glslang, SPIRV-Tools and a C compiler')
class GmemFlat(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as t:
            d = Path(t)
            def do(*a):
                r = subprocess.run([str(x) for x in a], capture_output=True, text=True)
                assert r.returncode == 0, r.stdout + r.stderr
                return r.stdout
            text = SHADER.replace('@MORE@', RUN).replace('@IO@', 'readonly').replace('@PRE@', '')
            for f in ('gwide', 'gload'): text = text.replace(f'{f}(uint lo, uint hi)', f'{f}(const uint lo, const uint hi)')   # (by value, as the translator's)
            (d / 's.frag').write_text(text)
            do('glslangValidator', '-V', '--target-env', 'vulkan1.2', d / 's.frag', '-o', d / 's.spv')
            m = spv.Module((d / 's.spv').read_bytes())
            spv.promote_locals(m); spv.loop_pool_search(m)
            spv.cache_raw_loads(m, {next(v['id'] for v in m.resources() if v['binding'] == 0)})
            for c in [x for x in m.ins if x[0] & 0xffff == spv.OP_ACCESS_CHAIN]:   # the wide load through a pointer to the uvec4 itself, as the translator's
                p = next((x for x in m.ins if x[0] & 0xffff == spv.OP_CONVERT_U_TO_PTR and x[2] == c[3]), None)
                if not p or m.op(next(x[3] for x in m.ins if x[0] & 0xffff == spv.OP_TYPE_POINTER and x[1] == c[1])) != spv.OP_TYPE_VECTOR: continue
                p[1], p[2] = c[1], c[2]; m.ins.remove(c)
            cls.before = spv.Module(m.data()); (d / 'b.spv').write_bytes(m.data()); (d / 't.c').write_text(TOOL)
            do('cc', '-g', '-fsanitize=address,undefined', f'-I{VKA}', f'-I{VKA.parent}', '-o', d / 't', d / 't.c', *(VKA / f for f in ('vka_spvpatch.c', 'vka_spv_bcast.c')))
            cls.n = tuple(map(int, do(d / 't', d / 'b.spv', d / 'flat.spv', d / 'group.spv').split())); cls.after = {}
            for k in ('flat', 'group'):
                do('spirv-val', '--target-env', 'vulkan1.3', d / f'{k}.spv'); cls.after[k] = spv.Module((d / f'{k}.spv').read_bytes())

    def test_shape(self):
        ifs, alone, grouped, again = self.n
        self.assertEqual(ifs, WORDS + WIDES, 'every if of both runs is gone')
        self.assertGreaterEqual(grouped, alone + WORDS - 1, 'their loads are read in groups'); self.assertEqual(again, 0, 'nothing is left to do')

    def test_same_outputs(self):
        table, pools, sink = pool_table(300); cases = []   # (A, B, n)
        for p in (1, 151, 300):
            s_, e_, _ = pools[p - 1]; mid = (s_ + e_) // 2 & ~3; far = pools[(p * 7) % 300][0] + 64
            cases += [(mid, mid + 0x40, n) for n in (0, 1, 2, 5, 7, WORDS, M)] + [(mid, far, n) for n in (3, WORDS)] + [(e_ - 32, far, WORDS), (far, e_ - 24, 6), (s_ - 20, mid, WORDS)]
        mid = (pools[99][0] + pools[99][1]) // 2 & ~3
        cases += [(0, 0, 0), (0, 0, WORDS), (0, mid, 0), (0, mid, 5), (mid, 0, 2), (M << 32 | 0xfffffff4, mid, WORDS), (0xffffffff_ffffffff, 0xffffffff_ffffffff, 0)]
        for a, b, n in cases:
            io = {0: a & M, 1: a >> 32, 2: b & M, 3: b >> 32, 4: 1, 5: n}; r0 = []
            want = outputs(self.before, table, io, r0); seen = set(r0)
            for k, m in self.after.items():
                what = f'{k}, A {a:#x}, B {b:#x}, n {n}'; r1 = []
                self.assertEqual(outputs(m, table, io, r1), want, what)
                for addr, c in r1:
                    self.assertTrue((addr, c) in seen or sink <= addr and addr + c <= sink + 8192 or any(s_ + dl <= addr and addr + c <= e_ + dl for s_, e_, dl in pools), f'{what}: {c} bytes read at {addr:#x}')

    def test_no_buffer(self):
        """a run none of whose conditions hold: at most one search a run, not one a load (each reads the table about 20 times)"""
        table, pools, _ = pool_table(300)
        class Counted(list):
            def __getitem__(self, i): self.n += 1; return list.__getitem__(self, i)
        a = (pools[9][0] + pools[9][1]) // 2 & ~3; io = {0: a & M, 1: a >> 32, 2: a & M, 3: a >> 32, 4: 0, 5: 0}; n = {}
        for k, m in (('before', self.before), ('after', self.after['group'])):
            t = Counted(table); t.n = 0; outputs(m, t, io); n[k] = t.n
        self.assertLessEqual(n['after'], n['before'] + 50)


if __name__ == '__main__':
    unittest.main()
