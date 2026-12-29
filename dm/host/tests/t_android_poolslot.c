// The pool tables' slots on the Android replay (dm/gfx/vk_android/vka_poolslot.h): a slot is written only when the view it would get is another than it holds, judged by
// the view handle and its image's serial, and a write over a known view counts as a change (a slot rewritten while parts that may read it are on the GPU)
#include "../../gfx/vk_android/vka_poolslot.h"
#include <stdio.h>

static int g_fail;
static uint32_t g_let[8]; static int g_nlet;
static void let(uint32_t b, uint32_t id) { g_let[g_nlet++ & 7] = id << 2 | b; }
#define CHECK(c, ...) do { if (!(c)) { g_fail++; printf("FAIL %s:%d: ", __FILE__, __LINE__); printf(__VA_ARGS__); printf("\n"); } } while (0)

int main(void) {
    vkps t = {0}; const void *old = (const void *)1;
    int a, b; const void *va = &a, *vb = &b;
    CHECK(vkps_put(&t, 5, va, 10, &old) == 1 && old == NULL && t.writes == 1 && t.changes == 0, "a first write: written, no change");
    CHECK(vkps_put(&t, 5, va, 10, &old) == 0 && t.writes == 1, "the same view again: not written");
    CHECK(vkps_put(&t, 5, vb, 10, &old) == 1 && old == va && t.changes == 1, "another view of the same image: written, a change");
    CHECK(vkps_put(&t, 5, vb, 11, &old) == 1 && old == vb && t.changes == 2, "the same handle of a new image (a handle reused after its image went): written");
    CHECK(vkps_put(&t, 5, NULL, 0, &old) == 0 && t.e[5].v == vb, "no view: nothing written, the slot keeps what it holds");
    CHECK(vkps_put(&t, 3000000, va, 1, &old) == 1 && t.n > 3000000 && t.e[5].v == vb && t.e[5].serial == 11, "a high ID: the table grows, earlier slots kept");
    CHECK(vkps_put(&t, 4096, va, 1, NULL) == 1 && vkps_put(&t, 4096, va, 1, NULL) == 0, "without old");
    vkps_free(&t);
    // An image's slots found when it goes (vkps_link, vkps_let): in both tables, not one another image took since, and written again even with the same handle and serial
    vkps tb[3] = {{0}}; uint32_t ia = 0, ib = 0;
    #define PUT(b, id, v, ser, im) (vkps_put(&tb[b], id, v, ser, NULL) + (vkps_link(tb, b, id, im), 0))
    PUT(0, 7, va, 20, &ia); PUT(2, 7, va, 20, &ia); PUT(0, 9, va, 20, &ia); PUT(0, 8, vb, 21, &ib); PUT(0, 9, vb, 21, &ib);
    CHECK(PUT(0, 7, va, 20, &ia) == 0, "linked twice: nothing to write");
    CHECK(vkps_let(tb, &ia, let) == 2 && !ia && g_nlet == 2 && (g_let[0] ^ g_let[1]) == 2 && g_let[0] >> 2 == 7, "the image's two slots, and no other");
    CHECK(tb[0].e[7].full && !tb[0].e[7].v && tb[0].e[9].v == vb, "a slot let go is still full; the other image's stay");
    CHECK(PUT(0, 7, va, 20, &ia) == 1, "the same handle and serial after the image went: written");
    CHECK(vkps_let(tb, &ib, let) == 2 && !ib && vkps_let(tb, &ia, let) == 1 && !ia && vkps_let(tb, &ia, let) == 0, "the rest");
    vkps_free(&tb[0]); vkps_free(&tb[2]);
    if (g_fail) { printf("t_android_poolslot: %d FAILED\n", g_fail); return 1; }
    printf("PASS: pool table slots (vka_poolslot.h): written only when their view changes, changes counted\n");
    return 0;
}
