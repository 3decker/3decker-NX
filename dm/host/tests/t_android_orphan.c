// 3DECKER-NX: the CPU maps a driver leaves behind after vkFreeMemory (vka_orphan.h, vka_mem.c orphan_probe / orphan_drop): which answers of /proc/self/maps make the host
// unmap one. Text only, so it runs on any host; the driver's own behaviour is read by the probe on the phone
#include "../../gfx/vk_android/vka_orphan.h"
#include <stdio.h>
static int fails;
#define CHECK(c) do { if (!(c)) { fails++; printf("FAILED line %d: %s\n", __LINE__, #c); } } while (0)
int main(void) {
    const uint64_t p = 0x7a10000000, n = 1u << 20;
    const char *a = "7a10000000-7a10100000 rw-s 1c3e000 00:15 1187                           /dev/kgsl-3d0";
    const char *other = "7a10000000-7a10100000 rw-s 2b71000 00:15 1187                           /dev/kgsl-3d0";
    CHECK(vkor_exact(a, p, n));
    CHECK(vkor_exact("7a10000000-7a10100000 rw-s 1c3e000 00:15 1187 /dev/kgsl-3d0\n", p, n));
    CHECK(vkor_left(a, a, p, n));                    // the Adreno 840's system driver
    CHECK(!vkor_left("", "", p, n));                 // unmapped by vkUnmapMemory (Turnip)
    CHECK(!vkor_left(a, "", p, n));                  // kept, then taken down by vkFreeMemory
    CHECK(!vkor_left("", a, p, n));
    CHECK(!vkor_left(a, other, p, n));               // taken down, and the address given to another allocation
    const char *big = "7a10000000-7a12000000 rw-s 1c3e000 00:15 1187 /dev/kgsl-3d0", *in = "7a0ff00000-7a10100000 rw-s 1c3e000 00:15 1187 /dev/kgsl-3d0";
    CHECK(!vkor_left(big, big, p, n));               // part of a larger map, at its start and at its end
    CHECK(!vkor_left(in, in, p, n));
    const char *anon = "7a10000000-7a10100000 rw-p 00000000 00:00 0 [anon:scudo:primary]", *bare = "7a10000000-7a10100000 rw-p 00000000 00:00 0";
    CHECK(!vkor_exact(anon, p, n));                  // the address now somebody else's
    CHECK(!vkor_exact(bare, p, n));
    CHECK(!vkor_exact("not a line", p, n));
    int due = 0; for (uint64_t k = 0; k < 4096; k++) due += vkor_check_due(k, 4096, vkor_sizes[VKOR_ROUNDS - 1]);
    CHECK(vkor_sizes[VKOR_ROUNDS - 1] == 5u << 20);   // where vka_mem.c's proven starts
    CHECK(vkor_check_due(0, 1, 1) && vkor_check_due(7, 1, 1) && !vkor_check_due(8, 1, 1) && due == 8 + 15);
    CHECK(vkor_check_due(9, (5u << 20) + 4096, 5u << 20) && !vkor_check_due(9, 5u << 20, 5u << 20));   // larger than any size proven: looked at first
    printf(fails ? "t_android_orphan: %d FAILED\n" : "t_android_orphan: OK\n", fails);
    return fails != 0;
}
