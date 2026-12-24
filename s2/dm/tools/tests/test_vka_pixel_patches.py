"""vka_spv_quad_swap (dm/gfx/vk_android/vka_spv_bcast.c) and vka_spv_merge_ifs (vka_spvpatch.c), run on small modules before and after by an evaluator of 64 lanes.
Quad swaps: a helper's scalar shuffle of (lane & 96) | ((lane & 31) ^ p) with p 1, 2 or 3 at every call goes, with another p or an unknown one it stays beside the swaps, another
mask is left alone; as relative shuffles (x) only constant p go. Last lane: a shuffle from the last active lane of a half (FindUMsb of a ballot) becomes two reads by lane where
the ballot is of true and leads to the call through merges of selections, with any lanes active. Merged ifs: a run on one condition (also through select / != 0 and two nots) becomes one if with the same results, decorations follow the copies, and an
atomic or another condition between two ifs ends the run. Early tests: a pixel shader that stores gets EarlyFragmentTests, not with a discard of its own unless forced, nor with a depth output.
Read-only buffers: only storage buffers read through access chains, not one written, coherent, or at the binding of a written one, and only in a module that writes. Built with the host's C compiler; spirv-val is used where it is installed."""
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
    size_t on = 0; int a = 0, b = 0; char err[256]; char k = v[1][0]; uint32_t *o = k == 'e' || k == 'f' ? vka_spv_early_z(w, n / 4, k == 'f', 1, &on, &a, err, sizeof err) : k == 'r' ? vka_spv_ro_buffers(w, n / 4, &on, &a, err, sizeof err) : k == 'l' ? vka_spv_last_lane(w, n / 4, &on, &a, err, sizeof err) : k == 'm' ? vka_spv_merge_ifs(w, n / 4, &on, &a, &b, err, sizeof err)
        : vka_spv_quad_swap(w, n / 4, k == 'x', &on, &a, &b, err, sizeof err);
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


def last_module(case='same'):
    """Private result = helper(lane * 7, last active lane of the half, 31); `case`: the ballot in the call's block, before an if ('merge'), of another condition, a wrong mask, a bool shuffle index"""
    glsl = ins(11, 70, *struct.unpack('<4I', b'GLSL.std.450\0\0\0\0'))
    w = ins(17, 1) + ins(17, 61) + ins(17, 64) + ins(17, 65) + glsl + head()[6:] + ins(23, 71, 4, 4) + ins(41, 5, 72) + ins(43, 4, 73, 32) + ins(43, 4, 74, 8) + ins(33, 75, 4, 4, 4, 4)
    w += ins(54, 2, 1, 0, 3) + ins(248, 40) + ins(61, 4, 41, 8) + ins(132, 4, 42, 41, 27) + ins(199, 4, 43, 41, 21) + ins(171, 5, 44, 43, 20)
    if case == 'cond': w += ins(170, 5, 45, 41, 41)
    w += ins(339, 71, 46, 23, 45 if case == 'cond' else 72) + ins(81, 4, 47, 46, 0) + ins(81, 4, 48, 46, 1) + ins(199, 4, 49, 41, 73) + ins(171, 5, 50, 49, 20) + ins(169, 4, 51, 50, 48, 47)
    w += ins(12, 4, 52, 70, 75, 51)
    if case == 'merge': w += ins(247, 54, 0) + ins(250, 44, 53, 54) + ins(248, 53) + ins(62, 13, 42) + ins(249, 54) + ins(248, 54)
    if case == 'block': w += ins(249, 54) + ins(248, 54)
    w += ins(57, 4, 55, 30, 42, 52, 28 if case == 'mask' else 29) + ins(62, 13, 55) + ins(253) + ins(56)
    w += ins(54, 4, 30, 0, 75) + ins(55, 4, 31) + ins(55, 4, 32) + ins(55, 4, 33) + ins(248, 34) + ins(61, 4, 35, 8) + ins(194, 4, 60, 33, 74) + ins(199, 4, 61, 60, 29) + ins(200, 4, 62, 61)
    w += ins(199, 4, 63, 35, 61) + ins(199, 4, 64, 32, 62) + ins(199, 4, 65, 64, 33) + ins(197, 4, 66, 65, 63) + ins(199, 4, 67, 35, 28) + ins(197, 4, 68, 67, 66) + ins(345, 4, 69, 23, 31, 68) + ins(254, 69) + ins(56)
    return struct.pack(f'<{5 + len(w)}I', 0x07230203, 0x00010300, 0, 200, 0, *w)


def pixel_module(store=True, kill=None, depth=False, coherent=False, alias=False):
    """A pixel shader with three storage buffers: 50 written by an atomic (if `store`), 51 and 52 read; kill: 'own' a discard, 'alpha' one beside the alpha test's constant"""
    out = [53] if depth else []
    w = ins(17, 1) + ins(14, 0, 1) + ins(15, 4, 1, *struct.unpack('<2I', b'main\0\0\0\0'), *out) + ins(16, 1, 7) + (ins(16, 1, 12) if depth else [])
    w += ins(71, 40, 3) + ins(72, 40, 0, 35, 0) + ins(71, 41, 6, 4)
    for i, v in enumerate((50, 51, 52)): w += ins(71, v, 34, 0) + ins(71, v, 33, 0 if alias and v == 51 else i)
    if coherent: w += ins(71, 52, 23)
    if depth: w += ins(71, 53, 11, 22)
    if kill == 'alpha': w += ins(71, 30, 1, 1)
    w += ins(19, 2) + ins(33, 3, 2) + ins(21, 4, 32, 0) + ins(20, 5) + ins(22, 11, 32) + ins(43, 4, 20, 0) + ins(43, 4, 21, 1) + ins(43, 4, 22, 51) + ins(50, 4, 30, 0) + ins(43, 11, 23, 0)
    w += ins(29, 41, 4) + ins(30, 40, 41) + ins(32, 42, 2, 40) + ins(32, 43, 2, 4) + ins(32, 44, 3, 11) + ins(59, 42, 50, 2) + ins(59, 42, 51, 2) + ins(59, 42, 52, 2)
    if depth: w += ins(59, 44, 53, 3)
    w += ins(54, 2, 1, 0, 3) + ins(248, 60) + ins(65, 43, 61, 51, 20, 20) + ins(61, 4, 62, 61) + ins(65, 43, 63, 52, 20, 21) + ins(61, 4, 64, 63) + ins(128, 4, 65, 62, 64)
    if store: w += ins(65, 43, 66, 50, 20, 20) + ins(234, 4, 67, 66, 21, 20, 65)
    if depth: w += ins(62, 53, 23)
    if kill: w += ins(170, 5, 68, 65, 30 if kill == 'alpha' else 22) + ins(247, 70, 0) + ins(250, 68, 69, 70) + ins(248, 69) + ins(252) + ins(248, 70)
    w += ins(253) + ins(56)
    return struct.pack(f'<{5 + len(w)}I', 0x07230203, 0x00010000, 0, 200, 0, *w)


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


def run(data, active=(1 << 64) - 1):
    """The Private result of each of 64 lanes: every lane goes alone, a subgroup operation computes its value on the lane it reads, which must be one of the active lanes when its result is used"""
    L = list(walk(data)); K, lab, fn = {}, {}, {}
    def at(v, x): assert active >> x & 1, x; return v(x)
    for i, (op, a) in enumerate(L):
        if op == 43: K[a[1]] = a[2]
        if op == 41: K[a[1]] = 1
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
            elif op == 345: R[a[1]] = lambda x, v=R[a[3]], k=R[a[4]]: at(v, k(x))
            elif op == 346: R[a[1]] = lambda x, v=R[a[3]], k=R[a[4]]: v(x ^ k(x))
            elif op == 339: R[a[1]] = lambda x, c=R[a[3]]: sum(1 << y for y in range(64) if active >> y & 1 and c(y))
            elif op == 81: R[a[1]] = lambda x, v=R[a[2]], n=a[3]: v(x) >> 32 * n & M
            elif op == 12: assert a[3] == 75; R[a[1]] = lambda x, v=R[a[4]]: v(x).bit_length() - 1 & M
            elif op == 4432: R[a[1]] = lambda x, v=R[a[2]], k=R[a[3]]: at(v, k(x))
            elif op == 200: R[a[1]] = lambda x, v=R[a[2]]: ~v(x) & M
            elif op == 366: R[a[1]] = lambda x, v=R[a[3]], d=K[a[4]] + 1: v(x ^ d)
            elif op == 169: R[a[1]] = lambda x, c=R[a[2]], t=R[a[3]], e=R[a[4]]: t(x) if c(x) else e(x)
            elif op == 168: R[a[1]] = lambda x, c=R[a[2]]: not c(x)
            else:
                h = {128: lambda p, q: p + q & M, 132: lambda p, q: p * q & M, 170: lambda p, q: p == q, 171: lambda p, q: p != q, 197: lambda p, q: p | q, 198: lambda p, q: p ^ q, 199: lambda p, q: p & q, 194: lambda p, q: p >> q}[op]
                R[a[1]] = lambda x, p=R[a[2]], q=R[a[3]], h=h: h(p(x), q(x))
    out = []
    for lane in range(64):
        if not active >> lane & 1: continue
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

    def patch(self, which, data, same=True):
        a, b = self.dir / 'a.spv', self.dir / 'b.spv'; a.write_bytes(data)
        r = subprocess.run([str(self.exe), which, str(a), str(b)], capture_output=True, text=True)
        if r.returncode == 3: self.assertEqual(r.stderr, ''); return None, None
        self.assertEqual(r.returncode, 0); out = b.read_bytes()
        if val := shutil.which('spirv-val'):
            v = subprocess.run([val, '--target-env', 'vulkan1.2', str(b)], capture_output=True, text=True); self.assertEqual(v.returncode, 0, v.stderr)
        if same: self.assertEqual(run(data), run(out))
        return tuple(map(int, r.stdout.split())), out

    def test_quad_swap(self):
        n, out = self.patch('q', swap_module([1, 2, 3, 1])); self.assertEqual(n, (1, 0))
        ops = [op for op, _ in walk(out)]; self.assertEqual((ops.count(345), ops.count(366)), (0, 3)); self.assertIn((17, (68,)), list(walk(out)))

    def test_early_z(self):
        early = (16, (1, 9))
        for which, kw, kind in (('e', {}, 1), ('e', {'kill': 'alpha'}, 2), ('f', {'kill': 'own'}, 1)):
            n, out = self.patch(which, pixel_module(**kw), same=False); self.assertEqual(n, (kind, 0)); a = list(walk(out)); self.assertEqual(a.count(early), 1)
            a.remove(early); self.assertEqual(a, list(walk(pixel_module(**kw))))
            self.assertEqual(self.patch('f', out, same=False), (None, None))
        for which, kw in (('e', {'store': False}), ('f', {'store': False}), ('e', {'kill': 'own'}), ('e', {'depth': True}), ('f', {'depth': True})):
            self.assertEqual(self.patch(which, pixel_module(**kw), same=False), (None, None))

    def test_early_z_default(self):   # the call site and the switch table agree
        self.assertIn('VKA_ENV("DM_VK_EARLY_Z", 3)', (VK / 'vka_shader.c').read_text(encoding='utf-8'))
        self.assertRegex((VK / 'vka_switches.h').read_text(encoding='utf-8'), r'X\(DM_VK_EARLY_Z,\s+3, restart')

    def test_early_z_keys(self):   # the table is searched by halves
        import re
        k = [int(x, 16) for x in re.findall(r'0x[0-9a-f]{16}(?=ull)', (VK / 'vka_early_z.inc').read_text(encoding='utf-8'))]
        self.assertEqual(k, sorted(set(k))); self.assertEqual(len(k), 156); self.assertIn(0x8a47660835959933, k); self.assertNotIn(0xdbfcd2cce0a18cc6, k)

    def test_read_only_buffers(self):
        for kw, marked in (({}, [51, 52]), ({'coherent': True}, [51]), ({'alias': True}, [52])):
            n, out = self.patch('r', pixel_module(**kw), same=False); self.assertEqual(n, (len(marked), 0))
            self.assertEqual([a[0] for op, a in walk(out) if op == 71 and a[1] == 24], marked)
        self.assertEqual(self.patch('r', pixel_module(store=False), same=False), (None, None))

    def test_other_lanes_keep_the_shuffle(self):
        for ps in ([1, 5], [0, 2], [3, None]):
            n, out = self.patch('q', swap_module(ps)); self.assertEqual(n, (1, 1)); self.assertEqual([op for op, _ in walk(out)].count(345), 1)

    def test_relative_shuffles(self):
        self.assertEqual(self.patch('x', swap_module([1, 2, 3, 5])), (None, None))
        n, out = self.patch('x', swap_module([1, 2, 2])); self.assertEqual(n, (1, 0)); ops = [op for op, _ in walk(out)]; self.assertEqual((ops.count(345), ops.count(346), ops.count(366)), (0, 1, 0))
        self.assertEqual(self.patch('x', swap_module([1, None])), (None, None))

    def test_last_lane(self):
        for case in ('same', 'merge'):
            data = last_module(case); n, out = self.patch('l', data); self.assertEqual(n[0], 1); ops = [op for op, _ in walk(out)]; self.assertEqual((ops.count(345), ops.count(4432)), (0, 2))
            for active in (1, 1 << 63, 0x0000100000000203, 0x00000000ffffffff, 0x7fffffff7fffffff, 0x0123456789abcdef): self.assertEqual(run(data, active), run(out, active))

    def test_last_lane_is_left(self):
        for case in ('cond', 'mask', 'block'): self.assertEqual(self.patch('l', last_module(case)), (None, None), case)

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
