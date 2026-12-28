// The replay's parallel deswizzle (vka_tex.c): a batch of parts, each a run of block rows of one level and layer, that the vk-upload helper threads and the calling thread take in
// turn (DM_VK_UPLOAD_MT). up_parallel returns once every part is done and no thread can claim another of that batch, so what the parts point at (the guest storage, the scratch
// memory, the part list) needs to outlive only the call. The includer defines VKA_ENV and vka_fp_host (vka.h). Header only: dm/host/tests/t_android_upparts.c tests it
#ifndef VKA_UPPARTS_H
#define VKA_UPPARTS_H
#include "../tex/nvn_deswizzle.h"
#include <pthread.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdlib.h>

typedef struct { const nvn_texdesc *d; const uint8_t *src; uint8_t *dst; size_t pitch; uint32_t lv, ly, y0, y1; _Atomic int *bad;   // bad: its piece's flag
                 int (*dec)(int, const uint8_t *, uint8_t *, uint32_t, uint32_t); int fmt; uint32_t w, h; } up_part;   // 3DECKER-NX: dec: a band of a BCn decode instead (up_bc_bands)
// The cursor holds the batch size in its high word and the next index in its low word.
// Claim both together: a delayed worker can see the same index in a smaller batch where that index is out of bounds.
// Publishing the cursor makes the parts visible to a successful claim. If the same cursor recurs in a later batch,
// the claim acquires that batch's parts. The owner can replace them only after the worker publishes its completion.
static struct {
    pthread_mutex_t mu;
    pthread_cond_t cv, done_cv;
    up_part *parts;
    _Atomic uint64_t cursor;
    _Atomic uint32_t done;
    _Atomic int fail;
    uint64_t gen;
    int nth;
} UP = {PTHREAD_MUTEX_INITIALIZER, PTHREAD_COND_INITIALIZER, PTHREAD_COND_INITIALIZER};
static pthread_mutex_t g_up_one = PTHREAD_MUTEX_INITIALIZER;   // one parallel upload at a time (another thread's upload runs on its own thread)
static void up_run(void) {   // take parts until none is left
    for (;;) {
        uint64_t cursor = atomic_load(&UP.cursor);
        uint32_t part_index = (uint32_t)cursor;
        uint32_t part_count = (uint32_t)(cursor >> 32);
        if (part_index >= part_count) return;
        if (!atomic_compare_exchange_weak(&UP.cursor, &cursor, cursor + 1)) continue;
        up_part *q = &UP.parts[part_index];
        if (q->dec ? q->dec(q->fmt, q->src, q->dst, q->w, q->h) : nvn_deswizzle_rows(q->d, q->lv, q->ly, q->src, q->dst, q->pitch, q->y0, q->y1)) { atomic_store(&UP.fail, 1); atomic_store(q->bad, 1); }
        if (atomic_fetch_add(&UP.done, 1) + 1 == part_count) {
            pthread_mutex_lock(&UP.mu);
            pthread_cond_broadcast(&UP.done_cv);
            pthread_mutex_unlock(&UP.mu);
        }
    }
}
static void *up_main(void *a) {
    (void)a; pthread_setname_np(pthread_self(), "vk-upload"); vka_fp_host("vk-upload");
    uint64_t seen = 0;
    for (;;) {
        pthread_mutex_lock(&UP.mu); while (UP.gen == seen) pthread_cond_wait(&UP.cv, &UP.mu); seen = UP.gen; pthread_mutex_unlock(&UP.mu);
        up_run();
    }
    return NULL;
}
// 1 = done in parallel (fail: a piece could not be deswizzled); 0 = not here (the caller does it piece by piece)
static int up_parallel(up_part *p, uint32_t n, int *fail) {
    int want = VKA_ENV("DM_VK_UPLOAD_MT", 3); if (want <= 0 || n < 2) return 0;
    if (want > 6) want = 6;
    if (pthread_mutex_trylock(&g_up_one)) return 0;
    while (UP.nth < want) { pthread_t th; if (pthread_create(&th, NULL, up_main, NULL)) break; pthread_detach(th); UP.nth++; }
    if (!UP.nth) { pthread_mutex_unlock(&g_up_one); return 0; }
    pthread_mutex_lock(&UP.mu);
    atomic_store(&UP.fail, 0);
    atomic_store(&UP.done, 0);
    UP.parts = p;
    atomic_store(&UP.cursor, (uint64_t)n << 32);
    UP.gen++;
    pthread_cond_broadcast(&UP.cv);
    pthread_mutex_unlock(&UP.mu);
    up_run();   // this thread takes parts too
    pthread_mutex_lock(&UP.mu);
    while (atomic_load(&UP.done) < n) pthread_cond_wait(&UP.done_cv, &UP.mu);
    atomic_store(&UP.cursor, 0);
    pthread_mutex_unlock(&UP.mu);
    *fail = atomic_load(&UP.fail);
    pthread_mutex_unlock(&g_up_one);
    return 1;
}
// Block rows [y0, y1) of level lv, layer ly in parallel, in parts of at least 64 KB cut at whole GOBs (8 rows; y0 starts a band). dst0: where row 0 would go. 1 = done (*fail: a
// part could not be deswizzled); 0 = not here (one part, no helpers, another thread's batch running): the caller does it on its own thread
static int up_rows_parallel(const nvn_texdesc *d, uint32_t lv, uint32_t ly, const uint8_t *src, uint8_t *dst0, size_t pitch, uint32_t y0, uint32_t y1, int *fail) {
    if (y1 <= y0 || !pitch) return 0;
    uint32_t per = (uint32_t)((65536 + pitch - 1) / pitch); per = (per + 7) & ~7u;
    uint32_t n = (y1 - y0 + per - 1) / per; if (n < 2) return 0;
    up_part *p = malloc(n * sizeof *p); if (!p) return 0;
    _Atomic int bad = 0;
    for (uint32_t i = 0; i < n; i++) p[i] = (up_part){d, src, dst0, pitch, lv, ly, y0 + i * per, i + 1 < n ? y0 + (i + 1) * per : y1, &bad};
    int r = up_parallel(p, n, fail);
    free(p);
    return r;
}
// 3DECKER-NX: DM_VK_MALI_BC_BANDS (vka_tex.c), the idea and the smallest size from MaliPeanutGPT-G720 (MIT): one slice of a BCn image decoded on the CPU in up to 16 bands of
// whole block rows, by the same threads. bpb: bytes a block, bpp: bytes a decoded pixel; both images tightly packed. A band's blocks and pixels are its own, so the bytes are
// the serial decode's. 1 = done (*fail: a band could not be decoded); 0 = not here (small, no helpers, another batch running): the caller decodes on its own thread
enum { UP_BC_BANDS = 16, UP_BC_MIN_PX = 524288 };
static int up_bc_bands(int (*dec)(int, const uint8_t *, uint8_t *, uint32_t, uint32_t), int fmt, uint32_t bpb, uint32_t bpp, const uint8_t *src, uint8_t *dst, uint32_t w, uint32_t h, int *fail) {
    if (!bpb || !bpp || (uint64_t)w * h < UP_BC_MIN_PX) return 0;
    uint32_t gh = (h + 3) / 4, per = (gh + UP_BC_BANDS - 1) / UP_BC_BANDS, n = 0;
    size_t sr = (size_t)((w + 3) / 4) * bpb, dr = (size_t)w * bpp * 4;
    up_part p[UP_BC_BANDS]; _Atomic int bad = 0;
    for (uint32_t y = 0; y < gh; y += per, n++)
        p[n] = (up_part){.src = src + sr * y, .dst = dst + dr * y, .bad = &bad, .dec = dec, .fmt = fmt, .w = w, .h = y + per < gh ? per * 4 : h - y * 4};
    return up_parallel(p, n, fail);
}
#endif
