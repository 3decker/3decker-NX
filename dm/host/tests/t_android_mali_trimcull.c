// The Mali replay's vka_spv_trim_cull: the per-vertex block of the selftest's vertex shader, given the translator's 8 clip distances and 1 cull distance, loses the cull member and
// nothing else, and keeps it when an instruction reaches it. After Peanuts Native 693a04ab40's t_android_spvpatch.c (GPL-3.0-or-later)
#include "../../gfx/vk_android_mali/vka_spvpatch.h"
#include "../../gfx/vk_android_mali/vka_selftest_spv.h"
#include <stdio.h>
#include <string.h>
static int g_fail;
#define CHECK(c, s) do { int ok_ = (c); printf("%s %s\n", ok_ ? "ok  " : "FAIL", s); g_fail += !ok_; } while (0)
int main(void) {
    enum { N = sizeof SPV_TRI_VERT / 4 };
    uint32_t w[N + 8], used[N + 14], id = SPV_TRI_VERT[3];
    size_t n = N, at = 5, fn = 5;
    while (at < n && SPV_TRI_VERT[at] != 0x6001e) at += SPV_TRI_VERT[at] >> 16;   // OpTypeStruct, four members
    CHECK(at < n, "the test shader has a per-vertex block");
    if (at >= n) return 1;
    const uint32_t array[] = {0x4002b, 13, id, 8, 0x4001c, id + 1, 6, id};   // %13 = uint, %6 = float: a constant 8 and float[8]
    memcpy(w, SPV_TRI_VERT, at * 4); memcpy(w + at, array, sizeof array); memcpy(w + at + 8, SPV_TRI_VERT + at, (n - at) * 4);
    w[3] += 2; w[at + 8 + 4] = id + 1;
    while (fn < n + 8 && (w[fn] & 0xffff) != 248) fn += w[fn] >> 16;
    fn += 2;
    const uint32_t access[] = {0x60041, 69, id + 2, 55, 73, 22};   // &gl_CullDistance[0]: %55 the output block, %73 the constant 3
    memcpy(used, w, fn * 4); memcpy(used + fn, access, sizeof access); memcpy(used + fn + 6, w + fn, (n + 8 - fn) * 4); used[3]++;
    CHECK(vka_spv_trim_cull(used, n + 14) == n + 14, "a cull distance in use stays");
    size_t nw = vka_spv_trim_cull(w, n + 8);
    CHECK(nw == n + 2 && w[at + 8 - 5] == 0x5001e && w[at + 8 - 5 + 4] == id + 1, "the unused one goes with its decoration, the clip distances stay");
    CHECK(vka_spv_trim_cull(w, nw) == nw, "a trimmed module is left alone");
    uint32_t tri[N]; memcpy(tri, SPV_TRI_VERT, sizeof tri);
    CHECK(vka_spv_trim_cull(tri, n) == n && !memcmp(tri, SPV_TRI_VERT, sizeof tri), "a block of another shape is left alone");
    return g_fail != 0;
}
