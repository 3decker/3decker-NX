// 3DECKER-NX: the cheat engine (hle_cheats.c) in a 32-bit game. Its modules, heap and alias region are the a32 runtime's (dm/host/a32: guest address = host address,
// below 4 GB), not loader.c's and hle_svc.c's, which hold nothing in such a run. a32_host_app.c fills this once its regions exist and before the game runs; then
// main.c calls dm_cheats_init as for any game. Data cheats run; a write into main's code is refused with its reason (the game runs the code translated when it was
// prepared, so a changed 32-bit word would do nothing)
#pragma once
#include <stdint.h>
#define DM_CHEATS_LOW_MODS 16
typedef struct { const char *name, *build_id; uint32_t base, size, text_end; } dm_cheats_low_mod;   // size: with the bss; text_end: module offset of the first byte after its code
typedef struct {
    dm_cheats_low_mod mod[DM_CHEATS_LOW_MODS]; int nmod;
    const uint32_t *heap_lo, *heap_size;     // heap_size: what the game has set (SetHeapSize), 0 before it does; read at every access
    uint32_t alias_lo, alias_size, stack_lo, stack_size;   // reserved whole, without access where the game has mapped nothing: only the kernel's copies touch them
} dm_cheats_low;
void dm_cheats_set_low(const dm_cheats_low *l);
