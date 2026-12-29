// A switch the live control can change while the game runs (an "env KEY=VALUE" line: the launcher's in-game settings), read by the host outside the replay.
// Live control keeps such a value in its own table and never in the process environment (vka_ctlenv.h: setenv beside other threads' getenv reads freed memory), so the
// table is asked first (vka_ctl.c vka_env_str), the environment on a host without it. NULL when unset or empty; the text is in b.
// 3DECKER-NX: after Peanuts Native #3572 (igawa6, GPL-3.0)
#pragma once
#include <stdio.h>
#include <stdlib.h>
#ifndef _WIN32   // (the tests on Windows have no replay; its linker takes no weak reference)
int vka_env_str(const char *key, char *out, size_t n) __attribute__((weak));
#endif
static inline const char *dm_live_env(const char *key, char *b, size_t n) {
#ifndef _WIN32
    if (vka_env_str) return vka_env_str(key, b, n) ? b : NULL;
#endif
    const char *e = getenv(key); if (!e || !*e) return NULL;
    snprintf(b, n, "%s", e); return b;
}
