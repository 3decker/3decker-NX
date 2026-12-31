// 3DECKER-NX: pipelines the driver's compiler crashed on (dm/gfx/vk_android/vka_psocrash.h): what a file of earlier crashes says about a pipeline
#include <stdio.h>
#include <string.h>
#ifdef VKPX_MALI
#include "../../gfx/vk_android_mali/vka_psocrash.h"
#else
#include "../../gfx/vk_android/vka_psocrash.h"
typedef uint64_t vkpx_rec;   // the crashes are their hashes alone
#endif

static int fails;
#define CHECK(c, what) do { if (!(c)) { fails++; printf("FAIL %s:%d: %s\n", __FILE__, __LINE__, what); } } while (0)

int main(void) {
    static uint64_t w[VKPX_HEAD + 4 * VKPX_MAX + 8]; vkpx_rec list[VKPX_MAX];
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
#ifdef VKPX_MALI
    // The vertex shader of a crash (Mali). The file above, hashes alone, was read as before: nothing in it suspects a shader
    static _Atomic uint64_t ok[VKPX_OK]; size_t at = VKPX_HEAD; enum { VS = 0x51, VS2 = 0x52, FULL = 0x53 };
    CHECK(vkpx_load(w, 5, 7, list) == 3 && !list[0].vs && !list[2].vs && !vkpx_vertex(list, 3, 0, 0), "an old file suspects no shader");
    at += vkpx_words(w + at, 0xa1, VS, 0xf1, ok);
    n = vkpx_load(w, at, 7, list); CHECK(n == 1 && list[0].h == 0xa1 && list[0].vs == VS && list[0].fs == 0xf1, "a crash with its shaders");
    CHECK(vkpx_action(list, n, 0xa1, 0) == VKPX_SKIP && !vkpx_vertex(list, n, VS, 0), "one crash: that pipeline alone");
    at += vkpx_words(w + at, 0xa2, VS, 0xf1, ok); n = vkpx_load(w, at, 7, list);
    CHECK(n == 2 && !vkpx_vertex(list, n, VS, 0), "the same two shaders in another state: either may be at fault");
    w[at++] = 0xb1;   // a crash of the old form in between
    at += vkpx_words(w + at, 0xa3, VS, 0xf2, ok); n = vkpx_load(w, at, 7, list);
    CHECK(n == 4 && vkpx_vertex(list, n, VS, 0), "two pixel shaders: the vertex shader is left out");
    CHECK(vkpx_action(list, n, 0xa4, 0) == VKPX_NORMAL && !vkpx_vertex(list, n, VS2, 0) && !vkpx_vertex(list, n, 0, 0), "others are made as before");
    CHECK(vkpx_action(list, n, 0xb1, 0) == VKPX_SKIP, "the old form's pipeline too");
    CHECK(!vkpx_vertex(list, n, VS, 1), "with a try without optimization first: not before two pipelines failed it");
    CHECK(vkpx_load(w, at - 1, 7, list) == 4 && !vkpx_vertex(list, 4, VS, 0), "a crash cut short keeps its hash");
    vkpx_ok_put(ok, FULL); vkpx_ok_put(ok, FULL); vkpx_ok_put(ok, FULL + VKPX_OK);
    CHECK(vkpx_ok_has(ok, FULL) && vkpx_ok_has(ok, FULL + VKPX_OK) && !vkpx_ok_has(ok, FULL + 2 * VKPX_OK) && !vkpx_ok_has(ok, VS), "the shaders made in this run");
    at = VKPX_HEAD; at += vkpx_words(w + at, 0xc1, FULL, 0xf1, ok); at += vkpx_words(w + at, 0xc2, FULL, 0xf2, ok);
    n = vkpx_load(w, at, 7, list); CHECK(n == 2 && !vkpx_vertex(list, n, FULL, 0) && vkpx_action(list, n, 0xc2, 0) == VKPX_SKIP, "a shader that compiled with others is not blamed");
    at = VKPX_HEAD; for (uint64_t i = 0; i <= VKPX_MAX; i++) { uint64_t r[VKPX_REC]; size_t k = vkpx_words(r, 0x1000 + i, VS, i, ok); if (at + k <= sizeof w / sizeof *w) { memcpy(w + at, r, 8 * k); at += k; } }
    CHECK(vkpx_load(w, at, 7, list) == VKPX_MAX && list[VKPX_MAX - 1].fs == VKPX_MAX - 1, "capped, the last one whole");
#endif
    printf("t_android_psocrash: %s\n", fails ? "FAILED" : "all passed");
    return fails != 0;
}
