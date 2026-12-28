// 3DECKER-NX: pipelines the driver's compiler crashed on (dm/gfx/vk_android/vka_psocrash.h): what a file of earlier crashes says about a pipeline
#include <stdio.h>
#ifdef VKPX_MALI
#include "../../gfx/vk_android_mali/vka_psocrash.h"
#else
#include "../../gfx/vk_android/vka_psocrash.h"
#endif

static int fails;
#define CHECK(c, what) do { if (!(c)) { fails++; printf("FAIL %s:%d: %s\n", __FILE__, __LINE__, what); } } while (0)

int main(void) {
    static uint64_t w[VKPX_HEAD + VKPX_MAX + 8]; uint64_t list[VKPX_MAX];
    w[0] = VKPX_MAGIC; w[1] = 7; w[2] = 0xa; w[3] = 0xb; w[4] = 0xa;
    CHECK(vkpx_load(w, 0, 7, list) == -1, "an empty file is started");
    CHECK(vkpx_load(w, 1, 7, list) == -1, "half a header is started again");
    CHECK(vkpx_load(w, 5, 8, list) == -1, "another build or driver forgets the crashes");
    CHECK(vkpx_load(w, 2, 7, list) == 0, "a header alone: no crash");
    int n = vkpx_load(w, 5, 7, list);
    CHECK(n == 3, "three crashes");
    CHECK(vkpx_action(list, n, 0xc, 1) == VKPX_NORMAL, "never crashed");
    CHECK(vkpx_action(list, n, 0xb, 1) == VKPX_PLAIN, "crashed once: made without optimization");
    CHECK(vkpx_action(list, n, 0xa, 1) == VKPX_SKIP, "crashed twice: left out");
    CHECK(vkpx_action(list, n, 0xc, 0) == VKPX_NORMAL, "Arm's driver: never crashed, made as before");
    CHECK(vkpx_action(list, n, 0xb, 0) == VKPX_SKIP, "Arm's driver: crashed once, left out");
    CHECK(vkpx_action(list, 0, 0xa, 0) == VKPX_NORMAL && vkpx_action(list, 0, 0xa, 1) == VKPX_NORMAL, "no list");
    w[0]++; CHECK(vkpx_load(w, 5, 7, list) == -1, "a file of another kind"); w[0]--;
    CHECK(vkpx_load(w, sizeof w / sizeof *w, 7, list) == VKPX_MAX, "capped");
    uint32_t a[2] = {1, 2}, b[2] = {2, 1};
    CHECK(vkpx_hash(VKPX_SEED, a, sizeof a) != vkpx_hash(VKPX_SEED, b, sizeof b), "the order counts");
    CHECK(vkpx_hash(vkpx_hash(VKPX_SEED, a, 4), a + 1, 4) == vkpx_hash(VKPX_SEED, a, 8), "in pieces as in one");
    printf("t_android_psocrash: %s\n", fails ? "FAILED" : "all passed");
    return fails != 0;
}
