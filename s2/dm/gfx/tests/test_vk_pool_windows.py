"""The Vulkan library's pool_windows (vk_android_spv.py, a profile's shader_pool_windows): raw global memory loads read through one pool table lookup a page.

main reads words through the translator's raw load helper (test_vk_gmem_cache.py) at the addresses PRAGMATA's shaders use: a 16-byte aligned base with constant offsets, the
same base with (X + c) & ~3 (a structured buffer's element: the sum is 32 bits wide, so it may wrap to the base's start), a base of any alignment, in one block, in
branches and in a loop, with stores to the same memory between two reads of one word. The evaluator (spv_eval.py) runs the module before and after over tables of
4 KiB pages mapped at random around the addresses, some in one long entry (with hints), some split at every page, some in no entry; the bases stand near the ends of pages and
the offsets near the wrap. Every load must give the same bits, in the same order as the stores."""
from pathlib import Path
import random
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[0] / 'tools'))
sys.path.insert(0, str(HERE))
import vk_android_spv as spv  # noqa: E402
from spv_eval import Machine, pool_table  # noqa: E402
from test_vk_gmem_cache import SHADER  # noqa: E402

SINK = 0x700000002000
HEAD = SHADER[:SHADER.index('uint plus1')].replace('uint g_last = 0u;', '''layout(set = 0, binding = 3, std140) uniform Cb { uvec4 v[8]; } cb;
#define LO (cb.v[0].x << 4)
#define HI (((cb.v[0].y << 4) | (cb.v[0].x >> 28)) & 0x1ffffu)
#define AT(b, h, o) (b) + (o), (h) + (((b) + (o)) < (b) ? 1u : 0u)
#define CAT(b, h, c) (b) + (c), (h) + (((b) + (c)) < (c) ? 1u : 0u)
#define X cb.v[0].z
#define DYN(c) gload(AT(LO, HI, (X + (c)) & 0xfffffffcu))
#define ROW(c) gload(AT(LO, HI, cb.v[0].w * 112u + (c)))
#define ANY(c) gload(AT(cb.v[1].x, cb.v[1].y, c))
uint g_last = 0u;''')
MAIN = HEAD + '''
void main()
{
    uint r[30];   // the words kept until the end: a store to io would end a run
    r[0] = gload(LO, HI); r[1] = gload(CAT(LO, HI, 4u)); r[2] = gload(AT(LO, HI, 12u)); r[3] = gload(AT(LO, HI, 20u));
    r[4] = gload(CAT(LO, HI, 0x214u)); r[5] = gload(AT(LO, HI, 0x218u)); r[6] = gload(AT(LO, HI, 4092u)); r[7] = gload(AT(LO, HI, 4104u));
    r[8] = DYN(0u); r[9] = DYN(4u); r[10] = DYN(72u); r[11] = DYN(80u); r[12] = DYN(6u); r[13] = DYN(2000u); r[14] = DYN(0xfffffff8u);
    r[15] = ROW(0u); r[16] = ROW(8u); r[17] = ROW(12u); r[18] = ROW(96u); r[19] = ROW(100u);
    r[20] = ANY(0u); r[21] = ANY(4u); r[22] = ANY(8u); r[23] = ANY(12u); r[24] = ANY(1000u);
    gstore(AT(LO, HI, 12u), 77u);
    r[25] = gload(AT(LO, HI, 8u)); r[26] = gload(AT(LO, HI, 12u));
    gstore(AT(LO, HI, (X + 72u) & 0xfffffffcu), 78u);
    r[27] = gload(AT(LO, HI, 12u)); r[28] = DYN(72u); r[29] = DYN(76u);
    for (uint i = 0u; i < 30u; i++) io.w[i] = r[i];
    if (cb.v[2].x > 5u) { io.w[30] = gload(AT(LO, HI, 32u)); io.w[31] = gload(AT(LO, HI, 36u)); io.w[32] = DYN(100u); }
    else { io.w[30] = gload(AT(LO, HI, 48u)); io.w[33] = DYN(104u); io.w[34] = gload(AT(io.w[30], 0u, 4u)); }
    for (uint i = 0u; i < 3u; i++) {
        io.w[40u + i] = gload(AT(LO, HI, 64u)) + gload(AT(LO, HI, i * 1372u + 8u)) + gload(AT(LO, HI, i * 1372u + 12u));
        gstore(AT(LO, HI, 64u), i);
    }
}
'''


def tables(rng, addresses):
    """Entries around the addresses: each page mapped or not, joined to the page before or not, a few entries megabytes long"""
    pages = sorted({(a >> 12) + d for a in addresses for d in (-1, 0, 1) if 0 <= (a >> 12) + d < 1 << 52})
    out, k = [], 1
    for p in pages:
        lo = p << 12
        if rng.random() < .2 or out and out[-1][1] > lo: continue
        if out and out[-1][1] == lo and rng.random() < .5: out[-1][1] += 4096; continue
        k += 1; out.append([lo, lo + 4096, (k << 36) + (rng.randrange(1 << 20) << 12)])
    for e, nxt in zip(out, [e[0] for e in out[1:]] + [1 << 63]):
        if rng.random() < .3: e[1] = min(nxt, e[1] + (5 << 20))
    return pool_table([tuple(e) for e in out], SINK)


def compare(before, after, table_var, helper, cases):
    """The cases (seeds) whose loads, stores or their order differ; and how many loads were compared, how many gave 0"""
    ids = [x[2] for x in before.ins if x[0] & 0xffff == spv.OP_FUNCTION_CALL and x[3] == helper]
    cb = next(v['id'] for v in before.resources() if v['binding'] == 3)
    bad, loads, zeros = [], 0, 0
    for c in cases:
        rng = random.Random(c)
        near = lambda: rng.choice((0, 16, 32, 512, 4080, 4096 - 544, rng.randrange(256) * 16))
        page = rng.choice((0, 1, 511, 512, 513, 0xfffff, 0x100000, rng.randrange(1 << 28)))
        base = (page << 12) + near(); x = rng.choice((0, 3, 100, 4000, -4, -8, -72, -76, -1000, -2004, -(base & 4095) - 40, rng.randrange(1 << 32))) & 0xffffffff
        other = rng.choice((base + 4090, 0xfffffff8, 0x1fffffffc, rng.randrange(1 << 34)))
        words = {(0, 0, 0): base >> 4 & 0xffffffff, (0, 0, 1): base >> 36, (0, 0, 2): x, (0, 0, 3): rng.choice((0, 1, 36, 37, 0xffffffff, 0x24924925, rng.randrange(1 << 32))),
                 (0, 1, 0): other & 0xffffffff, (0, 1, 1): other >> 32, (0, 2, 0): rng.randrange(12)}
        def machine(m, t, **k):
            r = Machine(m, table_var, t, c, ids, **k); r.store.update({(cb, i): v for i, v in words.items()}); return r.run()
        seen = set(); t = pool_table([], SINK)
        for _ in range(2): seen |= set(machine(before, t, watch=[helper]).addresses); t = tables(rng, seen)
        a, b = machine(before, t), machine(after, t)
        loads += len(a.got); zeros += sum(v == 0 for _, v in a.got)
        if a.got != b.got or a.log != b.log: bad.append(c)
    return bad, loads, zeros


@unittest.skipUnless(shutil.which('glslangValidator') and shutil.which('spirv-val'), 'needs glslang and SPIRV-Tools')
class PoolWindows(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as t:
            d = Path(t); (d / 's.comp').write_text(MAIN)
            r = subprocess.run(['glslangValidator', '-V', '--target-env', 'vulkan1.2', str(d / 's.comp'), '-o', str(d / 's.spv')], capture_output=True, text=True)
            assert r.returncode == 0, r.stdout + r.stderr
            m = spv.Module((d / 's.spv').read_bytes()); spv.promote_locals(m); spv.loop_pool_search(m)
            cls.before = m; cls.table = next(v['id'] for v in m.resources() if v['binding'] == 0)
            cls.helper = {v: k for k, v in m.names.items()}['gload(u1;u1;']
            cls.after = m.copy(); cls.n = spv.pool_windows(cls.after, {cls.table})
            (d / 'r.spv').write_bytes(cls.after.data())
            cls.val = subprocess.run(['spirv-val', '--target-env', 'vulkan1.3', str(d / 'r.spv')], capture_output=True, text=True)

    def test_valid(self): self.assertEqual(self.val.returncode, 0, self.val.stdout + self.val.stderr)

    def test_lookups(self):
        """every load replaced, the helper gone, and fewer lookups than half the loads"""
        count = lambda m, *f: sum(x[0] & 0xffff == spv.OP_FUNCTION_CALL and (not f or x[3] in f) for x in m.ins)
        self.assertEqual(self.n, count(self.before, self.helper))
        self.assertNotIn(self.helper, [x[2] for x in self.after.ins if x[0] & 0xffff == spv.OP_FUNCTION])
        self.assertLess(count(self.after) * 2, count(self.before))

    def test_same_words(self):
        bad, loads, zeros = compare(self.before, self.after, self.table, self.helper, range(150))
        self.assertEqual(bad, [])
        self.assertGreater(loads - zeros, 3000); self.assertGreater(zeros, 500)

    def test_nothing_to_do(self):
        m = self.after.copy(); d = m.data()
        self.assertEqual(spv.pool_windows(m, {self.table}), 0); self.assertEqual(m.data(), d)
        self.assertEqual(spv.pool_windows(self.before.copy(), set()), 0)


if __name__ == '__main__':
    unittest.main()
