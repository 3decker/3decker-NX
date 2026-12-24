// DM_VK_REPLAY_SPLIT=1 (live, off): where the replay thread's time goes, one group of lines every five seconds (vka_perf.c). The thread is in one part at a time; at each change the wall
// clock and the thread's own CPU clock are read (about half a microsecond), so a part that waits (CPU far under wall) is told from one that works. Off, a site costs one load and a branch
#pragma once
#include <stdatomic.h>
#include <stdint.h>
enum { SPL_WALK, SPL_SLOT, SPL_BEGIN, SPL_TEX, SPL_DRAW, SPL_MESH, SPL_LOOK, SPL_DISP, SPL_TABLE, SPL_COPY, SPL_BAR, SPL_COMMIT, SPL_DRAIN, SPL_N };
enum { SPC_SUB, SPC_SCAN, SPC_IMG, SPC_IMGKEEP, SPC_XKEEP, SPC_WIN, SPC_WINKEEP, SPC_TABLE, SPC_TABKEEP, SPC_WPIECE, SPC_WHOLE, SPC_GW, SPC_N };
// Work done thousands of times a frame is not a part of its own: two clocks at each entry cost more than the work. It is counted at every entry and timed at one in 16 or so, chosen at random, with
// the wall clock alone, and the time is scaled up. It stays inside the part it is called from, and one of these inside another counts in both
enum { SPS_BINDW, SPS_SETS, SPS_RANGE, SPS_XLATE, SPS_WRITTEN, SPS_N };
enum { SPW_RUN = 9, SPW_WRITTEN, SPW_N };     // who asks for an address of a virtual pool: 0-8 the operand (the VKA_VP_* bit's number), a piece (copies, indirect arguments), a range written to
typedef struct { uint64_t t; int part; } vka_smp;
extern int vka_split_on;                      // written by the replay thread at a submission's start
extern _Atomic uint64_t vka_split_c[SPC_N];
int vka_split_to(int part);                   // the replay thread goes to a part: the one it was in; -1 on any other thread
void vka_split_sub(int begin);                // a submission begins / has ended
extern _Atomic uint64_t vka_split_x[SPW_N][2];   // [0] asked, [1] not remembered: walked
vka_smp vka_split_smp(int part);              // the replay thread enters one of SPS_*: t 0 = not timed
void vka_split_smp_end(const vka_smp *s);
static inline void vka_smp_end_(const vka_smp *s) { if (__builtin_expect(s->t != 0, 0)) vka_split_smp_end(s); }
#define SPLS(part) __attribute__((cleanup(vka_smp_end_), unused)) vka_smp sps_ = __builtin_expect(vka_split_on, 0) ? vka_split_smp(part) : (vka_smp){0, 0}
static inline void vka_split_end(const int *was) { if (__builtin_expect(*was >= 0, 0)) vka_split_to(*was); }
#define SPL(part) __attribute__((cleanup(vka_split_end), unused)) int spl_ = __builtin_expect(vka_split_on, 0) ? vka_split_to(part) : -1   // to the end of the block
#define SPL_ADD(what, k) do { if (__builtin_expect(vka_split_on, 0)) atomic_fetch_add_explicit(&vka_split_c[what], (uint64_t)(k), memory_order_relaxed); } while (0)
#define SPL_CNT(what) SPL_ADD(what, 1)
#define SPL_ASKED(who) do { if (__builtin_expect(vka_split_on, 0)) atomic_fetch_add_explicit(&vka_split_x[who][0], 1, memory_order_relaxed); } while (0)
#define SPL_WALKED(who) do { if (__builtin_expect(vka_split_on, 0)) atomic_fetch_add_explicit(&vka_split_x[who][1], 1, memory_order_relaxed); } while (0)
