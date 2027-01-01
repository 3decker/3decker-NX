"""3DECKER-NX: the pointer cleared before an NRO's fini (hle_ro.c nro_fini_null, LEGO Harry Potter Collection's Quit To Launcher), taken from the source and built alone: that module only,
that word only, and before the fini runs."""
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

SRC = (Path(__file__).resolve().parents[3] / 'dm/host/hle_ro.c').read_text(encoding='utf-8')
CC = shutil.which('clang') or shutil.which('gcc')


class FiniNull(unittest.TestCase):
    def test_before_the_fini(self):
        body = SRC[SRC.index('void, h_ro_UnloadModule'):]
        self.assertLess(body.index('nro_fini_null(m);'), body.index('if (m->fini)'))

    @unittest.skipUnless(CC, 'no C compiler')
    def test_only_its_module_and_word(self):
        cut = re.search(r'^static const struct \{ uint64_t sha; .*?^}\n', SRC, re.M | re.S)[0]
        code = '''#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define LOG(...) ((void)0)
typedef struct { const char *name; uint8_t sha256[32]; uint8_t *base; size_t size; } module_t;
''' + cut + '''
int main(void) {
    static const uint8_t its[8] = {0x5e, 0xf8, 0x02, 0xd1, 0xb6, 0x0b, 0xe9, 0x7e};
    size_t n = 0xe00000; uint8_t *b = malloc(n); module_t m = {"nro1", {0}, b, n};
    for (int k = 0; k < 3; k++) {   // another module; the module; the module in an image too short for the word
        memset(b, 0x5a, n); memcpy(m.sha256, its, 8); if (k == 0) m.sha256[7] ^= 1; m.size = k == 2 ? 0xd7db48 + 7 : n;
        nro_fini_null(&m); size_t zero = 0, at = 0;
        for (size_t i = 0; i < n; i++) if (b[i] != 0x5a) { if (!zero++) at = i; }
        printf("%zx %zu ", at, zero);
    }
    return 0;
}
'''
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / 'p.c').write_text(code, encoding='utf-8')
            subprocess.run([CC, '-o', str(Path(d) / 'p.exe'), str(Path(d) / 'p.c')], check=True, capture_output=True)
            self.assertEqual(subprocess.run([str(Path(d) / 'p.exe')], capture_output=True, text=True).stdout.split(), '0 0 d7db48 8 0 0'.split())


if __name__ == '__main__':
    unittest.main()
