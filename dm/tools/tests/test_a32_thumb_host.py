"""dm/host/a32/a32_rt.c with a module that has Thumb code (dm/tools/a32t): the list behind the code read into a table by halfword, odd addresses run from it
(a32_run, and what the jump stub reads), refused lists, and a module without the list, which stops at an odd address as before. The C file is built as it is,
with stand-ins for the assembly and the memory calls."""
import os
import shutil
import struct
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
A32 = REPO / 'dm/host/a32'

MMAN = '''#pragma once
#include <stdlib.h>
enum { PROT_READ = 1, PROT_WRITE = 2, PROT_EXEC = 4, MAP_PRIVATE = 1, MAP_ANONYMOUS = 2 };
#define MAP_FAILED ((void *)-1)
static inline void *mmap(void *a, size_t n, int p, int f, int d, long o) { (void)a; (void)p; (void)f; (void)d; (void)o; return calloc(1, n); }
static inline int munmap(void *a, size_t n) { (void)n; free(a); return 0; }
static inline int mprotect(void *a, size_t n, int p) { (void)a; (void)n; (void)p; return 0; }
'''
MAIN = r'''
#include <stdio.h>
#include "a32_rt.c"
static const uint8_t *g_code; static uint32_t g_at[8]; static int g_n;
void a32_exit_stub(void) {} void a32_jump_stub(void) {}
int a32_host_svc(a32_ctx *c, uint32_t n) { (void)c; (void)n; return 0; }
int a32_host_undef(a32_ctx *c, uint32_t w) { (void)c; (void)w; return 0; }
int a32_host_bridge(a32_ctx *c, uint32_t s) { (void)c; (void)s; return 0; }
int a32_host_miss(a32_ctx *c, uint32_t p) { (void)c; (void)p; return 0; }
#define BASE 0x100000u
void a32_enter(a32_ctx *c, const void *host) {   /* what is entered, then where the test sends it next */
    static const uint32_t next[] = {BASE + 0x13, BASE + 0x1B, BASE + 0x15};
    g_at[g_n] = (uint32_t)((const uint8_t *)host - g_code);
    c->exit_reason = g_n ? A32_EXIT_THUMB : A32_EXIT_LOOKUP; c->next_pc = next[g_n++];
}
static size_t slurp(const char *p, uint8_t *b, size_t n) { FILE *f = fopen(p, "rb"); if (!f) return 0; n = fread(b, 1, n, f); fclose(f); return n; }
int main(int argc, char **argv) {
    static uint32_t cb[1024], tb[1024]; (void)argc;
    a32_code_file f; a32_module m = {0}; a32_rt rt = {&m, 1, 0, 0, 0xFFF00000u, NULL}; a32_ctx c = {0};
    size_t cl = slurp(argv[1], (uint8_t *)cb, sizeof cb), tl = slurp(argv[2], (uint8_t *)tb, sizeof tb);
    if (a32_code_parse((uint8_t *)cb, cl, (uint8_t *)tb, tl, &f)) { printf("refused\n"); return 0; }
    if (a32_module_map(&m, &f, BASE, "t")) return 1;
    g_code = m.code;
    int stop = a32_run(&rt, &c, BASE + 0x10);
    printf("%s %x at", a32_stop_name(stop), c.next_pc - BASE);
    for (int i = 0; i < g_n; i++) printf(" %x", g_at[i]);
    printf("; index %x %x %d; pc", a32_thumb.n ? a32_thumb.lo - BASE : 0, a32_thumb.n, a32_thumb.code == m.code && a32_thumb.table == m.thumb);
    for (uint32_t at = 32; at < 64; at += 8) printf(" %x", a32_guest_pc_of(&rt, m.code + at + 4, NULL) - BASE);
    printf("\n");
    return 0;
}
'''
MAGIC = struct.pack('<II', 0x00544854, 0x00323354)


def files(entries, count=None):
    """a code file of 64 bytes, veneers and all, with A32 code at guest 0x10 (code offset 32) and the Thumb list, and its table file"""
    code = bytes(32) + struct.pack('<I', 0xD503201F) * 8
    if entries is not None:
        code += b''.join(struct.pack('<II', *e) for e in entries) + struct.pack('<II', len(entries) if count is None else count, 0) + MAGIC
    table = [0] * 8; table[4] = 32
    return (b'A32C' + struct.pack('<IIIII', 2, 0, len(code), 0, len(table)) + bytes(8) + code,
            b'A32T' + struct.pack('<III', 2, 0, len(table)) + struct.pack('<8I', *table))


@unittest.skipUnless(shutil.which('cc'), 'no cc')
class Host(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = Path(tempfile.mkdtemp(prefix='a32-thumb-')); cls.addClassCleanup(shutil.rmtree, cls.d, True)
        (cls.d / 'inc/sys').mkdir(parents=True); (cls.d / 'inc/sys/mman.h').write_text(MMAN, encoding='utf-8')
        (cls.d / 't.c').write_text(MAIN, encoding='utf-8')
        cls.exe = cls.d / ('t.exe' if os.name == 'nt' else 't')
        r = subprocess.run(['cc', '-std=gnu11', '-O1', '-Wall', '-Wno-attributes', '-Wno-ignored-attributes', f'-I{cls.d / "inc"}', f'-I{A32}', '-o', str(cls.exe), str(cls.d / 't.c')],
                           capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=300)
        if r.returncode: raise AssertionError(r.stderr)

    def run_with(self, *a, **k):
        for name, b in zip(('code', 'table'), files(*a, **k)): (self.d / name).write_bytes(b)
        r = subprocess.run([str(self.exe), str(self.d / 'code'), str(self.d / 'table')], capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout.strip()

    def test_thumb_code_runs_from_its_list(self):   # 0x10 (A32) -> 0x13 -> 0x1b -> 0x15, which has no translation
        self.assertEqual(self.run_with([(0x13, 40), (0x1B, 48), (0x1D, 56)]), 'THUMB 15 at 20 28 30; index 12 6 1; pc 10 13 1b 1d')

    def test_a_module_without_the_list_stops_as_before(self):
        self.assertEqual(self.run_with(None), 'THUMB 13 at 20; index 0 0 0; pc 10 10 10 10')

    def test_a_list_that_does_not_hold_is_refused(self):
        for bad in ([(0x12, 40)], [(0x13, 40), (0x13, 48)], [(0x1B, 40), (0x13, 48)], [(0x13, 42)], [(0x13, 64)], [(0x13, 0)], [(0x21, 40)]):
            with self.subTest(bad): self.assertEqual(self.run_with(bad), 'refused')
        self.assertEqual(self.run_with([(0x13, 40)], count=1 << 28), 'refused')


if __name__ == '__main__':
    unittest.main()
