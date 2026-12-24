"""vka_spv_quad_swap (dm/gfx/vk_android/vka_spv_bcast.c) and vka_spv_merge_ifs (vka_spvpatch.c), run on small modules before and after by an evaluator of 64 lanes.
Quad swaps: a helper's scalar shuffle of (lane & 96) | ((lane & 31) ^ p) with p 1, 2 or 3 at every call goes, with another p or an unknown one it stays beside the swaps, another
mask is left alone. Merged ifs: a run on one condition (also through select / != 0 and two nots) becomes one if with the same results, decorations follow the copies, and an
atomic or another condition between two ifs ends the run. Built with the host's C compiler; spirv-val is used where it is installed."""
import shutil
import struct
import subprocess
import tempfile
from pathlib import Path
import unittest

REPO = Path(__file__).resolve().parents[3]
VK = REPO / 'dm/gfx/vk_android'
MAIN = r'''
#include "vka_spvpatch.h"
#include <stdio.h>
#include <stdlib.h>
int main(int c, char **v) {
    FILE *f = fopen(v[2], "rb"); fseek(f, 0, SEEK_END); long n = ftell(f); rewind(f);
    uint32_t *w = malloc(n); if (fread(w, 1, n, f) != (size_t)n) return 2; fclose(f);
    size_t on = 0; int a = 0, b = 0; char err[256]; uint32_t *o = (v[1][0] == 'q' ? vka_spv_quad_swap : vka_spv_merge_ifs)(w, n / 4, &on, &a, &b, err, sizeof err);
    if (!o) { fprintf(stderr, "%s", err); return 3; }
    printf("%d %d\n", a, b); f = fopen(v[3], "wb"); fwrite(o, 4, on, f); fclose(f); return 0;
}
'''
M = 0xffffffff


def ins(op, *a): return [(len(a) + 1) << 16 | op, *a]


def walk(data):
    w = struct.unpack(f'<{len(data) // 4}I', data); i = 5
    while i < len(w):
        yield w[i] & 0xffff, w[i + 1:i + (w[i] >> 16)]; i += w[i] >> 16


# ids: 1 main, 2 void, 3 fn type, 4 uint, 5 bool, 6 int, 8 the lane variable, 9 its pointer type, 10 ptr Function uint, 11 float, 12 ptr Private uint, 13 the Private result, 20.. constants 0..
def head(extra=()):
    w = ins(17, 1) + ins(17, 61) + ins(17, 65) + ins(14, 0, 1) + ins(15, 5, 1, *struct.unpack('<2I', b'main\0\0\0\0'), 8) + ins(16, 1, 17, 64, 1, 1) + ins(71, 8, 11, 41) + list(extra)
    w += ins(19, 2) + ins(33, 3, 2) + ins(21, 4, 32, 0) + ins(20, 5) + ins(21, 6, 32, 1) + ins(32, 9, 1, 4) + ins(32, 10, 7, 4) + ins(22, 11, 32) + ins(32, 12, 6, 4)
    for v in range(8): w += ins(43, 4, 20 + v, v)
    return w + ins(43, 4, 15, 72) + ins(43, 4, 28, 96) + ins(43, 4, 29, 31) + ins(33, 14, 4, 4, 4) + ins(59, 9, 8, 1) + ins(59, 12, 13, 6)


def swap_module(ps, mask=28):
    """Private result = the sum over ps of helper(lane * 7, p); p None: the lane itself, no constant"""
    w = head() + ins(54, 2, 1, 0, 3) + ins(248, 40) + ins(61, 4, 41, 8) + ins(132, 4, 42, 41, 27); acc, n = 20, 60
    for p in ps:
        w += ins(57, 4, n, 30, 42, 41 if p is None else 20 + p) + ins(128, 4, n + 1, acc, n); acc = n + 1; n += 2
    w += ins(62, 13, acc) + ins(253) + ins(56)
    w += ins(54, 4, 30, 0, 14) + ins(55, 4, 31) + ins(55, 4, 32) + ins(248, 33) + ins(61, 4, 34, 8) + ins(199, 4, 35, 34, 29) + ins(198, 4, 36, 35, 32) + ins(61, 4, 37, 8)
    w += ins(199, 4, 38, 37, mask) + ins(197, 4, 39, 38, 36) + ins(345, 4, 50, 23, 31, 39) + ins(254, 50) + ins(56)
    return struct.pack(f'<{5 + len(w)}I', 0x07230203, 0x00010300, 0, 200, 0, *w)


def ifs_module(case='run'):
    """Six ifs in a row on lane & 1: each multiplies or adds a local, a load / store and an add between them; `case` puts something else before the fourth"""
    w = head(ins(71, 72, 42) if case == 'deco' else ()) + ins(54, 2, 1, 0, 3) + ins(248, 40) + ins(59, 10, 41, 7) + ins(59, 10, 42, 7)
    w += ins(61, 4, 43, 8) + ins(199, 4, 44, 43, 21) + ins(171, 5, 45, 44, 20) + ins(62, 41, 43) + ins(62, 42, 27); n = 60
    for i in range(6):
        c = 45
        if i == 1: w += ins(169, 4, n, 45, 25, 20) + ins(171, 5, n + 1, n, 20); c = n + 1
        if i == 2: w += ins(168, 5, n, 45) + ins(168, 5, n + 1, n); c = n + 1
        if i == 3 and case == 'other': w += ins(170, 5, n, 43, 24); c = n
        if i == 3 and case == 'atomic': w += ins(225, 22, 15)   # (a memory barrier)
        w += ins(61, 4, n + 2, 41) + ins(128, 4, n + 3, 43, 20 + i) + ins(247, n + 6, 0) + ins(250, c, n + 5, n + 6)
        w += ins(248, n + 5) + ins(132, 4, n + 7, n + 2, 23) + ins(128, 4, n + 8, n + 7, n + 3) + ins(62, 41, n + 8) + ins(249, n + 6) + ins(248, n + 6)
        w += ins(61, 4, n + 9, 42) + ins(128, 4, n + 10, n + 9, n + 2) + ins(62, 42, n + 10); n += 12
    w += ins(61, 4, n, 41) + ins(61, 4, n + 1, 42) + ins(198, 4, n + 2, n, n + 1) + ins(62, 13, n + 2) + ins(253) + ins(56)
    return struct.pack(f'<{5 + len(w)}I', 0x07230203, 0x00010300, 0, 200, 0, *w)


def run(data):
    """The Private result of each of 64 lanes: every lane goes alone, a subgroup operation computes its value on the lane it reads"""
    L = list(walk(data)); K, lab, fn = {}, {}, {}
    for i, (op, a) in enumerate(L):
        if op == 43: K[a[1]] = a[2]
        if op == 248: lab[a[0]] = i
        if op == 54: fn[a[1]] = i
    def call(f, args, lane, mem):   # args: functions of the lane, as every value
        i = fn[f] + 1; R = {k: (lambda _, v=v: v) for k, v in K.items()}; args = list(args); prev = cur = None
        while True:
            op, a = L[i]; i += 1; g = lambda k, x=lane: R[a[k]](x)
            if op == 55: R[a[1]] = args.pop(0)
            elif op == 248:
                prev, cur, new = cur, a[0], {}
                while L[i][0] == 245:
                    p = L[i][1]; new[p[1]] = next(R[p[k]] for k in range(2, len(p), 2) if p[k + 1] == prev); i += 1
                R.update(new)
            elif op == 249: i = lab[a[0]]
            elif op == 250: i = lab[a[1] if g(0) else a[2]]
            elif op == 253: return None
            elif op == 254: return R[a[0]]
            elif op == 62: mem[a[0]] = R[a[1]]
            elif op == 61: R[a[1]] = (lambda x: x) if a[2] == 8 else mem[a[2]]
            elif op == 57:
                R[a[1]] = call(a[2], [R[x] for x in a[3:]], lane, mem)
            elif op in (59, 225, 247): pass
            elif op == 345: R[a[1]] = lambda x, v=R[a[3]], k=R[a[4]]: v(k(x))
            elif op == 366: R[a[1]] = lambda x, v=R[a[3]], d=K[a[4]] + 1: v(x ^ d)
            elif op == 169: R[a[1]] = lambda x, c=R[a[2]], t=R[a[3]], e=R[a[4]]: t(x) if c(x) else e(x)
            elif op == 168: R[a[1]] = lambda x, c=R[a[2]]: not c(x)
            else:
                h = {128: lambda p, q: p + q & M, 132: lambda p, q: p * q & M, 170: lambda p, q: p == q, 171: lambda p, q: p != q, 197: lambda p, q: p | q, 198: lambda p, q: p ^ q, 199: lambda p, q: p & q}[op]
                R[a[1]] = lambda x, p=R[a[2]], q=R[a[3]], h=h: h(p(x), q(x))
    out = []
    for lane in range(64):
        mem = {}; call(1, [], lane, mem); out.append(mem[13](lane))
    return out


class PixelPatches(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cc = shutil.which('clang') or shutil.which('cc') or shutil.which('gcc')
        if not cc: raise unittest.SkipTest('no C compiler')
        cls.tmp = tempfile.TemporaryDirectory(); cls.dir = Path(cls.tmp.name); (cls.dir / 'main.c').write_text(MAIN); cls.exe = cls.dir / 'patch.exe'
        subprocess.run([cc, '-O1', '-w', f'-I{VK}', '-o', str(cls.exe), str(cls.dir / 'main.c'), str(VK / 'vka_spv_bcast.c'), str(VK / 'vka_spvpatch.c')], check=True)

    @classmethod
    def tearDownClass(cls): cls.tmp.cleanup()

    def patch(self, which, data):
        a, b = self.dir / 'a.spv', self.dir / 'b.spv'; a.write_bytes(data)
        r = subprocess.run([str(self.exe), which, str(a), str(b)], capture_output=True, text=True)
        if r.returncode == 3: self.assertEqual(r.stderr, ''); return None, None
        self.assertEqual(r.returncode, 0); out = b.read_bytes()
        if val := shutil.which('spirv-val'):
            v = subprocess.run([val, '--target-env', 'vulkan1.2', str(b)], capture_output=True, text=True); self.assertEqual(v.returncode, 0, v.stderr)
        self.assertEqual(run(data), run(out)); return tuple(map(int, r.stdout.split())), out

    def test_quad_swap(self):
        n, out = self.patch('q', swap_module([1, 2, 3, 1])); self.assertEqual(n, (1, 0))
        ops = [op for op, _ in walk(out)]; self.assertEqual((ops.count(345), ops.count(366)), (0, 3)); self.assertIn((17, (68,)), list(walk(out)))

    def test_other_lanes_keep_the_shuffle(self):
        for ps in ([1, 5], [0, 2], [3, None]):
            n, out = self.patch('q', swap_module(ps)); self.assertEqual(n, (1, 1)); self.assertEqual([op for op, _ in walk(out)].count(345), 1)

    def test_other_mask_is_left(self): self.assertEqual(self.patch('q', swap_module([1], mask=29)), (None, None))

    def test_run_is_one_if(self):
        n, out = self.patch('m', ifs_module()); self.assertEqual(n, (6, 5)); self.assertEqual([op for op, _ in walk(out)].count(250), 1)

    def test_run_ends(self):
        for case in ('other', 'atomic'):
            n, out = self.patch('m', ifs_module(case)); self.assertEqual(n[0], 6); self.assertLess(n[1], 5); self.assertGreater([op for op, _ in walk(out)].count(250), 1)

    def test_decorations_follow(self):
        _, out = self.patch('m', ifs_module('deco')); self.assertGreaterEqual([op for op, a in walk(out) if a[1:] == (42,)].count(71), 1)

    def test_bad_input(self):
        for which in 'qm':
            a = self.dir / 'a.spv'; a.write_bytes(b'\0' * 40); r = subprocess.run([str(self.exe), which, str(a), str(a)], capture_output=True, text=True); self.assertEqual(r.returncode, 3); self.assertTrue(r.stderr)


if __name__ == '__main__': unittest.main()
