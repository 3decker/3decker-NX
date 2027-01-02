// 3DECKER-NX: how many of the game's compressed files begin with zeros instead of a zstd frame, for a line before the game's own abort. Ocarina of Time (Switch 2), reports #6245 and #7648:
// both logs name 33 and 8 such textures, their names next to each other (a hole in the copy), and both games stopped themselves at the same place while the next area loaded. No other log of
// that game has one. A few mean nothing: three were so in a dump whose SHA-256 matched. No POSIX: the unit test (tests/t_fs_zeros.c) runs on any host.
#pragma once
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#define FS_ZEROS_MANY 6
#define FS_ZEROS_MAX 256
typedef struct { _Atomic unsigned n; _Atomic uint32_t name[FS_ZEROS_MAX]; char first[200]; _Atomic int named; } fs_zeros;   // name: a hash of each, as a folder's file is checked at every open
static inline void fs_zeros_note(fs_zeros *z, const char *path, const uint8_t h[4]) {   // a damaged file (hle_fs.c), h its first four bytes. By any thread: two at once may count one twice
    if (h[0] | h[1] | h[2] | h[3]) return;
    unsigned n = atomic_load(&z->n); if (n >= FS_ZEROS_MAX) return;
    uint32_t k = 2166136261u; for (const char *c = path; *c; c++) k = (k ^ (uint8_t)*c) * 16777619u;
    for (unsigned i = 0; i < n; i++) if (atomic_load(&z->name[i]) == k) return;
    if ((n = atomic_fetch_add(&z->n, 1)) < FS_ZEROS_MAX) atomic_store(&z->name[n], k);
    if (!n) { snprintf(z->first, sizeof z->first, "%s", path); atomic_store(&z->named, 1); }
}
static inline unsigned fs_zeros_many(fs_zeros *z) { unsigned n = atomic_load(&z->n); return n >= FS_ZEROS_MANY && atomic_load(&z->named) ? n : 0; }   // 0: too few to say so
