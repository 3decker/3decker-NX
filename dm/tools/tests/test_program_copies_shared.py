"""Xenoblade Chronicles 3: programs set up again and again with the same shaders each left a copy behind for good (131,072 in four hours). A shared copy must
still replay, finalize and capture as each program's own copy did (hle_nvn.c ps_bind, nvn_progsnap.h)."""
from pathlib import Path
import os
import shutil
import subprocess
import tempfile
import unittest

DM = Path(__file__).resolve().parents[2]


def section(path, start, end):
    source = path.read_text(encoding='utf-8')
    first = source.index(start)
    return source[first:source.index(end, first)]


# hle_nvn.c and the replay need the whole host: only the parts a bind goes through are compiled, from their sources. The library is the key's first byte: 0xee is in none
PRELUDE = r'''
#include <pthread.h>
#include <stdatomic.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "nvn_progsnap.h"
#include "nvn_progkeys.h"
#define PLAT_FN
#define die(...) abort()
#define LOG(...) ((void)0)
#define VKA_NSTAGE 8
#define CHECK(c, ...) do { if (!(c)) { printf("line %d: ", __LINE__); printf(__VA_ARGS__); puts(""); return 1; } } while (0)
static int dm_ss_on(void) { return 0; }
static pthread_mutex_t g_hostseg_mu = PTHREAD_MUTEX_INITIALIZER;
static uint8_t *cmdwin_take(size_t n) { return malloc(n); }
static int cmdwin_has(const void *p) { (void)p; return 0; }
static unsigned asked; int mtl_prog_keys_known(const uint8_t (*key)[8], unsigned n) { asked++; for (unsigned i = 0; i < n; i++) if (key[i][0] == 0xee) return 0; return 1; }
typedef struct { const prog_t *bst[VKA_NSTAGE], *cprog; prog_snap_t pown[VKA_NSTAGE + 2]; unsigned bind_gen; } vka_dstate;
'''

MAIN = r'''
static p_bind_program rec_of(const prog_t *g, int stages) { p_bind_program rec, *r = &rec; REC_BODY return rec; }
static prog_t made(uint64_t serial, unsigned set, uint8_t ok) {   // SetShaders: a new serial, new shader addresses, the set's keys
    prog_t p = {.magic = PROG_MAGIC, .nstage = 2, .serial = serial};
    for (unsigned st = 0; st < 2; st++) p.sd[st] = (NVNshaderData){0x4000000000 + serial * 0x1000 + st, (const void *)(uintptr_t)(0x5000000000 + serial * 0x1000 + st)};
    prog_keys_t *k = pk_get(&p, 1); memset(k, 0, sizeof *k); k->ok = ok;
    for (unsigned st = 0; st < 2; st++) { k->key[st][0] = (uint8_t)(st + 1); memcpy(k->key[st] + 1, &set, 4); }
    return p;
}
static int is(const prog_t *p, uint64_t serial, unsigned set) {
    uint8_t k[8]; unsigned got; if (!p || p->magic != PROG_SNAP_MAGIC || p->serial != serial || p->nstage != 2) return 0;
    for (unsigned st = 0; st < 2; st++) { if (!nvn_prog_snap_key(p, st, k)) return 0; memcpy(&got, k + 1, 4); if (k[0] != st + 1 || got != set) return 0; }
    return 1;
}
int main(void) {
    enum { SETS = 1205, PROGRAMS = 11792 };   // Erythia Sea, 3decker 2.1.0: programs bound, and the different sets of shaders among them
    static p_bind_program list[PROGRAMS]; static vka_dstate d;
    for (unsigned i = 0; i < PROGRAMS; i++) {
        prog_t p = made(i + 1, i % SETS, 3); list[i] = rec_of(&p, 0x1f);
        CHECK(rec_of(&p, 0x1f).prog == list[i].prog, "a second bind of program %u made another copy", i);
        pk_drop(&p); memset(&p, 0xcc, sizeof p);
    }
    printf("copies %u\n", g_ps_n);
    for (unsigned i = 0; i < PROGRAMS; i++) { p_bind_program moved; memcpy(&moved, &list[i], sizeof moved); CHECK(is(own_prog(&d, &moved), i + 1, i % SETS), "list %u replays another program", i); }

    // two live programs on one copy: a finalize drops its own program's bindings alone
    CHECK(list[0].prog == list[SETS].prog, "the same shaders do not share a copy");
    d.bst[0] = own_prog(&d, &list[0]); d.bst[1] = own_prog(&d, &list[SETS]); d.cprog = own_prog(&d, &list[1]);
    CHECK(prog_unbind(&d, &(prog_t){0}, 1) == 1 && !d.bst[0], "the finalized program stayed bound");
    CHECK(is(d.bst[1], SETS + 1, 0) && is(d.cprog, 2, 1), "a finalize dropped another program's binding");

    // the addresses are kept where they are read: a shader the library lacks, and a key not made yet
    prog_t miss = made(20001, 1, 3), late = made(20002, 2, 1); pk_get(&miss, 0)->key[1][0] = 0xee;
    p_bind_program rm = rec_of(&miss, 0x1f), rl = rec_of(&late, 0x1f);
    CHECK(rm.prog->sd[1].data == miss.sd[1].data && rm.prog->sd[1].control == miss.sd[1].control, "a missing shader's addresses are lost");
    CHECK(rl.prog->sd[1].control == late.sd[1].control && rec_of(&miss, 1).prog == rm.prog, "a late key's address is lost, or an own copy is not found again");
    unsigned had = asked; rec_of(&miss, 0x1f); CHECK(asked == had, "a program with its own copy asked for the library's lock again");
    pk_get(&late, 0)->ok = 3; p_bind_program rl2 = rec_of(&late, 0x1f);
    CHECK(is(own_prog(&d, &rl2), 20002, 2), "the key made later did not reach the next bind"); CHECK(own_prog(&d, &rl)->serial == 20002 && !(((const prog_snap_t *)rl.prog)->ok & 2), "the first record changed");

    // two key sets with one id: the second gets a copy of its own
    prog_t a = made(20003, 3, 3), b = made(20004, 70000, 3); const prog_t *sa = rec_of(&a, 1).prog; uint8_t k[6][8]; pk_copy(&b, k);
    plat_ptrmap_set(g_ps, nvn_prog_share_id((const uint8_t (*)[8])k, 2), (void *)(uintptr_t)sa);
    p_bind_program rb = rec_of(&b, 0x3f); CHECK(is(own_prog(&d, &rb), 20004, 70000) && rb.stages == 0x3f, "another key set's copy was bound");

    // a frame capture keeps one entry per program
    uint64_t f0 = (uint64_t)(uintptr_t)list[0].prog, f1 = (uint64_t)(uintptr_t)list[SETS].prog, f2 = f0;
    cap_prog_rec(&f0, (uint8_t *)&list[0], sizeof list[0]); cap_prog_rec(&f1, (uint8_t *)&list[SETS], sizeof list[SETS]); cap_prog_rec(&f2, (uint8_t *)&list[0], sizeof list[0]);
    CHECK(g_cap_nprog == 2 && f0 == f2 && f0 != f1 && seen[0] == 1 && seen[1] == SETS + 1, "a capture took %u programs (serials %llu, %llu)", g_cap_nprog, (unsigned long long)seen[0], (unsigned long long)seen[1]);
    return 0;
}
'''

# The capture's program case, with its table and its output written down instead of stored
CAPTURE = r'''
typedef struct { uint32_t index, nstage; uint64_t serial; uint8_t key[6][8]; uint8_t ok, pad[7]; uint64_t iface[6]; } cap_prog_t;
#define cap_prog cap_prog_t
static uint32_t g_cap_nprog; static uint64_t seen[8]; static struct { uint64_t k[2]; void *v; } tab[8]; static unsigned ntab; static int g_cap_prog, g_cap_progb;
static void *nvn_hm_get(int *m, const uint64_t k[2]) { (void)m; for (unsigned i = 0; i < ntab; i++) if (!memcmp(tab[i].k, k, 16)) return tab[i].v; return NULL; }
static void nvn_hm_put(int *m, const uint64_t k[2], void *v) { (void)m; memcpy(tab[ntab].k, k, 16); tab[ntab++].v = v; }
static void cap_buf_put(int *b, const cap_prog_t *o, size_t n) { (void)b; (void)n; seen[o->index] = o->serial; }
static uint64_t cap_obj(int kind, uint64_t i) { return (uint64_t)kind << 56 | i; }
static void vcap_iface(const prog_t *p, uint64_t out[6]) { (void)p; (void)out; }
#define prog_key nvn_prog_snap_key
#define CAP_K_PROG 3
static int cap_prog_rec(uint64_t *field, uint8_t *payload, uint32_t size) { uint64_t v = *field; switch (CAP_K_PROG) {
'''


@unittest.skipUnless(shutil.which('cc'), 'needs a C compiler')
class SharedProgramCopies(unittest.TestCase):
    def run_c(self, engine, share='1'):   # 3DECKER-NX: off by default here (DM_NVN_PROG_SHARE)
        nvn, vk, plat = DM / 'gfx/nvn', DM / 'gfx' / engine, DM / 'host/plat'
        hle = nvn / 'hle_nvn.c'
        body = section(hle, '    r->prog = ps_bind(g);', '\n')
        parts = [PRELUDE,
                 section(plat / 'plat.h', 'typedef struct plat_ptrmap ', '\n\n'),
                 section(plat / 'plat_android.c', 'struct plat_ptrmap {', '// ---- Guest thread slots'),
                 section(hle, 'typedef struct { uint8_t key[6][8]; uint8_t ok, late;', '// Whether p may drop'),
                 section(hle, 'static uint8_t pk_copy(', '// PEANUTS(upstream-candidate) end'),
                 section(hle, 'static pthread_mutex_t g_ps_mu', '// Whether the renderer'),
                 section(hle, 'static int ps_share_on(', 'NVN(nvnCommandBufferBindProgram'),
                 section(vk / 'vka_draw.c', 'static const prog_t *own_prog(', '\n}\n') + '\n}',
                 section(vk / 'vka_exec.c', 'static int prog_unbind(', '\n}\n') + '\n}',
                 CAPTURE + section(vk / 'vka_capture.c', '        case CAP_K_PROG: {', '        case CAP_K_DPOOL') + '} return 0; }',
                 MAIN.replace('REC_BODY', body)]
        with tempfile.TemporaryDirectory() as tmp:
            source, binary = Path(tmp) / 'copies.c', Path(tmp) / 'copies'
            source.write_text('\n'.join(parts), encoding='utf-8')
            subprocess.run(['cc', '-std=gnu11', '-O1', '-pthread', '-fsanitize=address,undefined', '-fno-sanitize-recover=all',
                            '-I', str(nvn), '-I', str(nvn / 'include'), str(source), '-o', str(binary)], check=True)
            return subprocess.run([str(binary)], text=True, capture_output=True, env=dict({k: v for k, v in os.environ.items() if k != 'DM_NVN_PROG_SHARE'}, ASAN_OPTIONS='detect_leaks=0', **({'DM_NVN_PROG_SHARE': share} if share else {})))

    def test_programs_with_the_same_shaders_share_a_copy(self):
        for engine in ('vk_android', 'vk_android_mali'):
            with self.subTest(engine=engine):
                r = self.run_c(engine)
                self.assertEqual((r.returncode, r.stdout), (0, 'copies 1205\n'), r.stdout + r.stderr[-2000:])

    def test_by_default_every_program_keeps_its_own_copy(self):   # 3DECKER-NX: until a phone has run the other
        for engine in ('vk_android', 'vk_android_mali'):
            for share in (None, '0'):
                with self.subTest(engine=engine, share=share): self.assertEqual(self.run_c(engine, share).stdout.split('\n')[0], 'copies 11792')


if __name__ == '__main__':
    unittest.main()
