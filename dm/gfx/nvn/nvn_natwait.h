// 3DECKER-NX: DM_NVN_NATIVE_WAIT=1 (read once, off by default, not run on a phone): a game's thread that waits for the GPU (nvnSyncWait with a limit, nvnQueueFinish) gives its core up
// for the wait, as it already does for the next window texture. On the console another thread of that core runs meanwhile; without this one that it woke asks again every 50 us. The
// idea is nxnative's fd7f2164 (seedds, MIT), found on Donkey Kong Country: Tropical Freeze. Off: not one call more.
// A wait of 0 is a question, not a wait. Plain C, tested by dm/tools/tests/test_nvn_native_wait.py
#pragma once
#include <stdint.h>
#include <stdlib.h>
static inline int nvn_natwait_on(void) { static int on = -1; if (on < 0) { const char *e = getenv("DM_NVN_NATIVE_WAIT"); on = e && atoi(e) == 1; } return on; }
// 1 = entered, and the caller leaves with the same function once its wait is over. native: hle_thread.c dm_thread_native_wait, NULL in the graphics unit tests
static inline int nvn_natwait_enter(void (*native)(int), uint64_t timeout) { if (!timeout || !native || !nvn_natwait_on()) return 0; native(1); return 1; }
static inline void nvn_natwait_leave(void (*native)(int), int entered) { if (entered) native(0); }
