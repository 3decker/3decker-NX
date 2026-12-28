"""nvnTextureViewCompare (dm/gfx/nvn/hle_nvn.c), taken out of the source with view_t and run on the PC. The cases are Peanuts Native #3888's (GPL-3.0-or-later)."""
import pathlib
import re
import shutil
import subprocess
import tempfile
import unittest

NVN = pathlib.Path(__file__).resolve().parents[2] / 'gfx/nvn'
CC = next((c for c in ('cc', 'clang', 'gcc') if shutil.which(c)), None)
MAIN = r'''
static int bad;
#define EQ(w, a, b, what) do { int r = nvnTextureViewCompare(&a, &b), q = nvnTextureViewCompare(&b, &a); if (r != w || q != w) { bad = 1; printf("%s: %d %d\n", what, r, q); } } while (0)
int main(void) {
    view_t d = {0}, a = {0}, b = {0};
    EQ(1, a, b, "two default views");
    b._rsv = 7; EQ(1, a, b, "the padding does not count"); b = d;
    b.set_swizzle = 1; b.swz[0] = 2; b.swz[1] = 3; b.swz[2] = 4; b.swz[3] = 5; EQ(1, a, b, "an explicit identity mapping");
    b.swz[3] = 1; EQ(0, a, b, "another alpha"); b = d;
    a.set_levels = 1; a.nlevels = 1; EQ(0, a, b, "levels against none");
    b = a; EQ(1, a, b, "the same levels"); b.base_level = 1; EQ(0, a, b, "other levels"); a = b = d;
    a.set_layers = b.set_layers = 1; a.nlayers = 1; b.nlayers = 2; EQ(0, a, b, "other layers"); a = b = d;
    a.set_format = b.set_format = 1; a.format = 1; b.format = 0x26; EQ(0, a, b, "another format"); a = b = d;
    a.set_target = b.set_target = 1; a.target = 1; b.target = 4; EQ(0, a, b, "another target"); a = b = d;
    a.set_dsmode = b.set_dsmode = 1; b.dsmode = 1; EQ(0, a, b, "another depth-stencil mode");
    return bad;
}
'''


class ViewCompare(unittest.TestCase):
    @unittest.skipUnless(CC, 'no C compiler')
    def test_compare(self):
        view = re.search(r'typedef struct \{(?:(?!typedef struct).)*?\} view_t;', (NVN / 'nvn_obj.h').read_text(encoding='utf-8'), re.S).group(0)
        src = (NVN / 'hle_nvn.c').read_text(encoding='utf-8')
        at = src.index('static unsigned view_swz(')
        code = src[at:src.index('\n}\n', at) + 3]
        with tempfile.TemporaryDirectory() as t:
            t = pathlib.Path(t)
            (t / 't.c').write_text('#include <stdint.h>\n#include <stdio.h>\n' + view + '\ntypedef int NVNboolean; typedef view_t NVNtextureView;\n#define NVN(n, r, ...) static r n(__VA_ARGS__)\n'
                                   + code + MAIN, encoding='utf-8')
            r = subprocess.run([CC, '-w', '-o', str(t / 't.exe'), str(t / 't.c')], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            r = subprocess.run([str(t / 't.exe')], capture_output=True, text=True, timeout=60)
            self.assertEqual(r.returncode, 0, r.stdout)


if __name__ == '__main__':
    unittest.main()
