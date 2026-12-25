// 3DECKER-NX: compute shaders the driver's compiler crashed on (dm/gfx/vk_android/vka_cscrash.h): what is made, how, and that none is left out for good
#include <stdio.h>
#ifdef VKCC_MALI
#include "../../gfx/vk_android_mali/vka_cscrash.h"
#else
#include "../../gfx/vk_android/vka_cscrash.h"
#endif

static int fails;
#define CHECK(c, what) do { if (!(c)) { fails++; printf("FAIL %s:%d: %s\n", __FILE__, __LINE__, what); } } while (0)
static vkcc_rec L[VKCC_MAX + 8]; static int n;
static void add(uint64_t h, uint64_t k) { if (n < VKCC_MAX) { L[n].h = h; L[n].kind = k; n++; } }
// One start of a game that always needs shader h, on a driver that crashes on it (bad) or not: what was done with it
static enum vkcc_act start(uint64_t h, int bad) {
    int l, r; enum vkcc_act a = vkcc_action(L, n, h, &l, &r);
    if (vkcc_any_skip(L, n)) add(0, VKCC_START);
    if (a == VKCC_SKIP) return a;
    if (bad) add(h, a == VKCC_PLAIN ? VKCC_CRASH_PLAIN : VKCC_CRASH);
    else if (r) add(h, VKCC_WORKED);
    return a;
}
static int skips(uint64_t h, int bad) { int k = 0; while (k < 1000 && start(h, bad) == VKCC_SKIP) k++; return k; }   // ends with the start that tried it

int main(void) {
    int l, r;
    CHECK(vkcc_action(L, 0, 0xa, &l, &r) == VKCC_NORMAL && !l && !r && !vkcc_any_skip(L, 0), "no crash: made as before");
    // A shader the driver always crashes on
    CHECK(start(0xa, 1) == VKCC_NORMAL, "the first start crashes");
    CHECK(vkcc_action(L, n, 0xb, &l, &r) == VKCC_NORMAL, "another shader is made as before");
    CHECK(!vkcc_any_skip(L, n), "nothing left out after one crash");
    CHECK(start(0xa, 1) == VKCC_PLAIN, "the second start makes it without optimization");
    CHECK(vkcc_action(L, n, 0xa, &l, &r) == VKCC_SKIP && l == 10, "then it is left out for ten starts");
    CHECK(vkcc_action(L, n, 0xb, &l, &r) == VKCC_NORMAL, "still only that one");
    CHECK(skips(0xa, 1) == 10, "tried again after ten");
    CHECK(skips(0xa, 1) == 20 && skips(0xa, 1) == 40 && skips(0xa, 1) == 80 && skips(0xa, 1) == 80, "20, 40, 80 and never longer");
    CHECK(n < VKCC_MAX, "the file has room for that");
    // One that works again
    CHECK(skips(0xa, 0) == 80, "the last one served");
    CHECK(L[n - 1].kind == VKCC_WORKED && start(0xa, 0) == VKCC_PLAIN && !vkcc_any_skip(L, n), "worked: no longer left out");
    CHECK(start(0xa, 1) == VKCC_PLAIN && skips(0xa, 0) == 10, "a later crash starts at ten again");
    // Without optimization it works: never left out
    n = 0; start(0xc, 1); for (int i = 0; i < 50; i++) CHECK(start(0xc, 0) == VKCC_PLAIN, "made without optimization from then on");
    CHECK(n == 1, "and nothing more is written");
    // Two shaders
    n = 0; add(1, VKCC_CRASH_PLAIN); add(2, VKCC_CRASH_PLAIN); start(1, 0);
    CHECK(n == 3 && vkcc_action(L, n, 2, &l, &r) == VKCC_SKIP && l == 9, "one start counts once for both");
    // The file
    static uint64_t w[VKCC_HEAD + 2 * VKCC_MAX + 2]; vkcc_rec q[VKCC_MAX];
    w[0] = VKCC_MAGIC; w[1] = 7; w[2] = 0xa; w[3] = VKCC_CRASH; w[4] = 0xb; w[5] = VKCC_CRASH_PLAIN;
    CHECK(vkcc_load(w, 0, 7, q) == -1 && vkcc_load(w, 1, 7, q) == -1, "an empty file or half a header");
    CHECK(vkcc_load(w, 6, 8, q) == -1, "another build, driver or library forgets everything");
    CHECK(vkcc_load(w, 6, 7, q) == 2 && q[0].h == 0xa && q[1].kind == VKCC_CRASH_PLAIN, "two records");
    CHECK(vkcc_load(w, 5, 7, q) == 1, "half a record is left");
    CHECK(vkcc_load(w, VKCC_HEAD + 2 * VKCC_MAX, 7, q) == VKCC_MAX && vkcc_load(w, VKCC_HEAD + 2 * VKCC_MAX + 2, 7, q) == -1, "a file too long is started again");
    w[0]++; CHECK(vkcc_load(w, 6, 7, q) == -1, "a file of another kind");
    printf("t_android_cscrash: %s\n", fails ? "FAILED" : "all passed");
    return fails != 0;
}
