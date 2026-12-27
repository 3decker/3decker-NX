// The guest range of a host-lent command memory segment and when it is dead (dm/gfx/nvn/nvn_hostseg.h; hle_nvn.c, profile key cmd_reclaim). Super Mario Maker 2 grants 512 bytes for
// each small list although the lists lie closer together, so a grant covers neighbours that are still called
#include <stdio.h>
#include "../../gfx/nvn/nvn_hostseg.h"

static int fails;
#define CHECK(c, ...) do { if (!(c)) { fails++; printf("FAIL %s:%d: ", __FILE__, __LINE__); printf(__VA_ARGS__); printf("\n"); } } while (0)

int main(void) {
    uintptr_t lo, hi;
    // list B at 0x1100..0x1180 overflowed there; list A in front of it, at 0x1000, is recorded again with a grant of 512 bytes and writes 0x80 of them
    nvn_hostseg_origin(1, 1, 0x1100, 0x1180, 0x80, &lo, &hi);
    CHECK(lo == 0x1100 && hi == 0x1190, "origin %#lx..%#lx", (unsigned long)lo, (unsigned long)hi);
    CHECK(nvn_hostseg_dead(lo, hi, 0x1000, 0x1200), "the grant covers the list: by grant its segment goes back (the old rule)");
    CHECK(!nvn_hostseg_dead(lo, hi, 0x1000, 0x1080), "a neighbour's records retire a live list's segment");
    CHECK(!nvn_hostseg_dead(lo, hi, 0x10f8, 0x1100), "a record that ends where the list starts retires it");
    CHECK(nvn_hostseg_dead(lo, hi, 0x1100, 0x1108), "the list's first record is written over and its segment stays");
    CHECK(nvn_hostseg_dead(lo, hi, 0x1188, 0x1190), "the JUMP is written over and its segment stays");
    // a recording with no record yet: by write no origin, by grant the bytes at the write position
    nvn_hostseg_origin(1, 2, 0, 0x2000, 0x40, &lo, &hi);
    CHECK(!lo && !hi && !nvn_hostseg_dead(lo, hi, 0x1000, 0x3000), "an empty recording got guest bytes that are not its own");
    nvn_hostseg_origin(0, 2, 0, 0x2000, 0x40, &lo, &hi);
    CHECK(lo == 0x2000 && hi == 0x2010, "by grant the rule changed");
    // a list that went on in another block: only the bytes of the last grant
    for (int w = 0; w < 2; w++) {
        nvn_hostseg_origin(w, 1, 0x1000, 0x9040, 0x40, &lo, &hi);
        CHECK(lo == 0x9000 && hi == 0x9050, "origin over two blocks %#lx..%#lx", (unsigned long)lo, (unsigned long)hi);
        nvn_hostseg_origin(w, 0, 0x1000, 0x1040, 0x40, &lo, &hi); CHECK(!lo && !hi, "an origin outside a recording");
        nvn_hostseg_origin(w, 1, 0, 0, 0, &lo, &hi); CHECK(!lo && !hi, "an origin with no write position");
    }
    // the bytes lent once much is: small first, four times the one outgrown, never less than the record and the JUMP need, never more than full
    const size_t F = 256 << 10;
    CHECK(nvn_hostseg_lend(F, 0, 40) == 16 << 10 && nvn_hostseg_lend(F, 16 << 10, 40) == 64 << 10 && nvn_hostseg_lend(F, 64 << 10, 40) == F && nvn_hostseg_lend(F, F, 40) == F, "the steps");
    CHECK(nvn_hostseg_lend(F, 0, 16 << 10) == 64 << 10 && nvn_hostseg_lend(F, 0, (16 << 10) - 16) == 16 << 10 && nvn_hostseg_lend(F, 0, F - 16) == F, "a large record");
    if (!fails) printf("t_nvn_hostseg: ok\n");
    return fails != 0;
}
