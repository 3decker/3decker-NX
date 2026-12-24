// 3DECKER-NX: the dispatches that are never skipped while their pipeline is made (dm/gfx/vk_android/vka_cskeep.h)
#include <stdio.h>
#include "../../gfx/vk_android/vka_cskeep.h"

static int fails;
#define CHECK(c, ...) do { if (!(c)) { fails++; printf("FAIL %s:%d: ", __FILE__, __LINE__); printf(__VA_ARGS__); printf("\n"); } } while (0)

int main(void) {
    dmsh_vk_entry e = {0}; dmsh_vk_bind b[2] = {0};
    e.local[0] = e.local[1] = e.local[2] = 1; e.bind_count = 2;
    b[0].kind = DMSH_VK_KIND_CBUF; b[1].kind = DMSH_VK_KIND_SBUF; b[1].flags = DMSH_VK_BF_RW;
    CHECK(vkck_single_writer(&e, b, 1, 1, 1, 0), "one invocation that writes a buffer");
    CHECK(!vkck_single_writer(&e, b, 2, 1, 1, 0) && !vkck_single_writer(&e, b, 1, 1, 0, 0), "other group counts");
    CHECK(!vkck_single_writer(&e, b, 1, 1, 1, 0x1000), "an indirect dispatch");
    e.local[0] = 8; CHECK(!vkck_single_writer(&e, b, 1, 1, 1, 0), "a larger group"); e.local[0] = 1;
    b[1].flags = 0; CHECK(!vkck_single_writer(&e, b, 1, 1, 1, 0), "a buffer it only reads"); b[1].flags = DMSH_VK_BF_RW;
    b[1].kind = DMSH_VK_KIND_SBUF_UBO; CHECK(vkck_single_writer(&e, b, 1, 1, 1, 0), "a buffer whose address is in a uniform");
    b[1].kind = DMSH_VK_KIND_IMG; b[1].desc = 5; CHECK(vkck_single_writer(&e, b, 1, 1, 1, 0), "a storage texel buffer");
    b[1].desc = 3; CHECK(!vkck_single_writer(&e, b, 1, 1, 1, 0), "a storage image");
    printf("t_android_cskeep: %s\n", fails ? "FAILED" : "ok");
    return fails != 0;
}
