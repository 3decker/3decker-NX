// 3DECKER-NX: which views DM_VK_ASTC_UNORM8 asks 8-bit decoding for (vk_android_mali/vka_astcmode.h), by VkFormat number
#include <stdio.h>
#include "../../gfx/vk_android_mali/vka_astcmode.h"

int main(void) {
    int fails = 0, n = 0;
#define CHECK(c) do { if (!(c)) { fails++; printf("FAIL %s:%d: %s\n", __FILE__, __LINE__, #c); } } while (0)
    for (int f = 0; f < 1000; f++) { CHECK(!vka_astc_unorm8(0, f)); n += vka_astc_unorm8(1, f); }
    CHECK(n == 14);                       // the 14 block sizes, linear only
    CHECK(vka_astc_unorm8(1, 157));       // ASTC_4x4_UNORM
    CHECK(!vka_astc_unorm8(1, 158));      // ASTC_4x4_SRGB: 8 bits already
    CHECK(vka_astc_unorm8(1, 183));       // ASTC_12x12_UNORM
    CHECK(!vka_astc_unorm8(1, 184) && !vka_astc_unorm8(1, 156) && !vka_astc_unorm8(1, 37));   // 12x12 sRGB, EAC, R8G8B8A8_UNORM
    if (fails) { printf("t_android_mali_astcmode: %d FAILED\n", fails); return 1; }
    printf("t_android_mali_astcmode: ok\n");
    return 0;
}
