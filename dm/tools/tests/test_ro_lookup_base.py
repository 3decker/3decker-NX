"""nn::ro::LookupModuleSymbol by the module's base (hle_ro.c, loader.c guest_module_sym, both hosts): only the loaded module at exactly that base is searched. The two functions are cut
out of the host and run on this computer; the whole loader is t_nro.c's."""
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
HEAD = r'''
#include <assert.h>
#include <pthread.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#define LOG(...) ((void)0)
#define LOGQ(...) ((void)0)
#define HLE_FORCE(name, why, ret, fn, ...) static ret fn(__VA_ARGS__)
typedef uint32_t Result;
typedef struct { uint8_t *base; const char *sym; } module_t;
static module_t *g_loaded[4]; static int g_nloaded;
static pthread_rwlock_t g_modules_mu = PTHREAD_RWLOCK_INITIALIZER;
static void *module_sym(module_t *m, const char *name) { return strcmp(m->sym, name) ? NULL : m->base + 8; }
'''
MAIN = r'''
int main(void) {
    static uint8_t a[64], b[64], c[64]; module_t ma = {a, "x"}, mb = {b, "x"}, mc = {c, "x"};
    g_loaded[0] = &ma; g_loaded[1] = &mb; g_nloaded = 2; (void)mc;
    uintptr_t out = 1;
    assert(h_ro_LookupModuleSymbolAtBase(&out, (uintptr_t)b, "x") == 0 && out == (uintptr_t)b + 8);
    assert(h_ro_LookupModuleSymbolAtBase(&out, (uintptr_t)a, "x") == 0 && out == (uintptr_t)a + 8);
    out = 1;
    assert(h_ro_LookupModuleSymbolAtBase(&out, (uintptr_t)a + 1, "x") == 0xa16);   // not the base
    assert(h_ro_LookupModuleSymbolAtBase(&out, (uintptr_t)c, "x") == 0xa16);       // not loaded
    assert(h_ro_LookupModuleSymbolAtBase(&out, (uintptr_t)a, "y") == 0xa16);       // not defined there
    assert(h_ro_LookupModuleSymbolAtBase(&out, (uintptr_t)a, NULL) == 0xa16 && out == 1);
    assert(h_ro_LookupModuleSymbolAtBase(NULL, (uintptr_t)a, "x") == 0);
    return 0;
}
'''


@unittest.skipUnless(shutil.which('cc'), 'no C compiler')
class LookupByBase(unittest.TestCase):
    def test_only_the_module_at_that_base(self):
        for host in ('dm', 's2/dm'):
            with self.subTest(host), tempfile.TemporaryDirectory() as d:
                loader = (REPO / host / 'host/loader.c').read_text(encoding='utf-8'); ro = (REPO / host / 'host/hle_ro.c').read_text(encoding='utf-8')
                code = re.search(r'void \*guest_module_sym\(.*?\n}\n', loader, re.S).group(0)
                code += re.search(r'HLE_FORCE\("_ZN2nn2ro18LookupModuleSymbolEPmmPKc".*?\n}\n', ro, re.S).group(0)
                c = Path(d) / 't.c'; c.write_text(HEAD + code + MAIN, encoding='utf-8', newline='')
                b = subprocess.run(['cc', '-std=gnu11', '-w', '-UNDEBUG', '-o', str(Path(d) / 't.exe'), str(c), '-lpthread'], capture_output=True, text=True); self.assertEqual(b.returncode, 0, b.stderr)
                r = subprocess.run([str(Path(d) / 't.exe')], capture_output=True, text=True); self.assertEqual(r.returncode, 0, r.stderr)


if __name__ == '__main__':
    unittest.main()
