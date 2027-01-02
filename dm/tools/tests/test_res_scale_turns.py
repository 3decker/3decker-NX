"""A target drawn at the player's resolution scale and written by a compute shader every frame stays scaled for its passes (DM_RES_SCALE_IMAGE=1).

The shader addresses the image in the texture's pixels, so it needs it at 1x. That kept the shape at 1x for the run, and the depth target of the same pass with it: the scale did
nothing in FIFA 23. vka_resscale.inc whole and vka_draw.c's vka_rp_rs are compiled as they are, from both engines, over stand-ins for Vulkan and the texture cache.
"""
from pathlib import Path
import os
import re
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]
ENGINES = ('vk_android', 'vk_android_mali')

PRELUDE = r'''
#include <pthread.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <vulkan/vulkan_core.h>
#include "vka_resscale.h"
#define CHECK(c, ...) do { if (!(c)) { fprintf(stderr, "line %d: %s: ", __LINE__, #c); fprintf(stderr, __VA_ARGS__); fprintf(stderr, "\n"); exit(2); } } while (0)
#define VLOG(...) ((void)sizeof(printf(__VA_ARGS__)))
#define VRED VLOG
#define VRED_ONCE VLOG
// one thread: a lock taken twice or not given back is the error a phone would hang on
static pthread_mutex_t *g_held[4]; static int g_nheld;
static int t_lock(pthread_mutex_t *m) { for (int i = 0; i < g_nheld; i++) CHECK(g_held[i] != m, "locked twice"); g_held[g_nheld++] = m; return 0; }
static int t_unlock(pthread_mutex_t *m) { CHECK(g_nheld && g_held[g_nheld - 1] == m, "unlocked out of turn"); g_nheld--; return 0; }
#define pthread_mutex_lock t_lock
#define pthread_mutex_trylock t_lock
#define pthread_mutex_unlock t_unlock
enum { NVN_TEXTURE_FLAGS_IMAGE = 1, NVN_TEXTURE_FLAGS_LINEAR = 2, NVN_TEXTURE_FLAGS_LINEAR_RENDER_TARGET = 4, NVN_TEXTURE_FLAGS_SPARSE = 8, NVN_TEXTURE_FLAGS_VIDEO_DECODE = 16, NVN_TEXTURE_TARGET_2D = 1, ST_ZERO = 0 };
typedef struct { int width, height, format, flags, target; } nvn_texdesc;
typedef struct { uint64_t serial; uint8_t *mem; nvn_texdesc d; int L; } tex_t;
typedef struct { VkFormat vk; int kind; } vka_fmt;
typedef struct { uint64_t size; int z; } vka_imem;
typedef struct vka_img {
    uint64_t serial, bytes; uint8_t *mem; nvn_texdesc d; int L; vka_fmt f; vka_imem m; VkImage img; uint32_t w, h, layers, levels, samples, depth; void *views; struct vka_img *zold;
    int mode, from_mem, track, vtrack, wt, is_video, vpool, soft, base, gl_ahb, inited, gpu_owned, holds, refs, pool_fit, fl; void *rs;
    VkImageUsageFlags usage; VkImageAspectFlags aspect; uint32_t cflags, nvf, vf[2]; uint8_t rsc, rs_no, rsq, rs_turn : 1, rs_mix : 7;
} vka_img;
typedef struct { tex_t t; } treg_ent;
typedef struct { vka_img *im; } smap_ent;
static struct { VkPhysicalDevice pd; VkDevice dev; VkPhysicalDeviceProperties props; } V;
static pthread_mutex_t g_tmu = PTHREAD_MUTEX_INITIALIZER; static uint64_t g_img_lim, g_img_bytes, g_frame = 1; static _Atomic uint64_t g_tgen;
static int g_rswant, g_blits, g_barriers, g_slots, g_made; static vka_img *g_live[8]; static int g_nlive;
static treg_ent g_reg[8]; static smap_ent g_map[8];
static treg_ent *treg_lookup(int id) { return &g_reg[id]; }
static smap_ent *map_get(uint64_t s) { return &g_map[s]; }
static uint64_t vka_frame(void) { return g_frame; }
static uint64_t vka_fence_last(void) { return g_frame; }
static VkFormatFeatureFlags feats(VkFormat f) { (void)f; return ~0u; }
static int compressed(const vka_fmt *f) { (void)f; return 0; }
static int vka_env_str(const char *k, char *b, size_t n) { const char *e = getenv(k); if (!e) return 0; snprintf(b, n, "%s", e); return 1; }
static void vka_img_barrier(VkCommandBuffer c, VkImage i, VkImageAspectFlags a, VkImageLayout f, VkImageLayout t) { (void)c; (void)i; (void)a; (void)f; (void)t; }
static void vka_barrier(VkCommandBuffer c) { (void)c; g_barriers++; }
static void vka_imem_zowned(void) {}
static unsigned redirty_ids(vka_img *im) { (void)im; return 0; }
static void rewrite_pool_slots_now(vka_img *im) { CHECK(im->holds > 0, "called without a hold"); g_slots++; }
// what waits for the GPU: destroyed when its frame is done
static struct { vka_img *im; uint64_t at; } g_q[64]; static int g_nq;
static void img_destroy(void *p) { free(p); }
static void vka_after(uint64_t at, void (*fn)(void *), void *p) { (void)fn; CHECK(g_nq < 64, "images pile up"); g_q[g_nq].im = p; g_q[g_nq++].at = at; }
static void img_slots_to(vka_img *im, vka_img *n) { (void)im; (void)n; }
static void img_let(vka_img *im, uint64_t f) { vka_after(f, img_destroy, im); }
static void reap(void) { int n = 0; for (int i = 0; i < g_nq; i++) if (g_q[i].at + 1 < g_frame) img_destroy(g_q[i].im); else g_q[n++] = g_q[i]; g_nq = n; }
static void im_unhold_locked(vka_img *im) { if (im->holds > 0) im->holds--; if (!im->holds && im->zold) { vka_after(g_frame, img_destroy, im->zold); im->zold = NULL; } }
static vka_img *img_create(const tex_t *t, const vka_fmt *f, int base) {
    (void)base; vka_img *im = calloc(1, sizeof *im); im->serial = t->serial; im->d = t->d; im->f = *f; im->w = (uint32_t)t->d.width; im->h = (uint32_t)t->d.height; im->layers = im->levels = im->samples = im->depth = 1;
    im->aspect = f->kind >= 3 ? VK_IMAGE_ASPECT_DEPTH_BIT : VK_IMAGE_ASPECT_COLOR_BIT; im->usage = t->d.flags & NVN_TEXTURE_FLAGS_IMAGE ? VK_IMAGE_USAGE_STORAGE_BIT : 0;
    if (g_rswant) { im->w = vkrs_dim(im->w, (uint32_t)g_rswant); im->h = vkrs_dim(im->h, (uint32_t)g_rswant); im->rsc = 1; im->rsq = (uint8_t)g_rswant; im->usage = 0; }   // (vka_tex.c img_create_: no storage use while scaled)
    im->bytes = im->m.size = (uint64_t)im->w * im->h * 4; im->img = (VkImage)(uintptr_t)(uint64_t)++g_made; g_img_bytes += im->bytes; return im;
}
static void f_blit(VkCommandBuffer c, VkImage s, VkImageLayout sl, VkImage d, VkImageLayout dl, uint32_t n, const VkImageBlit *b, VkFilter f) { (void)c; (void)s; (void)sl; (void)d; (void)dl; (void)n; (void)b; (void)f; g_blits++; }
static void f_cc(VkCommandBuffer c, VkImage i, VkImageLayout l, const VkClearColorValue *v, uint32_t n, const VkImageSubresourceRange *r) { (void)c; (void)i; (void)l; (void)v; (void)n; (void)r; }
static void f_cd(VkCommandBuffer c, VkImage i, VkImageLayout l, const VkClearDepthStencilValue *v, uint32_t n, const VkImageSubresourceRange *r) { (void)c; (void)i; (void)l; (void)v; (void)n; (void)r; }
static void f_fp(VkPhysicalDevice p, VkFormat f, VkFormatProperties *o) { (void)p; (void)f; memset(o, 0xff, sizeof *o); }
static struct { PFN_vkCmdBlitImage vkCmdBlitImage; PFN_vkCmdClearColorImage vkCmdClearColorImage; PFN_vkCmdClearDepthStencilImage vkCmdClearDepthStencilImage; PFN_vkGetPhysicalDeviceFormatProperties vkGetPhysicalDeviceFormatProperties;
    PFN_vkCreateImage vkCreateImage; PFN_vkDestroyImage vkDestroyImage; PFN_vkFreeMemory vkFreeMemory; PFN_vkAllocateMemory vkAllocateMemory; PFN_vkBindImageMemory vkBindImageMemory; PFN_vkGetImageMemoryRequirements vkGetImageMemoryRequirements;
} vk = {f_blit, f_cc, f_cd, f_fp};
static uint32_t vka_mem_type(uint32_t b, VkMemoryPropertyFlags w, VkMemoryPropertyFlags p) { (void)b; (void)w; (void)p; return 0; }
'''

PASS = r'''
typedef struct { int n; const tex_t *color[8], *depth; } p_set_rt;
static struct { int on, rsc; } R; static struct { int n; } PC; static void pc_flush(void) {}
static VkCommandBuffer g_cb = (VkCommandBuffer)(uintptr_t)8;
static vka_img *vka_tex_get(const tex_t *t, VkCommandBuffer cb) { (void)cb; return g_map[t->serial].im; }
'''

MAIN = r'''
static vka_img *tex(int id, int fmt, int kind, int flags) {
    tex_t t = {.serial = (uint64_t)id, .d = {1280, 720, fmt, flags, NVN_TEXTURE_TARGET_2D}}; vka_fmt f = {(VkFormat)fmt, kind};
    vka_img *im = img_create(&t, &f, 0); im->inited = 1; g_reg[id].t = t; g_map[id].im = im; g_live[g_nlive++] = im; return im;
}
static int pass(int color, int depth) { p_set_rt rt = {1, {&g_reg[color].t}, &g_reg[depth].t}; int r = vka_rp_rs(&rt, 1); g_map[color].im->gpu_owned = g_map[depth].im->gpu_owned = 1; return r; }
static void dispatch(int id) {   // vka_dispatch: the turn, then the binding (img_storage_upgrade: 1x for good when it is still scaled)
    vka_img *im = g_map[id].im;
    if (vka_rs_on() && vka_rs_turns()) vka_tex_rs_turn(id, g_cb);
    if (im->rsc) vka_tex_rs_down(im, g_cb, RS_WHY_STORAGE);
    CHECK(!im->rsc && im->w == 1280 && im->h == 720, "the shader writes the texture's own pixels: %ux%u", im->w, im->h);
}
int main(int argc, char **argv) {
    const char *c = argv[1]; (void)argc; V.props.limits.maxImageDimension2D = 16384;
    vka_rs_init();
    int kind = !strcmp(c, "integer") ? 1 : 0, times = !strcmp(c, "often") ? 3 : 1, scaled = 0, frames = 60;
    vka_img *a = tex(1, 37, kind, NVN_TEXTURE_FLAGS_IMAGE), *d = tex(2, 126, 3, 0);
    if (!strcmp(c, "held")) a->holds = 1;
    int mix = !strcmp(c, "mix-once") ? 1 : !strcmp(c, "mix-always") ? frames : 0;   // a 256x256 colour of the game's own over the screen's depth
    if (mix) { d->holds = 1; vka_img *q = tex(3, 37, 0, 0); q->d.width = q->d.height = 256; g_reg[3].t.d = q->d; q->w = q->h = 256; }
    for (int i = 0; i < frames; i++, g_frame++) {
        if (i >= 20 && i < 20 + mix) { CHECK(pass(3, 2) == 0 && !d->rsc && d->w == 1280 && g_map[3].im->w == 256, "the mixed pass is at 1x"); }
        for (int k = 0; k < times; k++) { int r = pass(1, 2); CHECK(r >= 0 && a->rsc == r && d->rsc == r && a->w == d->w, "one scale per pass"); scaled += r; dispatch(1); }
        CHECK(!g_nheld, "a lock kept"); reap();
    }
    if (!strcmp(c, "rule") || mix) { char q[1600]; vka_rs_stats(q, sizeof q, frames); puts(q); }
    if (!strcmp(c, "live")) { setenv_("DM_RES_SCALE", "0.75"); vka_rs_live(); CHECK(pass(1, 2) == 1 && a->w == 960 && d->w == 960, "a live change is followed"); setenv_("DM_RES_SCALE", "1"); vka_rs_live(); CHECK(pass(1, 2) == 0 && a->w == 1280 && d->w == 1280, "and 1x"); }
    char b[1600]; vka_rs_stats(b, sizeof b, frames);
    printf("scaled %d of %d; denied %u; turns %llu; refused %llu; slots %d; depth %u; made %d; line %d\n", scaled, frames * times, g_rs_deny.n, (unsigned long long)vka_rs_st.turn, (unsigned long long)vka_rs_st.turn_full, g_slots,
           d->w, g_made, strstr(b, "turns for a compute shader's write per frame") != NULL);
    return 0;
}
'''


def function(src, name):
    m = re.search(r'^(?:static )?[A-Za-z_][\w ]*[ *]' + name + r'\([^;{]*\) \{.*\n', src, re.M)
    return src[m.start():src.index('\n}\n', m.start()) + 3]


class Engine:
    @classmethod
    def setUpClass(cls):
        cc = shutil.which('clang') or shutil.which('gcc')
        if not cc: raise unittest.SkipTest('no C compiler')
        vk = ROOT / 'dm/gfx' / cls.NAME
        h, draw = ((vk / f).read_text(encoding='utf-8') for f in ('vka.h', 'vka_draw.c'))
        decl = h[h.index('extern uint32_t vka_rs_q;'):h.index('int vka_rp_rs(')]
        forced = 'static int g_rs_forced;\n'
        live = '#ifdef _WIN32\n#define setenv_(k, v) _putenv_s(k, v)\n#else\n#define setenv_(k, v) setenv(k, v, 1)\n#endif\n'
        cls.tmp = tempfile.TemporaryDirectory(); cls.addClassCleanup(cls.tmp.cleanup)
        src, cls.exe = Path(cls.tmp.name) / 't.c', Path(cls.tmp.name) / 't.exe'
        src.write_text(PRELUDE + live + decl + '#include "vka_resscale.inc"\n' + PASS + forced + function(draw, 'vka_rp_rs') + MAIN, encoding='utf-8')
        r = subprocess.run([cc, '-std=gnu11', '-O1', '-g', '-w', '-Werror=implicit-function-declaration', '-fsanitize=address,undefined', '-fno-sanitize-recover=all', '-I', str(vk),
                            '-I', str(ROOT / 'dm/third_party/vulkan-headers/include'), str(src), '-o', str(cls.exe)], capture_output=True, text=True)
        if r.returncode: raise AssertionError(r.stderr)

    def run_case(self, case, turns=True):
        env = {k: v for k, v in os.environ.items() if not k.startswith('DM_')} | {'DM_RES_SCALE': '0.5', 'ASAN_OPTIONS': 'detect_leaks=0'}
        if turns: env['DM_RES_SCALE_IMAGE'] = '1'
        r = subprocess.run([str(self.exe), case], capture_output=True, text=True, env=env)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout

    def test_every_pass_is_scaled_and_every_write_is_at_1x(self):
        out = self.run_case('frames')
        self.assertIn('scaled 60 of 60; denied 0; turns 60; refused 0;', out)
        self.assertIn('depth 640;', out)      # its depth target stays scaled
        self.assertIn('line 1', out)
        self.assertIn('slots 119;', out)      # the pool's slots follow each change after the first scale-up

    def test_without_the_option_nothing_turns(self):
        out = self.run_case('frames', turns=False)
        self.assertIn('turns 0; refused 0; slots 0;', out)
        self.assertIn('depth 1280;', out)

    def test_the_statistics_say_which_rule_keeps_a_target_at_1x(self):
        """FIFA 23, #3470: "0 images scaled", and the lines with the reason among those a report leaves out"""
        out = self.run_case('rule', turns=False)
        self.assertEqual('images kept at 1x by rule: shader image 1); scale-downs' in out, self.NAME == 'vk_android', out)   # (Mali's engine tries such a target and undoes it at the shader's write)
        self.assertNotIn('kept at 1x by rule', self.run_case('rule'))

    def test_the_statistics_say_which_rule_undoes_a_pass(self):
        """FC 27, #3030: 12 of 20 scale-downs are "pass mix", and nothing says which target made them"""
        self.assertIn('; passes undone by a target of rule: square ', self.run_case('mix-once'))
        self.assertNotIn('passes undone', self.run_case('rule'))

    def test_what_cannot_turn_settles_at_1x(self):
        for case in ('integer', 'held', 'often'):
            out = self.run_case(case)
            self.assertIn('depth 1280;', out, case)
            self.assertLess(int(re.search(r'made (\d+)', out).group(1)), 12, case)   # it does not change scale for ever

    def test_a_pass_beside_a_target_of_another_size_does_not_end_the_scale(self):
        out = self.run_case('mix-once')
        self.assertIn('scaled 60 of 60; denied 0;', out); self.assertIn('depth 640;', out)
        out = self.run_case('mix-always')   # every frame: it settles at 1x
        self.assertIn('depth 1280;', out); self.assertIn('denied 1;', out.replace('denied 2;', 'denied 1;'))
        self.assertIn('depth 1280;', self.run_case('mix-once', turns=False))

    def test_a_live_change(self):
        self.run_case('live')

    def test_the_dispatch_turns_before_it_reads_the_scale_of_its_textures(self):
        s = (ROOT / 'dm/gfx' / self.NAME / 'vka_draw.c').read_text(encoding='utf-8'); s = s[s.index('void vka_dispatch('):]
        self.assertIn('if (vka_rs_on() && vka_rs_turns())', s)
        self.assertLess(s.index('vka_tex_rs_turn('), s.index('rs_fetch_fix(sh, d)'))


class Adreno(Engine, unittest.TestCase): NAME = 'vk_android'
class Mali(Engine, unittest.TestCase): NAME = 'vk_android_mali'


class App(unittest.TestCase):
    def test_the_games_that_get_the_switch(self):
        s = (ROOT / 'android/app/src/main/java/dev/nxnative/android/ResScale.java').read_text(encoding='utf-8')
        adreno, mali = (re.search(name + r' = new .*?asList\((.*?)\)\);', s, re.S).group(1) for name in ('UNSCALED', 'UNSCALED_MALI'))
        for tid in ('01001C8016B4E000', '0100DCA0064A6000', '010003F003A34000', '0100187003A36000', '010060700AC50000'): self.assertIn(tid, adreno)
        for tid in ('01005EA01C0FC000', '01007E3006DDA000', '0100F7B002340000', '010044700DEB0000'): self.assertIn(tid, adreno)   # 0 images scaled in every report
        ids = re.findall(r'"([0-9A-F]{16})"', adreno); self.assertEqual(len(ids), len(set(ids)))
        for tid in ids: self.assertTrue((ROOT / 'dm/games' / tid).is_dir(), tid)
        for tid in ('01001C8016B4E000', '0100F7B002340000'): self.assertIn(tid, mali)
        self.assertNotIn('0100DCA0064A6000', mali)

    def test_any_game_with_a_factor_has_the_switch(self):
        d = ROOT / 'android/app/src/main/java/dev/nxnative/android'
        s, heat, preset = ((d / f).read_text(encoding='utf-8') for f in ('ResScale.java', 'HeatMode.java', 'PicturePresetUi.java'))
        self.assertIn('if (!trying(a, id) && !unscaled(id, BuildConfig.NX_FLAVOR) && (quarters(a, id) == ONE || Pack.guestVulkan(id))) return null;', s)
        self.assertIn('return trying(c, id) ? TRYING_NOTE : unscaled(id, BuildConfig.NX_FLAVOR) ? UNSCALED_NOTE : works; }', s)   # said beside the option
        self.assertIn('if (trying(c, id)) env.add("DM_RES_SCALE_IMAGE=1");', s)
        # no step of a factor that changes nothing, and no word that it was taken
        self.assertIn('runFixed = idle(c, id);', s); self.assertIn('ResScale.idle(c, id) ? 0', heat); self.assertIn('!ResScale.idle(c, id)', preset)

    def test_fifa_23_is_not_offered_a_scale_that_does_nothing(self):
        d = ROOT / 'android/app/src/main/java/dev'
        s, panel, up = ((d / f).read_text(encoding='utf-8') for f in ('nxnative/android/ResScale.java', 'nxnative/android/SidePanel.java', 'peanuts/ctl/Up.java'))
        self.assertEqual(re.findall(r'[0-9A-F]{16}', re.search(r' FIXED = new .*?asList\((.*?)\)\);', s, re.S).group(1)), ['01001C8016B4E000'])   # the others keep their choices
        self.assertIn('&& !trying(c, id); }', s)                                     # Try the scale in this game brings them back
        self.assertIn('static int quarters(Context c, String id) { return fixed(c, id) ? ONE : ', s)   # so no DM_RES_SCALE line, whatever Settings says
        self.assertIn('if (fixed(a, id)) return new Ui.Setting(', s)
        self.assertIn('static int lower(int q) { if (runFixed) return 0;', s)        # Heat guard and AutoTune
        self.assertIn('if (ResScale.fixed(act, id)) note(ResScale.UNSCALED_NOTE);', panel)
        self.assertIn('ResScale.fixed(c, titleId)', up)


if __name__ == '__main__': unittest.main()
