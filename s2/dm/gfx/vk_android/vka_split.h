// DM_VK_REPLAY_SPLIT=1 (live, off): where the replay thread's time goes, one group of lines every five seconds (vka_perf.c). The thread is in one part at a time; at each change the wall
// clock and the thread's own CPU clock are read (about half a microsecond), so a part that waits (CPU far under wall) is told from one that works. Off, a site costs one load and a branch
#pragma once
#include <stdatomic.h>
#include <stdint.h>
enum { SPL_WALK, SPL_SLOT, SPL_BEGIN, SPL_TEX, SPL_DRAW, SPL_MESH, SPL_LOOK, SPL_DISP, SPL_BINDW, SPL_SETS, SPL_XLATE, SPL_TABLE, SPL_COPY, SPL_BAR, SPL_COMMIT, SPL_DRAIN, SPL_N };
enum { SPC_SUB, SPC_SCAN, SPC_IMG, SPC_IMGKEEP, SPC_XMISS, SPC_XKEEP, SPC_WIN, SPC_WINKEEP, SPC_TABLE, SPC_TABKEEP, SPC_N };
extern int vka_split_on;                      // written by the replay thread at a submission's start
extern _Atomic uint64_t vka_split_c[SPC_N];
int vka_split_to(int part);                   // the replay thread goes to a part: the one it was in; -1 on any other thread
void vka_split_sub(int begin);                // a submission begins / has ended
static inline void vka_split_end(const int *was) { if (__builtin_expect(*was >= 0, 0)) vka_split_to(*was); }
#define SPL(part) __attribute__((cleanup(vka_split_end), unused)) int spl_ = __builtin_expect(vka_split_on, 0) ? vka_split_to(part) : -1   // to the end of the block
#define SPL_CNT(what) do { if (__builtin_expect(vka_split_on, 0)) atomic_fetch_add_explicit(&vka_split_c[what], 1, memory_order_relaxed); } while (0)
