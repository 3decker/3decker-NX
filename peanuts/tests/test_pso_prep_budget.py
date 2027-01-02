"""3DECKER-NX: the preparing step's budget (vka_pso.c pcl_open, pcl_save, pp_prepare and its threads, of both Vulkan engines), run on a simulated driver cache and clock.
A list too large for a shader parts cache that a start reads (Metroid Prime 4: 129,972 programs of about 24 KB) began again at the first program at every start. Each start here
is a process of its own; only its files go to the next one."""
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
MIB = 1 << 20

HARNESS = r'''
#include <assert.h>
#include <errno.h>
#include <pthread.h>
#include <sched.h>
#include <stdatomic.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#if __has_include("vka_pwquiesce.h")   // (the Adreno engine's)
#include "vka_pwquiesce.h"
static vka_pwq g_pw_quiesce = VKA_PWQ_INIT;
#endif
#include "vka_psoguard.h"
#include "vka_ppcover.h"
#undef unlink
#ifdef _WIN32
static int ren(const char *a, const char *b) { remove(b); return rename(a, b); }   // (POSIX replaces the target)
#define rename ren
#endif

// The simulated driver: a program's parts take `per` bytes; a cache is the set of the programs it holds, and its data is that set, said to be the parts' size
enum { NMAX = 1 << 18 };
static uint64_t per; static uint32_t np_file; static long die_at_save, maps_now, depth_now = -1; static int lib_now = 1, saves;
typedef struct { uint8_t head[32]; uint8_t set[NMAX / 8]; } blob;
typedef struct { pthread_mutex_t mu; blob b; uint64_t n; } fcache;
typedef fcache *VkPipelineCache; typedef int VkResult; typedef struct { int sType; void *pNext; int flags; size_t initialDataSize; const void *pInitialData; } VkPipelineCacheCreateInfo;
enum { VK_SUCCESS = 0, VK_INCOMPLETE = 5, VK_ERROR_UNKNOWN = -13, VK_ERROR_OUT_OF_HOST_MEMORY = -1, VK_STRUCTURE_TYPE_PIPELINE_CACHE_CREATE_INFO = 17, VK_PIPELINE_CACHE_HEADER_VERSION_ONE = 1, VK_UUID_SIZE = 16 };
#define VK_NULL_HANDLE NULL
static void head(uint8_t *h) { uint32_t v[4] = {32, 1, 7, 8}; memcpy(h, v, 16); memset(h + 16, 9, 16); }
static uint64_t count(const blob *b) { uint64_t n = 0; for (size_t i = 0; i < sizeof b->set; i++) n += (uint64_t)__builtin_popcount(b->set[i]); return n; }
static VkResult mk(int dev, const VkPipelineCacheCreateInfo *ci, void *a, VkPipelineCache *o) {
    (void)dev; (void)a; fcache *c = calloc(1, sizeof *c); pthread_mutex_init(&c->mu, NULL);
    if (ci->initialDataSize) { memcpy(&c->b, ci->pInitialData, sizeof c->b); c->n = count(&c->b); }
    *o = c; return 0;
}
static void rmc(int dev, VkPipelineCache c, void *a) { (void)dev; (void)a; free(c); }
static VkResult mrg(int dev, VkPipelineCache d, uint32_t n, const VkPipelineCache *s) { (void)dev; (void)n; for (size_t i = 0; i < sizeof d->b.set; i++) d->b.set[i] |= s[0]->b.set[i]; d->n = count(&d->b); return 0; }
static VkResult getd(int dev, VkPipelineCache c, size_t *n, void *d) {
    (void)dev; pthread_mutex_lock(&c->mu); uint64_t sz = 32 + c->n * per; VkResult r = 0;
    if (sz < sizeof c->b) sz = sizeof c->b;   // (never said to be smaller than what is copied: a cache of one program was, and the copy went past the room)
    if (!d) *n = sz; else if (*n < sz) r = VK_INCOMPLETE; else { head(c->b.head); memcpy(d, &c->b, sizeof c->b); *n = sizeof c->b; }
    pthread_mutex_unlock(&c->mu); return r;
}
static struct { VkResult (*vkCreatePipelineCache)(int, const VkPipelineCacheCreateInfo *, void *, VkPipelineCache *); void (*vkDestroyPipelineCache)(int, VkPipelineCache, void *);
                VkResult (*vkMergePipelineCaches)(int, VkPipelineCache, uint32_t, const VkPipelineCache *); VkResult (*vkGetPipelineCacheData)(int, VkPipelineCache, size_t *, void *); } vk = {mk, rmc, mrg, getd};
static struct { int gpl, dev; struct { uint32_t vendorID, deviceID; uint8_t pipelineCacheUUID[16]; } props; } V = {1, 1, {7, 8, {9, 9, 9, 9, 9, 9, 9, 9, 9, 9, 9, 9, 9, 9, 9, 9}}};

// The clock: a program takes 88 ms of one of the four threads, 1 ms when the cache has it; the threads wait for the main loop's looks, so none of its saves is missed
static _Atomic uint64_t clk = 1000000000ull, seen = 1000000000ull;
static uint64_t now_ns(void) { return atomic_load(&clk); }
static int look(unsigned us) { (void)us; atomic_store(&seen, atomic_load(&clk)); sched_yield(); return 0; }
#define usleep look
#define VKA_ENV(name, def) (def)
#define VLOG(...) (printf(__VA_ARGS__), puts(""))
#define VRED_ONCE(...) (printf("RED "), printf(__VA_ARGS__), puts(""))
#define DM_GAME_DEPTH_MODE 2
static const char *envs(const char *n) { return !strcmp(n, "DM_PROFILE_PAIRS") ? "PAIRS" : NULL; }
#define getenv envs
static uint64_t fnv(const void *p, size_t n, uint64_t h) { const uint8_t *b = p; for (size_t i = 0; i < n; i++) { h ^= b[i]; h *= 1099511628211ull; } return h; }
static uint64_t vka_shader_lib_id(void) { return (uint64_t)lib_now; }
static int prep_full(void) { return 1; }
static int prep_depth_list(void) { return -1; }
static int prep_depth_seed(void) { return -1; }
static int vka_init(void) { return 1; }
static int gpl_on(void) { return 1; }
static int vka_classic_rp(void) { return 0; }
static uint64_t mem_avail_mb(void) { return 8000; }
static _Atomic uint64_t g_pcl_made;
static int plat_maps_count(int *m) { *m = 65530; return maps_now >= 0 ? (int)maps_now : atomic_load(&g_pcl_made) ? (int)-maps_now : 5000; }   // (below 0: only once a program is made, what a busy moment of the PC does)
static size_t vka_shader_drop_modules(void) { return 0; }
static size_t vka_shader_module_bytes(void) { return 0; }
static _Atomic int g_pl_due;
static void vka_fp_host(const char *n) { (void)n; }
#define pthread_setname_np(...) ((void)0)
static char g_pc_path[64] = "c", g_pw_path[64] = "k";
static _Atomic uint64_t g_pcl_made; static VkPipelineCache g_pcl, g_pcl_dt; static _Atomic int g_pcl_ig, g_pso_paused, g_pp_skip, g_pw_start_total, g_pw_running; static _Atomic uint32_t g_pw_processed, g_pw_next;
static uint32_t g_pw_limit; static pthread_mutex_t g_save_mu = PTHREAD_MUTEX_INITIALIZER, g_mu = PTHREAD_MUTEX_INITIALIZER; static struct { int n; } g_lib[4]; enum { L_PRE = 1, L_FS, L_PREFS };
static void pc_open(void);
static int pc_stage(const char *tmp, const void *data, size_t len) {
    if (strstr(tmp, ".parts") && !strstr(tmp, ".done") && ++saves == die_at_save) { FILE *f = fopen(tmp, "wb"); fwrite(data, 1, len / 2, f); fclose(f); puts("DIED in the write"); fflush(stdout); _exit(0); }
    FILE *f = fopen(tmp, "wb"); int ok = f && fwrite(data, 1, len, f) == len; if (f) fclose(f);
    return ok;
}
static int pc_write_atomic(const char *path, const char *tmp, const void *data, size_t len) { return pc_stage(tmp, data, len) && !rename(tmp, path); }
WRITE
static void *pl_slurp(const char *path, size_t *n) {   // (a parts file reads as the size of its programs' parts: the real one's limit is checked in the source)
    *n = 0;
    if (!strcmp(path ? path : "", "PAIRS")) { uint8_t *p = calloc(np_file, 16); for (uint32_t i = 0; i < np_file; i++) { uint32_t k = i + 1; memcpy(p + 16 * i, &k, 4); memcpy(p + 16 * i + 8, &k, 4); } *n = (size_t)np_file * 16; return p; }
    FILE *f = path && *path ? fopen(path, "rb") : NULL; if (!f) return NULL;
    uint8_t *d = calloc(1, 1 << 24); size_t g = fread(d, 1, 1 << 24, f); fclose(f);
    if (g == sizeof(blob)) { g = 32 + count((blob *)d) * per; if (g >= (size_t)VKPG_PARTS_READ_MB << 20) { puts("RED not read"); free(d); return NULL; } }
    *n = g; return d;
}
TYPES
HASHES
OPEN
static void pc_open(void) { static int o; if (!o++) pcl_open(); }
static void late(void);
SAVE
static _Atomic uint32_t newp, foundp; static _Atomic int shown_min = 1 << 30, shown_max;
static int prog_parts(const void *r) {
    uint32_t k; memcpy(&k, r, 4);
    while (atomic_load(&clk) > atomic_load(&seen) + 2000000000ull) sched_yield();
    pthread_mutex_lock(&g_pcl->mu); int had = g_pcl->b.set[k >> 3] >> (k & 7) & 1; if (!had) { g_pcl->b.set[k >> 3] |= (uint8_t)(1 << (k & 7)); g_pcl->n++; } pthread_mutex_unlock(&g_pcl->mu);
    if (!had) atomic_fetch_add(&g_pcl_made, 1);
    atomic_fetch_add(had ? &foundp : &newp, 1); atomic_fetch_add(&clk, had ? 250000 : 22000000);
    int t = atomic_load(&g_pw_start_total); if (t < atomic_load(&shown_min)) atomic_store(&shown_min, t); if (t > atomic_load(&shown_max)) atomic_store(&shown_max, t);
    return 1;
}
// (the guard's files are t_android_psoguard.c's)
#define PG_STUBS static int g_pg_fd = -1; static uint64_t g_pg_skip[1]; static size_t g_pg_nskip; static _Atomic uint32_t g_pg_skipped, g_pg_big; static _Atomic int g_pg_lowmem; static uint64_t g_pg_floor = 1024; \
    static void pg_slot(int me, uint64_t h) { (void)me; (void)h; (void)g_pg_fd; } static void pg_open(void) {} static void pp_hold(int me) { (void)me; }
STEP
// Saves by hand, one thread, the counts 34 programs behind at the first one
static void made_to(uint32_t from, uint32_t to) { for (uint32_t i = from; i < to; i++) { atomic_store(&seen, atomic_load(&clk)); prog_parts(&g_pairs[i]); } }
static uint32_t late_one;   // a program made and counted while the stamp alone is about to be written
static void late(void) { uint32_t i = late_one; late_one = 0; if (i) { made_to(i, i + 1); atomic_store(&g_pairs_done, i + 1); } }
static void by_hand(int how) {
    pc_open(); uint32_t n = (uint32_t)g_npairs; pstamp st = {0}; size_t sn = 0;
    if (how == 6) { made_to(0, n / 2); atomic_store(&g_pairs_done, n / 2); pcl_save(1); made_to(n / 2, n); }   // too large for a file now: the one before stays
    else { made_to(0, n - (how == 7)); atomic_store(&g_pairs_done, n - 34); }
    pcl_save(1); int s0 = saves;
    if (how == 4) { VkPipelineCacheCreateInfo ci = {0}; mk(1, &ci, NULL, &g_pcl_dt); atomic_store(&g_pcl_ig, 1); }   // the game runs: the last save was the main file's
    if (how == 5) { atomic_store(&g_pairs_done, n); pcl_save(0); }   // not a last save: nothing
    else { late_one = how == 7 ? n - 1 : 0; atomic_store(&g_pairs_done, n - (how == 7)); pcl_save(1); pcl_save(1); }
    pstamp *p = pl_slurp("c.parts.done", &sn); if (p && sn == sizeof st) st = *p;
    printf("HAND stamp %u of %u parts %d after %d\n", st.pairs_done, n, s0, saves - s0);
}
int main(int argc, char **argv) {   // programs, bytes each, library, die at save, maps, learned programs added first, the depth mode found wrong
    assert(argc == 8);
    np_file = (uint32_t)atoi(argv[1]); per = (uint64_t)atoll(argv[2]); lib_now = atoi(argv[3]); die_at_save = atol(argv[4]); maps_now = atol(argv[5]); depth_now = atol(argv[7]);
    int add = atoi(argv[6]);
    if (add) { pc_open(); for (int i = 0; i < add; i++) { memset(&g_learn[g_nlearn], 0, sizeof *g_learn); uint32_t k = 200000u + (uint32_t)i; memcpy(&g_learn[g_nlearn], &k, 4); ((prec *)&g_learn[g_nlearn])->n = 1; g_nlearn++; } }
    if (depth_now > 2) { by_hand((int)depth_now); return 0; }
    pp_prepare();
    if (depth_now > 0) { atomic_store(&g_pairs_done, 0); atomic_store(&g_learn_done, 0); atomic_store(&g_prep_depth_zero, 0); atomic_fetch_add(&g_pcl_made, 1); pcl_save(1); }   // (as pf_drain does)
    printf("END new %u found %u pairs %u of %u learned %u cut %d mib %llu shown %d-%d saves %d\n", atomic_load(&newp), atomic_load(&foundp), atomic_load(&g_pairs_done), (unsigned)g_npairs,
           atomic_load(&g_learn_done), atomic_load(&g_pp_cut), (unsigned long long)(g_pcl->n * per >> 20), newp + foundp ? atomic_load(&shown_min) : 0, atomic_load(&shown_max), saves);
    return 0;
}
'''


def between(s, a, b):
    i = s.index(a)
    return s[i:s.index(b, i)]


def harness(engine):
    s = (ROOT / 'dm/gfx' / engine / 'vka_pso.c').read_text(encoding='utf-8')
    types = between(s, 'typedef struct { uint8_t md[6][8];', 'static _Atomic uint64_t g_pf_set')
    hashes = between(s, 'static uint64_t prec_hash(', 'static void *pl_slurp(')
    step = (between(s, '#define PP_MAXT 8', '// The guard (vka_psoguard.h)') + 'PG_STUBS\n#define PP_HELD (UINT32_MAX - 1)\n' +
            between(s, "// 3DECKER-NX: the memory maps, looked at by whichever comes first", '// The programs the game sets (nvnProgramSetShaders)'))
    return (HARNESS.replace('TYPES', types).replace('HASHES', hashes).replace('\nOPEN\n', '\n' + between(s, 'static void pcl_open(void) {', "// The shader parts' cache, its stamp") + '\n')
            .replace('\nWRITE\n', '\n' + between(s, 'static int pc_write_parts(', '// The cache and the prewarm list') + '\n').replace('\nSAVE\n', '\n' + between(s, 'static void pcl_save(int force) {', '// PEANUTS: before the game (vka_pso_prepare_launch)').replace('        made = atomic_load(&g_pcl_made);', '        late(); made = atomic_load(&g_pcl_made);') + '\n').replace('\nSTEP\n', '\n' + step + '\n'))


class Budget:
    engine = ''

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(prefix='prep-budget-')
        d = Path(cls.tmp.name)
        (d / 't.c').write_text(harness(cls.engine), encoding='utf-8', newline='')
        cls.exe = d / 't.exe'
        subprocess.run(['cc', '-std=gnu11', '-O1', '-Wall', '-Wno-unused', '-Wno-constant-logical-operand', '-Wno-format', '-Wno-parentheses', '-Wno-misleading-indentation', '-I' + str(ROOT / 'dm/gfx' / cls.engine), '-pthread',
                        str(d / 't.c'), '-o', str(cls.exe)], check=True)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def setUp(self):
        self.run_dir = tempfile.TemporaryDirectory(prefix='prep-run-', dir=self.tmp.name)
        self.addCleanup(self.run_dir.cleanup)

    def start(self, n, per, lib=1, die=0, maps=5000, learned=0, wrong=0):
        r = subprocess.run([str(self.exe), *map(str, (n, per, lib, die, maps, learned, wrong))], cwd=self.run_dir.name, capture_output=True, text=True, timeout=120)
        self.assertEqual(r.returncode, 0, r.stdout[-3000:] + r.stderr)
        self.log = r.stdout
        m = re.search(r'END new (\d+) found (\d+) pairs (\d+) of (\d+) learned (\d+) cut (\d) mib (\d+) shown (-?\d+)-(\d+) saves (\d+)', r.stdout)
        return dict(zip(('new', 'found', 'pairs', 'of', 'learned', 'cut', 'mib', 'lo', 'hi', 'saves'), map(int, m.groups()))) if m else None

    def test_a_list_that_fits_is_not_touched(self):
        for n, per in ((20016, 21900), (26874, 9800), (43000, 20000)):   # about 418, 251 and 820 MiB
            with self.subTest(n=n):
                self.setUp()
                r = self.start(n, per)
                self.assertEqual((r['new'], r['pairs'], r['cut'], r['lo'], r['hi']), (n, n, 0, n, n), self.log[-1500:])
                r = self.start(n, per)
                self.assertEqual((r['new'], r['found'], r['cut']), (0, 0, 0))

    def hand(self, how, n=1000, per=1 << 20 >> 4):
        self.setUp(); self.assertIsNone(self.start(n, per, wrong=how))
        return tuple(map(int, re.search(r'HAND stamp (\d+) of (\d+) parts (\d+) after (\d+)', self.log).groups()))

    def test_a_save_that_ran_beside_the_last_programs_gets_its_stamp(self):
        # the save copied every part with a count 34 programs short, and nothing was made after it: the last save writes the stamp alone, not the parts again
        for how in (3, 4):   # 4: the game runs already
            self.assertEqual(self.hand(how), (1000, 1000, 1, 0), self.log)
            self.assertEqual(self.log.count('its stamp renewed'), 1)
            r = self.start(1000, 1 << 16)
            self.assertEqual((r['new'], r['found'], r['pairs']), (0, 0, 1000), self.log)
            self.assertNotIn('is gone', self.log)

    def test_the_stamp_never_claims_more_than_the_file_holds(self):
        self.assertEqual(self.hand(5), (966, 1000, 1, 0), self.log)   # a save that is not forced: as before
        self.assertEqual(self.hand(6, 100, 16 * MIB), (50, 100, 1, 0), self.log)   # the last cache was too large for a file: the one before stays, with its stamp
        self.assertEqual(self.hand(7), (1000, 1000, 1, 1), self.log)   # a program ends between the two counts: its parts are not in the file, so all is saved
        self.assertNotIn('its stamp renewed', self.log)
        self.assertEqual(self.start(1000, 1 << 16)['new'], 0)

    def test_metroid_prime_4(self):
        a = self.start(129972, 24000)
        self.assertEqual(a['cut'], 1, self.log[-1500:])
        self.assertTrue(384 <= a['mib'] < 512, a)
        self.assertTrue(a['pairs'] < 30280 * 3 // 4, a)   # well before where the player's run ended
        self.assertTrue(a['pairs'] - 1500 <= a['lo'] <= a['pairs'] + 1500, a)   # the count shown came near the real end
        b = self.start(129972, 24000)
        self.assertEqual((b['new'], b['found'], b['cut'], b['pairs']), (0, 0, 1, a['pairs']), self.log[-1500:])
        c = self.start(129972, 24000, learned=300)   # what the game's draws added is prepared, the list is not walked
        self.assertEqual((c['new'], c['learned'], c['pairs'], c['cut']), (300, 300, a['pairs'], 1), self.log[-1500:])

    def test_files_of_the_version_before(self):
        self.start(48000, 24000, die=0)   # any file, then told to be of other sizes by its programs' bytes
        a = self.start(129972, 90000)     # (a file that reads as over 1024 MiB: not read)
        self.assertIn('RED not read', self.log)
        self.assertEqual(a['cut'], 1)
        self.assertTrue(384 <= a['mib'] < 640, a)
        self.assertEqual(self.start(129972, 90000)['new'], 0)

    def test_library_update_keeps_the_parts(self):
        a = self.start(129972, 24000)
        b = self.start(129972, 24000, lib=2)
        self.assertGreaterEqual(b['found'], a['pairs'])
        self.assertEqual(b['cut'], 1)
        self.assertLess(b['mib'], 640)   # under DM_VK_PSO_PARTS_KEEP_MB: the update after keeps it too
        self.assertEqual(self.start(129972, 24000, lib=2)['new'], 0)

    def test_a_run_that_ends_inside_a_save_goes_on_from_the_save_before(self):
        self.assertIsNone(self.start(30000, 24000, die=5))
        r = self.start(30000, 24000)
        self.assertNotIn('its stamp is gone', self.log)
        self.assertTrue(4000 < 30000 - r['new'] < 8500, r)   # four saves, 30 s apart
        self.assertEqual(r['pairs'], 30000)

    def test_a_list_near_the_limit_ends_before_a_file_that_is_not_read(self):
        r = self.start(43500, 24000)   # 996 MiB: it would fit, with no room for what play adds
        self.assertEqual(r['cut'], 1)
        self.assertTrue(896 <= r['mib'] < 1024, r)
        r = self.start(43500, 24000)
        self.assertNotIn('RED', self.log)
        self.assertEqual(r['new'], 0)

    def test_memory_maps(self):
        a = self.start(20000, 20000, maps=50000)
        self.assertIn('memory maps in use', self.log)
        self.assertEqual(a['cut'], 0)
        b = self.start(20000, 20000)
        self.assertEqual((b['pairs'], b['cut']), (20000, 0))

    def test_memory_maps_after_the_first_program(self):
        # the limit is met when programs were made already. A list of one: the save holds exactly one program, the smallest there is
        for n in (1, 2, 20000):
            with self.subTest(n=n):
                self.setUp()
                a = self.start(n, 20000, maps=-50000)
                self.assertGreaterEqual(a['new'], 1, self.log)
                self.assertGreaterEqual(a['saves'], 1, self.log)
                if n == 1: self.assertEqual((a['new'], a['saves']), (1, 1), self.log)
                if n == 20000: self.assertIn('memory maps in use', self.log)
                b = self.start(n, 20000)   # and what it holds is found again
                self.assertEqual((b['new'], b['pairs'], b['cut']), (n - a['new'], n, 0), self.log)

    def test_the_other_depth_mode(self):   # what was prepared is of no use: the budget starts empty
        self.start(129972, 24000, wrong=1)
        r = self.start(129972, 24000)
        self.assertIn('started empty', self.log)
        self.assertEqual((r['found'], r['cut']), (0, 1), r)


@unittest.skipUnless(shutil.which('cc'), 'C compiler required')
class Adreno(Budget, unittest.TestCase):
    engine = 'vk_android'


@unittest.skipUnless(shutil.which('cc'), 'C compiler required')
class Mali(Budget, unittest.TestCase):
    engine = 'vk_android_mali'


if __name__ == '__main__':
    unittest.main()
