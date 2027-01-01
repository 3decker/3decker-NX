// PEANUTS: bounded draw ranges (dm/gfx/vk_android/vka_draw_range.h).
#include <assert.h>
#include <stdio.h>
#include "../../gfx/vk_android/vka_draw_range.h"

int main(void) {
    // Direct: last index ends at the mapping boundary. One byte short must not turn into a shorter draw.
    assert(vkdi_index_span(6, 2, 3, 0) == 6);
    assert(!vkdi_index_span(5, 2, 3, 0));
    assert(!vkdi_index_span(4096, 4, 0x40000001u, 0));
    assert(vkdi_index_span(UINT64_C(0x100000004), 4, 0x40000001u, 0) == UINT64_C(0x100000004));
    // Indirect: firstIndex and count are read at execution. Bind through the last full index before a hole.
    assert(vkdi_index_span(65541, 4, 0, 1) == 65540);
    assert(vkdi_index_span(9, 2, UINT32_MAX, 1) == 8);
    assert(vkdi_index_span(7, 1, 0, 1) == 7);
    assert(!vkdi_index_span(3, 4, 1, 1));
    // The last indirect record is read as well, but not the stride padding following it.
    assert(vkdi_arg_span(1, 64, 20) == 20);
    assert(vkdi_arg_span(3, 64, 20) == 148);
    assert(vkdi_arg_span(65536, 65537, 16) == UINT64_C(0x10000000f));
    // Host-generated index counts: no read of index 0 on an empty loop; never allocate a wrapped output length.
    assert(!vkdi_expanded_count(1, 3));
    assert(vkdi_expanded_count(1, 9) == 12);
    uint32_t last_quad = (UINT32_MAX / 6) * 4;
    assert(vkdi_expanded_count(1, last_quad + 3) == (UINT32_MAX / 6) * 6);
    assert(!vkdi_expanded_count(1, last_quad + 4));
    assert(!vkdi_expanded_count(2, 0));
    assert(vkdi_expanded_count(2, 4) == 5);
    assert(vkdi_expanded_count(2, UINT32_MAX - 1) == UINT32_MAX);
    assert(!vkdi_expanded_count(2, UINT32_MAX));
    // 3DECKER-NX: an indirect record read before the GPU wrote it. The counts of the players' logs (Fire Emblem Warriors, Atelier Yumia, Nights of Azure 2) draw nothing
    static const uint32_t bad[][2] = {{454696479, 454827292}, {253237015, 236394259}, {437656861, 471012122}, {404034326, 353834775}, {370414612, 387389208},
        {3209842605u, 1}, {4279073535u, 1}, {0x10101010, 0x10101010}, {4, 454827292}, {4, UINT32_MAX}, {VKDI_IND_VERTS + 1, 1}, {1u << 20, 65}};
    for (unsigned i = 0; i < sizeof bad / sizeof *bad; i++) assert(!vkdi_ind_sane(bad[i][0], bad[i][1]));
    // ...and real ones do: a picture on two triangles, 262,144 particles as instances of a quad or as one list, the largest allowed
    static const uint32_t good[][2] = {{4, 1}, {8, 1}, {12, 1}, {4, 262144}, {262144 * 4, 1}, {VKDI_IND_VERTS, 4}, {0, UINT32_MAX >> 8}, {4, 0}};
    for (unsigned i = 0; i < sizeof good / sizeof *good; i++) assert(vkdi_ind_sane(good[i][0], good[i][1]));
    puts("t_android_draw_range: ok");
    return 0;
}
