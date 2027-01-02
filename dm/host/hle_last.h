// 3DECKER-NX: DM_HLE_LAST=<n>: which SDK functions the game called last before it stopped itself (hle_count.c; peanuts-docs/reference/env_switches.tsv). Each function's stub keeps the time of
// its newest call and nothing else: no arguments, no return values. The choice of what to print is here, so a PC's unit test can run it (dm/tools/tests/test_hle_last.py).
#pragma once
#include <stdint.h>
enum { HLE_LAST_MAX = 64 };   // at most this many are printed
// The n newest of the calls at[0..count) (0: never called), newest first, as indexes in out; returns how many
static inline int hle_last_pick(const uint64_t *at, unsigned count, int n, unsigned *out) {
    int k = 0;
    if (n > HLE_LAST_MAX) n = HLE_LAST_MAX;
    for (unsigned i = 0; i < count && n > 0; i++) {
        if (!at[i] || (k == n && at[i] <= at[out[k - 1]])) continue;
        int j = k < n ? k++ : k - 1;
        while (j > 0 && at[out[j - 1]] < at[i]) { out[j] = out[j - 1]; j--; }
        out[j] = i;
    }
    return k;
}
// A stub's words 1 and 2 (x16 holds the address of the function's 8 bytes): the time of the call in place of the count's "movz x17, #1; stadd x17, [x16]"
#define HLE_LAST_W1 0xD53BE051u   // mrs x17, cntvct_el0
#define HLE_LAST_W2 0xF9000211u   // str x17, [x16]
