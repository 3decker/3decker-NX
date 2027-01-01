"""The line beside "is not in the shader library" (nvn_keylook.h, hle_nvn.c nvn_prog_key_look): the shader's stage, its lengths, when its key was made, where its parts are, and whether the bytes there
still give that key. LEGO Star Wars: The Skywalker Saga (#3606) lacked eight shaders that are in no list, and the log could not say why. The engines' own key code runs here on programs made up by the test."""
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]
TREES = {'s1': 'dm', 's2': 's2/dm'}
ENGINES = ('dm/gfx/vk_android', 'dm/gfx/vk_android_mali', 's2/dm/gfx/vk_android')


def text(p): return (ROOT / p).read_text(encoding='utf-8')


HEAD = r'''
#define _GNU_SOURCE
#include <pthread.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/uio.h>
#include <unistd.h>
#include "nvn_keylook.h"
typedef struct { uint64_t data; const void *control; } NVNshaderData; typedef struct { uint32_t magic, nstage; NVNshaderData sd[6]; uint64_t serial; } prog_t; typedef prog_t NVNprogram;
#define LOG(...) (printf(__VA_ARGS__), puts(""))
#define DM_GAME_SHADER_KEY_SKIP_LEN 4
#define DM_GAME_SHADER_KEY_SKIP_OFF 0x778
enum { NVN2_CAPTURE_SIZE = 0xd8 };
typedef struct { uint64_t h; } plat_sha256_t;   // any function of all the bytes in order
static void plat_sha256_init(plat_sha256_t *c) { c->h = 1469598103934665603ull; }
static void plat_sha256_update(plat_sha256_t *c, const void *p, size_t n) { for (size_t i = 0; i < n; i++) c->h = (c->h ^ ((const uint8_t *)p)[i]) * 1099511628211ull; }
static void plat_sha256_final(uint8_t *o, plat_sha256_t *c) { memset(o, 0, 32); memcpy(o, &c->h, 8); }
typedef struct { const void *k; void *v; } pmrow; typedef struct { pmrow r[64]; int n; } plat_ptrmap_t;
static plat_ptrmap_t *plat_ptrmap_create(void) { return calloc(1, sizeof(plat_ptrmap_t)); }
static void *plat_ptrmap_get(plat_ptrmap_t *m, const void *k) { for (int i = 0; i < m->n; i++) if (m->r[i].k == k) return m->r[i].v; return NULL; }
static void plat_ptrmap_set(plat_ptrmap_t *m, const void *k, void *v) { for (int i = 0; i < m->n; i++) if (m->r[i].k == k) { m->r[i].v = v; return; } m->r[m->n++] = (pmrow){k, v}; }
__attribute__((unused)) static void plat_ptrmap_remove(plat_ptrmap_t *m, const void *k) { for (int i = 0; i < m->n; i++) if (m->r[i].k == k) m->r[i] = m->r[--m->n]; }
static int plat_mem_read(uint64_t a, void *o, size_t n) { struct iovec l = {o, n}, r = {(void *)(uintptr_t)a, n}; return process_vm_readv(getpid(), &l, 1, &r, 1, 0) == (ssize_t)n ? 0 : -1; }
static int g_pool;   // whether the code is in a registered pool
static int mtl_addr(uint64_t a, uint64_t n, void **b, uint64_t *o) { (void)a; (void)n; (void)b; (void)o; return g_pool; }
static int nvn_shader_code_readable(uint64_t a, uint64_t n) { (void)a; (void)n; return 0; }
'''
S1 = r'''
#include <sys/statvfs.h>
#include "nvn_shsave.h"
#define COPIED ((void)0)
static int nvn_prog_snap_key(const prog_t *p, unsigned st, uint8_t *k) { (void)p; (void)st; (void)k; return 0; }
static const void *nvn_pk_id(uint64_t s) { return (const void *)(uintptr_t)(s + 2); } static int nvn_pk_may_drop(const void *o, const void *p) { return !o || o == p; }
'''
S2 = r'''
#define MAGIC(a, b, c, d) ((uint32_t)(a) | (uint32_t)(b) << 8 | (uint32_t)(c) << 16 | (uint32_t)(d) << 24)
#include <stddef.h>
typedef struct { uint8_t tag, images, accel, message, separate, room_lo, room_hi; } nvn_compute_tail;
static void die(const char *w) { puts(w); abort(); }
#define COPIED do { p.magic = PROG_MAGIC; p.serial = 9; say("copy", prog_copy_get(&p), 0); } while (0)   // the program as a record names it
static void mtl_prog_retire(void *k) { free(k); }
'''
SET1 = r'''
static void set(prog_t *p, int n, const NVNshaderData *sd) {
    static uint64_t serial; p->nstage = n; memcpy(p->sd, sd, n * sizeof *sd); p->serial = ++serial;
    prog_keys_t *k = pk_get(p, 1); k->ok = k->late = 0; k->owner = p; for (int i = 0; i < n; i++) if (keys_hash(&sd[i], 1, k->key[i])) k->ok |= (uint8_t)(1u << i);
}
'''
SET2 = r'''
static void set(prog_t *p, int n, const NVNshaderData *sd) {
    prog_keys_t *k = pk_capture(n, sd); p->nstage = n; memcpy(p->sd, sd, n * sizeof *sd); for (int i = 0; i < n; i++) if (keys_hash(&sd[i], 1, k->key[i])) k->ok |= (uint8_t)(1u << i); pk_publish(p, k);
}
'''
MAIN = r'''
static uint8_t *page(size_t n) { return mmap(NULL, n, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0); }
static uint8_t *ctl(uint32_t ver, uint32_t ncode) {
    uint8_t *c = page(4096); uint32_t m = 0x98761234u; memcpy(c, &m, 4); memcpy(c + 4, &ver, 4);
    if (ver == 0xc9) memcpy(c + 0x44, &ncode, 4); else memcpy(c + 0x704, &ncode, 4);
    c[0x30] = 9; c[0x778] = 7; return c;   // (bytes the key leaves out)
}
static uint8_t *code(uint32_t w0, uint32_t w30, size_t n) { uint8_t *b = page((n + 4095) & ~4095ul); for (size_t i = 0; i < n; i++) b[i] = (uint8_t)(i * 7); memcpy(b, &w0, 4); if (n >= 0x34) memcpy(b + 0x30, &w30, 4); return b; }
static void where(uint64_t a, char *b, size_t n) { (void)a; snprintf(b, n, "X"); }
static void say(const char *what, const prog_t *p, unsigned st) {
    uint8_t k[8] = {0}, was[8]; char b[480]; nvn_keylook o; int got = prog_key(p, st, k); memcpy(was, k, 8);
    if (!nvn_prog_key_look(p, st, k, &o)) { printf("%s: none\n", what); return; }
    nvn_kl_line(b, sizeof b, 0x51a93245e2fa265full, &o, where); prog_key(p, st, k); printf("%s: %d %d %s\n", what, got, !memcmp(k, was, 8), b);
}
int main(void) {
    const uint32_t G = 0x12345678u, C = 0x12345679u; prog_t p = {0};
    NVNshaderData sd[6] = {{(uintptr_t)code(G, 0x0461, 9000), ctl(1, 9000)}, {(uintptr_t)code(G, 5 << 10 | 1, 0x40), ctl(1, 0x40)}, {(uintptr_t)code(C, 0, 0x100), ctl(1, 0x100)}, {(uintptr_t)code(G, 0x0061, 0x40), ctl(1, 0x40)},
                           {(uintptr_t)code(1 << 10 | 1, 0, 0x40), ctl(0xc9, 0x40)}, {(uintptr_t)code(1, 0, 0x40), ctl(0xc9, 0x40)}};
    ((uint8_t *)sd[5].control)[0x56] = 7;
    g_pool = 1; set(&p, 6, sd);
    say("vertex", &p, 0); say("pixel", &p, 1); say("compute", &p, 2); say("catherine", &p, 3); say("nvn2 vertex", &p, 4); say("nvn2 mesh", &p, 5); say("past", &p, 6); COPIED;
    ((uint8_t *)(uintptr_t)sd[0].data)[8999] ^= 1; say("code changed", &p, 0);
    munmap((void *)(uintptr_t)sd[1].data, 4096); say("code gone", &p, 1);
    memset((void *)sd[2].control, 0xee, 4096); say("control reused", &p, 2);
    munmap((void *)sd[3].control, 4096); say("control gone", &p, 3);
    prog_t q = {0}; NVNshaderData late = {(uintptr_t)code(G, 5 << 10 | 1, 0x40), ctl(1, 0x40)};
    g_pool = 0; set(&q, 1, &late); say("late", &q, 0); say("late again", &q, 0);
    g_pool = 1; set(&q, 1, &late); say("set again", &q, 0);
    return 0;
}
'''


@unittest.skipUnless(sys.platform.startswith('linux') and shutil.which('cc'), 'Linux with a C compiler (process_vm_readv)')
class Line(unittest.TestCase):
    def run_tree(self, name):
        s = text(TREES[name] + '/gfx/nvn/hle_nvn.c')
        a, b = s.index('typedef struct { uint8_t key[6][8]; uint8_t ok, late;' if name == 's1' else 'typedef struct prog_copy prog_copy;'), s.index('// The Android frame replayer (vka_replay.c): a captured program')
        with tempfile.TemporaryDirectory() as tmp:
            c = Path(tmp) / 't.c'
            c.write_text(HEAD + (S1 if name == 's1' else S2 + 'typedef struct prog_keys prog_keys_t;\n') + s[a:b] + (SET1 if name == 's1' else SET2) + MAIN, encoding='utf-8')
            r = subprocess.run(['cc', '-std=gnu11', '-O1', '-g', '-Wall', '-Wno-unused-function', '-Wno-unused-variable', '-fsanitize=address,undefined', '-fno-sanitize-recover=undefined',
                                '-I' + str(ROOT / TREES[name] / 'gfx/nvn'), str(c), '-o', tmp + '/t', '-lpthread'], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            r = subprocess.run([tmp + '/t'], capture_output=True, text=True, env={'ASAN_OPTIONS': 'detect_leaks=0'})
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return dict(l.split(': ', 1) for l in r.stdout.splitlines())

    def test_the_line(self):
        for name in TREES:
            with self.subTest(name):
                o = self.run_tree(name)
                m = '1 1 missing shader 51a93245e2fa265f: '
                self.assertEqual(o['vertex'], m + 'vertex, control 2176 bytes at X, code 9000 bytes at X; key made at SetShaders, its bytes now give the same key')
                for case, stage in (('pixel', 'pixel'), ('compute', 'compute'), ('catherine', 'vertex')):
                    self.assertTrue(o[case].startswith(m + stage + ', control 2176 bytes') and o[case].endswith('give the same key'), o[case])
                for case, stage in (('nvn2 vertex', 'vertex'), ('nvn2 mesh', 'mesh')):
                    self.assertTrue(o[case].startswith(m + stage + ', control 72 bytes') and o[case].endswith('give the same key'), o[case])
                self.assertEqual(o['past'], 'none')
                self.assertTrue(o['code changed'].endswith('its bytes now give another key'))
                self.assertTrue(o['code gone'].endswith('its bytes now cannot be read'))
                if name == 's1':
                    self.assertNotIn('the same key', o['control reused'])
                    self.assertTrue(o['control gone'].endswith('control at X cannot be read, code at X; key made at SetShaders'), o['control gone'])
                else:   # (it keeps the section as SetShaders got it)
                    self.assertEqual(o['copy'], o['vertex'])
                    self.assertTrue(o['control reused'].endswith('the same key') and o['control gone'].endswith('the same key'))
                self.assertTrue(o['late'].endswith('key made at the first draw, its bytes now give the same key'), o['late'])
                self.assertEqual(o['late again'], o['late'])
                self.assertIn('key made at SetShaders', o['set again'])


class Source(unittest.TestCase):
    def test_one_header(self): self.assertEqual(text('dm/gfx/nvn/nvn_keylook.h'), text('s2/dm/gfx/nvn/nvn_keylook.h'))

    def test_every_engine_beside_the_old_line_and_within_its_limit(self):
        for e in ENGINES:
            s = text(e + '/vka_shader.c')
            self.assertRegex(s, r'if \(atomic_fetch_add\(&n, 1\) < 32\) \{\n +VRED\("shader %016llx \(program stage %u\) is not in the shader library", \(unsigned long long\)key, i\);\n +missing_line\(p, i, key, md\);')
            self.assertEqual(s.count('missing_line(p, i, key, md)'), 1)


if __name__ == '__main__': unittest.main()
