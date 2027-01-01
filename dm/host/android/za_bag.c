// SPDX-License-Identifier: GPL-3.0-or-later
// 3DECKER-NX: Pokémon Legends: Z-A (main 2.0.2): one line in the log when the bag's lists were made without an item that has a count and no pocket. The profile's patches.py leaves the item
// out and counts it in the upper half of x22; this gate, at the function's end, only reads it. Nothing of the game or of its save is written here.
#include "dm.h"
#include <stdatomic.h>
#include <stdint.h>

static atomic_flag g_said = ATOMIC_FLAG_INIT;

static void za_bag_gate(uint64_t *r, int param) {
    (void)param;
    unsigned n = (unsigned)(r[22] >> 32);
    if (n && !atomic_flag_test_and_set_explicit(&g_said, memory_order_relaxed)) LOG("za bag: %u items have a count and no pocket: left out of the bag's lists, the save is not changed", n);
}

__attribute__((constructor)) static void za_bag_attach(void) { gate_obs_set(OBS_ZA_BAG, za_bag_gate); }
