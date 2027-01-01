"""Shaders the library lacks, saved while the game runs (DM_NVN_SHDUMP; nvn_shsave.h, hle_nvn.c shs_note and nvn_shader_save, both Switch 1 engines). The engine's own key code runs here on
programs made up by the test, with a library that is a list of keys. With nothing missing nothing is copied and no file is made, and what that costs is measured against making the key. The files
saved are read by Prepare's own reader (shader_split.py nvn_dumps)."""
from pathlib import Path
import contextlib
import io
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / 'dm/tools/fuzz'), str(ROOT / 'dm/gfx/tools'), str(ROOT / 'dm/tools/tests')]
import test_missing_shader_line as line   # noqa: E402  (its stand-ins for the host)

ENGINES = ('dm/gfx/vk_android', 'dm/gfx/vk_android_mali')
# a plain SHA-256 behind the host's names: the files are read by the packer, which knows the real key
SHA = r'''
typedef struct { uint32_t h[8]; uint64_t n; uint8_t b[64]; } plat_sha256_t;
static const uint32_t K256[64] = {@K@};
static void sha_blk(plat_sha256_t *c, const uint8_t *p) {
    uint32_t w[64], s[8]; for (int i = 0; i < 16; i++) w[i] = (uint32_t)p[4*i] << 24 | (uint32_t)p[4*i+1] << 16 | (uint32_t)p[4*i+2] << 8 | p[4*i+3];
#define R(x, n) ((x) >> (n) | (x) << (32 - (n)))
    for (int i = 16; i < 64; i++) w[i] = w[i-16] + (R(w[i-15], 7) ^ R(w[i-15], 18) ^ w[i-15] >> 3) + w[i-7] + (R(w[i-2], 17) ^ R(w[i-2], 19) ^ w[i-2] >> 10);
    memcpy(s, c->h, 32);
    for (int i = 0; i < 64; i++) { uint32_t a = s[7] + (R(s[4], 6) ^ R(s[4], 11) ^ R(s[4], 25)) + ((s[4] & s[5]) ^ (~s[4] & s[6])) + K256[i] + w[i], b = (R(s[0], 2) ^ R(s[0], 13) ^ R(s[0], 22)) + ((s[0] & s[1]) ^ (s[0] & s[2]) ^ (s[1] & s[2]));
        memmove(s + 1, s, 28); s[4] += a; s[0] = a + b; }
    for (int i = 0; i < 8; i++) c->h[i] += s[i];
}
static void plat_sha256_init(plat_sha256_t *c) { static const uint32_t h[8] = {@H@}; memcpy(c->h, h, 32); c->n = 0; }
static void plat_sha256_update(plat_sha256_t *c, const void *v, size_t n) { const uint8_t *p = v; while (n) { size_t at = c->n % 64, k = 64 - at < n ? 64 - at : n; memcpy(c->b + at, p, k); c->n += k; p += k; n -= k; if (!(c->n % 64)) sha_blk(c, c->b); } }
static void plat_sha256_final(uint8_t *o, plat_sha256_t *c) { uint64_t l = c->n * 8; uint8_t x = 0x80; plat_sha256_update(c, &x, 1); x = 0; while (c->n % 64 != 56) plat_sha256_update(c, &x, 1); uint8_t b[8]; for (int i = 0; i < 8; i++) b[i] = (uint8_t)(l >> (56 - 8*i)); plat_sha256_update(c, b, 8); for (int i = 0; i < 32; i++) o[i] = (uint8_t)(c->h[i/4] >> (24 - 8*(i%4))); }
'''


def sha_c():
    def frac(n, root):   # the first 32 bits of the fractional part of a prime's root
        lo, hi = 0, 1 << 40
        while lo < hi:
            m = (lo + hi + 1) // 2
            if m ** root <= n << (32 * root): lo = m
            else: hi = m - 1
        return lo & 0xffffffff
    primes = [n for n in range(2, 312) if all(n % d for d in range(2, int(n ** .5) + 1))][:64]
    return SHA.replace('@K@', ','.join(map(str, (frac(p, 3) for p in primes)))).replace('@H@', ','.join(map(str, (frac(p, 2) for p in primes[:8]))))


MAIN = r'''
#include <time.h>
static uint8_t *page(size_t n) { return mmap(NULL, n, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0); }
static uint8_t *ctl(uint32_t ncode) { uint8_t *c = page(4096); uint32_t m = 0x98761234u, v = 1, n = 0x880; memcpy(c, &m, 4); memcpy(c + 4, &v, 4); memcpy(c + 0x20, &n, 4); memcpy(c + 0x704, &ncode, 4); return c; }
static uint8_t *code(uint32_t ty, size_t n, int seed) { uint8_t *b = page((n + 4095) & ~4095ul); uint32_t g = 0x12345678u; memcpy(b, &g, 4); memcpy(b + 0x30, &ty, 4); for (size_t i = 0x80; i < n; i++) b[i] = (uint8_t)(i * 7 + seed); return b; }
// the library: sorted keys, as vka_shlib_find searches them
static uint64_t g_keys[40000]; static unsigned g_nkeys, g_asked; static int g_loaded = 1;
static uint64_t k64(const uint8_t k[8]) { uint64_t v = 0; for (int i = 0; i < 8; i++) v = v << 8 | k[i]; return v; }
static int find(uint64_t k) { unsigned lo = 0, hi = g_nkeys; while (lo < hi) { unsigned m = lo + (hi - lo) / 2; if (g_keys[m] == k) return 1; if (g_keys[m] < k) lo = m + 1; else hi = m; } return 0; }
int mtl_shader_lacks(const uint8_t key[8]) { g_asked++; return g_loaded ? !find(k64(key)) : -1; }
static int cmp(const void *a, const void *b) { uint64_t x = *(const uint64_t *)a, y = *(const uint64_t *)b; return x < y ? -1 : x > y; }
static int rd(uint64_t a, void *o, size_t n) { return !plat_mem_read(a, o, n); }
static double now(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return t.tv_sec * 1e9 + t.tv_nsec; }
static unsigned files(void) { const char *d = getenv("DM_NVN_SHDUMP"); return d ? nvn_shs_usage(d).files : 0; }
int main(int argc, char **argv) {
    const char *what = argv[1]; (void)argc; g_pool = 1; prog_t p = {0}; uint8_t k[8];
    NVNshaderData sd[2] = {{(uintptr_t)code(0x0461, 0x400, 1), ctl(0x400)}, {(uintptr_t)code(0x1462, 0x300, 2), ctl(0x300)}};
    if (!strcmp(what, "known")) {
        uint8_t md[2][8]; set(&p, 2, sd); for (unsigned i = 0; i < 2; i++) { prog_key(&p, i, md[i]); g_keys[i] = k64(md[i]); } g_nkeys = 2; qsort(g_keys, 2, 8, cmp);
        memset(&g_shs, 0, sizeof g_shs); set(&p, 2, sd); printf("kept %u files %u asked %u\n", g_shs.n, files(), g_asked);
    } else if (!strcmp(what, "missing") || !strcmp(what, "late") || !strcmp(what, "reused") || !strcmp(what, "changed")) {
        if (!strcmp(what, "late")) g_pool = 0;   // the key is made at the first draw
        set(&p, 2, sd); if (!strcmp(what, "late")) for (unsigned i = 0; i < 2; i++) prog_key(&p, i, k);
        unsigned kept = g_shs.n, was = files();
        if (!strcmp(what, "reused")) { memset((void *)sd[0].control, 0xee, 4096); munmap((void *)sd[1].control, 4096); }   // after SetShaders the section is the game's again
        if (!strcmp(what, "changed")) ((uint8_t *)(uintptr_t)sd[0].data)[0x200] ^= 1;
        for (int t = 0; t < 3; t++) for (unsigned i = 0; i < 2; i++) { prog_key(&p, i, k); nvn_shader_save(&p, i, k, rd); }
        printf("kept %u files %u then %u\n", kept, was, files());
    } else if (!strcmp(what, "unloaded")) {   // programs made before the library is open, more than are kept: read again at the draw
        g_loaded = 0; prog_t q = {0}; for (int i = 0; i < 1100; i++) { NVNshaderData s = {(uintptr_t)code(0x1462, 0x100, 0), ctl(0x100)}; memcpy((void *)(uintptr_t)(s.data + 0x90), &i, 4); keys_hash(&s, 1, k); q.nstage = 1; q.sd[0] = s; }
        int has = nvn_shs_has(&g_shs, k); nvn_shader_save(&q, 0, k, rd); printf("kept %u has %d files %u\n", g_shs.n, has, files());
    } else if (!strcmp(what, "many")) {
        for (int i = 0; i < 20; i++) { NVNshaderData s = {(uintptr_t)code(0x1462, 0x100, 0), ctl(0x100)}; memcpy((void *)(uintptr_t)(s.data + 0x90), &i, 4); set(&p, 1, &s); prog_key(&p, 0, k); nvn_shader_save(&p, 0, k, rd); }
        printf("files %u\n", files());
    } else if (!strcmp(what, "cost")) {   // programs of 8 KB, a library of 40,000: making the key, with the saving on or off (the environment says)
        NVNshaderData s = {(uintptr_t)code(0x1462, 0x2000, 3), ctl(0x2000)}; uint8_t md[8]; keys_hash(&s, 1, md); memset(&g_shs, 0, sizeof g_shs);
        g_nkeys = 40000; for (unsigned i = 0; i < g_nkeys; i++) g_keys[i] = (uint64_t)i * 0x9E3779B97F4A7C15ull; g_keys[7] = k64(md); qsort(g_keys, g_nkeys, 8, cmp);
        double best = 1e18, alone = 1e18; for (int r = 0; r < 40; r++) { double a = now(); for (int i = 0; i < 200; i++) keys_hash(&s, 1, md); double b = now(); if (b - a < best) best = b - a; }
        volatile int v = 0; for (int r = 0; r < 40; r++) { double a = now(); for (int i = 0; i < 20000; i++) v += mtl_shader_lacks(md); double b = now(); if (b - a < alone) alone = b - a; }
        printf("key %.0f search %.1f kept %u\n", best / 200, alone / 20000, g_shs.n);
    }
    return 0;
}
'''


@unittest.skipUnless(sys.platform.startswith('linux') and shutil.which('cc'), 'Linux with a C compiler (process_vm_readv)')
class Save(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(); cls.addClassCleanup(cls.tmp.cleanup); t = cls.tmp.name
        s = (ROOT / 'dm/gfx/nvn/hle_nvn.c').read_text(encoding='utf-8')
        a, b = s.index('typedef struct { uint8_t key[6][8]; uint8_t ok, late;'), s.index('// The Android frame replayer (vka_replay.c): a captured program')
        head = re.sub(r'typedef struct \{ uint64_t h; \} plat_sha256_t;.*?(?=typedef struct \{ const void \*k;)', lambda m: sha_c(), line.HEAD, flags=re.S).replace('SKIP_LEN 4', 'SKIP_LEN 0')
        (Path(t) / 't.c').write_text(head + line.S1 + re.sub(r'__attribute__\(\(weak\)\) int mtl_shader_lacks[^\n]*', 'int mtl_shader_lacks(const uint8_t key[8]);', s[a:b]) + line.SET1 + MAIN, encoding='utf-8')
        for out, flags in (('t', ['-O1', '-g', '-fsanitize=address,undefined', '-fno-sanitize-recover=undefined']), ('fast', ['-O2'])):
            r = subprocess.run(['cc', '-std=gnu11', '-Wall', '-Wno-unused-function', '-Wno-unused-variable', *flags, '-I' + str(ROOT / 'dm/gfx/nvn'), t + '/t.c', '-o', f'{t}/{out}', '-lpthread'], capture_output=True, text=True)
            if r.returncode: raise AssertionError(r.stderr)

    def run_case(self, what, d=None, exe='t', **env):
        e = {'ASAN_OPTIONS': 'detect_leaks=0', **env}
        if d: e['DM_NVN_SHDUMP'] = str(d)
        r = subprocess.run([f'{self.tmp.name}/{exe}', what], capture_output=True, text=True, env=e)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r.stdout.strip().splitlines()

    def folder(self):
        d = tempfile.mkdtemp(); self.addCleanup(shutil.rmtree, d, True); return Path(d) / 'saved'

    def taken(self, d):
        import fuzzlib
        ss = fuzzlib.import_shader_split()
        with contextlib.redirect_stdout(io.StringIO()) as log: out = ss.nvn_dumps(str(d))
        return [x[1] for x in out], log.getvalue()

    def test_nothing_missing_copies_and_writes_nothing(self):
        d = self.folder()
        self.assertEqual(self.run_case('known', d)[-1], 'kept 0 files 0 asked 4')
        self.assertFalse(d.exists())
        self.assertEqual(self.run_case('known')[-1], 'kept 0 files 0 asked 0')   # switched off: not even asked

    def test_missing_are_saved_once_and_prepare_reads_them(self):
        d = self.folder()
        out = self.run_case('missing', d, DM_NVN_SHDUMP_MAX='512')
        self.assertEqual(out[-1], 'kept 2 files 0 then 2')   # files only at the skipped draw
        self.assertEqual(sum('saved on this phone' in l for l in out), 1)
        self.assertEqual(len(os.listdir(d)), 4)
        stages, log = self.taken(d)
        self.assertEqual(sorted(stages), ['ps', 'vs']); self.assertNotIn('[RED]', log)
        before = {f: os.stat(d / f).st_mtime_ns for f in os.listdir(d)}
        self.run_case('missing', d, DM_NVN_SHDUMP_MAX='512')   # the next run writes none again
        self.assertEqual(before, {f: os.stat(d / f).st_mtime_ns for f in os.listdir(d)})

    def test_control_gone_after_set_shaders_or_key_made_late(self):
        for case in ('reused', 'late'):
            with self.subTest(case):
                d = self.folder(); self.assertEqual(self.run_case(case, d)[-1], 'kept 2 files 0 then 2')
                self.assertEqual(sorted(self.taken(d)[0]), ['ps', 'vs'])

    def test_changed_code_is_never_saved(self):
        d = self.folder(); self.assertEqual(self.run_case('changed', d)[-1], 'kept 2 files 0 then 1'); self.assertEqual(self.taken(d)[0], ['ps'])

    def test_before_the_library_is_open(self):
        d = self.folder(); self.assertEqual(self.run_case('unloaded', d)[-1], 'kept 1024 has 0 files 1')

    def test_limits(self):
        d = self.folder()
        out = self.run_case('many', d, DM_NVN_SHDUMP_MAX='5'); self.assertEqual(out[-1], 'files 5')
        self.assertEqual(self.run_case('many', d, DM_NVN_SHDUMP_MAX='5')[-1], 'files 5')
        self.assertEqual(self.run_case('many', d)[-1], 'files 20')   # a developer's run has no limit
        big = self.folder(); big.mkdir()
        with open(big / 'x.code', 'wb') as f: f.truncate(32 << 20)
        self.assertEqual(self.run_case('many', big, DM_NVN_SHDUMP_MAX='512')[-1], 'files 1')

    def test_cost_with_nothing_missing(self):
        def one(d=None): return [float(x) for x in re.match(r'key (\d+) search ([\d.]+) kept 0$', self.run_case('cost', d, 'fast')[-1]).groups()]
        on, off = one(self.folder()), one()
        print(f'\nsaving on: {on[0]:.0f} ns a key of an 8 KB shader, off: {off[0]:.0f} ns; the search alone: {on[1]:.1f} ns in 40,000 shaders', flush=True)
        self.assertLess(on[1], off[0] * 0.05)   # a twentieth of the key's own cost at most, on a slow machine too


class Source(unittest.TestCase):
    def test_both_engines(self):
        for e in ENGINES:
            s = (ROOT / e / 'vka_shader.c').read_text(encoding='utf-8')
            self.assertEqual(s.count('nvn_shader_save(p, i, md, mem_read);'), 1)
            self.assertNotIn('DM_NVN_SHDUMP")', s)
            i = s.index('nvn_shader_save(p, i, md, mem_read);'); self.assertLess(s.rindex('if (!en) {', 0, i), i); self.assertIn('continue;', s[i:i + 120])   # in the missing branch only
            self.assertRegex(s, r'mod_libs_load\(\);[^\n]*\n\s*atomic_store_explicit\(&g_lib_ready, 1')
            self.assertIn('getenv("DM_VK_SHLIB_PLAYED")', s)
            self.assertIn('g_mlib[VKA_MOD_LIBS + VKA_PLAYED_LIBS]', s)


if __name__ == '__main__': unittest.main()
