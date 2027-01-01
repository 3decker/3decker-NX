"""The Joy-Con IR camera's service for a game that links its own client (dm/host/hle_irs.c; L.A. Noire's null read at main+0xeaca34) and the shared memory it hands out
(dm/host/hle_svc.c shmem_map), compiled and run on this computer with the host around them stood in."""
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

HOST = Path(__file__).resolve().parents[2] / 'host'

STUB = r'''
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <stdlib.h>
#include <errno.h>
#undef NDEBUG
#include <assert.h>
typedef uint32_t Result;
#define RES_OK 0
#define LOG(...) ((void)(logged++))
#define die(...) abort()
static int logged __attribute__((unused));
typedef struct { const void *bytes; size_t size; } hle_shmem;
uint32_t hle_new_shmem(const hle_shmem *m);
'''

IRS_MAIN = r'''
static const hle_shmem *shared;
uint32_t hle_new_shmem(const hle_shmem *m) { shared = m; return 0x1042; }
static sf_req q;
static Result ask(unsigned cmd, const void *in, size_t n) {
    memset(&q, 0, sizeof q); q.cmd = cmd; q.in = in; q.nin = n; return dm_irs_serve(&q);
}
int main(void) {
    uint64_t aruid = 0;
    assert(ask(302, &aruid, 8) == RES_OK && !q.copy && !q.nout);
    assert(ask(304, &aruid, 8) == RES_OK && q.copy == 0x1042 && shared && shared->size == 0x8000);
    const uint8_t *s = shared->bytes;
    for (int i = 0; i < 9; i++) { uint32_t v; memcpy(&v, s + i * 0xe30, 4); assert(v == 2); }   // every camera unconnected
    for (size_t i = 0; i < 0x8000; i++) if (i >= 0x7fb0 || i % 0xe30 >= 4) assert(!s[i]);
    uint32_t npad = 3;
    assert(ask(311, &npad, 4) == RES_OK && q.nout == 4 && q.out[0] == 3 && !q.out[1]);
    npad = 0x20; assert(ask(311, &npad, 4) == RES_OK && q.out[0] == 8);
    npad = 8; assert(ask(311, &npad, 4) == 0xdecd && !q.nout);
    assert(ask(311, &npad, 2) == 0x1ce0a);
    uint8_t run[0x38] = {0};   // RunClusteringProcessor for player 1, as the game asks at the start
    assert(ask(307, run, sizeof run) == RES_OK);
    run[0] = 9; assert(ask(307, run, sizeof run) == 0x198cd);
    run[0] = 0; run[1] = 1; assert(ask(307, run, sizeof run) == 0x198cd);
    run[1] = 0; assert(ask(309, run, 16) == 0xf0cd && ask(314, run, 16) == 0xdecd && ask(305, run, 16) == RES_OK && ask(307, run, 2) == 0x1ce0a);
    assert(ask(SF_CLOSE, NULL, 0) == RES_OK && !logged);
    assert(ask(400, NULL, 0) == 0x1ba0a && logged == 1);
    return 0;
}
'''

SVC_HEAD = r'''
#define PROT_NONE 0
#define PROT_READ 1
#define PROT_WRITE 2
#define MAX_MAP 4
#define pthread_mutex_t int   // (the C library may have its own already)
static int locked;
static void pthread_mutex_lock(int *m) { (void)m; assert(!locked); locked = 1; }
static void pthread_mutex_unlock(int *m) { (void)m; assert(locked); locked = 0; }
static int g_map_lock, g_nmap, page = PAGE, prot = -1, views, released;
static int getpagesize(void) { return page; }
static uint8_t *g_as, *g_alias, *g_stack; static size_t g_stack_cap;
static struct { uint64_t base, size, src; uint32_t state; } g_map[MAX_MAP];
#define MADV_DONTNEED 4
static int madvise(void *a, size_t n, int advice) { (void)a; (void)n; (void)advice; return 0; }
static int mprotect(void *a, size_t n, int p) { assert(!((uintptr_t)a & (page - 1)) && !(n & (page - 1))); prot = p; return 0; }
static void dm_guest_write_prepare(void *a, size_t n) { (void)a; (void)n; }
static int maps_again(const char *what, uintptr_t a, size_t n, int *tries) { (void)what; (void)a; (void)n; (void)tries; return 0; }   // 3DECKER-NX: mprotect above never fails
static int pmap_find(uint64_t a, uint64_t n) { (void)a; (void)n; return views; }
static int guest_release(uintptr_t lo, uintptr_t hi) { memset((void *)lo, 0, hi - lo); released++; return 1; }
'''

SVC_MAIN = r'''
int main(void) {
    static uint8_t bytes[0x8000] = {0x53, [0x7fff] = 0x49};
    const hle_shmem m = {bytes, sizeof bytes};
    uint8_t *raw = calloc(1, 0x90000), *block = (uint8_t *)(((uintptr_t)raw + 0xffff) & ~(uintptr_t)0xffff);   // [as 0x20000][alias 0x20000][stack 0x20000][heap]
    g_as = block; g_alias = block + 0x20000; g_stack = block + 0x40000; g_stack_cap = 0x20000;
    uint64_t as = (uintptr_t)g_as, al = (uintptr_t)g_alias, st = (uintptr_t)g_stack;
    assert(shmem_map(1, &m, st + 1, 0x8000, 1) == 0xCC01 && shmem_map(1, &m, st, 0x4000, 1) == 0xCA01 && shmem_map(1, &m, st, 0x8000, 3) == 0xD801);
    assert(shmem_map(1, &m, al, 0x8000, 1) == 0xDC01 && shmem_map(1, &m, al - 0x4000, 0x8000, 1) == 0xDC01 && shmem_map(1, &m, st + 0x20000, 0x8000, 1) == 0xDC01);
    assert(prot == -1 && !g_nmap);
    uint64_t at[] = {as, st + 0x10000};
    for (int i = 0; i < 2; i++) {
        assert(!shmem_map(1, &m, at[i], 0x8000, 1) && g_nmap == 1 && g_map[0].state == 6 && prot == PROT_READ);
        assert(!memcmp((void *)(uintptr_t)at[i], bytes, sizeof bytes));
        assert(shmem_map(1, &m, at[i] + 0x4000, 0x8000, 1) == 0xD401 && shmem_map(0, &m, at[i] + 0x1000, 0x8000, 0) == 0xD401);
        assert(!shmem_map(0, &m, at[i], 0x8000, 0) && !g_nmap && released == i + 1);
        assert(shmem_map(0, &m, at[i], 0x8000, 0) == 0xD401);
    }
    // an address only 4 KB aligned: with larger host pages the neighbours keep their bytes and stay writable
    uint64_t odd = st + 0x3000; ((uint8_t *)(uintptr_t)odd)[-1] = 0x77;
    assert(!shmem_map(1, &m, odd, 0x8000, 1) && prot == (PAGE == 0x1000 ? PROT_READ : (PROT_READ | PROT_WRITE)));
    assert(!shmem_map(0, &m, odd, 0x8000, 0) && ((uint8_t *)(uintptr_t)odd)[-1] == 0x77 && released == (PAGE == 0x1000 ? 3 : 2));
    g_map[0].base = st; g_map[0].size = 0x1000; g_map[0].src = 0; g_map[0].state = 0x0B; g_nmap = 1;   // a thread's stack
    assert(shmem_map(1, &m, st, 0x8000, 1) == 0xD401 && shmem_map(0, &m, st, 0x8000, 0) == 0xD401 && g_nmap == 1);
    views = 1; assert(shmem_map(1, &m, as, 0x8000, 1) == 0xD401); views = 0;
    g_nmap = MAX_MAP; for (int i = 1; i < MAX_MAP; i++) g_map[i] = g_map[0];
    assert(shmem_map(1, &m, as, 0x8000, 1) == 0xCE01 && !locked);
    free(raw); return 0;
}
'''


def between(text, start, end):
    i = text.index(start)
    return text[i:text.index(end, i)]


@unittest.skipUnless(shutil.which('clang'), 'no clang')
class IrsService(unittest.TestCase):
    def run_c(self, tmp, name, source, *flags):
        src, exe = Path(tmp) / (name + '.c'), Path(tmp) / (name + '.exe')
        src.write_text(source, encoding='utf-8', newline='\n')
        for cmd in (['clang', '-std=gnu11', '-Wall', '-Werror', '-Wno-unused-function', *flags, str(src), '-o', str(exe)], [str(exe)]):
            r = subprocess.run(cmd, capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)

    def test_answers(self):
        header = (HOST / 'hle.h').read_text(encoding='utf-8')
        request = between(header, '#define SF_CLOSE', 'typedef Result (*sf_serve)')
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, 'hle.h').write_text(STUB + request, encoding='utf-8')
            self.run_c(tmp, 'irs', (HOST / 'hle_irs.c').read_text(encoding='utf-8') + IRS_MAIN)

    def test_shared_memory(self):
        svc = (HOST / 'hle_svc.c').read_text(encoding='utf-8')
        code = ''.join((between(svc, 'static int map_find(', '// PEANUTS: writable views'),
                        between(svc, 'static int memory_contains(', 'static uint32_t map_arguments('),
                        between(svc, '#define ST_SHARED', 'int svc_thread(')))
        with tempfile.TemporaryDirectory() as tmp:
            for page in ('0x1000', '0x4000'):
                self.run_c(tmp, 'svc' + page, STUB + SVC_HEAD + code + SVC_MAIN, '-DPAGE=' + page)

    def test_other_handles_keep_the_placeholder(self):
        svc = (HOST / 'hle_svc.c').read_text(encoding='utf-8')
        case = between(svc, 'case 0x13: case 0x14:', 'case 0x2C:')
        self.assertRegex(case, r'if \(!m\) goto unserved;')
        self.assertRegex(svc, r'default: unserved:\n\s+if \(!g_seen')

    def test_only_a_games_own_client_reaches_it(self):   # the SDK's nn::irsensor stays taken over
        off = (HOST / 'hle_offline.c').read_text(encoding='utf-8')
        self.assertGreaterEqual(len(re.findall(r'HLE_FORCE\("_ZN2nn8irsensor', off)), 10)
        self.assertIn('{"irs", dm_irs_serve, sf_always}', (HOST / 'hle_sf.c').read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
