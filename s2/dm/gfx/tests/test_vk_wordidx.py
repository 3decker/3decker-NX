"""The Android renderer's vka_spv_wordidx (dm/gfx/vk_android/vka_spv_wordidx.inc, DM_VK_WORDIDX): (T + 4k) >> 2 as (T >> 2) + k. Every index is worked out before and after for
random and wrapping inputs: the same index wherever the old one is inside a buffer, and outside one where the old one was; shared, function and uniform arrays keep theirs."""
from pathlib import Path
import random
import shutil
import struct
import subprocess
import tempfile
import unittest

VKA = Path(__file__).resolve().parents[1] / 'vk_android'
M = 0xffffffff
SHADER = '''#version 450
layout(local_size_x = 1) in; layout(set=0,binding=0,std430) buffer B { uint d[]; } b; layout(set=0,binding=1,std430) buffer I { uint a, c, e; int f; } i; layout(set=0,binding=2,std140) uniform U { uvec4 u[8]; };
shared uint s[64];
void main() { uint t = i.a * 112u + i.c - (i.c & 0xffffffc0u); int n = i.f;
  b.d[0] = b.d[(t + 4u) >> 2] + b.d[(t + 8u + 5u) >> 2] + b.d[uint((n + 12 - int(i.e)) >> 2) & 0u] + b.d[(uint(n) + 12u - i.e) >> 2] + b.d[(16u - (i.e - 20u)) >> 2];
  s[(i.a + 4u) >> 2] = u[(i.a + 4u) >> 2].x; b.d[(t + 3u) >> 2] = b.d[(t + 4u) >> 3]; }
'''
TOOL = '''#include <stdio.h>
#include <stdlib.h>
#include "vka_spvpatch.h"
int main(int c, char **v) { static uint32_t w[1 << 16]; FILE *f = fopen(v[1], "rb"); size_t n = fread(w, 4, 1 << 16, f), on; fclose(f); int k; uint32_t *o = vka_spv_wordidx(w, n, atoi(v[3]), &on, &k);
    if (!o) return puts("0"), 0; f = fopen(v[2], "wb"); fwrite(o, 4, on, f); fclose(f); free(o); printf("%d", k); return 0; }
'''


def ins(path):
    b = path.read_bytes(); w = struct.unpack(f'<{len(b) // 4}I', b); i = 5; out = []
    while i < len(w): n = w[i] >> 16; out.append(w[i:i + n]); i += n
    return out


def indices(m, seed):
    """each buffer, shared and uniform access's last index, loads by the word they read (so both modules see the same values)"""
    r = random.Random(seed); val = {}; ptr = {}; mem = {}; got = []
    pick = lambda: r.choice([r.getrandbits(32), r.getrandbits(6), M - r.getrandbits(5)])   # with small negative ones: a constant brings those sums back into the buffer
    f = {128: lambda a, b: a + b, 130: lambda a, b: a - b, 132: lambda a, b: a * b, 194: lambda a, b: a >> b, 199: lambda a, b: a & b, 195: lambda a, b: (a - ((a >> 31) << 32)) >> b}
    for l in m:
        op = l[0] & 0xffff
        if op == 43: val[l[2]] = l[3]
        elif op == 65: ptr[l[2]] = (l[3],) + tuple(val[x] for x in l[4:]); got.append(((l[3], len(l)), val[l[-1]]))
        elif op == 61: val[l[2]] = mem.setdefault(ptr[l[3]], None) if ptr.get(l[3], (0,))[0] != 0 and mem.get(ptr[l[3]]) is not None else mem.setdefault(ptr[l[3]] + ('v',), pick()) if l[3] in ptr else val.get(l[3], 0)
        elif op == 62: val[l[1]] = val.get(l[2], 0)
        elif op == 124: val[l[2]] = val[l[3]]
        elif op in f: val[l[2]] = f[op](val[l[3]], val[l[4]]) & M
    return got


@unittest.skipUnless(shutil.which('glslangValidator') and shutil.which('spirv-val') and shutil.which('cc'), 'needs glslang, SPIRV-Tools and a C compiler')
class WordIdx(unittest.TestCase):
    def test_same_words_and_only_buffers(self):
        with tempfile.TemporaryDirectory() as t:
            d = Path(t)
            def do(*a):
                r = subprocess.run([str(x) for x in a], capture_output=True, text=True); assert r.returncode == 0, r.stdout + r.stderr; return r.stdout
            (d / 's.comp').write_text(SHADER); (d / 't.c').write_text(TOOL)
            do('glslangValidator', '-V', '--target-env', 'vulkan1.2', d / 's.comp', '-o', d / 'a.spv')
            do('cc', '-g', '-fsanitize=address,undefined', f'-I{VKA}', f'-I{VKA.parent}', '-o', d / 't', d / 't.c', *(VKA / f for f in ('vka_spvpatch.c', 'vka_spv_bcast.c')))
            self.assertEqual(do(d / 't', d / 'a.spv', d / 'c.spv', 2), '0\n')   # pixel shaders only
            self.assertEqual(do(d / 't', d / 'a.spv', d / 'b.spv', 3), '4')   # not: >> 3, no constant word (+ 3), shared, uniform
            do('spirv-val', '--target-env', 'vulkan1.2', d / 'b.spv')
            a, b = ins(d / 'a.spv'), ins(d / 'b.spv'); changed = 0
            seen = lambda m, s: [(k, v if v < 1 << 29 else 'outside') for k, v in indices(m, s)]
            for seed in range(20000):
                self.assertEqual(seen(a, seed), seen(b, seed)); changed += indices(a, seed) != indices(b, seed)
            self.assertTrue(changed)   # sums from 2^31 on came up: outside in both, another index


if __name__ == '__main__': unittest.main()
