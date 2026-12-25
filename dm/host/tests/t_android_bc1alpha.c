// 3DECKER-NX: vka_bc1alpha.h: RGB_DXT1 as RGBA_DXT1 only when asked, and no other format touched
#include <stdio.h>
#ifdef MALI
#include "../../gfx/vk_android_mali/vka_bc1alpha.h"
#else
#include "../../gfx/vk_android/vka_bc1alpha.h"
#endif
static int fails;
#define CHECK(c, m) do { if (!(c)) { printf("FAILED line %d: %s\n", __LINE__, m); fails++; } } while (0)
int main(void) {
    for (int f = 0; f < 256; f++) CHECK(bc1a_fmt(f, 0) == f, "a format changed with the switch off");
    CHECK(bc1a_fmt(0x41, 1) == 0x42, "RGB_DXT1 did not become RGBA_DXT1");
    CHECK(bc1a_fmt(0x45, 1) == 0x46, "RGB_DXT1_SRGB did not become RGBA_DXT1_SRGB");
    for (int f = 0; f < 256; f++) if (f != 0x41 && f != 0x45) CHECK(bc1a_fmt(f, 1) == f, "another format changed with the switch on");
    CHECK(!bc1a_on(), "on without DM_VK_BC1_ALPHA");
    printf("%s: %s\n", __FILE__, fails ? "FAILED" : "ok");
    return fails != 0;
}
