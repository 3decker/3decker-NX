"""A dispatch record the game records over while the replay is using it (Ocarina of Time, Switch 2, reports 7877, 6724 and 6118). The record's argument address read 0 when the arguments were looked
up and not 0 when they were copied, and the copy went to the driver from a null buffer. The engines' own lines, built for this computer: the record op, the two places that read the address
and the encoder's buffer copy."""
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
ENGINES = ('dm/gfx/vk_android', 'dm/gfx/vk_android_mali', 's2/dm/gfx/vk_android')
HARNESS = r"""
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "vka_recsnap.h"
typedef struct { int id; } *VkBuffer; typedef struct { int id; } *VkCommandBuffer; typedef uint64_t VkDeviceSize;
typedef struct { VkDeviceSize srcOffset, dstOffset, size; } VkBufferCopy;
#define VK_NULL_HANDLE NULL
#define VKAPI_CALL
enum { DMSH_C0_DISPATCH = 0x200, DMSH_C0_DISPATCH_NVN2 = 4, VKDM_COND = 1, VKDM_NOCB, VKDM_RAN, UNP_INDIRECT = 0 };
typedef struct { int32_t x, y, z; uint64_t caller, ind; } p_dispatch;
typedef struct { struct { uint32_t nvn2; } b; void *cprog; } vka_dstate;
static int reds, skips, damaged, copies, null_copies, ran, g_vdm_why, g_vdm; static uint64_t g_vdm_key; static int cb_; static VkCommandBuffer g_cb = (VkCommandBuffer)&cb_;
#define VRED_ONCE(...) (reds++, printf(__VA_ARGS__), printf("\n"))
#define GEO_SKIP(site, ...) do { skips++; return; } while (0)
#define SKIPU(w, a, ...) do { skips++; return; } while (0)
static int buf_ = 7, c0_ = 8, tail_ = 9; static int no_buffer;
static int single_indirect(uint64_t a, uint32_t n, VkBuffer *b, VkDeviceSize *o) { *b = no_buffer ? NULL : (VkBuffer)&buf_; *o = a & 0xff; return 1; }
static int vka_gpu_addr(uint64_t a, uint64_t n, VkBuffer *b, VkDeviceSize *o) { return single_indirect(a, n, b, o); }
// The driver: it reads the buffer's own record, as Turnip does
static void real_copy(VkCommandBuffer cb, VkBuffer s, VkBuffer d, uint32_t n, const VkBufferCopy *r) { copies++; printf("the driver copies from buffer %%d to %%d\n", s->id, d->id); }
static struct { void (*vkCmdCopyBuffer)(VkCommandBuffer, VkBuffer, VkBuffer, uint32_t, const VkBufferCopy *); } vk = {real_copy}, R = {real_copy};
static void vka_disp_settle(VkCommandBuffer cb) {} static void vka_barrier(VkCommandBuffer cb) {}
static void vkdm_op(int *v, int why, uint64_t key, uint64_t caller) {} static void vka_list_damage(const void *p) { damaged++; }
#define nvn_prog_keys_ready(p, m) 0
#define nvn_prog_is_program(p) 0
#define nvn_prog_snap_key(p, i, m) 0
#define prog_key_ready(p, i) 0
#define prog_key(p, i, m) 0
#define prog_t void
static uint64_t vka_shlib_key(const uint8_t *m) { return 0; }
#define vka_mali_ft_rec(...) ((void)0)
#define vka_tex_gw_sync_cpu_to_gpu_src(...) ((void)0)
static p_dispatch list[2], other; static int rewrite;
static void game(void) { if (rewrite) memcpy(&list[0], &other, sizeof other); }   // the game's thread, while the replay waits for the dispatch's pipeline
static void vka_dispatch(vka_dstate *d, const p_dispatch *dp) {
    struct { VkBuffer buf; VkDeviceSize off; } c0 = {(VkBuffer)&c0_, 0xa00};
%(look)s
    game();
%(copy)s
    g_vdm_why = VKDM_RAN; ran++;
}
%(op)s
#define DIRECT(f, cb, s, d, n, r) do { R.f(cb, s, d, n, r); return; } while (0)
%(enc)s
static void zero(void) { reds = skips = damaged = copies = ran = 0; }
int main(int argc, char **argv) {
    vka_dstate d = {.b = {1}};
    // a plain dispatch over which the game records an indirect one
    list[0] = (p_dispatch){4, 4, 1, 1, 0}; other = (p_dispatch){1, 1, 1, 2, 0x422d287100}; rewrite = 1; fflush(stdout);
    int over = vka_dispatch_op(&d, &list[0], 0);
    if (copies || ran != 1 || reds != 1 || !over) { printf("recorded over: copies %%d ran %%d lines %%d\n", copies, ran, reds); return 1; }
    // the other way: the arguments looked up are the ones copied
    zero(); list[0] = other; other = (p_dispatch){4, 4, 1, 1, 0}; vka_dispatch_op(&d, &list[0], 0);
    if (copies != 1 || ran != 1 || reds != 1) { printf("recorded over with a plain one: copies %%d ran %%d lines %%d\n", copies, ran, reds); return 2; }
    // records nobody writes over: no line, as before
    zero(); rewrite = 0; list[0] = (p_dispatch){4, 4, 1, 1, 0}; list[1] = (p_dispatch){1, 1, 1, 2, 0x422d287100}; over = vka_dispatch_op(&d, &list[0], 0) + vka_dispatch_op(&d, &list[1], 0);
    if (over || copies != 1 || ran != 2 || reds || skips || damaged) { printf("good records: copies %%d ran %%d lines %%d skips %%d\n", copies, ran, reds, skips); return 3; }
    // arguments in memory with no buffer: the dispatch is left out
    zero(); no_buffer = 1; vka_dispatch_op(&d, &list[1], 0);
    if (copies || ran || skips != 1) { printf("no buffer: copies %%d ran %%d skips %%d\n", copies, ran, skips); return 4; }
    // the encoder leaves a copy with a null buffer out, whoever asks
    zero(); VkBufferCopy r = {0, 0, 12};
    e_vkCmdCopyBuffer(g_cb, NULL, (VkBuffer)&c0_, 1, &r); e_vkCmdCopyBuffer(g_cb, (VkBuffer)&buf_, NULL, 1, &r); e_vkCmdCopyBuffer(g_cb, (VkBuffer)&buf_, (VkBuffer)&c0_, 1, &r);
    if (copies != 1 || reds != 2) { printf("encoder: copies %%d lines %%d\n", copies, reds); return 5; }
    return 0;
}
"""
GRANTS = r"""
#include <stdio.h>
#include "nvn_grantlog.h"
static nvn_grantlog l;
int main(void) {
    uint64_t seen; if (nvn_grant_find(&l, 0, 0, &seen) || seen) return 1;
    for (int i = 0; i < 3000; i++) nvn_grant_add(&l, 0x1000 * (uint64_t)(i % 100 + 1), 0x1000, i, i / 10, i * 2, i % 100 == 50);
    const nvn_grant *g = nvn_grant_find(&l, 0x1000 * 51 + 8, 0, &seen), *h = nvn_grant_find(&l, 0x1000 * 51 + 8, 1, &seen);
    if (!g || g->ns != 2950 || g->frame != 295 || g->fence != 5900 || !g->lent || !h || h->ns != 2850 || seen != NVN_GRANTS) return 2;
    return nvn_grant_find(&l, 0x1000 * 200, 0, &seen) ? 3 : 0;
}
"""

# vka_list_damage with what it reads, and the full draw records
DAMAGE = r"""
#include <pthread.h>
#include <stdarg.h>
#include <stdio.h>
#include <string.h>
#include "../nvn/nvn_grantlog.h"
typedef struct { uint64_t serial, frame, t_park; int resumed; } qs_sub;
typedef struct { uint64_t t, q, f, x; uint32_t a, b, c, d; const volatile void *w; uint8_t kind; } qt_t;
static qt_t g_qt[512]; static uint32_t g_qtn = 512; static uint64_t g_qti; static pthread_mutex_t g_qtmu = PTHREAD_MUTEX_INITIALIZER;
static struct { qs_sub *cur; } g_qs; static _Atomic uint64_t vka_recording_fence = 58623; nvn_grantlog nvn_grants;
static int events, lines; static char out[16384]; static uint64_t now = 5000000;
static void say(const char *f, ...) { va_list v; va_start(v, f); size_t n = strlen(out); vsnprintf(out + n, sizeof out - n, f, v); strcat(out, "\n"); va_end(v); }
#define VRED(...) (lines++, say(__VA_ARGS__))
#define VLOG(...) (events++, say(__VA_ARGS__))
static uint64_t wns(void) { return now; } static uint64_t vka_done(void) { return 58619; } static uint64_t vka_fence_last(void) { return 58630; } static uint64_t vka_frame(void) { return 901; }
static int vka_qtrace_on(void) { return 1; }
%(fn)s
int main(void) {
    qs_sub s = {5, 900, 0, 1}; g_qs.cur = &s;
    nvn_grant_add(&nvn_grants, 0x1000, 0x1000, 1000000, 898, 58600, 0); nvn_grant_add(&nvn_grants, 0x1000, 0x800, 9000000, 901, 58625, 1);   // (the second after the clock was read)
    for (int i = 0; i < 700; i++) g_qt[g_qti++ %% 512] = (qt_t){.t = (uint64_t)i, .f = (uint64_t)i, .kind = (uint8_t)(i %% 20)};
    vka_list_damage((void *)0x1138); int n = lines, e = events; vka_list_damage((void *)0x1138);
    if (n != 3 || e != 64 || lines != n || events != e || strstr(out, "--") || strstr(out, "qtrace")) { puts(out); return 1; }
    if (!strstr(out, "submission 58623 of queue 5 (made in frame 900, it was parked)") || !strstr(out, "a segment the host lent, went to a command buffer 0.00 ms ago, in frame 901") ||
        !strstr(out, "0x1000-0x2000, the game's memory, went to a command buffer 4.00 ms ago, in frame 898, after submission 58600") || !strstr(out, "submission 699 x") || strstr(out, "submission 635 x")) { puts(out); return 2; }
    return 0;
}
"""
DRAWS = r"""
#include <stdint.h>
#include <string.h>
typedef struct { int32_t prim, first, count, instances, base_instance; uint64_t ind, mdi_cnt; int32_t mdi_i, mdi_n, mdi_stride; } p_draw;
typedef struct { int32_t prim, itype, count, instances, base_vertex, base_instance; uint64_t ibuf, ind, mdi_cnt; int32_t mdi_i, mdi_n, mdi_stride; } p_draw_idx;
%(small)s
%(draw)s
%(idx)s
int main(void) {
    p_draw a = {.prim = 4, .count = 9, .ind = 0x1000}, t; const p_draw *d = draw_rec(&a, 8 + sizeof a, &t);
    p_draw_idx b = {.prim = 4, .count = 7, .ind = 0x2000}, u; const p_draw_idx *e = draw_idx_rec(&b, 8 + sizeof b, &u);
    if (memcmp(d, &a, sizeof a) || memcmp(e, &b, sizeof b)) return 1;
    memset(&a, 0xff, sizeof a); memset(&b, 0xff, sizeof b);   // the game records over them
    return d->ind != 0x1000 || d->count != 9 || e->ind != 0x2000 || e->count != 7 ? 2 : 0;
}
"""


def part(s, a, b):
    i = s.index(a)
    return s[i:s.index(b, i) + len(b)]


def harness(draw, enc):
    return HARNESS % {
        'look': part(draw, '    VkBuffer ib = VK_NULL_HANDLE; VkDeviceSize io = 0;', 'skipped", (unsigned long long)dp->ind);\n').replace('g_vdm_why = VKDM_ARGS;', ''),
        'copy': part(draw, '    if (dp->ind && c0.buf) {', '\n    }\n'), 'op': part(draw, 'int vka_dispatch_op(', '\n}\n'),
        'enc': part(enc, 'static void VKAPI_CALL e_vkCmdCopyBuffer(', ', rg);\n') + '}\n'}


@unittest.skipUnless(shutil.which('cc'), 'no C compiler')
class RecordOnce(unittest.TestCase):
    def run_c(self, text, inc):
        with tempfile.TemporaryDirectory() as t:
            src, exe = Path(t, 'r.c'), str(Path(t, 'r'))
            src.write_text(text, encoding='utf-8', newline='')
            b = subprocess.run(['cc', '-std=gnu11', '-O2', '-w', '-I', str(REPO / inc), '-o', exe, str(src)], capture_output=True, text=True)
            self.assertEqual(b.returncode, 0, b.stderr)
            return subprocess.run([exe], capture_output=True, text=True)

    def test_a_record_written_over_gives_one_answer(self):
        for e in ENGINES:
            with self.subTest(e):
                r = self.run_c(harness((REPO / e / 'vka_draw.c').read_text(encoding='utf-8'), (REPO / e / 'vka_enc.c').read_text(encoding='utf-8')), e)
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_without_the_copy_it_crashes(self):   # the check can fail: the record read in place, as before
        draw = (REPO / ENGINES[2] / 'vka_draw.c').read_text(encoding='utf-8')
        old = re.sub(r'    p_dispatch taken; .*\n', '    const p_dispatch *dp = rec; p_dispatch taken = *rec;\n', draw)
        self.assertNotEqual(old, draw)
        r = self.run_c(harness(old, (REPO / ENGINES[2] / 'vka_enc.c').read_text(encoding='utf-8')), ENGINES[2])
        self.assertLess(r.returncode, 0, r.stdout + r.stderr)

    def test_the_header_is_one_file(self):
        self.assertEqual(len({(REPO / e / 'vka_recsnap.h').read_bytes() for e in ENGINES}), 1)

    def test_the_grant_that_covers_an_address(self):
        r = self.run_c(GRANTS, 's2/dm/gfx/nvn')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_what_the_damage_lines_say(self):
        s = (REPO / 's2/dm/gfx/vk_android/vka_worker.c').read_text(encoding='utf-8')
        r = self.run_c(DAMAGE % {'fn': part(s, 'void vka_list_damage(const void *p) {', '\n}\n')}, 's2/dm/gfx/vk_android')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_a_full_draw_record_is_taken_too(self):
        for t in ('dm', 's2/dm'):
            with self.subTest(t):
                s = (REPO / t / 'gfx/nvn/nvn_obj.h').read_text(encoding='utf-8'); i = s.find('typedef struct { int32_t count; uint32_t first_prim;')
                small = '\n'.join(l for l in s[i:].split('\n')[:2]) if i >= 0 else ''
                r = self.run_c(DRAWS % {'small': small, 'draw': part(s, 'static inline const p_draw *draw_rec(', '}\n' if i < 0 else '\n}\n'),
                                        'idx': part(s, 'static inline const p_draw_idx *draw_idx_rec(', '}\n' if i < 0 else '\n}\n')}, t + '/gfx/vk_android')
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_copies_and_draw_texture_take_their_record(self):
        for e in ENGINES:
            s = (REPO / e / 'vka_exec.c').read_text(encoding='utf-8')
            for bad in ('copy_b2t(a)', 'copy_bt(a,', 'copy_t2t_over(a)', 'draw_tex(a)', 'draw_tex_plain(a)'): self.assertNotIn(bad, s, e)


if __name__ == '__main__':
    unittest.main()
