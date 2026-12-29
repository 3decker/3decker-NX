"""Check real native pack/local recipe merging and promotion using small compute records."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

VK = Path(__file__).resolve().parents[2] / 'gfx/vk_android'


class PackStarter(unittest.TestCase):
    @unittest.skipIf(os.name == 'nt', 'maps memory with mmap (sys/mman.h)')
    def test_real_load_observe_save(self):
        native = (VK / 'vka_pso.c').read_text()
        def section(start, end):
            return native[native.index(start):native.index(end)]
        fixture = r'''
#include "vka_pwlist.h"
#include "vka_pwpriority.h"
#include "vka_cachefile.h"
#include <assert.h>
#include <stdatomic.h>
#include <pthread.h>
#include <dirent.h>
static int enabled = 1, known_on;
#define VKA_ENV(key, value) (!strcmp(key,"DM_VK_PREWARM_SEED") ? enabled : !strcmp(key,"DM_VK_PREWARM_KNOWN") ? known_on : (value))
#define VLOG(...) ((void)0)
#define VLOGQ(g, ...) ((void)0)
#define LOGQ(g, ...) ((void)0)
#define LOG_ON(g) 0
#define VRED(...) ((void)0)
static char g_pw_path[] = "./vk_pipelines-local.keys", g_pc_path[] = "./vk_pipelines-local.bin", g_pw_shared[] = "./vk_pipelines.keys";
static const size_t dm_vk_prewarm_seed_len;
static const unsigned char dm_vk_prewarm_seed[1];
static size_t dm_vk_known_len;
static unsigned char dm_vk_known[4096];
static const char *dm_module_dir(void) { return "."; }
// pw_cost_load also feeds the pipeline libraries made ahead (tested in dm/host/tests/t_android_libsahead.c): off here
static struct { int qcom_old, vin_dyn, provoking_last, discard_rect, sample_pos, sample_mask_dyn; } V;
static int la_on(void) { return 0; }
static void la_learn(const uint64_t key[5], const void *kb, uint32_t klen, int known) { (void)key; (void)kb; (void)klen; (void)known; }
// the prewarm pick and whether the pipeline cache was read back (vka_pso.c's pw_pick_on and g_pc_persisted): the pick changes only the cost file, not the lists checked here
static int g_pc_persisted;
static int pw_pick_on(void) { return VKA_ENV("DM_VK_PREWARM_PICK", 1) != 0; }
'''
        fixture += section('static pthread_mutex_t g_pw_mu', 'static _Atomic uint32_t g_pw_next')
        fixture += section('static size_t pw_size(', '// Called under g_mu, once per prewarmed')
        fixture += section('static void pw_cost_read(', '// A graphics pipeline\'s stages as a record')
        fixture += section('static int pw_take(', 'static void pw_mark_bad(')
        fixture += r'''
static const uint64_t local[] = {7, 4}, pack[] = {3, 4, 5}, other[] = {9, 7}, decoy[] = {11};
static void list(const char *path, const uint64_t *keys, size_t n, int wrong) {
    FILE *f = fopen(path, "wb"); assert(f);
    pwhdr2 header = {"NXVKPW2", sizeof(vka_gkey), (uint32_t)n, vka_pw_layout() + wrong, 0};
    assert(fwrite(&header, sizeof header, 1, f) == 1);
    for (size_t i = 0; i < n; i++) {
        pwrec r = {.kind = VKA_PW_CS, .key = {keys[i]}};
        assert(fwrite(&r, sizeof r, 1, f) == 1);
    }
    assert(!fclose(f));
}
static void gfx_list(const char *path, uint64_t key) {   // one vertex pipeline of the dynamic vertex input mode
    FILE *f = fopen(path, "wb"); assert(f);
    pwhdr2 header = {"NXVKPW2", sizeof(vka_gkey), 1, vka_pw_layout(), 0};
    vka_gkey k; memset(&k, 0, sizeof k); k.samples = 1;
    pwrec r = {.kind = VKA_PW_GFX, .klen = offsetof(vka_gkey, va), .key = {key}};
    assert(fwrite(&header, sizeof header, 1, f) == 1 && fwrite(&r, sizeof r, 1, f) == 1 && fwrite(&k, (r.klen + 7) & ~7u, 1, f) == 1);
    assert(!fclose(f));
}
static uint64_t cs_hash(uint64_t key) { pwrec r = {.kind = VKA_PW_CS, .key = {key}}; return vka_pw_hash(&r, &r); }
static void costs(const char *path, uint64_t a, uint32_t na, uint64_t b, uint32_t nb) {   // two recipes with their session counts
    pw_cost c[2] = {{cs_hash(a), 3, na}, {cs_hash(b), 90, nb}};
    FILE *f = fopen(path, "wb"); assert(f && fwrite("NXVKPRI1", 8, 1, f) == 1 && fwrite(c, sizeof c, 1, f) == 1 && !fclose(f));
}
int main(int argc, char **argv) {
    assert(argc == 2);
    int mode = atoi(argv[1]);  // fresh, local overlap, disabled, incorrect layout, another driver's list of the game, its vertex pipeline of the other vertex input
    // mode (not taken) and of this one (taken, not saved), no DM_TEMP (the folder may hold other games' lists: none taken),
    // the profile's known list with its switch off (8: not taken) and on (9: its new key made ahead, not saved)
    if (mode != 7) setenv("DM_TEMP", ".", 1); else unsetenv("DM_TEMP");
    V.vin_dyn = mode == 6;
    if (mode == 5 || mode == 6) gfx_list("vk_pipelines-other.keys", 13);
    if (mode == 4 || mode == 7) { list("vk_pipelines-other.keys", other, 2, 0); list("vk_pipelines-other.keys.tmp", decoy, 1, 0); }   // (its 9 made ahead, not saved; a .tmp not read)
    if (mode == 4 || mode == 7) { costs("vk_pipelines-local.bin.priority", 7, 1, 4, 20); costs("vk_pipelines-other.bin.priority", 7, 17, 4, 5); }
    if (mode != 0) list(g_pw_path, local, 2, 0);
    if (mode == 2) enabled = 0;
    list("vk_prewarm.keys", pack, 3, mode == 3);
    if (mode >= 8) {
        static const uint64_t known[] = {4, 21};
        list("known", known, 2, 0);
        FILE *f = fopen("known", "rb"); assert(f); dm_vk_known_len = fread(dm_vk_known, 1, sizeof dm_vk_known, f); fclose(f);
        known_on = mode == 9;
    }
    pw_load();
    if (mode == 2 || mode == 3) { assert(g_pw_load_n == 2); return 0; }
    assert(g_pw_load_n == (mode == 0 ? 3 : mode == 4 || mode == 6 || mode == 9 ? 5 : 4));
    if (mode == 4 || mode == 7) {   // the other driver's session counts where they are higher; the build times stay this driver's
        pw_entry *seven = pw_slot(cs_hash(7)), *four = pw_slot(cs_hash(4));
        assert(seven->cost.sessions == (mode == 4 ? 17u : 1u) && seven->cost.peak_ms == 3 && four->cost.sessions == 20 && four->cost.peak_ms == 90);
    }
    const pwrec *rr = (pwrec *)g_pw_load;
    assert(rr[0].key[0] == (mode == 0 ? 3 : 7));
    assert(pw_save() == 0);   // speculative records do not replace the user's list
    if (mode == 0) assert(access(g_pw_path, F_OK));
    pwrec used = {.kind = VKA_PW_CS, .key = {3}};
    pw_observe(vka_pw_hash(&used, &used), 0, 1);
    assert(pw_save() == (mode == 0 ? 1 : 3));
    const uint64_t fresh[] = {3}, merged[] = {7, 4, 3};
    list("expected", mode == 0 ? fresh : merged, mode == 0 ? 1 : 3, 0);
    size_t len;
    const void *bytes = vka_cache_map("expected", &len);
    assert(bytes && vka_cache_equal(g_pw_path, bytes, len));
    assert(!munmap((void *)bytes, len));
    return 0;
}
'''
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            exe = root / 'pw'
            subprocess.run(['cc', '-std=gnu11', '-I', VK, '-x', 'c', '-', '-pthread', '-o', exe],
                           input=fixture, text=True, check=True)
            for case in range(10):
                folder = root / str(case)
                folder.mkdir()
                subprocess.run([exe, str(case)], cwd=folder, check=True)
