"""8-bit UNORM halfway constants (dm/gfx/vk_android/vka_unorm_tie.h, profile key unorm_tie_rtne; after Peanuts Native pull request #1679's test): the pass on small pixel shaders,
and every pixel module of both replays going through it once, only for a profile with the key."""
import re
import shutil
import struct
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
TREES = [REPO / 'dm/gfx' / t for t in ('vk_android', 'vk_android_mali')]
CC = next((c for c in ('clang', 'cc', 'gcc') if shutil.which(c)), None)
EntryPoint, TypeFloat, Constant, Variable, Store, AccessChain, Decorate, FAdd = 15, 22, 43, 59, 62, 65, 71, 129
F32, CHAIN, OUT0, OUT1, HALF0, HALF1, ODD, SHARED, SUM, MAIN = 1, 2, 3, 4, 5, 6, 7, 8, 9, 10
HARNESS = '''#include <stdio.h>
#include "vka_unorm_tie.h"
int main(int c, char **v) {
    uint32_t w[256]; if (c != 4) return 2;
    FILE *f = fopen(v[1], "rb"); size_t n = fread(w, 4, 256, f); fclose(f);
    printf("%d", vka_unorm_tie(w, n, (uint32_t)strtoul(v[3], NULL, 0)));
    f = fopen(v[2], "wb"); fwrite(w, 4, n, f); fclose(f); return 0;
}
'''


def ins(op, *w): return [op | (len(w) + 1) << 16, *w]


def bits(v): return struct.unpack('<I', struct.pack('<f', v))[0]


def shader(model=4):   # two outputs; 66.5 / 255 stored into each (one through an access chain), 67.5 / 255 stored, and a 66.5 / 255 that an add reads too
    w = [0x07230203, 0x10000, 0, 20, 0] + ins(EntryPoint, model, MAIN, 0x6d) + ins(Decorate, OUT0, 30, 0) + ins(Decorate, OUT1, 30, 1) + ins(TypeFloat, F32, 32)
    for i, v in ((HALF0, 66.5), (HALF1, 66.5), (ODD, 67.5), (SHARED, 66.5)): w += ins(Constant, F32, i, bits(v / 255))
    w += ins(Variable, 11, OUT0, 3) + ins(Variable, 11, OUT1, 3) + ins(AccessChain, 12, CHAIN, OUT0, 13)
    return w + ins(Store, CHAIN, HALF0) + ins(Store, OUT1, HALF1) + ins(Store, OUT0, ODD) + ins(Store, OUT1, SHARED) + ins(FAdd, F32, SUM, SHARED, SHARED)


def constants(w):
    out, i = {}, 5
    while i < len(w):
        if w[i] & 0xffff == Constant: out[w[i + 2]] = w[i + 3]
        i += w[i] >> 16
    return out


class UnormTie(unittest.TestCase):
    @unittest.skipUnless(CC, 'no C compiler')
    def test_the_pass(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d); (d / 't.c').write_text(HARNESS)
            subprocess.run([CC, '-std=gnu11', '-Wall', '-Werror', '-Wno-deprecated-declarations', '-I', str(TREES[0]), str(d / 't.c'), '-o', str(d / 't.exe'), '-lm'], check=True)

            def run(w, raw=0):
                (d / 'i').write_bytes(struct.pack(f'<{len(w)}I', *w))
                n = int(subprocess.run([str(d / 't.exe'), str(d / 'i'), str(d / 'o'), hex(raw)], capture_output=True, check=True).stdout)
                b = (d / 'o').read_bytes(); return n, constants(struct.unpack(f'<{len(b) // 4}I', b))
            was, even = constants(shader()), bits(66 / 255)
            self.assertEqual(run(shader()), (2, {**was, HALF0: even, HALF1: even}))   # the odd one and the one an add reads stay
            self.assertEqual(run(shader(), 1 << 1), (1, {**was, HALF0: even}))        # output 1 goes to an integer target: its bits stay
            self.assertEqual(run(shader(model=0)), (0, was))                          # a vertex shader
            self.assertEqual(run(shader()[:-2])[0], 0)                                # cut words: nothing is changed

    def test_both_replays(self):
        self.assertEqual(*[(t / 'vka_unorm_tie.h').read_bytes() for t in TREES])
        for t in TREES:
            s = (t / 'vka_shader.c').read_text(encoding='utf-8')
            self.assertIn('if (!VKA_ENV("DM_VK_UNORM_TIE", (int)DM_GAME_UNORM_TIE_RTNE)) return;', s)
            self.assertEqual(s.count(' unorm_tie(*w, *nb / 4, raw_locs);'), 1)
            for m in re.finditer(r'vka_spv_fout_retype\(w,', s):   # the module whose outputs are retyped names them
                self.assertTrue(s[s.rfind('prep_words', 0, m.start()):].startswith('prep_words_raw(s->e, s->key, &w, &nb, '), t.name)

    def test_only_for_the_game_that_asks(self):
        on = [p.parent.name for p in (REPO / 'dm/games').glob('*/game.tsv') if re.search(r'^unorm_tie_rtne\ton', p.read_text(encoding='utf-8'), re.M)]
        self.assertEqual(on, ['01004AD014BF0000'])


if __name__ == '__main__': unittest.main()
