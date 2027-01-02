"""The log lines of a refused MapPhysicalMemory (dm/host/hle_svc.c phys_refused): the rule the range broke and, when the SDK refused the thread's address region just before,
that request (World War Z maps the address without looking at the result). The host's own code, compiled and run on this computer with what it calls stood in."""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

HOST = Path(__file__).resolve().parents[2] / 'host'

HEAD = r'''
#include <pthread.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define LOG(fmt, ...) ((void)printf(fmt "\n", ##__VA_ARGS__))
typedef struct { const char *name; uint8_t *base; size_t size; } module_t;
static module_t mods[2] = {{"main", (uint8_t *)0x10000000, 0x5000000}, {"sdk", (uint8_t *)0x20000000, 0x1000000}};
static module_t *module_of(const void *p) {
    for (int i = 0; i < 2; i++) if ((uintptr_t)p - (uintptr_t)mods[i].base < mods[i].size) return &mods[i];
    return NULL;
}
static module_t *dm_sdk_module(void) { return &mods[1]; }
static int plat_mem_read(uint64_t a, void *out, size_t n) { memcpy(out, (const void *)(uintptr_t)a, n); return 0; }
static void mem_init(void) {}
static uint8_t *g_alias = (uint8_t *)0x4010000000; static size_t g_alias_cap = 0x118000000;
'''

MAIN = r'''
static void ask(uint64_t size) {   // AllocateAddressRegion's entry gate: called from sdk+0x33d4d0, which main+0xca53bc called
    static _Alignas(16) uint64_t gate[2], frame[2];
    static uint64_t r[100];
    gate[1] = 0x20000000 + 0x33d4d0; frame[1] = 0x10000000 + 0xca53bc;
    r[2] = size; r[29] = (uintptr_t)frame; r[99] = (uintptr_t)gate; region_ask(r, 0);
}
static void got(uint64_t off) { static uint64_t r[100]; r[8] = 0x4010000000 + off; region_got(r, 8); }
int main(void) {
    phys_refused(0x2C, 0x4010000000 - 0x1000, 0x1000);      // nothing asked yet
    ask(0x38000000); got(0x3e00000); ask(0xc0000000); got(0x40000000);
    phys_refused(0x2C, 0x4128000000, 0x1000);               // every request so far was given
    ask(0x2120000);                                         // refused: the success store is never reached
    phys_refused(0x2C, 0x405b9a9120, 0x2120000);
    phys_refused(0x2D, 0x405b9a9000, 0);                    // an unmap: one line
    for (int i = 0; i < 9; i++) phys_refused(0x2C, 1, 0x1000);
    return 0;
}
'''


@unittest.skipUnless(shutil.which('clang'), 'no clang')
class PhysRefused(unittest.TestCase):
    def test_lines(self):
        src = (HOST / 'hle_svc.c').read_text(encoding='utf-8')
        start = src.index('typedef struct { uint64_t off, size, via; char who[40]; } region_t;')
        code = src[start:src.index("// ---- StandardAllocator's address space ----", start)]
        with tempfile.TemporaryDirectory() as d:
            c, exe = Path(d, 't.c'), Path(d, 't.exe')
            c.write_text(HEAD + code + MAIN, encoding='utf-8', newline='\n')
            r = subprocess.run(['clang', '-std=gnu11', '-Wall', '-Werror', '-Wno-unused-function', str(c), '-o', str(exe), '-pthread'], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            r = subprocess.run([str(exe)], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        out = [ln for ln in r.stdout.splitlines() if not ln.startswith('[mem] address region ')]   # not region_got's own lines
        region = ' (alias region 0x4010000000+0x118000000)'
        self.assertEqual(out[:7], [
            'SVC 0x2c refused: 0x400ffff000+0x1000 is outside the alias region' + region,
            '[mem] address regions at that map: 0 live, 0.00 GB, the last ends at +0.00 GB of 4.38 GB',
            'SVC 0x2c refused: 0x4128000000+0x1000 is outside the alias region' + region,
            '[mem] address regions at that map: 2 live, 3.88 GB, the last ends at +4.00 GB of 4.38 GB',
            'SVC 0x2c refused: 0x405b9a9120+0x2120000 is not whole 4 KiB pages' + region,
            "[mem] address regions at that map: 2 live, 3.88 GB, the last ends at +4.00 GB of 4.38 GB; this thread's last region request was refused (inferred): 0.03 GB asked, "
            'returning to main+0xca53bc, via sdk+0x33d4d0',
            'SVC 0x2d refused: 0x405b9a9000+0 is empty' + region])
        self.assertEqual(sum(ln.startswith('SVC') for ln in out[7:]), 9)
        self.assertEqual(sum(ln.startswith('[mem]') for ln in out), 8)   # the second line stops at 8

    def test_the_svc_uses_it(self):   # and still answers 0xD401, as before
        self.assertIn('phys_refused(num, a, size); regs[0] = 0xD401; return 0;', (HOST / 'hle_svc.c').read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
