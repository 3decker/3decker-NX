"""Capture the driver-visible compute set list before and after the first guest submission."""
import re
import subprocess
import sys
import tempfile
import unittest
import hostcc  # the POSIX calls a Windows C library lacks
from pathlib import Path

DM = Path(__file__).resolve().parents[2]
VK = DM / 'gfx/vk_android'
RUNS = [('0', '0', '0'), ('104', '0', '0'), ('0', '1', '0'), ('104', '0', '104'), ('0', '0', '-1')]   # the shader that fails, a cache that cannot be saved, one that traces rays (-1: two the device refuses)


def function(source, signature):
    start = source.index(signature)
    return source[start:source.index('\n}', start) + 2]


class ComputeLayout(unittest.TestCase):
    def test_parallel_import_drains_before_checkpoint(self):
        code = (VK / 'vka_shader.c').read_text(encoding='utf-8')
        source = r'''
#include <assert.h>
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdatomic.h>
#include <unistd.h>
#include <vulkan/vulkan_core.h>
#include "vka_psogate.h"
#include "../nvn/dmsh_abi_vk.h"
#define VLOGQ(...)
static _Atomic int alive_lines;   // (two workers may say it at once)
#define VLOG(...) (alive_lines += strstr(#__VA_ARGS__, "at work") != NULL)
static uint64_t now_ns(void) { static _Atomic uint64_t t = 1ull << 40; return atomic_fetch_add(&t, 1000000000) + 1000000000; }   // (a second a look)
#define VKA_NSTAGE 6
typedef struct { uint64_t key; const dmsh_vk_entry *e; const void *lib; } vka_shader;
enum { TYPED_ASK, TYPED_PASS, TYPED_PLAY };
static int vka_cache_replace(const char *path, const char *data, size_t n);
static uint32_t cs_bytes(const vka_shader *s) { return s->key % 9 == 3 ? 2 << 20 : 4096; }   // some big ones in every group
typedef int vka_layout;
static dmsh_vk_header header = {.entry_count = 108};
static dmsh_vk_entry entries[108];
static struct { int memu, clip_ctl, memu_many, tex_raw; VkDevice dev; } V;
// Shader 30 writes an image, 31 only samples a texture, 32 samples one it treats as a float: with V.tex_raw only the first can need a second version
static const dmsh_vk_bind binds[2] = {{.desc = VK_DESCRIPTOR_TYPE_STORAGE_IMAGE, .set = DMSH_VK_SET_DRAW, .flags = DMSH_VK_BF_RW}, {.desc = VK_DESCRIPTOR_TYPE_COMBINED_IMAGE_SAMPLER, .set = DMSH_VK_SET_DRAW}};
static const dmsh_vk_bind *vka_shlib_binds(const void *lib, const dmsh_vk_entry *e) { return &binds[e->bind]; }
static int vka_bind_writes(int d, unsigned flags) { return d == VK_DESCRIPTOR_TYPE_STORAGE_IMAGE && (flags & DMSH_VK_BF_RW); }
static int second[110];
// The mesh shader's two forms are 107 and 108, the task shader's one 109
static const uint64_t MESH = 0x1000;
static uint64_t vka_memu_tag(int form) { return MESH ^ (107 + form); }
static struct { dmsh_vk_header *h; dmsh_vk_entry *ent; } g_lib = {&header, entries};
static int vka_importing, g_lib_empty;
static vka_shader shaders[107];
static pthread_t caller;
static int samples, stop, fail, saved, write_error, rays;
static int cs_no_rays(const void *lib, const dmsh_vk_entry *e) { return rays && (int)e->key == rays; }   // traces rays, which are off: never made
static _Atomic int active, seen[110], started, big, beside;
// In a group of several workers a big shader is taken first and small ones are made while it is. Each side waits for the other, as threads this short need never meet by
// chance (on Windows they often did not); an engine that keeps them apart leaves the wait at its end, and the test fails
static int pair;   // this group has a big one and small ones
static _Atomic int big_in, small_in;
static void meet(_Atomic int *other) {
    for (int i = 0; i < 3000 && !*other; i++) usleep(1000);
    assert(*other);
}
static void vka_fp_host(const char *who) {}
static int vka_init(void) { return 1; }
static int lib_ready(void) { return 1; }
static void vka_compute_report_log(void) {}
static uint64_t vka_compute_cache_id(int *ok) { *ok = 1; return 42; }
static int vka_pso_prep_slots(int n) { return n; }
static int limit(void *unused) {
    assert(pthread_equal(caller, pthread_self()) && active == 0);
    samples++;
    if (stop && samples == 2) return 0;
    return samples == 4 ? 1 : 7;
}
static int vka_pso_prep_heavy(uint64_t k) { return k == 20 ? 2 : 0; }   // (2: alone)
static int g_cs_lanes, reads, unreadable;
static int one_lane_forced(uint64_t key) { return key == 34; }
static int cs_variant(const vka_shader *s) { assert(s->lib == &g_lib && s->key == s->e->key); return DMSH_VK_MOD_BASE; }
static const dmsh_vk_module *vka_shlib_module(const void *lib, const dmsh_vk_entry *e, int variant) {
    static dmsh_vk_module m;
    assert(lib == &g_lib && variant == DMSH_VK_MOD_BASE && (e->key == 30 || e->key == 31 || e->key == 32 || e->key == 35 || e->key == 49));
    m.size = e->key;
    return &m;
}
static uint32_t *vka_shlib_spirv(const void *lib, const dmsh_vk_module *m, size_t *nb, char *err, size_t n) {
    reads++;
    if (unreadable == m->size) return NULL;
    uint32_t *words = calloc(11, 4);
    words[5] = 6 << 16 | (m->size == 31 ? 339 : m->size == 35 ? 4432 : m->size == 49 ? 349 : 345);   // ballot, KHR read, sum, shuffle
    *nb = 44;
    return words;
}
static int short_lanes;
static int vka_shader_cs_short(void) { return short_lanes; }
static int vka_pso_prep_skip(uint64_t k) { return k == 22; }
#define vka_pso_crash_skip(cs) 0
#define INT_KEY_XOR 0x494e545645525331ull
static int group;
static void vka_pso_prep_begin(const uint64_t *keys, int n) {
    int bigs = 0;
    for (int i = 0; i < n; i++) bigs += keys[i] <= 106 && keys[i] % 9 == 3;
    group = n; pair = n > 8 && bigs && bigs < n; big_in = small_in = 0;
}
static void vka_pso_prep_end(const uint64_t *keys, int n) {
    assert(active == 0);
    for (int i = 0; i < n; i++) assert(keys[i] > 109 ? second[keys[i] ^ INT_KEY_XOR] : seen[keys[i]]);
}
static int vka_compiler_thread(pthread_t *th, void *(*fn)(void *), void *arg) {
    return pthread_create(th, NULL, fn, arg);
}
static vka_shader *vka_shader_make(void *lib, uint64_t k) {
    assert(!active);
    shaders[k].key = k; shaders[k].e = &entries[k];
    return &shaders[k];
}
static int vka_layout_of(vka_shader **sh, int cs, int *out) { *out = sh[5]->key; return 1; }
static int vka_shader_int_uses(vka_shader *s, uint64_t *all, uint64_t *buf) { *buf = 0; *all = s->key == 32 ? 0 : 1; return *all != 0; }
typedef struct { VkPipeline p; } gval;
#define VKA_ENV(...) 0
#define vka_is_ndve_key(k) 0
#define vka_shader_img_ok(...) 1
static void destroy(VkDevice dev, VkPipeline p, const VkAllocationCallbacks *a) { assert(p); }
static struct { PFN_vkDestroyPipeline vkDestroyPipeline; } vk = { destroy };
static VkResult cs_build(gval *g, vka_shader *s, const int *layout, uint64_t umask, uint64_t smask, int prewarm, int async) {
    int k = s->key;
    if (umask) { assert(umask == 1 && seen[106] && !second[k]++); g->p = (VkPipeline)1; return VK_SUCCESS; }
    if (k == 106) while (!seen[107]) {}   // the last group holds both kinds, in no order: here the mesh form always starts first
    assert(k == *layout && k != 22 && !atomic_exchange(&seen[k], 1));
    atomic_fetch_add(&active, 1);
    int large = cs_bytes(s) > 4096;
    if (large) {
        assert(atomic_fetch_add(&big, 1) == 0);   // one at a time ...
        if (pair) { big_in = 1; meet(&small_in); beside = 1; }   // ... and small ones beside it
    } else if (pair) { small_in = 1; meet(&big_in); }
    if (k <= 7) {
        atomic_fetch_add(&started, 1);
        while (started < 7) {}
    }
    if (k == 12 || k == 13 || k == 20) assert(active == 1 && group == 1);
    if (large) atomic_fetch_sub(&big, 1);
    atomic_fetch_sub(&active, 1);
    if (fail == k) return VK_ERROR_OUT_OF_HOST_MEMORY;
    if (rays < 0 && (k == 39 || k == 40)) return k == 39 ? VK_ERROR_FEATURE_NOT_PRESENT : VK_ERROR_UNKNOWN;
    g->p = (VkPipeline)1;
    return VK_SUCCESS;
}
PREPARE
static int vka_prepare_mesh_pipeline(uint64_t key, int form) {
    int k = key ^ vka_memu_tag(form);
    atomic_fetch_add(&active, 1);
    assert(k >= 107 && k <= 109 && !atomic_exchange(&seen[k], 1));
    atomic_fetch_sub(&active, 1);
    return k != 108;   // one that has no such form
}
static int vka_pso_checkpoint(void) {
    assert(!active);
    saved = 0;
    for (int k = 1; k <= 109 && (seen[k] || k == 22); k++) saved++;
    if (saved == 109 && second[30] && second[31]) saved = 112;
    return !write_error;
}
static void vka_pso_logged_open(void) {}   // t_vk_nvn.c tests the real one
static int vka_cache_replace(const char *path, const char *data, size_t n) {
    unsigned done;
    if (strstr(path, ".lanes")) assert(n == 2 && !memcmp(data, "2\n", n));
    else if (!strstr(path, ".typed")) assert(sscanf(data, "1 %*x %u", &done) == 1 && done <= saved);
    FILE *f = fopen(path, "w");
    assert(f && fwrite(data, 1, n, f) == n);
    return fclose(f) == 0;
}
'''
        header = (VK / 'vka.h').read_text(encoding='utf-8')
        source += header[header.index('typedef struct { unsigned end, skipped, kept, count; } vka_compute_update;'):header.index('unsigned vka_compute_pass_list(')]
        source += function((VK / 'vka_compute_lanes.inc').read_text(encoding='utf-8'), 'int vka_spv_exchanges(') + '\n'
        source += function(code, 'static int cs_lanes_changed(') + '\n'
        source = source.replace('PREPARE', function((VK / 'vka_pso.c').read_text(encoding='utf-8'), 'int vka_prepare_compute_pipeline(').replace('const vka_layout *lay', 'vka_layout *lay'))
        source += code[code.index('// Keep shader and layout creation'):code.index("// For the boot hold's compute pass")]
        source += r'''
int main(int argc, char **argv) {
    caller = pthread_self();
    setenv("DM_VK_IMPORT_PROGRESS", argv[1], 1);
    for (int k = 1; k <= 106; k++) {
        entries[k].key = k;
        entries[k].stage = DMSH_VK_STAGE_CS;
        entries[k].local[0] = 64; entries[k].local[1] = entries[k].local[2] = 1;
    }
    entries[12].flags = DMSH_VK_F_HMMA;
    entries[0] = (dmsh_vk_entry){.key = MESH, .stage = DMSH_VK_STAGE_MS, .flags = DMSH_VK_F_GL_DEPTH};
    entries[107] = (dmsh_vk_entry){.key = 109 ^ vka_memu_tag(0), .stage = DMSH_VK_STAGE_TS, .flags = DMSH_VK_F_GL_DEPTH};
    unsigned compute;
    assert(pass_items(NULL, &compute, vka_pass_typed(TYPED_ASK)) == 106 && compute == 106);   // mesh shaders of the driver: no compute forms
    V.memu = V.clip_ctl = 1; assert(pass_items(NULL, &compute, vka_pass_typed(TYPED_ASK)) == 108 && compute == 106);   // GL's depth range by the viewport
    V.clip_ctl = 0; assert(pass_items(NULL, &compute, vka_pass_typed(TYPED_ASK)) == 109 && compute == 106);
    unsigned skipped = 0; vka_compute_update old;
    stop = 1;
    assert(nxhost_vk_prepare_compute(limit, NULL) == 1 && saved == 11);   // up to the matrix kernel, 12
    stop = 0;
    fail = atoi(argv[2]);
    write_error = atoi(argv[3]); rays = atoi(argv[4]);
    int rc = nxhost_vk_prepare_compute(limit, NULL);
    unsigned cursor = compute_cursor_read(argv[1], 42, 109, 106, &skipped, &old);
    assert(alive_lines >= 1);   // what the launcher's watch sees of a pass that goes on
    if (rays < 0) { assert(rc == 0 && cursor == 109 && skipped == 4); return 0; }   // refused: left out, and everything after them is made and recorded
    if (rays) { assert(rc == 0 && cursor == 109 && skipped == 3); return 0; }   // left out, not failed: the preparation ends
    if (write_error) assert(rc == -3 && cursor == 11 && saved == 100);
    else if (fail) assert(rc == -2 && cursor == 100);
    else {
        assert(rc == 0 && cursor == 109 && skipped == 2 && beside);
        compute_cursor_save(argv[1], 42, 106, 106, 1, (vka_compute_update){0});   // a record of before the mesh shaders' forms counted: only they are left
        assert(compute_cursor_read(argv[1], 42, 109, 106, &skipped, &old) == 106 && skipped == 1);
        for (int k = 107; k <= 109; k++) seen[k] = 0;
        assert(nxhost_vk_prepare_compute(limit, NULL) == 0 && seen[107] && seen[108] && seen[109]);
        // As in t_vk_nvn.c meshagain, old single-line records still cover the ordinary compute shaders.
        short_lanes = g_cs_lanes = 1;
        assert(!mesh_lanes_old(argv[1], 1) && !mesh_lanes_old(argv[1], 0));
        int rounds = samples;
        assert(nxhost_vk_prepare_compute(limit, NULL) == 0 && samples == rounds);
        char rule[1100]; snprintf(rule, sizeof rule, "%s.lanes", argv[1]);
        FILE *f = fopen(rule, "w"); assert(f && fprintf(f, "1\n") == 2 && !fclose(f));
        g_cs_lanes = 0; assert(compute_cursor_save(argv[1], 42, 109, 109, 1, (vka_compute_update){0}));
        g_cs_lanes = 1;
        for (int k = 107; k <= 109; k++) seen[k] = 0;
        assert(nxhost_vk_prepare_compute(limit, NULL) == 0 && seen[107] && seen[108] && seen[109] && !mesh_lanes_old(argv[1], 0));
        rounds = samples;
        assert(nxhost_vk_prepare_compute(limit, NULL) == 0 && samples == rounds);
        short_lanes = g_cs_lanes = 0;
        for (int k = 30; k <= 32; k++) { entries[k].bind = k > 30; entries[k].bind_count = 1; }   // the second versions, on a record of before them: the compute shaders stay
        assert(pass_items(NULL, &compute, vka_pass_typed(TYPED_ASK)) == 112 && compute == 106 && compute_cursor_read(argv[1], 42, 112, 106, &skipped, &old) == 106 && skipped <= 2);
        char typed[1100]; snprintf(typed, sizeof typed, "%s.typed", argv[1]); assert(!unlink(typed));   // (the first pass, of a new game, wrote it.) A game prepared before them: nothing until it is played
        assert(pass_items(NULL, &compute, vka_pass_typed(TYPED_ASK)) == 109 && !vka_pass_typed(TYPED_PASS) && nxhost_vk_prepare_compute(limit, NULL) == 0 && !second[30] && access(typed, F_OK));
        for (int k = 107; k <= 109; k++) seen[k] = 0;
        assert(!vka_pass_typed(TYPED_PLAY) && vka_pass_typed(TYPED_PLAY) && pass_items(NULL, &compute, vka_pass_typed(TYPED_ASK)) == 112);
        assert(nxhost_vk_prepare_compute(limit, NULL) == 0 && second[30] == 1 && second[31] == 1 && !second[32]);
        assert(compute_cursor_read(argv[1], 42, 112, 106, &skipped, &old) == 112);
        V.tex_raw = 1; assert(pass_items(NULL, &compute, vka_pass_typed(TYPED_ASK)) == 110);
        assert(compute_cursor_read(argv[1], 42, 110, 106, &skipped, &old) == 106);
        V.tex_raw = 0;
        g_cs_lanes = 1;
        int before = samples;
        assert(nxhost_vk_prepare_compute(limit, NULL) == 0 && samples == before && !reads);   // no subgroup programs
        entries[30].flags |= DMSH_VK_F_SUBGROUP;
        entries[31].flags |= DMSH_VK_F_SUBGROUP;   // only votes
        entries[32].flags |= DMSH_VK_F_SUBGROUP;   // the second version was already counted as skipped
        entries[33].flags |= DMSH_VK_F_SUBGROUP; entries[33].local[0] = 48;
        entries[34].flags |= DMSH_VK_F_SUBGROUP;   // forced one lane
        entries[35].flags |= DMSH_VK_F_SUBGROUP;   // only KHR reads, which the rewrite cannot handle
        entries[49].flags |= DMSH_VK_F_SUBGROUP;
        g_cs_lanes = 0;
        assert(compute_cursor_save(argv[1], 42, 112, 112, 3, (vka_compute_update){0}));   // old complete pass, including the three second versions
        g_cs_lanes = 1;
        unreadable = 49;
        assert(nxhost_vk_prepare_compute(limit, NULL) == -3 && samples == before);
        unreadable = 0;
        seen[30] = seen[32] = seen[49] = second[30] = 0;
        fail = 49;
        assert(nxhost_vk_prepare_compute(limit, NULL) == -2 && seen[30] && seen[32] && seen[49] && second[30]);
        seen[30] = seen[32] = seen[49] = second[30] = fail = 0;
        assert(nxhost_vk_prepare_compute(limit, NULL) == 0 && seen[30] && seen[32] && seen[49] && second[30] && !second[32]);
        assert(compute_cursor_read(argv[1], 42, 112, 106, &skipped, &old) == 112 && skipped == 3);
        before = samples; reads = 0;
        assert(nxhost_vk_prepare_compute(limit, NULL) == 0 && samples == before && !reads);
    }
}
'''
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp, 'import.c')
            path.write_text(source, encoding='utf-8', newline='')
            exe = Path(temp, 'import')
            hostcc.run(['clang', '-std=gnu11', '-Werror', '-I', str(DM / 'third_party/vulkan-headers/include'), '-I', str(VK), '-o', str(exe),
                            str(path), '-pthread'], check=True)
            for error, save, rays in RUNS:
                subprocess.run([exe, Path(temp, error + save + rays), error, save, rays], check=True, timeout=60)
            # The same threads under the race detector, where there is one
            tsan = Path(temp, 'import-tsan')
            if sys.platform.startswith('linux') and not hostcc.run(['clang', '-std=gnu11', '-g', '-O1', '-fsanitize=thread', '-I', str(DM / 'third_party/vulkan-headers/include'),
                                                                    '-I', str(VK), '-o', str(tsan), str(path), '-pthread'], capture_output=True).returncode:
                for error, save, rays in RUNS:
                    ran = subprocess.run([tsan, Path(temp, 'tsan' + error + save + rays), error, save, rays], capture_output=True, encoding='utf-8', errors='replace', timeout=120)
                    self.assertEqual((ran.returncode, ran.stderr), (0, ''))

    def test_import_and_guest_layouts_and_cursor(self):
        device = (VK / 'vka_dev.c').read_text(encoding='utf-8')
        tex = (VK / 'vka_tex.c').read_text(encoding='utf-8')
        pso = (VK / 'vka_pso.c').read_text(encoding='utf-8')
        importer = function((VK / 'vka_shader.c').read_text(encoding='utf-8'), 'int nxhost_vk_prepare_compute(')
        replay = function((VK / 'vka_exec.c').read_text(encoding='utf-8'), 'void vka_rp_sub_begin(void)')
        self.assertLess(importer.index('vka_init()'), importer.index('vka_layout_of('))
        self.assertLess(replay.index('vka_init()'), replay.index('vka_tex_prepare('))
        init = function(device, 'static int init_once(void)')
        prepare = function(tex, 'void vka_tex_prepare(')
        # Extract the actual layout initialization calls from both paths. Moving one
        # back to guest replay yields a short layout in the headless invocation.
        def pool_calls(body):
            return '\n'.join(re.findall(r'^\s*((?:vka_)?bindless_init\(\);|vka_tex_pfb_flags\(\);)', body, re.M))
        layout = function(pso, 'static int layout_make(')
        driver_call = layout[layout.index('VkDescriptorSetLayout sets['):layout.index('\n    }', layout.index('VkDescriptorSetLayout sets['))]
        source = r'''
#include <assert.h>
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <vulkan/vulkan_core.h>
#include "vka_pwlist.h"
#include "vka_memu_abi.h"
#include "../nvn/dmsh_abi_vk.h"
static struct { VkDevice dev; VkPhysicalDeviceProperties props; } V;
static int bindless, feedback, subgroup = 64;
static VkDescriptorSetLayout pool, bitmap;
static void vka_bindless_init(void) { if (bindless) pool = (VkDescriptorSetLayout)2; }
static unsigned vka_tex_pfb_flags(void) { if (feedback) bitmap = (VkDescriptorSetLayout)3; return feedback; }
static VkDescriptorSetLayout vka_bindless_layout(void) { return pool; }
static VkDescriptorSetLayout vka_pfb_layout(void) { return bitmap; }
static uint32_t vka_shader_sg_pin(int stage) { assert(stage == DMSH_VK_STAGE_CS); return subgroup; }
static void pc_open(void) {}
static int g_pc_persisted = 1;
static pthread_mutex_t g_save_mu = PTHREAD_MUTEX_INITIALIZER;
static uint64_t g_pc_lib = 123;
#define fnv vka_pw_fnv
static const char *build_set = "";   // vka_ctl.c: the renderer settings in force that change what the driver compiles
static size_t vka_build_switches(char *b, size_t n) { return (size_t)snprintf(b, n, "%s", build_set); }
IDENTITY
static int observed;
static VkResult capture(VkDevice dev, const VkPipelineLayoutCreateInfo *info,
                        const VkAllocationCallbacks *alloc, VkPipelineLayout *out) {
    observed = info->setLayoutCount;
    for (int i = 0; i < observed; i++) assert(info->pSetLayouts[i] == (VkDescriptorSetLayout)(uintptr_t)(i + 1));
    *out = (VkPipelineLayout)1;
    return VK_SUCCESS;
}
static struct { PFN_vkCreatePipelineLayout vkCreatePipelineLayout; } vk = {capture};
static void capture_layout(void) {
    struct { VkDescriptorSetLayout set0; VkPipelineLayout layout; } instance = {(VkDescriptorSetLayout)1}, *L = &instance;
    struct { uint32_t pc; } k = {0};
    VkResult r;
    VkDevice dev = V.dev;
    typeof(vk) *fn = &vk;
    struct { VkDescriptorSetLayout pool, bitmap; } *target = NULL;
    DRIVER_CALL
    assert(r == VK_SUCCESS && L->layout);
}
int main(int argc, char **argv) {
    assert(argc == 4);
    bindless = atoi(argv[1]); feedback = atoi(argv[2]); subgroup = atoi(argv[3]);
    DEVICE_INIT
    int accepted = 0;
    uint64_t legacy = fnv(V.props.pipelineCacheUUID, VK_UUID_SIZE, g_pc_lib);
    uint64_t offline = vka_compute_cache_id(&accepted);
    assert(accepted && offline != legacy);
    capture_layout();
    assert(observed == 1 + bindless + feedback);
    GUEST_PREPARE
    capture_layout();
    assert(observed == 1 + bindless + feedback && vka_compute_cache_id(&accepted) == offline);
    build_set = "DM_VK_RAWLOAD=1 ";   // a pass made with other settings than the game's is another pass
    assert(vka_compute_cache_id(&accepted) != offline);
    build_set = "";
    g_pc_persisted = 0;
    assert(vka_compute_cache_id(&accepted) == offline && !accepted);
    printf("%llu\n", (unsigned long long)offline);
}
'''
        source = source.replace('IDENTITY', function(pso, 'uint64_t vka_compute_cache_id(int *accepted)'))
        source = source.replace('DRIVER_CALL', driver_call)
        source = source.replace('DEVICE_INIT', pool_calls(init)).replace('GUEST_PREPARE', pool_calls(prepare))
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp, 'layout.c')
            path.write_text(source, encoding='utf-8', newline='')
            exe = Path(temp, 'layout')
            hostcc.run(['clang', '-std=gnu11', '-Werror', '-I', str(DM / 'third_party/vulkan-headers/include'),
                            '-I', str(VK), '-o', str(exe), str(path), '-pthread'], check=True)
            identities = [subprocess.check_output([exe, *args]) for args in
                          [('0', '0', '64'), ('1', '0', '64'), ('1', '1', '64'), ('1', '1', '32')]]
            self.assertEqual(len(set(identities)), len(identities))


if __name__ == '__main__':
    unittest.main()
