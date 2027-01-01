// 3DECKER-NX: a command record the replay reads more than once, taken from the game's command memory once. The replay runs behind the game on its own thread and walks the lists where the
// game recorded them. When the game records over a list the replay is still in, a field read twice gives two answers: Ocarina of Time (Switch 2, reports 7877, 6724, 6118) had an indirect
// dispatch whose argument address read 0 first (no arguments to look up) and not 0 later, and the copy of its group counts went to the driver from a null buffer, which closed the app.
// Pure C; the same file in the three Vulkan engines. Tested by dm/tools/tests/test_record_once.py
#ifndef VKA_RECSNAP_H
#define VKA_RECSNAP_H
#include <stddef.h>
#include <string.h>

// The bytes of rec into dst, once: the barrier keeps the compiler from reading rec again in place of dst
static inline void vka_rec_take(void *dst, const void *rec, size_t n) { memcpy(dst, rec, n); __asm__ volatile("" : : "r"(dst) : "memory"); }
// 1: the record holds other bytes now than when it was taken: something wrote over it while the replay was using it
static inline int vka_rec_changed(const void *taken, const void *rec, size_t n) { __asm__ volatile("" : : : "memory"); return memcmp(taken, rec, n) != 0; }
#endif
