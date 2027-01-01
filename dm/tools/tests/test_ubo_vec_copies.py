"""DM_VK_UBO_VEC (vka_spv_ubo_vec) is the same code in the three Android engines: Switch 1, Mali and Switch 2. Each copy rewrites the module of t_android_spvpatch.c, and the vec4
and the component every read takes stay the same for made-up offsets."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]
TREES = ('dm/gfx/vk_android', 'dm/gfx/vk_android_mali', 's2/dm/gfx/vk_android')

HEAD = '#include <assert.h>\n#include <stdint.h>\n#include <stdio.h>\n#include <stdlib.h>\n#include "vka_spvpatch.h"\n'
MAIN = r"""
int main(void) {
    size_t n = sizeof UBOVEC_FRAG / 4, o = 0, o2 = 0; int sites = 0, s2 = 0; char err[200] = "";
    uint32_t *x = vka_spv_ubo_vec(UBOVEC_FRAG, n, &o, &sites, err, sizeof err);
    assert(x && sites == 4 && ubovec_same(UBOVEC_FRAG, n, x, o, 4096) == 4);
    assert(!vka_spv_ubo_vec(x, o, &o2, &s2, err, sizeof err) && !err[0] && !s2);
    free(x);
    for (size_t cut = 5; cut < n; cut += 7) {   // (a copy of its own size: ASan sees a read past it)
        uint32_t *c = malloc(cut * 4); for (size_t i = 0; i < cut; i++) c[i] = UBOVEC_FRAG[i];
        free(vka_spv_ubo_vec(c, cut, &o, &sites, err, sizeof err)); free(c);
    }
    return 0;
}
"""


def function(tree):
    s = (ROOT / tree / 'vka_spvpatch.c').read_text(encoding='utf-8')
    i = s.index('uint32_t *vka_spv_ubo_vec(')
    return s[i:s.index('\n}\n', i)]


class UboVecCopies(unittest.TestCase):
    def test_same_code(self):
        self.assertEqual(len({function(t) for t in TREES}), 1)

    def test_called_when_a_module_is_loaded(self):
        for t in TREES:
            s = (ROOT / t / 'vka_shader.c').read_text(encoding='utf-8')
            self.assertEqual(s.count('    ubo_vec(key, e->stage, w, nb);'), 1, t)
            self.assertIn('if (!VKA_ENV("DM_VK_UBO_VEC", 0)) return;', s, t)

    @unittest.skipUnless(shutil.which('gcc'), 'no C compiler')
    def test_same_reads(self):
        s = (ROOT / 'dm/host/tests/t_android_spvpatch.c').read_text(encoding='utf-8')
        i = s.index('static const uint32_t UBOVEC_FRAG[]')
        j = s.index('\n}\n', s.index('static long ubovec_same(', i)) + 3
        with tempfile.TemporaryDirectory() as d:
            c = Path(d) / 't.c'
            c.write_text(HEAD + s[i:j] + MAIN, encoding='utf-8')
            for t in TREES:
                with self.subTest(tree=t):
                    exe = Path(d) / t.replace('/', '_')
                    subprocess.run(['gcc', '-std=gnu11', '-w', '-g', '-fsanitize=address,undefined', '-fno-sanitize-recover=all', '-I', str(ROOT / t), str(c), str(ROOT / t / 'vka_spvpatch.c'),
                                    '-o', str(exe)], check=True)
                    subprocess.run([str(exe)], check=True)


if __name__ == '__main__':
    unittest.main()
