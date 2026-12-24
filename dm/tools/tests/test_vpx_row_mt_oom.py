"""libvpx's row-MT buffers when an allocation fails (both hosts' vendored copies): what was allocated is given back at once, no count stays set beside a missing buffer (the
next frame wrote through null, nxnative #4296), and the same call goes through afterwards. The two functions are cut out of vp9_decoder.c and built for this computer; the
whole decoder's test is t_movie_vpx.c."""
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
HEAD = r'''
#include <assert.h>
#include <pthread.h>
#include <setjmp.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define CONFIG_MULTITHREAD 1
#define DQCOEFFS_PER_SB_LOG2 12
#define EOBS_PER_SB_LOG2 8
#define PARTITIONS_PER_SB 85
#define VPX_CODEC_ERROR 1
#define VPX_CODEC_MEM_ERROR 2
typedef struct { int dummy[4]; } ThreadData;
typedef struct { int num_sbs, num_jobs; int *eob[3]; int *partition; int32_t *dqcoeff[3]; int8_t *recon_map;
    pthread_mutex_t *recon_sync_mutex; pthread_cond_t *recon_sync_cond; ThreadData *thread_data; } RowMTWorkerData;
typedef struct { struct { int code; } error; } VP9_COMMON;
static jmp_buf out; static int seq, fail_at, live;
static void vpx_internal_error(void *e, int code, const char *m, ...) { (void)e; (void)m; longjmp(out, code); }
#define CHECK_MEM_ERROR(e, l, x) do { (l) = (x); if (!(l)) vpx_internal_error(e, VPX_CODEC_MEM_ERROR, #l); } while (0)
static void *vpx_malloc(size_t n) { if (++seq == fail_at) return NULL; live++; return malloc(n ? n : 1); }
static void *vpx_memalign(size_t a, size_t n) { (void)a; return vpx_malloc(n); }
static void *vpx_calloc(size_t k, size_t n) { void *p = vpx_malloc(k * n); if (p) memset(p, 0, k * n); return p; }
static void vpx_free(void *p) { if (p) { live--; free(p); } }
void vp9_dec_free_row_mt_mem(RowMTWorkerData *w);
'''
MAIN = r'''
static int alloc(RowMTWorkerData *w) { static VP9_COMMON cm; seq = 0; int r = setjmp(out); if (!r) vp9_dec_alloc_row_mt_mem(w, &cm, 6, 2, 3); return r; }
int main(void) {
    RowMTWorkerData w = {0};
    assert(!alloc(&w) && w.num_sbs == 6 && w.num_jobs == 3); int total = seq; assert(total == 11 && live == total);
    vp9_dec_free_row_mt_mem(&w); assert(!live && !w.num_sbs && !w.num_jobs);
    for (int f = 1; f <= total; f++) {
        fail_at = f; assert(alloc(&w) == VPX_CODEC_MEM_ERROR); fail_at = 0;
        assert(!live && !w.num_sbs && !w.num_jobs && !w.recon_map && !w.partition && !w.dqcoeff[0] && !w.eob[0] && !w.recon_sync_mutex);
        assert(!alloc(&w) && w.num_sbs == 6 && w.recon_map && live == total);
        vp9_dec_free_row_mt_mem(&w); vp9_dec_free_row_mt_mem(&w); assert(!live);
    }
    return 0;
}
'''


@unittest.skipUnless(shutil.which('cc'), 'no C compiler')
class RowMtOom(unittest.TestCase):
    def test_each_failed_allocation_is_rolled_back(self):
        for host in ('dm', 's2/dm'):
            with self.subTest(host), tempfile.TemporaryDirectory() as d:
                s = (REPO / host / 'third_party/libvpx/vp9/decoder/vp9_decoder.c').read_text(encoding='utf-8')
                code = ''.join(re.search(r'\nvoid %s\(.*?\n}\n' % f, s, re.S).group(0) for f in ('vp9_dec_alloc_row_mt_mem', 'vp9_dec_free_row_mt_mem'))
                c = Path(d) / 't.c'; c.write_text(HEAD + code + MAIN, encoding='utf-8', newline='')
                subprocess.run(['cc', '-std=gnu11', '-w', '-UNDEBUG', '-o', str(Path(d) / 't'), str(c), '-lpthread'], check=True, capture_output=True, text=True)
                r = subprocess.run([str(Path(d) / 't')], capture_output=True, text=True); self.assertEqual(r.returncode, 0, r.stderr)


if __name__ == '__main__':
    unittest.main()
