// Save states (hle_savestate.c, peanuts-docs/reference/savestates.md): what the parts of the host give it
#ifndef HLE_SAVESTATE_H
#define HLE_SAVESTATE_H
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
// 3DECKER-NX: the switch. Save states need the host's and the game's memory at fixed addresses, so they are asked for before the game starts: DM_SAVESTATES=1 (Save states in the
// app's settings, off unless the player turns it on). Without it nothing here changes an address, an allocator or a thread. NX_SAVESTATES: compiled in
// (android/host/CMakeLists.txt: every flavor; the Mali app shows them only with a developer switch, SaveStates.java available)
#ifdef NX_SAVESTATES
static inline int dm_ss_on(void) { static int on = -1; int v = __atomic_load_n(&on, __ATOMIC_RELAXED); if (v < 0) { const char *e = getenv("DM_SAVESTATES"); v = e && *e == '1'; __atomic_store_n(&on, v, __ATOMIC_RELAXED); } return v; }
#else
static inline int dm_ss_on(void) { return 0; }
#endif
typedef struct { uintptr_t a; size_t n; } ss_range;
int dm_state_save(const char *path, char *msg, size_t n);   // 1: written; 0: not, msg says why. Both from a host thread
int dm_state_load(const char *path, char *msg, size_t n);
int dm_state_progress(void);   // 0..100 while one of them runs, else -1
// The parts of a state other than the game's memory, written to and read from its file by the same function
typedef struct { FILE *f; int rd, bad; } ss_ar;
static inline void ss_io(ss_ar *a, void *p, size_t n) { if (!a->bad && n && (a->rd ? fread(p, 1, n, a->f) : fwrite(p, 1, n, a->f)) != n) a->bad = 1; }
static inline void ss_arr(ss_ar *a, void *pp, size_t n) {   // *pp: an array of n bytes, allocated when it is read
    void **p = pp; if (a->rd) { *p = a->bad || n > (4ull << 30) ? NULL : malloc(n + 1); if (!*p) { a->bad = 1; return; } } ss_io(a, *p, n);
}
typedef struct { char name[40], build[40]; uint64_t base, size; } ss_mod;
// n bytes in compressed blocks, worked on by several threads (the images' texels: vka_tex.c)
typedef struct { size_t n, nb, bytes; struct ss_blk { uint8_t *d; uint32_t n; } *b; } ss_blob;
int dm_ss_pack(const uint8_t *src, size_t n, ss_blob *o); int dm_ss_unpack(const ss_blob *o, uint8_t *dst); void dm_ss_pack_free(ss_blob *o); void dm_ss_pack_io(ss_ar *a, ss_blob *o);
// Memory the host gives to the game's code (or keeps for it) that a state has to carry: at fixed addresses. NULL: no room (the caller uses malloc; such a block is not in a state)
void *dm_lend(size_t n); int dm_lend_free(void *p);   // 0: not one of these
// calloc / free that use it where there is room
__attribute__((weak)) void *dm_lend(size_t n); __attribute__((weak)) int dm_lend_free(void *p);
#include <string.h>
static inline void *dm_lend_calloc(size_t n) { void *p = dm_lend ? dm_lend(n) : NULL; if (p) memset(p, 0, n); else p = calloc(1, n); return p; }
static inline void dm_lend_cfree(void *p) { if (p && (!dm_lend_free || !dm_lend_free(p))) free(p); }
// A host object the game's memory refers to and a state does not carry (a movie decoder, a sound output): a state can only be loaded while the same ones are open. what: for the player
__attribute__((weak)) void dm_ss_bound(const void *p, const char *what);   // what NULL: closed
static inline void dm_ss_bind(const void *p, const char *what) { if (dm_ss_bound) dm_ss_bound(p, what); }
// The same with how to let go of it: a load closes the ones its state does not have (the game's memory that names them is about to be the state's). drop runs on a host thread with the
// game's threads standing: it frees the host's side and calls none of the game's code
__attribute__((weak)) void dm_ss_droppable(const void *p, void (*drop)(void *p));
static inline void dm_ss_bind_drop(void *p, const char *what, void (*drop)(void *)) { dm_ss_bind(p, what); if (dm_ss_droppable) dm_ss_droppable(p, drop); }
// A host variable a state carries as it is: what the game set through a call and the host only remembers (settings, the events to signal, sampling numbers). Not for pointers
// into the host's own heap. DM_SS_KEEP(v) at file scope, after v. DM_SS_AFTER(f): void f(int foreign) runs once a state is loaded, the game's threads still standing
__attribute__((weak)) void dm_ss_keep(const char *name, void *p, size_t n); __attribute__((weak)) void dm_ss_after(void (*f)(int foreign));
#define DM_SS_KEEP(v) __attribute__((constructor)) static void ss_keep_##v(void) { if (dm_ss_keep) dm_ss_keep(#v, (void *)&v, sizeof v); }
__attribute__((weak)) void dm_ss_before(void (*f)(void));   // and before one is made
#define DM_SS_BEFORE(f) __attribute__((constructor)) static void ss_before_##f(void) { if (dm_ss_before) dm_ss_before(f); }
#define DM_SS_AFTER(f) __attribute__((constructor)) static void ss_after_##f(void) { if (dm_ss_after) dm_ss_after(f); }
#endif
