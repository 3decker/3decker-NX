// 3DECKER-NX: which BC textures the Mali engine keeps as ASTC and which copies between two of them stay compressed (vk_android_mali/vka_astcpick.h)
#include <stdio.h>
#include "../../gfx/vk_android_mali/vka_astcpick.h"

int main(void) {
    int fails = 0;
#define CHECK(c) do { if (!(c)) { fails++; printf("FAIL %s:%d: %s\n", __FILE__, __LINE__, #c); } } while (0)
    CHECK(vka_astc_flags_ok(0, 0) && vka_astc_flags_ok(0, 1) && !vka_astc_flags_ok(0, 2));
    CHECK(vka_astc_flags_ok(0x20, 1));                                   // Unreal Engine 4's streamed textures: Demon Slayer, Stray
    CHECK(!vka_astc_flags_ok(0x20, 2) && !vka_astc_flags_ok(0x20, 0));   // a virtual pool, or a pool not known
    for (unsigned f = 1; f <= 0x40; f <<= 1) if (f != 2 && f != 0x20) for (int p = 0; p < 3; p++) CHECK(!vka_astc_flags_ok(f, p) && !vka_astc_flags_ok(f | 0x20, p));
    // copies: source offset, destination offset, length, source level, destination level
    CHECK(vka_astc_copy_axis_ok(0, 0, 256, 256, 256) && vka_astc_copy_axis_ok(4, 8, 4, 64, 64));
    CHECK(vka_astc_copy_axis_ok(0, 0, 2, 2, 2) && vka_astc_copy_axis_ok(0, 0, 1, 1, 1));   // a streamed texture's last mips
    CHECK(vka_astc_copy_axis_ok(0, 0, 4, 2, 2) && vka_astc_copy_axis_ok(0, 0, 4, 1, 1));   // named as a whole block
    CHECK(vka_astc_copy_axis_ok(8, 0, 2, 10, 2));
    CHECK(!vka_astc_copy_axis_ok(0, 0, 2, 2, 8) && !vka_astc_copy_axis_ok(0, 0, 2, 8, 2) && !vka_astc_copy_axis_ok(0, 0, 4, 2, 8));   // part of a block of the other level
    CHECK(!vka_astc_copy_axis_ok(0, 0, 6, 256, 256) && !vka_astc_copy_axis_ok(2, 0, 4, 64, 64) && !vka_astc_copy_axis_ok(0, 1, 4, 64, 64));
    CHECK(!vka_astc_copy_axis_ok(-4, 0, 4, 64, 64) && !vka_astc_copy_axis_ok(0, 0, 0, 64, 64) && !vka_astc_copy_axis_ok(64, 0, 4, 64, 64));
    CHECK(vka_astc_extent(0, 4, 2) == 2 && vka_astc_extent(0, 4, 1) == 1 && vka_astc_extent(0, 64, 64) == 64 && vka_astc_extent(8, 4, 64) == 4 && vka_astc_extent(8, 4, 8) == 0);
    if (fails) { printf("t_android_mali_astcpick: %d FAILED\n", fails); return 1; }
    printf("t_android_mali_astcpick: ok\n");
    return 0;
}
