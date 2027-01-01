"""The write log (nvn_dirty.c, DM_VK_DIRTY_LOG): over random writes, uploads, pools that come and go and protections that fail, a texture it says is still clean is one the full
look at its pages finds clean, and the same textures are found written with it as without it. Ordinary textures, and those of sparse pools through their page table."""
from pathlib import Path
import os
import shutil
import subprocess
import tempfile
import unittest

GFX = Path(__file__).resolve().parents[2] / 'gfx'

HEAD = r'''
#include <stdatomic.h>
#include <stddef.h>
#include <stdint.h>
int t_mprotect(void *a, size_t n, int prot);
int t_pagesize(void);
#define mprotect t_mprotect
#define getpagesize t_pagesize
typedef struct { const char *name; const uint8_t *base; } module_t;
static module_t *module_of(const void *p) { (void)p; return NULL; }
typedef struct { uint32_t numer, denom; } plat_timebase_t;
#define plat_timebase(t) ((t)->numer = (t)->denom = 1)
#define plat_abs_time() 1
#define LOG(...) ((void)0)
#define LOGQ(q, ...) ((void)0)
#define die(...) abort()
static int plat_mem_read(uint64_t a, void *out, size_t n) { (void)a; (void)out; (void)n; return 0; }
static void dm_fault_hook_register(int (*f)(void *, int, void *)) { (void)f; }
static void dm_fault_explain_register(void (*f)(void *)) { (void)f; }
static void dm_guest_write_prep_register(void (*f)(void *, size_t)) { (void)f; }
#include "dirty_body.h"
#undef mprotect
#undef getpagesize
#include <assert.h>
enum { PG = 4096, NPG = 1 << 14, POOLS = 24, TEX = 300 };
static uint8_t *const M = (uint8_t *)0x10000000;   // an address only
static _Atomic int g_ro[NPG]; static int fail_1_in;
static _Thread_local unsigned rs = 12345;
static unsigned rnd(unsigned n) { rs = rs * 1103515245u + 12345u; return (rs >> 8 & 0xffffff) % n; }
int t_pagesize(void) { return PG; }
int t_mprotect(void *a, size_t n, int prot) {
    size_t p = (size_t)((uint8_t *)a - M) / PG; int bad = prot == PROT_READ && fail_1_in && !rnd((unsigned)fail_1_in);
    for (size_t i = 0; i < (bad ? n / PG / 2 : n / PG); i++) atomic_store(&g_ro[p + i], prot == PROT_READ);
    if (bad) { errno = ENOMEM; return -1; }
    return 0;
}
static void w(size_t page) { for (int k = 0; atomic_load(&g_ro[page]); k++) { assert(k < 1000); assert(on_fault(M + page * PG + 8, 1, NULL)); } }
// The sparse pool: pages of its own range over physical pages of M
typedef struct { const uint8_t *phys; uint64_t gen; } vpte; enum { VPT_LEAF = 512, VP_PAGES = 4096 };
struct vpool { uint8_t *base; uint64_t size; vpte e[VP_PAGES]; }; static struct vpool VP = {(uint8_t *)0x900000000, VP_PAGES * 0x1000ull, {{0}}};
static pthread_mutex_t g_vp_mu = PTHREAD_MUTEX_INITIALIZER; static uint64_t vp_gen = 1, chg[VP_PAGES];
static struct vpool *vpool_at(const void *pool, uint64_t a) { (void)pool; (void)a; return &VP; }
static vpte *vpt_get(struct vpool *v, uint64_t o) { return &v->e[o >> 12]; }
'''
TEXTURE = r'''
typedef struct { const uint8_t *mem; struct { uint64_t size; } L; uint64_t stamp, vgen, vchk_gen; nvn_dlog_seen dlog; const void *vpool; uint64_t (*vrun)[2]; int nvrun, live; } vka_img;
'''
MAIN = r'''
static int changed_since(uint64_t g, const vka_img *t) { for (uint64_t p = (uint64_t)(t->mem - VP.base) >> 12, e = p + (t->L.size >> 12); p < e; p++) if (chg[p] > g) return 1; return 0; }   // (nvn_sparse_changed)
static struct { size_t at, n; int live; } pool[POOLS];
static vka_img tex[TEX], sp[40]; static uint64_t kept, full_dirty, blind, looks, skept, sdirty;
static void upload(vka_img *t) { t->stamp = nvn_dirty_now(); nvn_dirty_protect(t->mem, t->L.size); }
static void supload(vka_img *t) { t->vgen = vp_gen; t->stamp = nvn_dirty_now(); vpt_walk(NULL, (uintptr_t)t->mem, t->L.size, ~0ull, 0, run_protect, 0); }
static void look(int strict, int fix) {   // one full scan of vka_tex_prepare. No protection fails inside it: a failure while it runs is listed past it, and found at the next one
    int fails = fail_1_in; fail_1_in = 0;
    nvn_dirty_now(); nvn_dlog_begin(&g_dl); looks++; blind += g_dl.n < 0;
    for (int i = 0; i < TEX; i++) { vka_img *t = &tex[i];
        int k = nvn_dlog_kept(&g_dl, &t->dlog, t->stamp) && !nvn_dlog_hit(&g_dl, (uintptr_t)t->mem, (uintptr_t)t->mem + t->L.size);
        int wrote = nvn_dirty_since(t->mem, t->L.size, t->stamp);
        kept += k; full_dirty += wrote; if (strict) assert(!(k && wrote));
        nvn_dlog_note(&g_dl, &t->dlog, t->stamp, k || !wrote);
        if (fix && wrote && !k && rnd(4)) upload(t);
    }
    for (int i = 0; i < 40; i++) { vka_img *t = &sp[i]; uint64_t va = (uintptr_t)t->mem;
        int k = dlog_sparse(t) && !changed_since(t->vchk_gen, t), wrote = nvn_sparse_since(NULL, va, t->L.size, t->vgen, t->stamp);
        skept += k; sdirty += wrote; if (strict) assert(!(k && wrote));
        if (k) { t->vchk_gen = vp_gen; nvn_dlog_note(&g_dl, &t->dlog, t->stamp, 1); continue; }
        int again = dlog_sparse_since(t, va); if (strict) assert(again == wrote);
        if (!again) { t->vchk_gen = vp_gen; continue; }
        if (fix && rnd(4)) supload(t);
    }
    fail_1_in = fails;
}
static void add(int i) { pool[i].at = rnd(NPG - 700) * 4096ull; pool[i].n = (1 + rnd(600)) * 4096ull; pool[i].live = 1; nvn_dirty_add_range(M + pool[i].at, pool[i].n); }
static void map(void) { uint64_t p = rnd(VP_PAGES - 40), n = 1 + rnd(40), ph = rnd(NPG - 40); vp_gen++; int none = !rnd(8); for (uint64_t i = 0; i < n; i++) { VP.e[p + i] = (vpte){none ? NULL : M + (ph + i) * PG, vp_gen}; chg[p + i] = vp_gen; } }
static _Atomic int stop, idle; static _Atomic int hold;
static void *writer(void *a) { rs = (unsigned)(uintptr_t)a; while (!atomic_load(&stop)) { if (atomic_load(&hold)) { atomic_fetch_add(&idle, 1); while (atomic_load(&hold)) sched_yield(); atomic_fetch_sub(&idle, 1); } w(rnd(NPG)); } return NULL; }
int main(void) {
    setenv("DM_DIRTY_FAULT_RUN_KB", "64", 1);
    for (int i = 0; i < POOLS; i++) add(i);
    nvn_dirty_add_range(M, NPG / 2 * 4096ull);   // one that stays and holds half of it, after the rest: a span there is its again when its own pool goes, elsewhere nobody's
    for (int i = 0; i < 200; i++) map();
    for (int i = 0; i < TEX; i++) { int p = (int)rnd(POOLS); size_t n = pool[p].n < 65536 || !rnd(20) ? pool[p].n : (1 + rnd(64)) * 1024; tex[i].L.size = n; tex[i].mem = M + pool[p].at + rnd((unsigned)((pool[p].n - n) / 512 + 1)) * 512; upload(&tex[i]); }
    for (int i = 0; i < 40; i++) { uint64_t n = 1 + rnd(40); sp[i].L.size = n * 4096; sp[i].mem = VP.base + rnd((unsigned)(VP_PAGES - n)) * 4096ull; supload(&sp[i]); }
    g_dl_on = 2;
    for (int round = 0; round < 6000; round++) {
        fail_1_in = round % 1000 > 900 ? 6 : 0;
        for (unsigned op = rnd(5); op; op--) switch (rnd(12)) {
            case 0: { int i = (int)rnd(POOLS); if (pool[i].live) { nvn_dirty_remove_range(M + pool[i].at); pool[i].live = 0; } else add(i); } break;
            case 1: map(); break;
            case 2: prep_write(M + rnd(NPG - 16) * 4096ull, 1 + rnd(16 * 4096)); break;
            case 3: case 4: upload(&tex[rnd(TEX)]); break;
            case 5: supload(&sp[rnd(40)]); break;
            default: w(rnd(NPG)); }
        if (round % 701 == 0) for (int i = 0; i < 5000; i++) { upload(&tex[rnd(TEX)]); w(rnd(NPG)); }   // more than the log holds
        if (round % 97 == 0) { g_dl.pos = 0; continue; }   // a scan with the switch off
        look(1, 1);
    }
    fprintf(stderr, "%llu looks, %llu blind; kept %llu, written %llu; sparse: kept %llu, changed %llu\n", (unsigned long long)looks, (unsigned long long)blind, (unsigned long long)kept, (unsigned long long)full_dirty, (unsigned long long)skept, (unsigned long long)sdirty);
    assert(blind > 20 && blind < looks / 4 && kept > looks * TEX / 2 && full_dirty > 5000 && skept > looks * 2 && sdirty > 1000);
    for (int i = 0; i < POOLS; i++) if (!pool[i].live) add(i);
    pthread_t t[3]; fail_1_in = 0; for (int i = 0; i < 3; i++) pthread_create(&t[i], NULL, writer, (void *)(uintptr_t)(77 + i));
    for (int round = 0; round < 300; round++) {
        for (int k = 0; k < 5; k++) look(0, 1);   // (a write in progress may be found at the next look)
        atomic_store(&hold, 1); while (atomic_load(&idle) != 3) sched_yield();
        look(1, 0);
        atomic_store(&hold, 0); while (atomic_load(&idle)) sched_yield();
    }
    atomic_store(&stop, 1); for (int i = 0; i < 3; i++) pthread_join(t[i], NULL);
    printf("%llu looks, %llu blind; kept %llu, written %llu; sparse: kept %llu, changed %llu\n", (unsigned long long)looks, (unsigned long long)blind, (unsigned long long)kept, (unsigned long long)full_dirty, (unsigned long long)skept, (unsigned long long)sdirty);
    return 0;
}
'''


def cut(s, a, b):
    i = s.index(a)
    return s[i:s.index(b, i)]


@unittest.skipUnless(shutil.which('gcc'), 'no C compiler')
class DirtyLog(unittest.TestCase):
    def build(self, tmp, change=lambda s: s):
        body = '\n'.join(l for l in (GFX / 'nvn/nvn_dirty.c').read_text(encoding='utf-8').split('\n') if not l.startswith('#include "../../host/dm.h"'))
        nvn, tex = (GFX / 'nvn/hle_nvn.c').read_text(encoding='utf-8'), (GFX / 'vk_android/vka_tex.c').read_text(encoding='utf-8')
        walk = cut(nvn, 'static int vpt_walk(', 'int nvn_sparse_mapped(')
        known = cut(tex, 'static nvn_dlog_look g_dl;', 'static void dlog_differs(')
        protect = 'static int run_protect(const uint8_t *p, uint64_t n, uint64_t unused) { (void)unused; nvn_dirty_protect(p, n); return 0; }\n'
        if protect.split('(')[0] in walk:
            protect = ''
        tmp = Path(tmp)
        (tmp / 'dirty_body.h').write_text(change(body), encoding='utf-8')
        (tmp / 't.c').write_text(HEAD + walk + protect + TEXTURE + known + MAIN, encoding='utf-8')
        subprocess.run(['gcc', '-std=gnu11', '-O1', '-g', '-D_GNU_SOURCE', '-DS2', '-Wno-unused-function', '-fsanitize=address,undefined', '-I', str(tmp), '-I', str(GFX / 'nvn'),
                        str(tmp / 't.c'), '-o', str(tmp / 't'), '-lpthread'], check=True)
        return subprocess.run([str(tmp / 't')], capture_output=True, text=True, env={**os.environ, 'ASAN_OPTIONS': 'detect_leaks=0'})   # (the tracker leaves old tables to a late reader on purpose)

    def test_same_textures_found(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = self.build(tmp)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_the_test_notices_a_missing_entry(self):
        # The entries of a pool that goes and of a failure in one pool alone are not here: a clean texture's pages are all protected, so the stamps of their release list it already
        for line in ('    dlog_add(lo, hi);   // 3DECKER-NX\n', '    dlog_add(base, end); atomic_fetch_add(&g_now, 1);', '    if (err) { dlog_add(lo, hi); atomic_fetch_add(&g_now, 1); }'):
            with self.subTest(line=line), tempfile.TemporaryDirectory() as tmp:
                def without(s):
                    self.assertEqual(s.count(line), 1)
                    return s.replace(line, line[:line.index('dlog_add')] + line[line.index(';', line.index('dlog_add')):])
                self.assertIn('Assertion', self.build(tmp, without).stderr)


if __name__ == '__main__':
    unittest.main()
