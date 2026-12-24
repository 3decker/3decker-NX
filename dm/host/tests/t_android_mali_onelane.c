// 3DECKER-NX: the Mali replay's one-lane subgroup rewrite with DM_VK_ONE_LANE_ZERO (dm/gfx/vk_android_mali/vka_spvpatch.c vka_spv_subgroup_single_zero): a warp sum written
// as a butterfly of shuffles is the lane's own value, not 32 times it. The module is run by a small interpreter of the few instructions it has. Argument: a file for the
// rewritten module, for spirv-val
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "../../gfx/vk_android_mali/vka_spvpatch.h"

static int fails;
#define CHECK(c, ...) do { if (!(c)) { fails++; printf("FAIL %s:%d: ", __FILE__, __LINE__); printf(__VA_ARGS__); printf("\n"); } } while (0)
// glslc --target-env=vulkan1.1 -O of a compute shader over buffer { uint n; float f; uint d; }:
//   v = n; v += subgroupShuffleXor(v, 16u), then 8, 4, 2, 1; f += subgroupShuffle(f, d); f += subgroupShuffleDown(f, 1u); d = subgroupShuffleXor(v, 0u); n = v
static const uint32_t CS_SUM[282] = {
    0x07230203, 0x00010300, 0x000d000a, 0x0000004a, 0x00000000, 0x00020011, 0x00000001, 0x00020011, 0x0000003d, 0x00020011, 0x00000041, 0x00020011,
    0x00000042, 0x0006000b, 0x00000001, 0x4c534c47, 0x6474732e, 0x3035342e, 0x00000000, 0x0003000e, 0x00000000, 0x00000001, 0x0005000f, 0x00000005,
    0x00000004, 0x6e69616d, 0x00000000, 0x00060010, 0x00000004, 0x00000011, 0x00000020, 0x00000001, 0x00000001, 0x00050048, 0x0000000a, 0x00000000,
    0x00000023, 0x00000000, 0x00050048, 0x0000000a, 0x00000001, 0x00000023, 0x00000004, 0x00050048, 0x0000000a, 0x00000002, 0x00000023, 0x00000008,
    0x00030047, 0x0000000a, 0x00000002, 0x00040047, 0x0000000c, 0x00000022, 0x00000000, 0x00040047, 0x0000000c, 0x00000021, 0x00000000, 0x00040047,
    0x00000049, 0x0000000b, 0x00000019, 0x00020013, 0x00000002, 0x00030021, 0x00000003, 0x00000002, 0x00040015, 0x00000006, 0x00000020, 0x00000000,
    0x00030016, 0x00000009, 0x00000020, 0x0005001e, 0x0000000a, 0x00000006, 0x00000009, 0x00000006, 0x00040020, 0x0000000b, 0x0000000c, 0x0000000a,
    0x0004003b, 0x0000000b, 0x0000000c, 0x0000000c, 0x00040015, 0x0000000d, 0x00000020, 0x00000001, 0x0004002b, 0x0000000d, 0x0000000e, 0x00000000,
    0x00040020, 0x0000000f, 0x0000000c, 0x00000006, 0x0004002b, 0x0000000d, 0x00000014, 0x00000001, 0x00040020, 0x00000015, 0x0000000c, 0x00000009,
    0x0004002b, 0x00000006, 0x00000019, 0x00000010, 0x0004002b, 0x00000006, 0x0000001a, 0x00000003, 0x0004002b, 0x00000006, 0x0000001f, 0x00000008,
    0x0004002b, 0x00000006, 0x00000024, 0x00000004, 0x0004002b, 0x00000006, 0x00000029, 0x00000002, 0x0004002b, 0x00000006, 0x0000002e, 0x00000001,
    0x0004002b, 0x0000000d, 0x00000033, 0x00000002, 0x0004002b, 0x00000006, 0x0000003f, 0x00000000, 0x00040017, 0x00000047, 0x00000006, 0x00000003,
    0x0004002b, 0x00000006, 0x00000048, 0x00000020, 0x0006002c, 0x00000047, 0x00000049, 0x00000048, 0x0000002e, 0x0000002e, 0x00050036, 0x00000002,
    0x00000004, 0x00000000, 0x00000003, 0x000200f8, 0x00000005, 0x00050041, 0x0000000f, 0x00000010, 0x0000000c, 0x0000000e, 0x0004003d, 0x00000006,
    0x00000011, 0x00000010, 0x00050041, 0x00000015, 0x00000016, 0x0000000c, 0x00000014, 0x0004003d, 0x00000009, 0x00000017, 0x00000016, 0x0006015a,
    0x00000006, 0x0000001b, 0x0000001a, 0x00000011, 0x00000019, 0x00050080, 0x00000006, 0x0000001d, 0x00000011, 0x0000001b, 0x0006015a, 0x00000006,
    0x00000020, 0x0000001a, 0x0000001d, 0x0000001f, 0x00050080, 0x00000006, 0x00000022, 0x0000001d, 0x00000020, 0x0006015a, 0x00000006, 0x00000025,
    0x0000001a, 0x00000022, 0x00000024, 0x00050080, 0x00000006, 0x00000027, 0x00000022, 0x00000025, 0x0006015a, 0x00000006, 0x0000002a, 0x0000001a,
    0x00000027, 0x00000029, 0x00050080, 0x00000006, 0x0000002c, 0x00000027, 0x0000002a, 0x0006015a, 0x00000006, 0x0000002f, 0x0000001a, 0x0000002c,
    0x0000002e, 0x00050080, 0x00000006, 0x00000031, 0x0000002c, 0x0000002f, 0x00050041, 0x0000000f, 0x00000034, 0x0000000c, 0x00000033, 0x0004003d,
    0x00000006, 0x00000035, 0x00000034, 0x00060159, 0x00000009, 0x00000036, 0x0000001a, 0x00000017, 0x00000035, 0x00050081, 0x00000009, 0x00000038,
    0x00000017, 0x00000036, 0x0006015c, 0x00000009, 0x0000003a, 0x0000001a, 0x00000038, 0x0000002e, 0x00050081, 0x00000009, 0x0000003c, 0x00000038,
    0x0000003a, 0x0006015a, 0x00000006, 0x00000040, 0x0000001a, 0x00000031, 0x0000003f, 0x0003003e, 0x00000010, 0x00000031, 0x0003003e, 0x00000016,
    0x0000003c, 0x0003003e, 0x00000034, 0x00000040, 0x000100fd, 0x00010038
};

// Runs the module over mem (n, f, d): 32-bit scalars only. 0 when it meets an instruction it does not know
static int run(const uint32_t *w, size_t nw, uint32_t mem[3]) {
    static uint32_t val[4096]; memset(val, 0, sizeof val); int in_fn = 0;
#define F(x) ({ float f_; uint32_t u_ = (x); memcpy(&f_, &u_, 4); f_; })
    if (w[3] > 4096) return 0;
    for (size_t i = 5; i < nw; i += w[i] >> 16) {
        const uint32_t *p = w + i; uint32_t op = *p & 0xffff;
        if (op == 43) val[p[2]] = p[3];                       // OpConstant
        else if (op == 46) val[p[2]] = 0;                     // OpConstantNull
        else if (op == 54) in_fn = 1;                         // OpFunction
        else if (!in_fn || op == 248 || op == 253 || op == 56) continue;
        else if (op == 65) val[p[2]] = val[p[4]];             // OpAccessChain: the member
        else if (op == 61) val[p[2]] = mem[val[p[3]] % 3];    // OpLoad
        else if (op == 62) mem[val[p[1]] % 3] = val[p[2]];    // OpStore
        else if (op == 128) val[p[2]] = val[p[3]] + val[p[4]];
        else if (op == 129) { float f = F(val[p[3]]) + F(val[p[4]]); memcpy(&val[p[2]], &f, 4); }
        else if (op == 170) val[p[2]] = val[p[3]] == val[p[4]];
        else if (op == 169) val[p[2]] = val[p[3]] ? val[p[4]] : val[p[5]];
        else if (op == 83) val[p[2]] = val[p[3]];
        else { printf("instruction %u\n", op); return 0; }
    }
    return 1;
}
int main(int argc, char **argv) {
    enum { N = sizeof CS_SUM / 4 }; size_t n = 0; int ch = 0, z = 0; char err[256] = ""; float three = 3, f;
    uint32_t *o = vka_spv_subgroup_single(CS_SUM, N, &n, &ch, err, sizeof err);
    CHECK(o && ch, "the plain rewrite: %s", err);
    if (o) { uint32_t m[3] = {7, 0, 0}; memcpy(&m[1], &three, 4); CHECK(run(o, n, m) && m[0] == 7 * 32, "plain: the sum is 32 times the lane's value (%u)", m[0]); free(o); }
    n = 0; ch = 0; o = vka_spv_subgroup_single_zero(CS_SUM, N, &n, &ch, &z, err, sizeof err);
    CHECK(o && ch && z == 8, "the rewrite with 0 from other lanes: %d shuffles, %s", z, err);
    if (o) {
        for (uint32_t d = 0; d < 2; d++) {
            uint32_t m[3] = {7, 0, d}; memcpy(&m[1], &three, 4); int ok = run(o, n, m); memcpy(&f, &m[1], 4);
            CHECK(ok && m[0] == 7 && m[2] == 7, "zero: the sum is the lane's value (%u), its own lane still reads it (%u)", m[0], m[2]);
            CHECK(f == (d ? 3.f : 6.f), "zero: an index known only at run time, %u: %f", d, f);
        }
        if (argc > 1) { FILE *h = fopen(argv[1], "wb"); if (h) { fwrite(o, 4, n, h); fclose(h); } }
        free(o);
    }
    if (fails) { printf("t_android_mali_onelane: %d FAILED\n", fails); return 1; }
    printf("t_android_mali_onelane: ok\n");
    return 0;
}
