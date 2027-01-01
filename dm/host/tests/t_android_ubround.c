// 3DECKER-NX: the bound size of a uniform buffer (dm/gfx/vk_android/vka_ubround.h). After igawa6/peanuts-native pull request 2670 (Shape6253), GPL-3.0-or-later
#include <stdio.h>
#include "../../gfx/vk_android/vka_ubround.h"

static int fails;
#define CHECK(c, ...) do { if (!(c)) { fails++; printf("FAIL %s:%d: ", __FILE__, __LINE__); printf(__VA_ARGS__); printf("\n"); } } while (0)

int main(void) {
    CHECK(vka_ub_round(0x40, 65536) == 0x100, "64 bytes: 256 (Crysis Remastered's colour grading reads 128)");
    CHECK(vka_ub_round(0x100, 65536) == 0x100 && vka_ub_round(0x101, 65536) == 0x200 && vka_ub_round(65536, 65536) == 65536, "whole units stay, one byte more takes the next");
    CHECK(vka_ub_round(0, 65536) == 0 && vka_ub_round(65537, 65536) == 65537, "not declared, or above the range: as they are");
    CHECK(vka_ub_round(16300, 16384) == 16384 && vka_ub_round(1000, 1001) == 1001, "never past the device's range");
    CHECK(vka_ub_bound(0x40, 0x100, 0x100, 0) == 0x100 && vka_ub_bound(0x40, 0x100, 1 << 20, 0) == 0x100, "all in one piece: the rounded size");
    CHECK(vka_ub_bound(0x40, 0x100, 0x80, 1) == 0x40, "the piece ends before: the game's size");
    CHECK(vka_ub_bound(0x40, 0x100, 0, 1) == 0x100 && vka_ub_bound(0x40, 0x100, 0, 0) == 0x40, "a copy: only when the CPU can read the rest");
    CHECK(vka_ub_bound(0x100, 0x100, 0x100, 1) == 0x100, "already whole");
    printf("t_android_ubround: %s\n", fails ? "FAIL" : "ok");
    return fails != 0;
}
