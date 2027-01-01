"""3DECKER-NX: the savings of MaliPeanutGPT-G720 in the Mali engine (vka_mali_save.h): what the replay does with them, off and on.

Compiles ubo_desc and sets_push of vka_draw.c as they are with stand-ins. The copy mode's memory is modelled: the GPU's bytes are the CPU's as of the last copy, except where the GPU wrote.
"""
from pathlib import Path
import os
import re
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]
MALI = ROOT / 'dm/gfx/vk_android_mali'
SWITCHES = ('LOCAL_UBO', 'UBO_WAY2', 'BC_REUSE', 'SET_REUSE', 'BC4_SET', 'COMPWAKE')

PRELUDE = r'''
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <vulkan/vulkan_core.h>
#include "vka_mali_save.h"
#include "../vk_android/vka_ubround.h"
#include "../vk_android/vka_ubext.h"
#define CHECK(c) do { if (!(c)) { fprintf(stderr, "line %d: %s\n", __LINE__, #c); exit(2); } } while (0)
#define VRED_ONCE(...) ((void)0)
#define UNPLACED(k, a) ((void)0)
#define M6E_SRC_UBO 0
static int extent;   // DM_VK_UB_EXTENT; every other switch at its default
#define VKA_ENV(n, d) (!strcmp(n, "DM_VK_UB_EXTENT") ? extent : (d))
typedef struct { vkue_tab ubext; int inst_bind; } vka_shader;
#define VKA_DESC_MAX 64
typedef struct { VkBuffer buf; VkDeviceSize off; uint8_t *ptr; } vka_span;
static struct { uint64_t ub_range, ub_align; int null_desc; VkDevice dev; } V = {65536, 256, 1};
// memory: buffer 1 is the GPU's copy of the game's; buffer 2 scratch
static uint8_t cpu[1 << 16], gpu[1 << 16], scr[1 << 20]; static uint32_t scr_at; static long copies;
static struct { uint64_t lo, hi; } gw[8]; static int ngw;   // ranges the GPU wrote: not copied over
static uint64_t g_ep = 1; static uint32_t g_iv = 1; static _Atomic uint32_t vka_seg_gen = 1; static uint32_t g_move;   // g_move: where the pool lies now
static uint64_t vka_tex_gw_epoch(void) { return g_ep; }
static uint32_t vka_mali_iv_gen(void) { return g_iv; }
static int vka_mali_upload_opt_on(void) { return 0; }
static uint64_t vka_tex_gw_other(void) { return 0; }
static void vka_tex_gw_sync_cpu_to_gpu_src(uint64_t a, uint64_t n, int ro, int src) {
    copies++;
    for (uint64_t i = a; i < a + n; i++) { int w = 0; for (int k = 0; k < ngw; k++) w |= i >= gw[k].lo && i < gw[k].hi; if (!w) gpu[i] = cpu[i]; }
}
static uint64_t vka_gpu_addr_run(uint64_t a, uint64_t n, VkBuffer *b, VkDeviceSize *o) { *b = (VkBuffer)(uintptr_t)(1 + 2 * g_move); *o = a; return n; }
static int short_fix(uint64_t a, uint64_t w, uint64_t r, int x, int y, const char *s, VkBuffer *b, VkDeviceSize *o) { return 0; }
static int vka_scratch(uint64_t n, uint64_t al, vka_span *s) { scr_at = (scr_at + 255) & ~255u; *s = (vka_span){(VkBuffer)2, scr_at, scr + scr_at}; scr_at += (uint32_t)n; CHECK(scr_at < sizeof scr); return 1; }
static int cpu_read(uint64_t a, void *o, size_t n) { memcpy(o, cpu + a, n); return 1; }
#include "vka_ub_defer.h"
static struct { vka_span m_span[VKA_UBM_N]; vka_ub_q q; } UB;
static int ub_overlaps(uint64_t a, uint64_t n) { return vka_ub_overlaps(&UB.q, a, n); }
static void ub_apply(uint64_t a, void *o, size_t n) { vka_ub_apply(&UB.q, a, o, n); }
static int vka_tex_gw_read(uint64_t a, uint64_t n, void *o) { memcpy(o, gpu + a, n); vka_ub_apply(&UB.q, a, o, n); return 1; }
typedef struct { uint64_t addr, size, sub, gw_ep; uint32_t iv_gen, seg_gen, ub_seq; uint8_t storage, valid; VkDescriptorBufferInfo bi; } sw_buf_ent_t;
static sw_buf_ent_t g_sw_buf[256]; static uint64_t g_sw_sub = 1, g_sw_hit, g_sw_miss; static int g_sw_cache_on = 1, g_sw_hash;
static uint32_t vkbm_slot(uint64_t a, uint64_t s, uint64_t st, int h) { return 0; }
static vkul_tab g_lub; static int g_lub_on, g_lub_two; static vkdr g_msr;
// sets
typedef struct { int push; VkPipelineLayout layout; VkDescriptorSetLayout set0; } vka_layout;
static struct { uint64_t *w; size_t n, cap; } g_pd[2]; static int g_prof; static uint64_t g_ps[4]; static uint64_t cntvct(void) { return 0; }
static struct { VkWriteDescriptorSet w[VKA_DESC_MAX]; VkDescriptorBufferInfo bi[VKA_DESC_MAX]; VkDescriptorImageInfo ii[VKA_DESC_MAX]; uint32_t n; } g_w;
static VkWriteDescriptorSet g_dw[4]; static uint32_t g_dwn; static VkCommandBuffer g_cb;
static int push_same(VkPipelineBindPoint bp, VkPipelineLayout l) { return 0; }
static void set_no_nulls(void) {}
static void vka_tex_pfb_draw(void) {}
static VkDescriptorSet vka_bindless_set(void) { return VK_NULL_HANDLE; }
static VkDescriptorSet vka_pfb_set(void) { return VK_NULL_HANDLE; }
static long allocs; static uint64_t bound; static uint64_t has[4096][3];   // what each set holds
static VkDescriptorSet set_alloc(VkDescriptorSetLayout l) { return (VkDescriptorSet)(uintptr_t)++allocs; }
static void upd(VkDevice d, uint32_t n, const VkWriteDescriptorSet *w, uint32_t c, const VkCopyDescriptorSet *x) {
    for (uint32_t i = 0; i < n; i++) has[(uintptr_t)w[i].dstSet][i] = w[i].pBufferInfo ? w[i].pBufferInfo->offset : (uint64_t)(uintptr_t)w[i].pImageInfo->imageView; }
static void bnd(VkCommandBuffer cb, VkPipelineBindPoint bp, VkPipelineLayout l, uint32_t f, uint32_t n, const VkDescriptorSet *s, uint32_t dn, const uint32_t *d) { bound = (uintptr_t)*s; }
static void pus(VkCommandBuffer cb, VkPipelineBindPoint bp, VkPipelineLayout l, uint32_t s, uint32_t n, const VkWriteDescriptorSet *w) { CHECK(0); }
static struct { void (*vkUpdateDescriptorSets)(VkDevice, uint32_t, const VkWriteDescriptorSet *, uint32_t, const VkCopyDescriptorSet *);
    void (*vkCmdBindDescriptorSets)(VkCommandBuffer, VkPipelineBindPoint, VkPipelineLayout, uint32_t, uint32_t, const VkDescriptorSet *, uint32_t, const uint32_t *);
    void (*vkCmdPushDescriptorSetKHR)(VkCommandBuffer, VkPipelineBindPoint, VkPipelineLayout, uint32_t, uint32_t, const VkWriteDescriptorSet *); } vk = {upd, bnd, pus};
'''
MAIN = r'''
static const uint8_t *seen(uint64_t a, uint64_t n) {   // the bytes a draw binding the range reads
    VkDescriptorBufferInfo bi; CHECK(ubo_desc(NULL, 0, a, n, &bi) && bi.range == n);
    if (bi.buffer == (VkBuffer)2) return scr + bi.offset;
    CHECK(bi.buffer == (VkBuffer)(uintptr_t)(1 + 2 * g_move) && bi.offset == a); return gpu + a;
}
int main(int argc, char **argv) {
    int on = atoi(argv[1]); g_lub_on = on; g_lub_two = on;
    uint64_t A = 0x1000, B = 0x2000;
    memset(cpu, 1, sizeof cpu);
    for (int i = 0; i < 10; i++) { CHECK(seen(A, 256)[0] == 1); CHECK(seen(B, 512)[0] == 1); }
    CHECK(copies == (on ? 2 : 20));                                   // off: every bind copies, as before
    CHECK(seen(A, 512)[0] == 1 && copies == (on ? 3 : 21));           // another size is another range
    g_sw_sub++; memset(cpu + A, 2, 256); CHECK(seen(A, 256)[0] == 2);   // the next submission sees what the game wrote
    memset(gpu + A, 3, 256); gw[ngw].lo = A; gw[ngw++].hi = A + 256; g_ep++;  // the GPU writes it: its bytes stay
    CHECK(seen(A, 256)[0] == 3 && seen(A, 256)[0] == 3);
    ngw = 0; g_iv++; CHECK(seen(A, 256)[0] == 2);                     // its write is over and the range is let go: copied again
    g_move++; atomic_fetch_add(&vka_seg_gen, 1); CHECK(seen(A, 256)[0] == 2);   // the pool placed elsewhere: the new buffer (seen)
    uint8_t up[16]; memset(up, 9, 16); long c = copies;                // an inline update waits in the open pass: its bytes, never the kept descriptor
    { int ch; CHECK(vka_ub_defer(&UB.q, A + 32, 16, up, &ch)); } { const uint8_t *p = seen(A, 256); CHECK(p[31] == 2 && p[32] == 9 && p[47] == 9 && p[48] == 2); }
    CHECK(copies == c + 1);
    memcpy(gpu + A + 32, up, 16); memcpy(cpu + A + 32, up, 16); vka_ub_reset(&UB.q); g_ep++; CHECK(seen(A, 256)[32] == 9);
    // DM_VK_UB_EXTENT: a shader that reads 256 of the buffer's 512 bytes has it in place while an update waits over the rest; the next shader reads all of it and needs the update
    vka_shader sh = {.ubext = {.b = {3}, .bytes = {256}, .n = 1}}; VkDescriptorBufferInfo bi; extent = 1; g_sw_sub++; g_ep++;
    { int ch; memset(up, 8, 16); CHECK(vka_ub_defer(&UB.q, B + 300, 16, up, &ch)); }
    CHECK(ubo_desc(&sh, 3, B, 512, &bi) && bi.buffer != (VkBuffer)2 && bi.offset == B);
    { const uint8_t *p = seen(B, 512); CHECK(p[299] == 1 && p[300] == 8 && p[315] == 8 && p[316] == 1); }
    CHECK(ubo_desc(&sh, 3, B, 512, &bi) && bi.buffer != (VkBuffer)2 && bi.offset == B); extent = 0;
    vka_ub_free(&UB.q);
    // sets
    vka_layout l = {0, (VkPipelineLayout)1, (VkDescriptorSetLayout)1}, l2 = {0, (VkPipelineLayout)2, (VkDescriptorSetLayout)2};
    vkdr_begin(&g_msr, on);
    #define DRAW(L, bp, x, y) do { g_w.n = 2; for (int i = 0; i < 2; i++) g_w.w[i] = (VkWriteDescriptorSet){.dstBinding = i, .descriptorCount = 1}; \
        g_w.bi[0] = (VkDescriptorBufferInfo){(VkBuffer)1, x, 256}; g_w.w[0].descriptorType = VK_DESCRIPTOR_TYPE_UNIFORM_BUFFER; g_w.w[0].pBufferInfo = &g_w.bi[0]; \
        g_w.ii[1] = (VkDescriptorImageInfo){(VkSampler)1, (VkImageView)(uintptr_t)(y), 0}; g_w.w[1].descriptorType = VK_DESCRIPTOR_TYPE_COMBINED_IMAGE_SAMPLER; g_w.w[1].pImageInfo = &g_w.ii[1]; \
        bound = 0; CHECK(sets_push(&L, bp, 0) == 1); CHECK(bound && has[bound][0] == (x) && has[bound][1] == (y)); } while (0)
    enum { G = VK_PIPELINE_BIND_POINT_GRAPHICS, C = VK_PIPELINE_BIND_POINT_COMPUTE };
    for (int i = 0; i < 10; i++) DRAW(l, G, 256, 7);
    CHECK(allocs == (on ? 1 : 10)); long a = allocs;
    DRAW(l, G, 512, 7); DRAW(l, G, 512, 8); DRAW(l2, G, 512, 8); CHECK(allocs == a + 3);   // any difference: a set of its own
    DRAW(l2, C, 512, 8); CHECK(allocs == a + 4);   // a dispatch always writes its own
    DRAW(l2, G, 512, 8); a = allocs;
    vkdr_begin(&g_msr, on); DRAW(l2, G, 512, 8); CHECK(allocs == a + 1);   // the pools were reset: never a set of the last submission
    g_w.n = 0; CHECK(sets_push(&l2, G, 0) == 1 && allocs == a + 2);
    return 0;
}
'''


def function(src, name):
    m = re.search(r'^static (?:int|uint64_t) ' + name + r'\([^;{]*\) \{.*\n', src, re.M)
    return src[m.start():src.index('\n}\n', m.start()) + 3]


class MaliSave(unittest.TestCase):
    @unittest.skipUnless(shutil.which('cc'), 'needs a C compiler')
    def test_the_draws_read_the_same_off_and_on(self):
        src = (MALI / 'vka_draw.c').read_text(encoding='utf-8')
        code = ''.join(function(src, f) for f in ('ub_grow', 'ub_clamp', 'ubo_desc', 'set_words', 'sets_push'))
        with tempfile.TemporaryDirectory() as d:
            c, exe = Path(d, 't.c'), Path(d, 't')
            c.write_text(PRELUDE + code + MAIN, encoding='utf-8')
            r = subprocess.run(['cc', '-std=gnu11', '-O1', '-g', '-w', '-Werror=implicit-function-declaration', '-fsanitize=address,undefined', '-fno-sanitize-recover=all', f'-I{MALI}',
                                f'-I{ROOT / "dm/third_party/vulkan-headers/include"}', '-o', str(exe), str(c)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr[-6000:])
            for on in '01':
                with self.subTest(on=on):
                    run = subprocess.run([str(exe), on], capture_output=True, text=True, timeout=60)
                    self.assertEqual(run.returncode, 0, run.stderr[-3000:])

    def test_off_by_default_and_only_in_the_mali_engine(self):
        for s in SWITCHES:
            with self.subTest(switch=s):
                uses = [x for f in MALI.glob('vka_*.[ci]*') for x in f.read_text(encoding='utf-8').splitlines() if f'"DM_VK_MALI_{s}"' in x]
                self.assertEqual(len(uses), 1)
                self.assertIn(f'VKA_ENV("DM_VK_MALI_{s}", 0)', uses[0])
                if s != 'COMPWAKE':   # (threads, not memory: the copy mode does not matter)
                    self.assertIn('V.mali_staging && ', uses[0])
                for other in ('dm/gfx/vk_android', 's2/dm/gfx/vk_android'):
                    for f in (ROOT / other).glob('vka_*.[ci]*'):
                        self.assertNotIn(f'DM_VK_MALI_{s}"', f.read_text(encoding='utf-8'), f)

    def test_the_wake_is_the_tested_one(self):
        # dm/host/tests/t_android_compwake.c runs the engine's; the Mali copy differs by its note only
        a = (ROOT / 'dm/gfx/vk_android/vka_compwake.h').read_text(encoding='utf-8')
        b = [x for x in (MALI / 'vka_compwake.h').read_text(encoding='utf-8').splitlines() if '3DECKER-NX' not in x]
        self.assertEqual(a.splitlines(), b)

    def test_an_upload_keeps_one_buffer(self):
        src = (MALI / 'vka_tex.c').read_text(encoding='utf-8')
        up = src[src.index('\nstatic void upload_(vka_img *im, const tex_t *t, VkCommandBuffer cb, uint64_t *nbytes) {'):]
        up = up[:up.index('\n}\n')]
        self.assertIn('reuse ? vkbr_take(&part, &part_cap, bc_piece) : malloc(bc_piece), *bc_own = reuse ? NULL : bc_linear;', up)
        self.assertNotIn('free(bc_linear)', up)   # with it the buffer is part, freed once, at every way out
        self.assertEqual(up.count('free(bc_own)'), 3)
        for line in up[up.index('uint8_t *part = NULL;'):].splitlines():
            if 'return;' in line:
                self.assertIn('free(part)', line)

    def test_dear_submits_send_a_submission_whole(self):
        # the rule itself: dm/host/tests/t_android_mali_subcost.c. Here: off by default, asked once a submission, and no part is cut in the middle of a game's submission that began whole
        dev, ex = ((MALI / f).read_text(encoding='utf-8') for f in ('vka_dev.c', 'vka_exec.c'))
        self.assertEqual(dev.count('"DM_VK_CHUNK_COST"'), 1)
        self.assertIn('VKA_ENV("DM_VK_CHUNK_COST", 0)', dev)
        self.assertIn('if (cb && g_sc_lim) { vksc_add(', dev)   # off: nothing is measured
        self.assertEqual(ex.count('g_chunk_dear = vka_submit_dear('), 1)
        chk = ex[ex.index('static inline void chunk_check(void) {'):]
        chk = chk[:chk.index('\n}\n')]
        self.assertLess(chk.index('if (g_chunk_dear) return;'), chk.index('chunk();'))

    def test_one_choice_turns_the_group_on(self):
        app = ROOT / 'android/app/src/main/java/dev/nxnative/android'
        t = (app / 'MaliTry.java').read_text(encoding='utf-8')
        lines = re.findall(r'"(DM_VK_[A-Z0-9_]+)=1"', t)
        self.assertEqual(sorted(lines), sorted([f'DM_VK_MALI_{s}' for s in SWITCHES] + ['DM_VK_MALI_SW_HASH_OPT', 'DM_VK_MALI_VIN_STAMP_GUARD', 'DM_VK_MALI_UPLOAD_OPT', 'DM_VK_MALI_UPLOAD_HOT']))
        known = {x.split('\t')[0] for x in (ROOT / 'peanuts-docs/reference/env_switches.tsv').read_text(encoding='utf-8').splitlines()}
        self.assertEqual(set(lines) - known, set())
        self.assertIn('"DM_VK_CHUNK_COST=3000"', t)
        self.assertIn('DM_VK_CHUNK_COST', known)
        self.assertIn('getBoolean(Prefs.gameKey("mali_try", id), false)', t)
        self.assertIn('!on ? Collections.<String>emptyList()', t)
        self.assertIn('wrong picture', t); self.assertIn('turn it off', t)   # the row and its help say what to do
        h = next(x for x in (ROOT / 'android/app/src/main/java/dev/peanuts/ui/GameHelp.java').read_text(encoding='utf-8').splitlines() if 'm.put("Mali speed-ups"' in x)
        self.assertIn('wrong picture: turn it off', h)
        g = (app / 'GameActivity.java').read_text(encoding='utf-8')
        block = g[g.index('if ("mali".equals(BuildConfig.NX_FLAVOR) && id != null && id.startsWith("01")) {'):]
        self.assertIn('MaliTry.lines(', block[:block.index('\n        }\n')])   # the Mali APK alone, before the player's lines
        self.assertIn('if (MaliTry.fits(BuildConfig.NX_FLAVOR, id))', (app / 'GameSettings.java').read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
