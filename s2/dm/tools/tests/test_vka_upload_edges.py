"""Two edges of a texture upload (vka_tex.c unmapped_content, vka_dev.c vka_up_cur), from asterwake 857f1636 and f4b02a39: with no memory for the copy of a storage the guest has not
mapped whole, the storage itself is not read; and when an upload batch cannot start again part way, the barrier goes to the command buffer that holds the last copies."""
import subprocess
import tempfile
import unittest
from pathlib import Path
import hostcc

VKA = Path(__file__).resolve().parents[2] / 'gfx/vk_android'


def cut(name, first, end):
    t = (VKA / name).read_text(encoding='utf-8')
    i = t.index(first)
    return t[i:t.index(end, i)]


CODE = r'''
#include <assert.h>
#include <math.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define VRED(...) ((void)0)
typedef struct { uint8_t *mem; unsigned long long serial; struct { uint64_t size; } L; } tex_t;
typedef struct { void *vpool; int gw_seen; } vka_img;
static int holes, no_memory, guest_reads, uploads;
static uint64_t dm_guest_unmapped(uintptr_t a, uint64_t n) { (void)a; (void)n; return holes; }
static void dm_guest_read_mapped(void *d, uintptr_t a, size_t n) { (void)a; memset(d, 0, n); }
static void *allocate(size_t n) { return no_memory ? NULL : malloc(n); }
typedef int VkCommandBuffer; typedef uint64_t VkDeviceSize;
static uint8_t storage[64];
static int over_skip(vka_img *im, const tex_t *t) { (void)im; (void)t; return 0; }
static uint8_t *gw_content(const void *m, size_t n, int *seen) { (void)m; (void)n; (void)seen; return NULL; }
static int upload(vka_img *im, const tex_t *t, VkCommandBuffer cb) { (void)im; (void)cb; uploads++; guest_reads += t->mem == storage; return 1; }
static int g_gw_over;
#define malloc allocate
%s
#undef malloc
// ---- the batch ----
#define NUP 2
static int vka_scr_up, g_ui, no_batch; static struct { VkCommandBuffer cb; } g_ub[NUP] = {{1}, {2}};
static pthread_mutex_t g_smu = PTHREAD_MUTEX_INITIALIZER; static VkDeviceSize g_ubytes;
static VkCommandBuffer vka_rp_cb(void) { return 3; }
static void vka_up_flush(void) { g_ui = -1; g_ubytes = 0; }
static VkCommandBuffer vka_up_begin(void) { if (no_batch) { no_batch = 0; return 0; } vka_scr_up = 1; g_ui = 1; return g_ub[1].cb; }
#define VKA_ENVF(n, d) (d)
#define VKHW_LOAD_BATCH_MB 0
#define vka_load_staging() 0
#define vkhw_upload_mb(a, b, c, d) 1.0
%s
int main(void) {
    tex_t t = {.mem = storage, .serial = 1, .L = {sizeof storage}}; vka_img im = {0};
    assert(upload_fill(&im, &t, 1) && uploads == 1 && guest_reads == 1);    // mapped whole: read in place
    holes = 1; assert(upload_fill(&im, &t, 1) && uploads == 2 && guest_reads == 1);   // not whole: a copy, its holes zeros
    no_memory = 1; assert(!upload_fill(&im, &t, 1)); assert(uploads == 2 && guest_reads == 1);   // no copy: nothing is read
    vka_scr_up = 1; g_ui = 0; g_ubytes = 64 << 20;
    assert(vka_up_point(1) == 2 && vka_up_cur(1) == 2);      // a full batch is sent and the next one starts
    g_ubytes = 64 << 20; no_batch = 1;
    VkCommandBuffer last = vka_up_point(2); assert(last == 3 && !vka_scr_up);   // the next one cannot start: the rest of the copies go to the replay's buffer
    assert(vka_up_cur(1) == last && vka_up_cur(2) == last && g_ui < 0);         // and so does the barrier, even if a batch could start again now
    puts("ok"); return 0;
}
'''


class UploadEdges(unittest.TestCase):
    def test_edges(self):
        tex = cut('vka_tex.c', 'static int unmapped_content(', 'static uint64_t ft_hash(') + cut('vka_tex.c', 'static int upload_fill(', 'void vka_tex_over_end(')
        dev = cut('vka_dev.c', 'static int is_batch(', 'void vka_up_flush(')
        with tempfile.TemporaryDirectory() as d:
            src = Path(d) / 't.c'
            src.write_text(CODE.replace('%s', tex, 1).replace('%s', dev, 1), encoding='utf-8')
            hostcc.run(['cc', '-std=gnu11', '-w', '-o', 't', src], cwd=d, check=True)
            r = subprocess.run([Path(d) / 't'], capture_output=True, text=True)
            self.assertEqual((r.returncode, r.stdout.strip()), (0, 'ok'), r.stderr)


if __name__ == '__main__':
    unittest.main()
