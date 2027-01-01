// A texture whose offset lies outside its memory pool has no storage (nvn_obj.h nvn_tex_mem, hle_nvn.c nvnTextureInitialize): Unity's pool allocator answers -1 when a request does not
// fit, and Hollow Knight initializes its third swap chain texture there. Its storage was the byte before the pool, which the first upload read
#include <stdio.h>
#include "../../gfx/nvn/nvn_obj.h"

static int fails;
#define CHECK(c, m) do { if (!(c)) { fails++; printf("FAIL %s:%d: %s\n", __FILE__, __LINE__, m); } } while (0)

int main(void) {
    static uint8_t mem[0x3000];
    pool_t p = {.mem = mem + 0x1000, .size = 0x1000};
    CHECK(nvn_tex_mem(&p, 0) == mem + 0x1000 && nvn_tex_mem(&p, 0xfff) == mem + 0x1fff, "inside the pool");
    CHECK(!nvn_tex_mem(&p, -1), "before the pool");
    CHECK(!nvn_tex_mem(&p, 0x1000) && !nvn_tex_mem(&p, 0x1800), "past the pool");
    p.flags = NVN_MEMORY_POOL_FLAGS_VIRTUAL;   // a virtual pool's range is mapped bit by bit: only an offset before it is refused
    CHECK(nvn_tex_mem(&p, 0x1800) == mem + 0x2800 && !nvn_tex_mem(&p, -1), "a virtual pool");
    p.mem = NULL;
    CHECK(!nvn_tex_mem(&p, 0) && !nvn_tex_mem(NULL, 0), "no storage, no pool");
    printf("%s\n", fails ? "t_nvn_texmem: FAILED" : "t_nvn_texmem: ok");
    return fails != 0;
}
