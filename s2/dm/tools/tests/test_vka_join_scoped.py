"""DM_VK_BIND_SLOTS and DM_VK_JOIN_SCOPED (vka_tex.c): with any setting, each draw's textures get the same view and sampler as with none, whatever is let go, made again or registered again between two
draws; the slots work in a process started with DM_VK_BIND_SLOTS alone; and what each setting saves is counted, not timed (the time is the phone's to tell)."""
import re
import subprocess
import tempfile
import unittest
from pathlib import Path
import hostcc  # the POSIX calls a Windows C library lacks

DM = Path(__file__).resolve().parents[2]
VK = DM / 'gfx/vk_android'
TEX = (VK / 'vka_tex.c').read_text(encoding='utf-8')
DRAW = (VK / 'vka_draw.c').read_text(encoding='utf-8')


def cut(text, first, end):
    a = text.index(first)
    return text[a:text.index(end, a)]


HEAD = r'''
#include <assert.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
typedef uint64_t VkImage, VkImageView, VkSampler; typedef void *VkCommandBuffer; typedef int VkFormat;
#define VK_NULL_HANDLE 0
#define VK_FORMAT_UNDEFINED 0
typedef struct vka_img { VkImage img; uint64_t serial, last_frame, last_fence; uint32_t smap_n; int refs, dead, rc_reason, rc_repeat; void *pool; struct { int kind; } f; } vka_img;
#define VKA_SMAP_IM vka_img
#include "vka_smap.h"
static struct { int replay_hot, descriptor_join; } V;
static int e_slots, e_memo, e_scoped, e_join_scoped;
static int env(const char *k, int d) {
    return !strcmp(k, "DM_VK_BIND_SLOTS") ? e_slots : !strcmp(k, "DM_VK_IMG_SAMP_MEMO") ? e_memo : !strcmp(k, "DM_VK_JOIN_SCOPED") ? e_join_scoped : d;
}
#define VKA_ENV(k, d) env(k, d)
enum { TEX_IDS = 1 << 20, SAMP_IDS = 64, VKA_SLOTS = 32, IDS = 48, SERIALS = 4096, IMAGES = 1 << 20 };
static vksm_epochs g_map_epochs; static vksm g_smap = {.epochs = g_map_epochs};
static _Atomic uint32_t g_tgen, tver[IDS], sver[SAMP_IDS], *g_tver = tver, *g_sver = sver;
static int g_scoped = 1; static _Atomic uint64_t g_memo_flush, g_memo_miss; static pthread_mutex_t g_tmu = PTHREAD_MUTEX_INITIALIZER;
static uint64_t frame_ = 1, fence_ = 1, lookups;
static uint64_t vka_frame(void) { return frame_; }
static uint64_t vka_rp_fence(void) { return fence_; }
static VkImage target;   // the open pass's
static int g_nfb;
static int in_fb_image(VkImage i) { return g_nfb && i == target; }
static int in_fb(const vka_img *im) { return im && in_fb_image(im->img); }
static int vka_grid_enabled; static void grid_bound(vka_img *im) { (void)im; }
static void img_used(vka_img *im) { assert(!im->dead); if (im->last_fence < fence_) im->last_fence = fence_; }
static void gpu_read(vka_img *im, uint64_t f, uint64_t n) { (void)f; (void)n; assert(!im->dead); }
static uint64_t id_serial[IDS]; static VkImage next_img = 1;
static void unref_locked(vka_img *im) { if (!--im->refs) im->dead = 1; }   // (kept, so that a touch is seen)
static int rc_on(void) { return 0; }
static int redirty_ids(vka_img *im) { (void)im; return 0; }
static int park_drop_locked(vka_img *im) { (void)im; return 0; }
static void memo_flush(void) { atomic_fetch_add(&g_tgen, 1); atomic_fetch_add(&g_memo_flush, 1); }
static int vka_tex_id_is_buffer(int id) { return id == 7; }
static int vka_tex_id_class_rec(int id) { return id % 3; }
static VkSampler samp(int id, VkFormat f) { return id * 1000000ull + sver[id] * 100ull + (unsigned)f; }
static VkSampler vka_samp_view_rec(int id, const VkFormat *f, int n) { assert(n == 1); return samp(id, *f); }
static VkSampler vka_samp_id_rec(int id) { return samp(id, 0); }
static VkSampler vka_samp_default(void) { return 99; }
static vka_img *serial_image(uint64_t s) {   // the serial's image, made at its first use: a new one after it was let go
    smap_ent *e = vksm_get(&g_smap, s);
    if (e && e->im) return e->im;
    vka_img *im = calloc(1, sizeof *im); im->img = next_img++; im->serial = s; im->refs = 1; im->pool = (void *)(uintptr_t)(1 + s % 3); assert(vksm_put(&g_smap, s, im)); return im;
}
// The full path: what the binding must get
static VkImageView id_view(int id, VkCommandBuffer cb, uint8_t dim, int storage, vka_img **out, VkFormat want, VkFormat *actual, vksm_stamp *stamp) {
    (void)cb; (void)storage; (void)want; lookups++;
    vka_img *im = serial_image(id_serial[id]); if (out) *out = im; if (actual) *actual = 1 + id % 5;
    if (stamp) *stamp = vksm_stamp_of(g_map_epochs, id_serial[id]);
    return im->img * 16 + dim;
}
'''

MAIN = r'''
typedef struct { uint64_t hash, flushes, lookups, hits, draws; } result;
static void mix(uint64_t *h, uint64_t v) { *h = (*h ^ v) * 0x100000001b3ull; }
static uint32_t rnd; static unsigned r_(void) { rnd = rnd * 1664525u + 1013904223u; return rnd >> 8; }
static result run(int slots, int memo, int join_scoped_on, int scoped) {
    e_slots = slots; e_memo = memo; e_join_scoped = join_scoped_on; g_scoped = scoped; rnd = 4242;
    JOIN_AT_START
    memset(g_vm, 0, sizeof g_vm); memset(g_slots, 0, sizeof g_slots); atomic_store(&g_memo_flush, 0); lookups = 0; next_img = 1; g_nfb = 0; frame_ = fence_ = 1; g_slot_hit = g_slot_miss = 0;
    memo_flush(); atomic_store(&g_memo_flush, 0);
    free(g_smap.e); g_smap = (vksm){.epochs = g_map_epochs};
    for (int i = 1; i < IDS; i++) id_serial[i] = 1 + r_() % SERIALS;
    for (int i = 0; i < IDS; i++) atomic_store(&tver[i], 1);
    for (int i = 0; i < SAMP_IDS; i++) atomic_store(&sver[i], 1);
    int tid[VKA_SLOTS] = {0}, sid[VKA_SLOTS] = {0}; uint8_t dim[VKA_SLOTS] = {0}; result o = {.hash = 14695981039346656037ull};
    for (int d = 0; d < 60000; d++) {
        for (int i = 0; i < 8; i++) if (!d || !(r_() % 6)) { tid[i] = 1 + r_() % (IDS - 1); sid[i] = r_() % 5; dim[i] = r_() % 3; }   // most bindings are the draw before's
        switch (r_() % 60) {
        case 0: case 1: case 2: { vka_img *im = serial_image(id_serial[1 + r_() % (IDS - 1)]); pthread_mutex_lock(&g_tmu); img_evict_(im, 0, 0); pthread_mutex_unlock(&g_tmu); break; }   // an image let go
        case 3: { int id = 1 + r_() % (IDS - 1); id_serial[id] = 1 + r_() % SERIALS; atomic_fetch_add(&tver[id], 1); break; }   // registered again
        case 4: atomic_fetch_add(&sver[r_() % 5], 1); break;
        case 5: { uint64_t s = id_serial[1 + r_() % (IDS - 1)]; vka_img *im = serial_image(s); pthread_mutex_lock(&g_tmu); map_del(s); unref_locked(im); pthread_mutex_unlock(&g_tmu); break; }   // the game threw it away
        case 6: { void *pool = (void *)(uintptr_t)(1 + r_() % 3); pthread_mutex_lock(&g_tmu); if (V.descriptor_join && !join_scoped()) memo_flush(); vksm_release_pool(&g_smap, pool, unref_locked);
                  if (!g_scoped) memo_flush(); pthread_mutex_unlock(&g_tmu); break; }   // a memory pool went
        case 7: case 8: target = serial_image(id_serial[1 + r_() % (IDS - 1)])->img; g_nfb = 1; break;
        case 9: case 10: g_nfb = 0; break;
        case 11: case 12: fence_++; break;
        case 13: frame_++; fence_++; break;
        case 14: { vka_img *im = serial_image(id_serial[1 + r_() % (IDS - 1)]), *im2 = serial_image(id_serial[1 + r_() % (IDS - 1)]); (void)im2;   // two serials share one image
                   uint64_t s = 1 + r_() % SERIALS; if (!vksm_get(&g_smap, s)) { assert(vksm_put(&g_smap, s, im)); im->refs++; } break; }
        }
        uint64_t fr = 0, fe = UINT64_MAX;
        for (int i = 0; i < 8; i++) {   // as vka_draw.c stage_write_descriptors
            int id = tid[i], filter = i & 1; VkImageView v = 0; VkSampler s = 0; VkFormat f = 0;
            if (id == 7) continue;
            int ready = vka_slot_ready(i, id, dim[i]);
            assert(!ready || !in_fb(serial_image(id_serial[id])));
            assert(vka_slot_class(i, id, dim[i]) == vka_tex_id_class_rec(id));
            if (!(V.descriptor_join && vka_slot_img_samp(i, id, sid[i], dim[i], filter, &fr, &fe, &v, &s))) {
                v = id_view_rec(id, NULL, dim[i], 0, filter ? &f : NULL);
                s = !sid[i] ? vka_samp_default() : filter ? vka_samp_view_rec(sid[i], &f, 1) : vka_samp_id_rec(sid[i]);
            }
            smap_ent *e = vksm_get(&g_smap, id_serial[id]);
            assert(e && e->im && !e->im->dead && v == e->im->img * 16 + dim[i]);   // the view of the image its serial has now
            assert(e->im->last_frame == frame_ && e->im->last_fence >= fence_);   // and the image counts as used by this draw
            assert(s == (!sid[i] ? 99 : samp(sid[i], filter ? 1 + id % 5 : 0)));
            mix(&o.hash, v); mix(&o.hash, s);
        }
        o.draws++;
    }
    o.flushes = atomic_load(&g_memo_flush); o.lookups = lookups; o.hits = g_slot_hit;
    return o;
}
int main(void) {
    for (int hot = 0; hot < 2; hot++) {
        V.replay_hot = hot;
        result off = run(0, 0, 0, 1), memo = run(0, 1, 0, 1), slots = run(1, 0, 0, 1), near_ = run(1, 0, 1, 1), whole = run(1, 0, 1, 0);
        assert(!off.hits && memo.hash == off.hash && slots.hash == off.hash && near_.hash == off.hash && whole.hash == off.hash);
        assert(slots.hits > 0);                      // DM_VK_BIND_SLOTS alone is enough
        assert(slots.flushes > 1000 && !near_.flushes && whole.flushes >= slots.flushes);
        assert(near_.lookups < slots.lookups && near_.lookups <= off.lookups);
        for (int i = 0; i < 4; i++) { result r = i == 0 ? off : i == 1 ? memo : i == 2 ? slots : near_;
            printf("%s: %.2f full lookups a draw, %.0f %% of the bindings kept, all expired %llu times\n", i == 0 ? "off" : i == 1 ? "IMG_SAMP_MEMO" : i == 2 ? "BIND_SLOTS" : "BIND_SLOTS+JOIN_SCOPED",
                   (double)r.lookups / (double)r.draws, 100.0 * (double)r.hits / (8.0 * (double)r.draws), (unsigned long long)r.flushes); }
    }
    return 0;
}
'''


def harness():
    dev = (VK / 'vka_dev.c').read_text(encoding='utf-8')
    join = re.search(r'V\.descriptor_join = [^;]*;', dev).group(0)   # the engine's own line
    code = HEAD
    code += cut(TEX, 'static int join_scoped(void)', '\n') + '\n'
    code += cut(TEX, 'static void map_del(uint64_t s)', '\n') + '\n'
    code += cut(TEX, 'static void img_evict_(vka_img *im, int ids, int reason)', 'static void img_evict_locked(')
    code += cut(TEX, 'typedef struct { int id; uint8_t dim, bucket;', 'int vka_tex_id_in_pass_rec(')
    code += cut(TEX, 'static VkImageView id_view_rec(', 'VkImageView vka_tex_id_view_rec(')
    code += cut(TEX, '// Only registered low IDs have versions.', 'void vka_slot_stats(')
    return code + MAIN.replace('JOIN_AT_START', join)


class JoinScoped(unittest.TestCase):
    def build(self, code, tmp):
        c = Path(tmp) / 't.c'; c.write_text(code, encoding='utf-8'); exe = Path(tmp) / 't.exe'
        r = hostcc.run(['cc', '-std=gnu11', '-O1', '-I', str(VK), str(c), '-o', str(exe)], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        return subprocess.run([str(exe)], capture_output=True, text=True, timeout=300)

    def test_same_descriptors_with_every_setting(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = self.build(harness(), tmp)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            if __name__ == '__main__': print(r.stdout)

    def test_a_missing_expiry_is_noticed(self):
        """An entry taken out of the map without its epoch: the test must fail, or it proves nothing"""
        code = harness().replace('#include "vka_smap.h"', (VK / 'vka_smap.h').read_text(encoding='utf-8').replace(
            'if (m->epochs) atomic_fetch_add_explicit(&m->epochs[vksm_epoch_bucket(e->serial)], 1, memory_order_release);', ''))
        self.assertNotIn('m->epochs[vksm_epoch_bucket(e->serial)], 1', code)
        with tempfile.TemporaryDirectory() as tmp:
            self.assertNotEqual(self.build(code, tmp).returncode, 0)


class RecordingParts(unittest.TestCase):
    def test_draw_parts(self):
        """DM_VK_PACE_PARTS' numbers: each phase over the timed draws of the window, and the cores they were recorded on"""
        code = '#include <assert.h>\n#include <stdint.h>\n#include <stdio.h>\n#include <string.h>\nstatic uint64_t g_pq[4], g_pq_n, g_pq_core[16]; static double tick_us(void) { return 0.5; }\n'
        code += cut(DRAW, 'int vka_draw_parts(char *b, size_t n) {', 'static int vegetation_cut_p(')
        code += r'''
int main(void) {
    char b[500]; assert(!vka_draw_parts(b, sizeof b) && !b[0]);
    g_pq[0] = 40; g_pq[1] = 20; g_pq[2] = 60; g_pq[3] = 100; g_pq_n = 20; g_pq_core[7] = 15; g_pq_core[4] = 5;
    assert(vka_draw_parts(b, sizeof b));
    assert(!strcmp(b, "images first used 1.00, what ends the open pass 0.50, pass 1.50, texture classes 2.50 us (the timed draws, on core 4 25 %, 7 75 %)"));
    g_pq[2] = 70; g_pq_n = 30; g_pq_core[7] = 25; assert(vka_draw_parts(b, sizeof b));
    assert(!strcmp(b, "images first used 0.00, what ends the open pass 0.00, pass 0.50, texture classes 0.00 us (the timed draws, on core 7 100 %)"));
    for (size_t n = 0; n < 140; n++) { char s[160]; memset(s, 1, sizeof s); g_pq_n++; vka_draw_parts(s, n); assert(s[n] == 1); }
    return 0;
}
'''
        with tempfile.TemporaryDirectory() as tmp:
            r = JoinScoped.build(self, code, tmp); self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


if __name__ == '__main__':
    unittest.main()
