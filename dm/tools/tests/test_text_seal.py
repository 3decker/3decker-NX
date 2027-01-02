"""Where the loader seals a module's text (loader.c text_seal_len): whole 16 KB as before, but never over the module's own data. FINAL FANTASY VIII Remastered has NROs with a
4 KB text and data at 0x2000 (report #1961). The function is cut out of the host and run on this computer."""
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
MAIN = r'''
int main(void) {
    int s;
    assert(text_seal_len(0x5000, 0x9000, 0x1000, &s) == 0x8000 && !s);    // as before: to the 16 KB after the text
    assert(text_seal_len(0x5000, 0x8000, 0x1000, &s) == 0x8000 && !s);    // the data starts right after
    assert(text_seal_len(0x5000, 0, 0x4000, &s) == 0x8000 && !s);         // no data known
    assert(text_seal_len(0x1000, 0x2000, 0x1000, &s) == 0x1000 && !s);    // FF VIII's nro8 on 4 KB pages: only its text
    assert(text_seal_len(0x1000, 0x2000, 0x4000, &s) == 0x4000 && s);     // 16 KB pages: text and data share the page, which stays writable
    assert(text_seal_len(0x5000, 0x7000, 0x4000, &s) == 0x8000 && s);     // the page before it is sealed
    return 0;
}
'''


@unittest.skipUnless(shutil.which('cc'), 'no C compiler')
class TextSeal(unittest.TestCase):
    def test_never_over_the_data(self):
        c = (REPO / 'dm/host/loader.c').read_text(encoding='utf-8')
        f = re.search(r'^static uint64_t text_seal_len\(.*?^}\n', c, re.S | re.M).group(0)
        self.assertEqual(c.count('    seal_text(m);\n'), 2)   # both layouts: the patch area after the image and before the base
        with tempfile.TemporaryDirectory() as d:
            src, exe = Path(d) / 't.c', Path(d) / 't.exe'
            src.write_text('#include <assert.h>\n#include <stdint.h>\n' + f + MAIN, encoding='utf-8')
            subprocess.run(['cc', '-Wall', '-Werror', '-o', str(exe), str(src)], check=True)
            subprocess.run([str(exe)], check=True)

    def test_switch_2_never_over_the_data(self):   # the other engine: its text's end is known at load, and the page shared with the data stays writable
        c = (REPO / 's2/dm/host/loader.c').read_text(encoding='utf-8')
        f = re.search(r'^static uint64_t text_ro_len\(.*?}\n', c, re.M).group(0)
        self.assertEqual(c.count('    seal_text(m);\n'), 2)
        main = """int main(void) {
    assert(text_ro_len(0x8000, 0x9000, 0x1000) == 0x8000);   // as before
    assert(text_ro_len(0x8000, 0x8000, 0x4000) == 0x8000);
    assert(text_ro_len(0x8000, 0, 0x4000) == 0x8000);        // no data known
    assert(text_ro_len(0x8000, 0x7000, 0x4000) == 0x4000);   // the shared page is left out
    assert(text_ro_len(0x4000, 0x2000, 0x4000) == 0);
    return 0;
}
"""
        with tempfile.TemporaryDirectory() as d:
            src, exe = Path(d) / 't.c', Path(d) / 't.exe'
            src.write_text('#include <assert.h>\n#include <stdint.h>\n' + f + main, encoding='utf-8')
            subprocess.run(['cc', '-Wall', '-Werror', '-o', str(exe), str(src)], check=True)
            subprocess.run([str(exe)], check=True)


if __name__ == '__main__':
    unittest.main()
