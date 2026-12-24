"""Thread stacks in Switch 2's stack region (s2/dm/host/hle_stack_alloc.c, hle_svc.c dm_stack_place): the SDK's own placement is kept, and only when its random tries give up the first
free gap is taken, with its guards. Both parts are cut out of the host and run on this computer; the SDK's allocator is a stand-in that can be told to fail."""
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

HOST = Path(__file__).resolve().parents[3] / 's2/dm/host'
HEAD = r'''
#include <assert.h>
#include <pthread.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define LOG(...) ((void)0)
#define die(...) abort()
#define HLE_FORCE(name, why, ret, fn, ...) static const char *const fn##_name = name; static ret fn(__VA_ARGS__)
typedef struct { const char *name; int nro; } module_t;
static module_t g_mod[2] = {{"main", 0}, {"sdk", 0}}; static int g_nmod = 2;
static struct { uint64_t base, size; } g_map[256]; static int g_nmap;
static uint8_t *g_stack = (uint8_t *)0x7000000000ull; static size_t g_stack_cap = 64 << 20;
static pthread_mutex_t g_map_lock = PTHREAD_MUTEX_INITIALIZER;
static int map_find(uint64_t a, uint64_t n) { for (int i = 0; i < g_nmap; i++) if (a < g_map[i].base + g_map[i].size && g_map[i].base < a + n) return i + 1; return 0; }
static uint64_t sdk_gives; static int made;   // the SDK's allocator: the address it finds, 0 = its tries gave up
static void sdk_ctor(void *s, uint64_t a, uint64_t b, uint64_t g) { (void)s; (void)a; (void)b; (void)g; made++; }
static void sdk_base(void *s, uint64_t a, uint64_t b, uint64_t g, const void *f, size_t n) { (void)s; (void)a; (void)b; (void)g; (void)f; (void)n; made++; }
static uint64_t sdk_a2(void *s, uint64_t n, uint64_t al) { (void)s; (void)n; (void)al; return sdk_gives; }
static uint64_t sdk_a3(void *s, uint64_t n, uint64_t al, uint64_t o) { (void)s; (void)n; (void)al; (void)o; return sdk_gives; }
static uint64_t sdk_a4(void *s, uint64_t n, uint64_t al, uint64_t o, uint64_t (*r)(uint64_t)) { (void)s; (void)n; (void)al; (void)o; assert(r); return sdk_gives; }
static void *module_sym(module_t *m, const char *n);
'''
MAIN = r'''
static void *module_sym(module_t *m, const char *n) {
    if (strcmp(m->name, "sdk")) return NULL;
    return !strcmp(n, CTOR1) || !strcmp(n, CTOR2) ? (void *)sdk_ctor : !strcmp(n, CTOR_BASE) ? (void *)sdk_base : !strcmp(n, ALLOC2) ? (void *)sdk_a2 : !strcmp(n, ALLOC3) ? (void *)sdk_a3 :
           !strcmp(n, ALLOC4) ? (void *)sdk_a4 : NULL;
}
static uint64_t rnd(uint64_t m) { return m / 2; }
#define MB (1ull << 20)
#define S ((uint64_t)(uintptr_t)g_stack)
static void add(uint64_t b, uint64_t n) { assert(b >= S && b + n <= S + g_stack_cap && !map_find(b, n)); g_map[g_nmap].base = b; g_map[g_nmap++].size = n; }
int main(void) {
    const uint64_t G = 0x10000; int st, other, forb, base;
    h_sal_ctor1(&st, S, S + g_stack_cap, G); h_sal_ctor2(&other, 0x1000, 0x100000, G);
    h_sal_ctor_base(&base, S, S + g_stack_cap, G, NULL, 0); h_sal_ctor_base(&forb, S, S + g_stack_cap, G, &st, 1); assert(made == 4);
    sdk_gives = 0x1234000;   // a place the SDK finds is always kept
    assert(h_sal_alloc2(&st, MB, 0x1000) == 0x1234000 && h_sal_alloc3(&base, MB, 0x1000, 0) == 0x1234000 && h_sal_alloc4(&base, MB, 0x1000, 0, rnd) == 0x1234000 && h_sal_alloc2(&other, MB, 0x1000) == 0x1234000);
    sdk_gives = 0;           // it gives up: the first gap, only for the stack region's allocators
    assert(h_sal_alloc2(&st, MB, 0x1000) == S + G && h_sal_alloc3(&base, MB, 0x1000, 0) == S + G && h_sal_alloc4(&base, MB, 0x1000, 0, rnd) == S + G);
    assert(!h_sal_alloc2(&other, MB, 0x1000) && !h_sal_alloc4(&forb, MB, 0x1000, 0, rnd));
    int n = 0; uint64_t a;   // filled with 8 MB stacks: each with its guards free, until none fits
    while ((a = h_sal_alloc2(&st, 8 * MB, 0x1000))) { assert(!map_find(a - G, 8 * MB + 2 * G) && a - G >= S && a + 8 * MB + G <= S + g_stack_cap); add(a, 8 * MB); n++; }
    assert(n == 7);
    uint64_t gone = g_map[3].base; g_map[3] = g_map[--g_nmap];   // one stack ends: exactly its place comes back
    assert(h_sal_alloc2(&st, 8 * MB, 0x1000) == gone && h_sal_alloc2(&st, 8 * MB + 0x1000, 0x1000) == 0);
    a = dm_stack_place(0x1000, 0x10000, 0x3000, 0x4000); assert(a && (a - 0x3000) % 0x10000 == 0);
    assert(!dm_stack_place(0, 0x1000, 0, G) && !dm_stack_place(g_stack_cap, 0x1000, 0, G) && !dm_stack_place(MB, 0x1000, 0, UINT64_MAX - 0xffff) && !dm_stack_place(MB, 0x3000, 0, G));
    g_nmap = 0; srand(1);    // stacks of mixed sizes that come and go at random: never over another, never without guards, and refused only when no gap is wide enough
    for (int k = 0; k < 20000; k++) {
        if (g_nmap && rand() % 3 == 0) { int i = rand() % g_nmap; g_map[i] = g_map[--g_nmap]; continue; }
        uint64_t sz = rand() % 4 ? (uint64_t)(1 + rand() % 128) << 12 : 8 * MB; if (g_nmap > 200) continue;
        a = h_sal_alloc2(&st, sz, 0x1000);
        if (a) { assert(!map_find(a - G, sz + 2 * G) && a - G >= S && a + sz + G <= S + g_stack_cap); add(a, sz); }
        else for (uint64_t t = S + G; t + sz + G <= S + g_stack_cap; t += 0x1000) assert(map_find(t - G, sz + 2 * G));
    }
    int st2 = 0; h_sal_ctor1(&st, 0x1000, 0x100000, G); assert(!h_sal_alloc2(&st, 0x1000, 0x1000)); (void)st2;   // the object made again for another region
    return 0;
}
'''


@unittest.skipUnless(shutil.which('cc'), 'no C compiler')
class StackPlaces(unittest.TestCase):
    def test_the_first_gap_only_when_the_sdk_gives_up(self):
        svc = (HOST / 'hle_svc.c').read_text(encoding='utf-8')
        code = re.search(r'int dm_stack_region_matches\(uint64_t start.*?\n', svc).group(0) + re.search(r'uint64_t dm_stack_place\(.*?\n}\n', svc, re.S).group(0)
        code += (HOST / 'hle_stack_alloc.c').read_text(encoding='utf-8').replace('#include "hle.h"\n', '')
        with tempfile.TemporaryDirectory() as d:
            c = Path(d) / 't.c'; c.write_text(HEAD + code + MAIN, encoding='utf-8', newline='')
            b = subprocess.run(['cc', '-std=gnu11', '-O1', '-w', '-UNDEBUG', '-o', str(Path(d) / 't.exe'), str(c), '-lpthread'], capture_output=True, text=True); self.assertEqual(b.returncode, 0, b.stderr)
            r = subprocess.run([str(Path(d) / 't.exe')], capture_output=True, text=True, timeout=60); self.assertEqual(r.returncode, 0, r.stderr)


if __name__ == '__main__':
    unittest.main()
