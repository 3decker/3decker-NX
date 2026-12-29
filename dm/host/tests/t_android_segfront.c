// The recording thread's last segments (dm/gfx/vk_android/vka_segfront.h): over random tables of segments that change, every answer is the whole lookup's, and a changed table is never answered for
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "../../gfx/vk_android/vka_segfront.h"   // (the Mali engine includes the same file)
static int fails;
#define CHECK(c, ...) do { if (!(c)) { fails++; if (fails < 10) { printf("FAIL %s:%d: ", __FILE__, __LINE__); printf(__VA_ARGS__); printf("\n"); } } } while (0)
static uint32_t rs = 2463534242u; static uint32_t rnd(void) { rs ^= rs << 13; rs ^= rs >> 17; rs ^= rs << 5; return rs; }
static vksg_seg T[12]; static int nt;
static void table(void) {   // segments in address order, some touching, some apart, one at the address space's end
    nt = 1 + rnd() % 12; uint64_t a = rnd() % 4096;
    for (int i = 0; i < nt; i++) { a += rnd() % 3 ? 0 : 1 + rnd() % 5000; uint64_t n = 1 + rnd() % 9000; T[i] = (vksg_seg){a, a + n, 0x1000 + rnd() % 64, rnd() % 3 ? 0 : rnd() % 4096}; a += n; }
}
static const vksg_seg *whole(uint64_t a) { for (int i = 0; i < nt; i++) if (a >= T[i].lo && a < T[i].hi) return &T[i]; return NULL; }
int main(void) {
    vksg_front f; memset(&f, 0, sizeof f); uint64_t gen = 1, hits = 0, asks = 0;
    for (int r = 0; r < 3000; r++) {
        table(); gen++;
        for (int k = 0; k < 400; k++) {
            uint64_t a = rnd() % 60000, len = rnd() % 8 ? 1 + rnd() % 4096 : UINT64_MAX, b = 7, o = 7;
            const vksg_seg *s = whole(a); uint64_t want = s ? (s->hi - a < len ? s->hi - a : len) : 0, got = vksg_run(&f, gen, a, len, &b, &o);
            asks++;
            if (got) { hits++; CHECK(s && got == want && b == s->buf && o == a - s->lo + s->boff, "address %llu length %llu: %llu, the whole lookup says %llu", (unsigned long long)a, (unsigned long long)len, (unsigned long long)got, (unsigned long long)want); }
            else if (s) { vksg_put(&f, gen, *s); CHECK(vksg_run(&f, gen, a, len, &b, &o) == want, "a kept segment answers"); }
        }
    }
    CHECK(hits > asks / 5, "the front answers (%llu of %llu)", (unsigned long long)hits, (unsigned long long)asks);
    // A table that changed: nothing kept before answers
    vksg_put(&f, 5, (vksg_seg){100, 200, 1, 0}); uint64_t b, o;
    CHECK(vksg_run(&f, 5, 150, 10, &b, &o) == 10 && vksg_run(&f, 6, 150, 10, &b, &o) == 0, "another generation is not answered for");
    vksg_put(&f, 6, (vksg_seg){300, 400, 2, 0}); CHECK(!vksg_run(&f, 6, 150, 10, &b, &o) && vksg_run(&f, 6, 399, 10, &b, &o) == 1, "and its segments are forgotten");
    if (fails) { printf("t_android_segfront: %d failed\n", fails); return 1; }
    printf("t_android_segfront: ok\n"); return 0;
}
