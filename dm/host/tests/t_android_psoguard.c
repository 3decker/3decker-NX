// PEANUTS: the preparing step guard (vka_psoguard.h)
// The preparing step's guard (dm/gfx/vk_android/vka_psoguard.h): programs a killed run was in, and the MemAvailable floor
#include <stdio.h>
#include "../../gfx/vk_android/vka_psoguard.h"

static int fails;
#define CHECK(c, ...) do { if (!(c)) { fails++; printf("FAIL %s:%d: ", __FILE__, __LINE__); printf(__VA_ARGS__); printf("\n"); } } while (0)

int main(void) {
    uint64_t list[VKPG_SKIP_MAX]; size_t n = 0, added = 9; vkpg_inflight f; memset(&f, 0, sizeof f);
    // a clean file (magic, every slot clear) leaves nothing out
    f.magic = VKPG_MAGIC;
    n = vkpg_absorb(&f, list, n, &added); CHECK(n == 0 && added == 0, "clean file: %zu/%zu", n, added);
    // a killed run: two threads were inside programs
    f.slot[0] = 0x5641; f.slot[3] = 0xabc;
    n = vkpg_absorb(&f, list, n, &added); CHECK(n == 2 && added == 2, "two in flight: %zu/%zu", n, added);
    CHECK(vkpg_has(list, n, 0x5641) && vkpg_has(list, n, 0xabc) && !vkpg_has(list, n, 1), "membership");
    // the same program again (killed twice in it) is not added twice
    n = vkpg_absorb(&f, list, n, &added); CHECK(n == 2 && added == 0, "no duplicates: %zu/%zu", n, added);
    // a file of another kind (or short, zeroed) holds nothing
    f.magic = 0; n = vkpg_absorb(&f, list, 0, &added); CHECK(n == 0 && added == 0, "wrong magic ignored");
    n = vkpg_absorb(NULL, list, 0, &added); CHECK(n == 0 && added == 0, "no file");
    // the list is capped
    size_t m = 0; f.magic = VKPG_MAGIC;
    for (uint64_t k = 1; k < 100; k++) { for (int i = 0; i < VKPG_SLOTS; i++) f.slot[i] = k * 100 + i; m = vkpg_absorb(&f, list, m, &added); }
    CHECK(m == VKPG_SKIP_MAX, "capped at %d, got %zu", VKPG_SKIP_MAX, m);
    CHECK(!vkpg_prep_full(9999, 1, 0) && vkpg_prep_full(10000, 1, 0), "default follows the RAM cutoff");
    CHECK(!vkpg_prep_full(11535, 1, 1), "draw-only avoids speculative builds even with enough RAM");
    CHECK(vkpg_prep_full(8192, 2, 1), "explicit full preparation overrides both limits");
    CHECK(vkpg_list_dropped(0, 1, 12878), "a cache with the whole list, now left out: started empty");
    CHECK(!vkpg_list_dropped(0, 1, 0), "a cache of learned programs only is kept");
    CHECK(!vkpg_list_dropped(1, 1, 12878), "the whole list forced: its cache is kept");
    CHECK(!vkpg_list_dropped(1, 0, 12878) && !vkpg_list_dropped(0, 0, 12878), "every game without the option keeps its cache");
    // the floor: stops under it; no check at 0; unknown MemAvailable never stops
    CHECK(vkpg_warm_memory(1023, 2048, 1, 0) == VKPG_WARM_STOP, "even the first worker stops below the single-worker floor");
    CHECK(vkpg_warm_memory(1024, 2048, 1, 0) == VKPG_WARM_RUN && vkpg_warm_memory(1024, 2048, 0, 0) == VKPG_WARM_WAIT, "one worker remains at half");
    CHECK(vkpg_warm_memory(2047, 2048, 0, 1) == VKPG_WARM_STOP && vkpg_warm_memory(2047, 2048, 1, 1) == VKPG_WARM_STOP, "learned-only workers never wait");
    CHECK(vkpg_warm_memory(2048, 2048, 0, 0) == VKPG_WARM_RUN, "parallel at the full threshold");
    CHECK(vkpg_warm_memory(0, 2048, 0, 0) == VKPG_WARM_RUN && vkpg_warm_memory(512, 0, 1, 0) == VKPG_WARM_RUN, "unknown or disabled");

    CHECK(vkpg_low_mem(500, VKPG_MIN_AVAIL_MB), "500 MiB is under 1024");
    CHECK(!vkpg_low_mem(1024, VKPG_MIN_AVAIL_MB) && !vkpg_low_mem(6000, VKPG_MIN_AVAIL_MB), "enough memory goes on (the reports start at 6-8 GB)");
    CHECK(!vkpg_low_mem(100, 0), "floor 0 = off");
    CHECK(!vkpg_low_mem(0, VKPG_MIN_AVAIL_MB), "not known = goes on");
    // the background thread while the game runs: stops with little memory or many memory maps, leaves out a program a run ended in (Peanuts Native #4050, marcinsz89)
    static const uint64_t pf_skip[2] = {0x5641, 0xabc};
    CHECK(vkpg_pf_check(pf_skip, 2, 0x5641, 6000, VKPG_MIN_AVAIL_MB, 0) == VKPG_PF_SKIP, "a program on the list is left out");
    CHECK(vkpg_pf_check(pf_skip, 2, 0x9999, 6000, VKPG_MIN_AVAIL_MB, 0) == VKPG_PF_RUN, "another one is made");
    CHECK(vkpg_pf_check(pf_skip, 2, 0x9999, 500, VKPG_MIN_AVAIL_MB, 0) == VKPG_PF_STOP && vkpg_pf_check(pf_skip, 2, 0x5641, 500, VKPG_MIN_AVAIL_MB, 0) == VKPG_PF_STOP, "little memory stops it, listed or not");
    CHECK(vkpg_pf_check(pf_skip, 2, 0x9999, 6000, VKPG_MIN_AVAIL_MB, 1) == VKPG_PF_STOP, "memory maps stop it");
    CHECK(vkpg_pf_check(pf_skip, 2, 0x9999, 100, 0, 0) == VKPG_PF_RUN && vkpg_pf_check(pf_skip, 2, 0x5641, 100, 0, 0) == VKPG_PF_SKIP, "no floor: only the list");
    CHECK(vkpg_pf_check(NULL, 0, 0x9999, 0, VKPG_MIN_AVAIL_MB, 0) == VKPG_PF_RUN, "no list, memory not known");
    // 3DECKER-NX: very large shaders, by driver (driverInfo as Turnip builds report it) and by module size (Super Mario Odyssey's library)
    CHECK(vkpg_big_driver(1, "Mesa 27.0.0-devel (git-2648b2059f)", 1) && vkpg_big_driver(1, "Mesa 27.0.0-devel (git-c5ef4bdfab) [tu-oq-wfi]", 1), "a Turnip without the fix");
    CHECK(!vkpg_big_driver(1, "Mesa 27.0.0-devel [tu-oq-wfi] [ir3-mem]", 1) && !vkpg_big_driver(1, "Mesa 27.0.0-devel [ir3-mem]", 1), "ours compiles them all");
    CHECK(vkpg_big_driver(1, "", 1) && vkpg_big_driver(1, NULL, 1), "a Turnip that says nothing");
    CHECK(!vkpg_big_driver(0, "", 1) && !vkpg_big_driver(1, "", 0), "another driver, or the switch off");
    CHECK(vkpg_big(1, 3299348) && vkpg_big(1, 3299732) && !vkpg_big(1, 242628) && !vkpg_big(1, 193700), "Odyssey's 007d7e411ef14ebd, and none of its next largest pixel and compute shaders");
    CHECK(vkpg_big(1, VKPG_BIG_BYTES) && !vkpg_big(1, VKPG_BIG_BYTES - 1) && !vkpg_big(1, 0) && !vkpg_big(0, 3299348), "the threshold, a shader not in the library, a driver that needs no guard");
    // 3DECKER-NX: the parts cache's budget. A player's log of Metroid Prime 4 (129,972 programs): the bytes and the programs done at saves 30 s apart
    static const struct { uint64_t b; uint32_t n; } mp4[] = {{39924501, 1350}, {77457517, 2688}, {214653501, 7864}, {310011181, 11710}, {400627085, 15627}, {429898165, 16904}, {714027365, 30280}};
    int end = -1;
    for (int i = 0; i < 7 && end < 0; i++) {
        uint64_t b = mp4[i].b, per = b / mp4[i].n; uint32_t left = 129972 - mp4[i].n, t = vkpg_parts_total(b, per, mp4[i].n, 129972, VKPG_PARTS_BUDGET_MB);
        CHECK(t > 13000 && t < 17500, "the count shown at save %d: %u", i, t);
        if (vkpg_parts_stop(b, per, left, VKPG_PARTS_BUDGET_MB)) end = i;
    }
    CHECK(end == 5, "ends at the first save over 384 MiB, got %d", end);
    // Tears of the Kingdom (20,016 programs, 418 MB in all), Super Mario Odyssey (26,874, 251 MB): never cut, the count shown is the list's
    for (uint32_t n = 1000; n < 20016; n += 500) CHECK(!vkpg_parts_stop(n * 20883ull, 20883, 20016 - n, 384) && vkpg_parts_total(n * 20883ull, 20883, n, 20016, 384) == 20016, "at %u of 20016", n);
    CHECK(!vkpg_parts_stop(700ull << 20, 9340, 5000, 384), "over the budget, but it fits");
    CHECK(vkpg_parts_stop(896ull << 20, 0, 1, 384) && vkpg_parts_stop(896ull << 20, 0, 1, 0) && !vkpg_parts_stop(896ull << 20, 0, 0, 384), "the end of what a file may hold, unless nothing is left");
    CHECK(!vkpg_parts_stop(500ull << 20, 24000, 100000, 0), "budget 0 = none");
    CHECK(!vkpg_parts_stop(500ull << 20, 0, 100000, 384), "a kept cache walked again (nothing grew) is not cut");
    CHECK(vkpg_parts_wait(100ull << 20, 0, 100, 0, 0, 5, 384) == 5, "no rate known: as asked");
    CHECK(vkpg_parts_wait(300ull << 20, 9000, 1000, 40ull << 20, 30000000000ull, 90000000000ull, 384) == 90000000000ull, "a list that fits keeps its interval");
    CHECK(vkpg_parts_wait(364ull << 20, 24000, 100000, 40ull << 20, 30000000000ull, 90000000000ull, 384) == 16000000000ull, "a list that does not: the save where the budget ends");
    CHECK(vkpg_parts_wait(880ull << 20, 24000, 2000, 40ull << 20, 10000000000ull, 90000000000ull, 384) == 30000000000ull, "near what a file may hold: sooner, 30 s at least");
    CHECK(vkpg_maps_full(49148, 65530, 75) && !vkpg_maps_full(49000, 65530, 75) && !vkpg_maps_full(-1, 65530, 75) && !vkpg_maps_full(60000, 0, 75) && !vkpg_maps_full(60000, 65530, 0), "memory maps");
    CHECK(vkpg_maps_wait(5306, 30000, 25000000) == 200000000ull && vkpg_maps_wait(30000, 31000, 90000000) == 200000000ull, "maps that climb are counted again at once");
    CHECK(vkpg_maps_wait(-1, 5306, 3000000) == 200000000ull && vkpg_maps_wait(40000, 40010, 30000000) == 600000000ull && vkpg_maps_wait(40000, 30000, 500000000) == 2000000000ull && vkpg_maps_wait(5, -1, ~0ull) == 2000000000ull, "steady maps: a twentieth of the time at most");
    static uint32_t l[VKPG_RECORDED_FIRST + 3]; const size_t np = VKPG_RECORDED_FIRST, nr = 3;
    for (size_t i = 0; i < np + nr; i++) l[i] = (uint32_t)i;
    CHECK(!vkpg_recorded_first(l, 4, np - nr, nr) && !vkpg_recorded_first(l, 4, np + nr, 0) && !vkpg_recorded_first(l, 4, 0, np + nr) && l[0] == 0, "a list that fits keeps its order");
    CHECK(vkpg_recorded_first(l, 4, np, nr) && l[0] == np && l[2] == np + 2 && l[3] == 0 && l[np + 2] == np - 1, "a long one: the recorded programs first, both parts in order");
    printf("t_android_psoguard: %s\n", fails ? "FAILED" : "all passed");
    return fails != 0;
}
