"""DM_VK_IMG_RESIZED (vka_tex.c, Switch 2 engine): after a change of the game's resolution, the images the GPU drew at the old size go, and only those whose content the console
would have lost too. The engine's own code, cut out, with images made by hand."""
from pathlib import Path
import os
import shutil
import subprocess
import tempfile
import unittest

VKA = Path(__file__).resolve().parents[2] / 'gfx/vk_android'
PRELUDE = r'''
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "vka_texlimit.h"
#define VKA_GROW_RED(w, n, s) ((void)0)
#include "vka_treg.h"
static int e_small, e_resized, e_dead, e_super = -1; static uint64_t avail = 8ull << 30;
static int env(const char *k, int d) { return !strcmp(k, "DM_VK_IMG_SMALL_KEEP") ? e_small : !strcmp(k, "DM_VK_IMG_RESIZED") ? e_resized : !strcmp(k, "DM_VK_IMG_DEAD") ? e_dead : !strcmp(k, "DM_VK_IMG_SUPERSEDE") ? e_super : d; }
#define VKA_ENV(k, d) env(k, d)
static char line[1024]; static int lines;
#define VLOG(...) (lines++, snprintf(line, sizeof line, __VA_ARGS__))
enum { VK_FORMAT_R32_SFLOAT = 100, ST_SPARSE = 9, RC_OVERWRITE = 1 };
typedef struct vka_img { int refs, holds, nkids, gpu_owned, is_video, wb_pending, mode, levels, layers, depth, gpu_first, gone, owned, registered; uint64_t serial, last_frame, pfb_frame, wr_frame, last_fence, bytes;
    void *mem, *rs; struct vka_img *par; struct { int width, height, format; } d; struct { int vk; } f; struct { uint64_t size; } L; } vka_img;
typedef struct { vka_img *im; uint64_t last; int gpu; } prune_ent; typedef struct { vka_img *im; } smap_ent;
typedef struct { uint64_t serial; void *pool; } tex_t; typedef struct { tex_t t; uint64_t pgen; } treg_ent;
typedef struct { int klen; } nvn_hmap; static void *nvn_hm_get(const nvn_hmap *m, const void *k) { (void)m; return (void *)k; }
static vka_img *g_live[64], *g_by[64]; static int g_nlive, g_nby, g_ntreg; static treg_ent g_treg[64]; static uint64_t g_ram_total = 16ull << 30, g_img_bytes, g_sup_n, g_sup_b, done = ~0ull;
#define g_ram_avail avail
static struct { uint32_t id; } g_rdp[1]; static uint32_t g_nrdp; static vktl_gone g_sup_gone[VKTL_GONE_N];
static int by_cmp(const void *a, const void *b) { const vka_img *x = *(vka_img *const *)a, *y = *(vka_img *const *)b; return (x->mem > y->mem) - (x->mem < y->mem); }
static void by_sorted(void) { g_nby = g_nlive; memcpy(g_by, g_live, sizeof g_by); qsort(g_by, (size_t)g_nby, sizeof *g_by, by_cmp); }
static uint64_t vka_done(void) { return done; }
static int sup_kept(int w, int h, int f, int add) { (void)w; (void)h; (void)f; (void)add; return 0; }
static int vksm_cache_only(const vka_img *im, int refs) { (void)im; return refs == 1; }
static int vka_sup_diag(void) { return 0; } static void sup_note(vka_img *im, vka_img **w, int nw, int j, int o, uint64_t c) { (void)im; (void)w; (void)nw; (void)j; (void)o; (void)c; }
static int prune_ids_gather(prune_ent *c, int n) { (void)c; (void)n; return 0; } static void redirty_id(int id) { (void)id; }
static void img_evict_(vka_img *im, int ids, int why) { (void)ids; (void)why; im->gone = 1; g_img_bytes -= im->bytes; for (int i = 0; i < g_nlive; i++) if (g_live[i] == im) { g_live[i] = g_live[--g_nlive]; return; } }
static smap_ent *map_get(uint64_t s) { static smap_ent e; e.im = NULL; for (int i = 0; i < g_nlive; i++) if (g_live[i]->serial == s) e.im = g_live[i]; return e.im ? &e : NULL; }
static int nvn_pool_registration_live(const tex_t *t, uint64_t g) { (void)t; (void)g; return 1; }
static int supersede_frames(void) { return vktl_supersede_frames(e_super, 0, g_ram_total, g_ram_avail); }
'''
MAIN = r'''
static int tex_obj_holds(uintptr_t obj, uint64_t serial) { (void)obj; for (int i = 0; i < g_nlive; i++) if (g_live[i]->serial == serial) return g_live[i]->owned; return 0; }
static int pfb_avail(void) { return 1; }
static unsigned resizes; unsigned dm_oe_resizes(void) { return resizes; }
static char heap[1 << 16]; static vka_img I[16]; static int n;
static vka_img *add(int at, int size, uint64_t last) {
    vka_img *im = &I[n]; *im = (vka_img){.refs = 1, .gpu_owned = 1, .levels = 1, .layers = 1, .depth = 1, .gpu_first = 1, .owned = 1, .serial = (uint64_t)++n, .last_frame = last, .wr_frame = last, .mem = heap + at, .bytes = (uint64_t)size, .d = {n, n, 1}};
    im->L.size = (uint64_t)size; g_live[g_nlive++] = im; g_img_bytes += im->bytes; return im;
}
#define T(c) do { if (!(c)) { printf("line %d: %s\n", __LINE__, #c); return 1; } } while (0)
static void frames(uint64_t from, uint64_t to, vka_img *now) { for (uint64_t f = from; f < to; f++) { if (now) now->last_frame = now->wr_frame = f; img_resize_tick(f); img_overwritten_out(f); img_orphans_out(f); } }
// DM_VK_IMG_SMALL_KEEP: eight small images drawn over, RAM short, in a device with room for five of them
static int small_keep(int on) {
    e_small = on; e_super = 1; g_ram_total = 128 * 5 * 1024 + 127; avail = 0;
    for (int i = 0; i < 8; i++) add(i * 1024, 1024, (uint64_t)(900 - 10 * i));
    vka_img *now = add(0, 8192, 1000);
    frames(1000, 1030, now);
    for (int i = 0; i < 8; i++) T(I[i].gone == (on ? i >= 5 : 1));   // the latest used stay; without the switch none does, as before
    T(!now->gone); frames(1030, 1100, now); T(g_nlive == (on ? 6 : 1));
    puts("ok"); return 0;
}
int main(int argc, char **argv) {
    if (argc > 1 && argv[1][0] == 's') return small_keep(argv[1][1] == '1');
    e_resized = argc > 1 && atoi(argv[1]); int change = argc > 2 && atoi(argv[2]); g_tex_own.klen = 8;
    vka_img *over = add(0, 4096, 990), *grace = add(4096, 4096, 1100), *alone = add(16384, 4096, 990), *orphan = add(24576, 4096, 990), *named = add(28672, 4096, 990), *pool = add(4096, 2048, 990),
            *part = add(6144, 8192, 990), *held = add(0, 2048, 990), *busy = add(2048, 1024, 990);
    orphan->owned = 0; named->owned = 0; g_ntreg = 2; g_treg[1].t.serial = named->serial;   // reused texture objects: nothing names the first; the second is still in the pool
    pool->pfb_frame = 1290;      // read through the texture pool well after the change
    part->levels = 2;            // only its first quarter is drawn over
    held->holds = 1; busy->last_fence = 5; done = 4;
    vka_img *now = add(0, 8192, 1000);   // the new size's target, over the old ones' storage
    frames(900, 1000, NULL); if (change) resizes++;
    now->last_frame = now->wr_frame = 1001; frames(1000, 1200, now);
    T(!over->gone && !grace->gone);   // the game may still be changing
    frames(1200, 1599, now); int on = e_resized && change;
    T(over->gone == on && grace->gone == on && orphan->gone == on);
    T(!alone->gone && !named->gone && !part->gone && !held->gone && !busy->gone && !now->gone);   // its content is still there on the console, or something holds it
    T(!pool->gone);
    T(lines == (on ? 1 : 0)); lines = 0;   // the orphan's own line
    frames(1599, 1602, now); T(lines == change);
    if (change) T(strstr(line, on ? "3 images of the size before let go" : "0 images of the size before let go") && strstr(line, on ? "(DM_VK_IMG_RESIZED 1)" : "(DM_VK_IMG_RESIZED 0)"));
    held->holds = 0; done = ~0ull; frames(1602, 1700, now); T(held->gone == on && busy->gone == on);   // once free, within the two minutes
    vka_img *late = add(0, 1024, 990); frames(4700, 5200, now); T(!late->gone);   // past them the usual rules stand alone
    // RAM short: the engine's own rule goes on as before, with the switch or without it
    avail = 1ull << 30; frames(5200, 5230, now); T(late->gone);
    puts("ok"); return 0;
}
'''


def program():
    s = (VKA / 'vka_tex.c').read_text(encoding='utf-8')
    a = s.index('// 3DECKER-NX: DM_VK_IMG_RESIZED=1 (live'); body = s[a:s.index('static VkResult image_create_view(', a)]
    # (the stand-ins of the test are the definitions here)
    return PRELUDE + body.replace('__attribute__((weak)) unsigned dm_oe_resizes(void) { return 0; }', 'unsigned dm_oe_resizes(void);') + MAIN


class ImgResized(unittest.TestCase):
    def test_the_old_size_goes_and_nothing_else(self):
        cc = shutil.which('cc') or shutil.which('gcc')
        if not cc: raise unittest.SkipTest('needs a C compiler')
        with tempfile.TemporaryDirectory() as tmp:
            c, x = Path(tmp) / 't.c', Path(tmp) / 't'
            c.write_text(program(), encoding='utf-8', newline='')
            b = subprocess.run([cc, '-std=gnu11', '-O1', '-g', '-fsanitize=address,undefined', '-fno-sanitize-recover=all', '-I', str(VKA), str(c), '-o', str(x)], capture_output=True, text=True)
            self.assertEqual(b.returncode, 0, b.stderr[:6000])
            for on in '01':
                for change in '01':
                    with self.subTest(switch=on, change=change):
                        r = subprocess.run([str(x), on, change], capture_output=True, text=True, env={**os.environ, 'ASAN_OPTIONS': 'detect_leaks=0'})
                        self.assertEqual((r.returncode, r.stdout.strip()), (0, 'ok'), r.stderr[:3000])

    def test_small_images_drawn_over_stay_up_to_a_bound(self):
        self.assertIn('X(DM_VK_IMG_SMALL_KEEP,      0, live', (VKA / 'vka_switches.h').read_text(encoding='utf-8'))
        cc = shutil.which('cc') or shutil.which('gcc')
        if not cc: raise unittest.SkipTest('needs a C compiler')
        with tempfile.TemporaryDirectory() as tmp:
            c, x = Path(tmp) / 't.c', Path(tmp) / 't'
            c.write_text(program(), encoding='utf-8', newline='')
            subprocess.run([cc, '-std=gnu11', '-O1', '-g', '-fsanitize=address,undefined', '-fno-sanitize-recover=all', '-I', str(VKA), str(c), '-o', str(x)], check=True, capture_output=True)
            for arg in ('s0', 's1'):
                r = subprocess.run([str(x), arg], capture_output=True, text=True, env={**os.environ, 'ASAN_OPTIONS': 'detect_leaks=0'})
                self.assertEqual((r.returncode, r.stdout.strip()), (0, 'ok'), arg + r.stderr[:3000])

    def test_off_by_default_and_wired(self):
        self.assertIn('X(DM_VK_IMG_RESIZED,         0, live', (VKA / 'vka_switches.h').read_text(encoding='utf-8'))
        s = (VKA / 'vka_tex.c').read_text(encoding='utf-8')
        self.assertRegex(s, r'img_resize_tick\(cur_frame\);\s+img_overwritten_out\(cur_frame\);\s+img_orphans_out\(cur_frame\);')
        self.assertIn('atomic_fetch_add(&g_resizes, 1)', (VKA.parents[1] / 'host/hle_oe.c').read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
