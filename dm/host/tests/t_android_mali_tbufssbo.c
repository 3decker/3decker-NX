// 3DECKER-NX: the Mali replay's DM_VK_MALI_TBUF_ATOMIC_SSBO rewrite (dm/gfx/vk_android_mali/vka_spvpatch.c vka_spv_tbuf_atomic_ssbo, from MaliPeanutGPT): a storage texel
// buffer used only through atomics and its size becomes a storage buffer; one that is also written as an image stays. Argument: a file for the rewritten module, for spirv-val
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "../../gfx/vk_android_mali/vka_spvpatch.h"
#include "../../gfx/vk_android_mali/vka_psosync.h"

static int fails;
#define CHECK(c, ...) do { if (!(c)) { fails++; printf("FAIL %s:%d: ", __FILE__, __LINE__); printf(__VA_ARGS__); printf("\n"); } } while (0)
// glslc --target-env=vulkan1.1 -O of a compute shader (the size query made unsigned, as the translator's), buffer { uint i, v, size; } at binding 0:
//   layout(binding = 5, r32ui) uimageBuffer grid; layout(binding = 6, r32ui) uimageBuffer plain;
//   if (i < imageSize(grid)) imageAtomicOr(grid, i, v); imageStore(plain, 0, uvec4(imageAtomicAdd(plain, 1, 1))); size = imageSize(grid)
static const uint32_t CS[297] = {
    0x07230203, 0x00010300, 0x00070000, 0x00000031, 0x00000000, 0x00020011, 0x00000001, 0x00020011, 0x0000002f, 0x00020011, 0x00000032, 0x0006000b,
    0x00000001, 0x4c534c47, 0x6474732e, 0x3035342e, 0x00000000, 0x0003000e, 0x00000000, 0x00000001, 0x0005000f, 0x00000005, 0x00000004, 0x6e69616d,
    0x00000000, 0x00060010, 0x00000004, 0x00000011, 0x00000001, 0x00000001, 0x00000001, 0x00050048, 0x00000007, 0x00000000, 0x00000023, 0x00000000,
    0x00050048, 0x00000007, 0x00000001, 0x00000023, 0x00000004, 0x00050048, 0x00000007, 0x00000002, 0x00000023, 0x00000008, 0x00030047, 0x00000007,
    0x00000002, 0x00040047, 0x00000009, 0x00000022, 0x00000000, 0x00040047, 0x00000009, 0x00000021, 0x00000000, 0x00040047, 0x00000011, 0x00000022,
    0x00000000, 0x00040047, 0x00000011, 0x00000021, 0x00000005, 0x00030047, 0x00000011, 0x00000017, 0x00040047, 0x00000024, 0x00000022, 0x00000000,
    0x00040047, 0x00000024, 0x00000021, 0x00000006, 0x00040047, 0x00000030, 0x0000000b, 0x00000019, 0x00020013, 0x00000002, 0x00030021, 0x00000003,
    0x00000002, 0x00040015, 0x00000006, 0x00000020, 0x00000000, 0x0005001e, 0x00000007, 0x00000006, 0x00000006, 0x00000006, 0x00040020, 0x00000008,
    0x0000000c, 0x00000007, 0x0004003b, 0x00000008, 0x00000009, 0x0000000c, 0x00040015, 0x0000000a, 0x00000020, 0x00000001, 0x0004002b, 0x0000000a,
    0x0000000b, 0x00000000, 0x00040020, 0x0000000c, 0x0000000c, 0x00000006, 0x00090019, 0x0000000f, 0x00000006, 0x00000005, 0x00000000, 0x00000000,
    0x00000000, 0x00000002, 0x00000021, 0x00040020, 0x00000010, 0x00000000, 0x0000000f, 0x0004003b, 0x00000010, 0x00000011, 0x00000000, 0x00020014,
    0x00000015, 0x0004002b, 0x0000000a, 0x0000001c, 0x00000001, 0x0004002b, 0x00000006, 0x0000001f, 0x00000000, 0x00040020, 0x00000020, 0x0000000b,
    0x00000006, 0x0004002b, 0x00000006, 0x00000022, 0x00000001, 0x0004003b, 0x00000010, 0x00000024, 0x00000000, 0x00040017, 0x00000028, 0x00000006,
    0x00000004, 0x0004002b, 0x0000000a, 0x0000002a, 0x00000002, 0x00040017, 0x0000002f, 0x00000006, 0x00000003, 0x0006002c, 0x0000002f, 0x00000030,
    0x00000022, 0x00000022, 0x00000022, 0x00050036, 0x00000002, 0x00000004, 0x00000000, 0x00000003, 0x000200f8, 0x00000005, 0x00050041, 0x0000000c,
    0x0000000d, 0x00000009, 0x0000000b, 0x0004003d, 0x00000006, 0x0000000e, 0x0000000d, 0x0004003d, 0x0000000f, 0x00000012, 0x00000011, 0x00040068,
    0x00000006, 0x00000013, 0x00000012, 0x00040053, 0x00000006, 0x00000014, 0x00000013, 0x000500b0, 0x00000015, 0x00000016, 0x0000000e, 0x00000014,
    0x000300f7, 0x00000018, 0x00000000, 0x000400fa, 0x00000016, 0x00000017, 0x00000018, 0x000200f8, 0x00000017, 0x0004003d, 0x00000006, 0x0000001a,
    0x0000000d, 0x0004007c, 0x0000000a, 0x0000001b, 0x0000001a, 0x00050041, 0x0000000c, 0x0000001d, 0x00000009, 0x0000001c, 0x0004003d, 0x00000006,
    0x0000001e, 0x0000001d, 0x0006003c, 0x00000020, 0x00000021, 0x00000011, 0x0000001b, 0x0000001f, 0x000700f1, 0x00000006, 0x00000023, 0x00000021,
    0x00000022, 0x0000001f, 0x0000001e, 0x000200f9, 0x00000018, 0x000200f8, 0x00000018, 0x0004003d, 0x0000000f, 0x00000025, 0x00000024, 0x0006003c,
    0x00000020, 0x00000026, 0x00000024, 0x0000001c, 0x0000001f, 0x000700ea, 0x00000006, 0x00000027, 0x00000026, 0x00000022, 0x0000001f, 0x00000022,
    0x00070050, 0x00000028, 0x00000029, 0x00000027, 0x00000027, 0x00000027, 0x00000027, 0x00040063, 0x00000025, 0x0000000b, 0x00000029, 0x0004003d,
    0x0000000f, 0x0000002b, 0x00000011, 0x00040068, 0x00000006, 0x0000002c, 0x0000002b, 0x00040053, 0x00000006, 0x0000002d, 0x0000002c, 0x00050041,
    0x0000000c, 0x0000002e, 0x00000009, 0x0000002a, 0x0003003e, 0x0000002e, 0x0000002d, 0x000100fd, 0x00010038
};
enum { GRID = 17, PLAIN = 36, INDEX = 27 };   // ids: the two images, the atomic's element

// How many instructions op name the id at word k
static int uses(const uint32_t *w, size_t n, uint32_t op, uint32_t k, uint32_t id) {
    int c = 0;
    for (size_t i = 5; i < n && w[i] >> 16; i += w[i] >> 16) if ((w[i] & 0xffff) == op && w[i] >> 16 > k && w[i + k] == id) c++;
    return c;
}
int main(int argc, char **argv) {
    enum { N = sizeof CS / 4, TEXEL_PTR = 60, QUERY = 104, ARRAY_LEN = 68, CHAIN = 65, VAR = 59, STORAGE = 12 };
    size_t n = 0; uint64_t m = 0; char err[200] = "";
    CHECK(uses(CS, N, TEXEL_PTR, 3, GRID) == 1 && uses(CS, N, TEXEL_PTR, 3, PLAIN) == 1, "the module as compiled");
    uint32_t *o = vka_spv_tbuf_atomic_ssbo(CS, N, 0, 1ull << 5 | 1ull << 6, &n, &m, err, sizeof err);
    CHECK(o && m == 1ull << 5, "only the buffer used through atomics: mask %#llx %s", (unsigned long long)m, err);
    if (o) {
        CHECK(!uses(o, n, TEXEL_PTR, 3, GRID) && uses(o, n, TEXEL_PTR, 3, PLAIN) == 1, "its texel pointer is gone, the other one's stays");
        CHECK(uses(o, n, CHAIN, 3, GRID) == 1 && uses(o, n, CHAIN, 5, INDEX) == 1, "its element is reached by the same index");
        CHECK(uses(o, n, ARRAY_LEN, 3, GRID) == 2 && uses(o, n, QUERY, 0, 4u << 16 | QUERY) == 0, "both size queries are the array's length");
        CHECK(uses(o, n, VAR, 2, GRID) == 1 && uses(o, n, VAR, 3, STORAGE) == 2, "one variable for it, in the storage buffer class");
        CHECK(o[3] > CS[3], "the bound covers the new ids");
        if (argc > 1) { FILE *h = fopen(argv[1], "wb"); if (h) { fwrite(o, 4, n, h); fclose(h); } }
        free(o);
    }
    o = vka_spv_tbuf_atomic_ssbo(CS, N, 0, 1ull << 6, &n, &m, err, sizeof err);
    CHECK(!o && !m && !err[0], "a buffer also written as an image is left alone");
    o = vka_spv_tbuf_atomic_ssbo(CS, N, 1, 1ull << 5, &n, &m, err, sizeof err);
    CHECK(!o && !m && !err[0], "another set's binding is left alone");
    uint32_t cut[N]; memcpy(cut, CS, sizeof cut);
    o = vka_spv_tbuf_atomic_ssbo(cut, N - 1, 0, 1ull << 5, &n, &m, err, sizeof err); free(o);   // (a cut module: refused or left, never read past its end)
    // One run of one invocation that writes such a buffer is still never skipped (vka_psosync.h)
    dmsh_vk_entry e = {.bind_count = 1, .local = {1, 1, 1}};
    dmsh_vk_bind b = {.kind = DMSH_VK_KIND_IMG, .desc = 5, .flags = DMSH_VK_BF_RW};
    CHECK(vkps_single_buffer_writer(&e, &b, 1, 1, 1, 0), "a storage texel buffer's writer");
    b.desc = 7;
    CHECK(vkps_single_buffer_writer(&e, &b, 1, 1, 1, 0) && !vkps_single_buffer_writer(&e, &b, 2, 1, 1, 0), "the same one through a storage buffer");
    b.desc = 3;
    CHECK(!vkps_single_buffer_writer(&e, &b, 1, 1, 1, 0), "a storage image's writer is not one");
    if (fails) { printf("t_android_mali_tbufssbo: %d FAILED\n", fails); return 1; }
    printf("t_android_mali_tbufssbo: ok\n");
    return 0;
}
