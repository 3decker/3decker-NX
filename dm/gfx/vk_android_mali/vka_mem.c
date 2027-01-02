// NVN memory pools as placed Vulkan memory (peanuts-docs/development/android/PORTING.md "NVN → Vulkan replay", Guest memory).
// Guest RAM stays anonymous memory, committed when touched. Only what the GPU can reach becomes Vulkan memory: when the GPU is first given an address in a memory pool (mtl_pool_need; see Pools
// below), its pages are swapped for one VkDeviceMemory of the guest type (DEVICE_LOCAL | HOST_VISIBLE | HOST_COHERENT | HOST_CACHED on the Adreno 840) mapped with VK_EXT_map_memory_placed at the pool's
// own address, with the bytes the pages held; finalizing the pool (mtl_pool_del) swaps anonymous memory back in, with the bytes and the protection. Driver memory is committed
// when it is allocated, so placing the whole 9 GiB heap of Donkey Kong Bananza (the earlier design: 1 GiB chunks of every opened region) made the low-memory killer end the game.
// Each placed range is a segment: one VkDeviceMemory, one VkBuffer over it, its device address. A pool is normally one segment; parts of a pool another pool's segment already covers
// are shared (counted), and a pool the driver cannot allocate in one piece is split at maxMemoryAllocationSize. Lookups (vka_addr, vka_addr_run) answer for one segment.
// The swap. A pool's pages may hold data (the game fills storage before it makes the pool) and other threads may touch them meanwhile, so neither copy may lose a write or show
// a reader zeros: placing, the range is made read-only, the new memory is mapped where the driver likes and filled from the range, unmapped, then mapped placed over the range in one
// mmap (readers see the old pages or the new ones, both with the bytes); giving back, the bytes go to fresh anonymous pages elsewhere (zero pages skipped, so they stay uncommitted)
// and those are moved over the range with mremap. A thread that writes during a swap faults, waits in the fault hook (or, for the host's own writes, in the pre-write hook) and retries
// Locks. g_pl (a mutex) is held by whoever changes the segment table: placing (mtl_pool_need), dropping references (mtl_pool_del, vka_mem_release); one placement at a time.
// g_rw (a reader-writer lock) guards the table against the lookups (vka_addr, vka_addr_run, vka_mem_chunks: the replay thread and the game's NVN calls); its write side is
// taken only for the table's own edits (an insert, a reference count, a removal), never across the work of a placement. A placement's Vulkan allocation, copy, placed map
// and prefault take about 0.7 ms a MiB on the Adreno 840, and they ran under the write lock: every lookup that missed its cache meanwhile waited (DKB's level load places
// pools of 100-500 MiB; the replay thread stood 300-500 ms in one submission, the game waited that long on its GPU fences with 3-4 ms of GPU work, and its render thread
// that long in its own NVN calls). A lookup misses no segment by this: a pool's range is not in the table until its placement ends, and no command can use the pool before
// mtl_pool_need returns.
#if defined(__ANDROID__)
#include "vka.h"
#include "vka_vwidx.h"   // 3DECKER-NX
#include "../nvn/nvn_mtl.h"
#include "../nvn/nvn_dirty.h"
#include "../vk_android/vka_segfront.h"   // 3DECKER-NX
#include "vka_place.h"
#include "vka_short.h"   // 3DECKER-NX
#include "../vk_android/vka_gbmove.h"   // 3DECKER-NX: DM_VK_GIVEBACK_ATOMIC
#include "vka_lowram.h"   // Cherry: the profile's low_ram_place_part_mb (part_min), kept over Peanuts 0.2.0
#include "vka_gmem.h"
#include "../../host/dm.h"
#include <errno.h>
#include <stddef.h>
#include <sched.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/syscall.h>
#include <stdarg.h>
// PEANUTS begin: lines logged while unplace holds the dirty tracker are kept and printed after the hold. A log line takes stderr's lock, which another thread may hold
// while it waits for the tracker (the reason prefault_line logs after the swap): unplace's seg_free, sw_hole_check and give-back lines ran inside the hold since #1444
static __thread int t_logq_on; static __thread char t_logq[4096]; static __thread size_t t_logq_n;
static void logq_add(const char *fmt, ...) __attribute__((format(printf, 1, 2)));
static void logq_add(const char *fmt, ...) {
    size_t room = sizeof t_logq - t_logq_n; if (room < 2) return;
    va_list ap; va_start(ap, fmt); int k = vsnprintf(t_logq + t_logq_n, room - 1, fmt, ap); va_end(ap);
    if (k < 0) return;
    t_logq_n += (size_t)k < room - 2 ? (size_t)k : room - 2;
    t_logq[t_logq_n++] = '\n'; t_logq[t_logq_n] = 0;
}
static void logq_flush(void) {
    t_logq_on = 0; if (!t_logq_n) return;
    flockfile(stderr);
    for (char *l = t_logq, *e; *l; l = e + 1) { e = strchr(l, '\n'); if (!e) break; fprintf(stderr, "[dm] %.*s\n", (int)(e - l), l); }
    funlockfile(stderr); t_logq_n = 0; t_logq[0] = 0;
}
#undef VLOG
#undef VRED
#define VLOG(...) do { if (t_logq_on) logq_add("[vk] " __VA_ARGS__); else LOG("[vk] " __VA_ARGS__); } while (0)
#define VRED(...) do { if (t_logq_on) logq_add("[RED] vk: " __VA_ARGS__); else LOG("[RED] vk: " __VA_ARGS__); } while (0)
// PEANUTS end
#include <unistd.h>
#include <time.h>
#include <fcntl.h>
#include "vka_mapbudget.h"
#include "vka_rsslog.h"   // the [mem] rss: line (rss_log, below)
#include "vka_fd_alias.h"
#include "vka_fileback.h"
#include "../vk_android/vka_filewait.h"   // 3DECKER-NX: pools that wait before they go to the file
#include <sys/statvfs.h>
#include "vka_holes.h"   // PEANUTS: ranges given back inside a placed segment
#include "vka_pend.h"
#include "vka_freed.h"   // 3DECKER-NX: the pool memory given back last (a GPU hang's lines)
#include "vka_ss_copy.h"   // 3DECKER-NX
#include "../../host/hle_savestate.h"
#include "vka_ivlist.h"   // 3DECKER-NX: the copy mode's list of ranges copied
#include "vka_upkeep.h"   // 3DECKER-NX: ranges not worth keeping, and the share copied again unchanged
#include "../../host/plat/plat_guestmap.h"
uint64_t nvn_sparse_gen(void);
int nvn_sparse_since(const void *pool, uint64_t a, uint64_t n, uint64_t gen, uint64_t stamp);
void nvn_sparse_protect(const void *pool, uint64_t a, uint64_t n);

static void fb_placed(uintptr_t lo, uintptr_t hi);           // File-backed pools (below): a placement took [lo, hi) from the file
static void fb_gone(uintptr_t lo, uintptr_t hi, int back);   // a pool's range finalized (back 1: its pieces go back to anonymous memory) or released (0: dropped)
static void fb_unwait(uintptr_t lo, uintptr_t hi);           // 3DECKER-NX: [lo, hi) no longer waits for its move to the file (caller holds g_pl)
static _Atomic int g_fbw_n;                                  // 3DECKER-NX: pools that wait for it (read without a lock)
typedef struct { uintptr_t lo, hi; VkDeviceMemory mem; VkBuffer buf; VkDeviceAddress bda; int refs, fd_alias;
                 VkDeviceSize boff, mem_size;
                 void *mali_mapped;
                 uint64_t id;   // 3DECKER-NX: this segment and no other, set as it enters the table (a VkDeviceMemory handle can come back for other memory: vw_sync)
                 uint8_t mali_cached; void *ahb; /* 3DECKER-NX: an alias of the copy mode's: its AHardwareBuffer (vka_ahb_alias.h) */ } seg_t;   // PEANUTS: boff, the offset of lo in buf: 0 in the table; a lookup's answer for a segment with holes is the part between two holes (lookup)
                                               // mali_mapped: non-NULL on a Mali shadow/staging buffer (DM_VK_MALI_STAGING): the persistent vkMapMemory pointer (lo is the guest address, NOT touched/remapped)
                                               // mali_cached: 1 when s.mem uses non-coherent HOST_CACHED memory requiring explicit flush/invalidate
static seg_t *g_sg; static int g_nsg, g_sgcap;   // sorted by lo, disjoint
// Bumped (under g_rw for writing) whenever a segment comes or goes: the replay's per-thread lookup cache (vka_addr, vka_addr_run) holds while it stands
static _Atomic uint64_t g_sg_gen = 1;
uint64_t vka_mem_gen(void) { return atomic_load_explicit(&g_sg_gen, memory_order_acquire); }
// PEANUTS begin: sparse pool helpers and pair generation (segments + virtual-pool mappings)
int nvn_sparse_has(void);
uint64_t nvn_sparse_gen(void);
int nvn_sparse_runs(uint64_t *vlo, uint64_t *vhi, uint64_t *plo, int max);
vka_gmem_gen_t vka_gmem_gen(void) { return (vka_gmem_gen_t){atomic_load_explicit(&g_sg_gen, memory_order_acquire), nvn_sparse_gen()}; }
// PEANUTS end
static pthread_rwlock_t g_rw = PTHREAD_RWLOCK_INITIALIZER;
static pthread_mutex_t g_pl = PTHREAD_MUTEX_INITIALIZER;   // table changes and placements, one at a time (see Locks above)
// Attribution ([longframe], vka_perf.c): time in placements and give-backs (any thread), and lookups that waited for the table's lock (the replay thread's and the others')
static _Atomic uint64_t g_place_ns, g_place_bytes, g_place_n, g_give_ns, g_lkw_rec_ns, g_lkw_oth_ns;
void vka_mem_waits(uint64_t *place_ns, uint64_t *place_bytes, uint64_t *place_n, uint64_t *give_ns, uint64_t *wait_rec_ns, uint64_t *wait_other_ns) {
    *place_ns = atomic_load(&g_place_ns); *place_bytes = atomic_load(&g_place_bytes); *place_n = atomic_load(&g_place_n); *give_ns = atomic_load(&g_give_ns);
    *wait_rec_ns = atomic_load(&g_lkw_rec_ns); *wait_other_ns = atomic_load(&g_lkw_oth_ns);
}
static uint64_t g_placed_bytes, g_placed_peak, g_placed_logged;
static _Atomic int g_maps_n = -1, g_maps_max;   // the process's memory maps at the last count (maps_tick, below) and vm.max_map_count

static int placed_on(void) { static int v = -1; if (v < 0) { const char *e = getenv("DM_VK_PLACED"); v = !(e && !strcmp(e, "0")); if (!v) VLOG("DM_VK_PLACED=0: memory pools stay anonymous memory (the GPU sees none)"); } return v; }
static uintptr_t pg_align(void) { uintptr_t pg = vkfb_host_page(); return V.placed_align > pg ? (uintptr_t)V.placed_align : pg; }   // 3DECKER-NX: never less than the phone's own page (16 KB on some)

static int sg_find(uintptr_t a) {   // the last segment with lo <= a, or -1; caller holds g_rw
    int lo = 0, hi = g_nsg - 1, hit = -1;
    while (lo <= hi) { int m = (lo + hi) / 2; if (g_sg[m].lo <= a) { hit = m; lo = m + 1; } else hi = m - 1; }
    return hit;
}
static int sg_room(void) {   // room for one more segment; 0 = no memory (the table is as it was). Caller holds g_rw for writing
    if (g_nsg < g_sgcap) return 1;
    int c = g_sgcap ? g_sgcap * 2 : 64; seg_t *t = realloc(g_sg, (size_t)c * sizeof *t);
    if (!t) return 0;
    g_sg = t; g_sgcap = c; return 1;
}
static uint64_t g_sg_id;   // 3DECKER-NX: (seg_t.id, under g_rw)
static int sg_insert(const seg_t *s) {   // caller holds g_rw for writing; 0 = no memory, not inserted
    if (!sg_room()) return 0;
    atomic_fetch_add(&g_sg_gen, 1);
    int i = sg_find(s->lo) + 1; memmove(&g_sg[i + 1], &g_sg[i], (size_t)(g_nsg - i) * sizeof *g_sg); g_sg[i] = *s; g_sg[i].id = ++g_sg_id; g_nsg++;
    return 1;
}

// ---------- Swaps and the threads that meet them ----------
// The range being swapped (lo < hi while one runs) and the last few finished ones with their end times. Read in the fault handler: atomics, clock_gettime and sched_yield only.
// A fault taken during a swap can reach the hook just after the swap ended; a fault in a range that finished less than RECENT_NS ago is retried. The cost of a wrong claim
// (a page another hook owns, a real bad access) is at most RECENT_NS of retrying before that hook or the crash report sees it
enum { NRECENT = 8 };
static const uint64_t RECENT_NS = 50000000ull;
static _Atomic uintptr_t g_sw_lo, g_sw_hi;
static struct { _Atomic uintptr_t lo, hi; _Atomic uint64_t end; } g_recent[NRECENT];
static _Atomic unsigned g_nrecent;
static pthread_mutex_t g_swmu = PTHREAD_MUTEX_INITIALIZER;   // one swap at a time
static uint64_t mono_ns(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return (uint64_t)t.tv_sec * 1000000000ull + (uint64_t)t.tv_nsec; }
// 3DECKER-NX: the two ends are looked at again before the answer is no. One swap can end and another begin between the two reads; the old start with the new end then said that an address
// inside the new swap was in none, and a game thread that only had to wait became a crash (report #7427 has the state: pages read-only, no placed segment, no hook that claimed the write)
static int in_swap(uintptr_t a, uintptr_t b) {
    for (;;) {
        uintptr_t lo = atomic_load(&g_sw_lo), hi = atomic_load(&g_sw_hi);
        if (lo < hi && a < hi && b > lo) return 1;
        if (lo == atomic_load(&g_sw_lo) && hi == atomic_load(&g_sw_hi)) return 0;
    }
}
static _Atomic long g_sw_owner;   // the thread that runs the swap (gettid), 0 when none
// A fault the swap's own thread takes in its range is not a writer to hold back: nothing would end the swap, and the thread (with g_pl, the dirty tracker's hold and the swap's
// lock) would spin here for ever while every other thread that needs them stops too. It goes to the next hook and, unhandled, is a crash with a backtrace
static int swap_fault(void *addr, int is_write, void *uc) {
    (void)is_write; (void)uc; uintptr_t a = (uintptr_t)addr;
    if (in_swap(a, a + 1)) { if (atomic_load(&g_sw_owner) == (long)gettid()) return 0; while (in_swap(a, a + 1)) sched_yield(); return 1; }
    uint64_t t = mono_ns();
    for (int i = 0; i < NRECENT; i++) { uint64_t e = atomic_load(&g_recent[i].end); if (e && t - e < RECENT_NS && a >= atomic_load(&g_recent[i].lo) && a < atomic_load(&g_recent[i].hi)) return 1; }
    return 0;
}
static void swap_prep(void *addr, size_t len) { uintptr_t a = (uintptr_t)addr; if (atomic_load(&g_sw_owner) == (long)gettid()) return; while (len && in_swap(a, a + len)) sched_yield(); }
static uint64_t g_sw_reads;   // g_snap_reads at the swap's start (under g_swmu)
static void swap_nomark_begin(void);
// The swap's hooks go in before nvn_dirty's (hooks run in the order they were registered): mtl_pool_add registers them, and hle_nvn.c tracks a pool only after mtl_pool_add.
// A pool is no longer placed at mtl_pool_add, so the first swap can come long after the tracker's hooks
// The last swaps for the crash report (fault_explain): range, end time and the function that ran it (under g_swmu; read without a lock by the crash report only)
enum { NHIST = 64 };
static struct { uintptr_t lo, hi; uint64_t end; void *by; } g_swhist[NHIST]; static unsigned g_nswhist; static void *g_sw_by;
static void fault_explain(void *addr);
static void swap_hooks_once(void) { dm_fault_hook_register(swap_fault); dm_guest_write_prep_register(swap_prep); dm_fault_explain_register(fault_explain); }
static void swap_hooks(void) { static pthread_once_t o = PTHREAD_ONCE_INIT; pthread_once(&o, swap_hooks_once); }   // (every caller returns after they are in)
static __attribute__((noinline)) void swap_begin(uintptr_t lo, uintptr_t hi) {
    swap_hooks();
    pthread_mutex_lock(&g_swmu); atomic_store(&g_sw_hi, 0); atomic_store(&g_sw_lo, lo); atomic_store(&g_sw_owner, (long)gettid()); atomic_store(&g_sw_hi, hi);
    g_sw_by = __builtin_return_address(0);
    swap_nomark_begin();
}
static void swap_nomark_end(uintptr_t lo, uintptr_t hi, int exact);
static void swap_end_ok(int exact) { swap_nomark_end(atomic_load(&g_sw_lo), atomic_load(&g_sw_hi), exact); }
static void swap_end(void) {
    unsigned k = atomic_fetch_add(&g_nrecent, 1) % NRECENT;
    atomic_store(&g_recent[k].end, 0); atomic_store(&g_recent[k].lo, atomic_load(&g_sw_lo)); atomic_store(&g_recent[k].hi, atomic_load(&g_sw_hi)); atomic_store(&g_recent[k].end, mono_ns());
    { unsigned h = g_nswhist++ % NHIST; g_swhist[h].lo = atomic_load(&g_sw_lo); g_swhist[h].hi = atomic_load(&g_sw_hi); g_swhist[h].end = mono_ns(); g_swhist[h].by = g_sw_by; }
    atomic_store(&g_sw_hi, 0); atomic_store(&g_sw_lo, 0); atomic_store(&g_sw_owner, 0);
    pthread_mutex_unlock(&g_swmu);
}
// For the crash report: the placed segment holding the address, and the recorded swaps over it (newest first), each with the function that ran it as an offset in this
// library (llvm-addr2line on libnxhost_<title ID>.so names it). Read without locks: the process is ending
#include <dlfcn.h>
static void fault_explain(void *addr) {
    uintptr_t a = (uintptr_t)addr; int k = sg_find(a);
    if (k >= 0 && a < g_sg[k].hi) fprintf(stderr, "[dm] fault placed: segment %#lx-%#lx (%.1f MiB), %d references%s; %d segments\n", (unsigned long)g_sg[k].lo, (unsigned long)g_sg[k].hi,
                                          (g_sg[k].hi - g_sg[k].lo) / 1048576.0, g_sg[k].refs, g_sg[k].fd_alias ? ", exported alias" : "", g_nsg);
    else fprintf(stderr, "[dm] fault placed: in no placed segment (%d segments)\n", g_nsg);
    uint64_t now = mono_ns(); unsigned n = g_nswhist, shown = 0;
    for (unsigned i = 0; i < NHIST && i < n; i++) {
        unsigned h = (n - 1 - i) % NHIST;
        if (a < g_swhist[h].lo || a >= g_swhist[h].hi) continue;
        Dl_info di; uintptr_t off = 0; if (g_swhist[h].by && dladdr(g_swhist[h].by, &di) && di.dli_fbase) off = (uintptr_t)g_swhist[h].by - (uintptr_t)di.dli_fbase;
        fprintf(stderr, "[dm] fault placed: swap %u of the last %u over it: %#lx-%#lx, %.1f s ago, run from libnxhost+%#lx\n", i + 1, n < NHIST ? n : NHIST,
                (unsigned long)g_swhist[h].lo, (unsigned long)g_swhist[h].hi, (now - g_swhist[h].end) / 1e9, (unsigned long)off);
        if (++shown >= 6) break;
    }
    if (!shown) fprintf(stderr, "[dm] fault placed: none of the last %u swaps (of %u) covered it\n", n < NHIST ? n : NHIST, n);
}

// The protection of [lo, hi) page by page as /proc/self/maps has it: runs of one protection, -1 for unmapped. 0 = could not read it.
// The text is generated from the first mapping on, and the process has thousands (the dirty tracker's write protections split the pools' mappings): one read took
// 1-5 ms, which was 75 % of all placement time on the phone (2026-11-03, `placed memory: 2048 placements: … protections read 7525 ms (5691 lines … a read)`), and the
// game's loading threads place hundreds of small pools in one go (231 pools of 7.9 MB took 1,281 ms on DKB's StageScene threads while its main thread waited: a 1.7 s
// frame). The kernel's PROCMAP_QUERY ioctl would answer per address, but SELinux refuses it to apps (EACCES).
// So the text is read once into a snapshot of the guest address space's runs, and a read answers from it while no protection in its range changed since. Changes are
// seen where they are made: this library's mmap, munmap, mprotect and mremap (defined below over the system calls, so every caller in the host binds to them) mark the
// 256 KiB blocks (PBLK_SHIFT) they touch with a new generation after the call. A range any of whose blocks changed after the snapshot began is read again (the whole text,
// once). Nothing else maps into the guest block (it is one reservation the kernel never places other mappings in). A swap (place / unplace) is the one exception: its calls
// and the Vulkan driver's placed map (made and taken down by the driver's own mmap, which this library does not see) leave the range with the protections it had, so the swap
// makes them through sw_* (the system calls, unmarked) and marks its range at its end only when the end state may differ from what a snapshot holds (swap_end_ok).
// Hits (answers from a snapshot that was not read again for them) are checked against the text: the first 16, then every 64th; a difference turns the snapshot off for
// the run ([RED], with the range and the first run that differs). DM_VK_MAPS=1,cache=0: the text each time
typedef struct { uintptr_t lo, hi; int prot; } prun;
enum { MAXRUN = 64, MAXRUN_ = MAXRUN, PBLK_SHIFT = 18 };
static _Atomic uint64_t g_pgen = 1;
static _Atomic(_Atomic uint64_t *) g_pblk; static uintptr_t g_pg_lo, g_pg_hi;   // the guest block's generation per 256 KiB block (allocated at the first read)
// Snapshot reads begun and ended (+1 each: odd while one runs)
static _Atomic uint64_t g_snap_reads;
static void prot_mark(uintptr_t a, size_t n) {   // async-signal-safe (the dirty tracker unprotects in its fault handler): atomics only
    uint64_t g = atomic_fetch_add_explicit(&g_pgen, 1, memory_order_acq_rel) + 1;
    _Atomic uint64_t *b = atomic_load_explicit(&g_pblk, memory_order_acquire);
    if (!b || !n) return;
    uintptr_t lo = a > g_pg_lo ? a : g_pg_lo, hi = a + n < g_pg_hi ? a + n : g_pg_hi;
    for (uintptr_t x = lo; x < hi; x = ((x >> PBLK_SHIFT) + 1) << PBLK_SHIFT) {   // the block's generation only rises: a thread that took an older one and stores late must not hide a newer change
        _Atomic uint64_t *e = &b[(x - g_pg_lo) >> PBLK_SHIFT]; uint64_t o = atomic_load_explicit(e, memory_order_relaxed);
        while (o < g && !atomic_compare_exchange_weak_explicit(e, &o, g, memory_order_release, memory_order_relaxed)) {}
    }
}
// The swap's own memory calls (under g_swmu): the system calls without the mark. A failed one (a protection not put back, a range not mapped) sets g_sw_fail, and the swap
// marks its range at its end
static int g_sw_fail;
static long sw_mprotect(uintptr_t a, size_t n, int prot) { long r = syscall(__NR_mprotect, a, n, prot); if (r) g_sw_fail = 1; return r; }
// Anonymous pages over [a, a + n) of the guest block with the block's flags and name (plat_guestmap.h): they merge with their neighbours. Without MAP_NORESERVE the map had
// VM_ACCOUNT and no VM_NORESERVE, so every give-back left a mapping of its own for the process's life
static void *sw_mmap_fixed(uintptr_t a, size_t n) { long r = syscall(__NR_mmap, a, n, PROT_READ | PROT_WRITE, PLAT_GUEST_MAP | MAP_FIXED, -1, 0); if (r == -1 || r != (long)a) { g_sw_fail = 1; return MAP_FAILED; } plat_mem_name_guest((void *)r, n); return (void *)r; }
static int prot_runs_text(uintptr_t lo, uintptr_t hi, prun *out, int max);
#ifndef MAP_FIXED_NOREPLACE
#define MAP_FIXED_NOREPLACE 0x100000
#endif
// Before a swap maps its range again where the driver may have taken it down (unplace; place after a failed placed map): the range is reserved with MAP_FIXED_NOREPLACE,
// which the caller's fixed map then replaces. A free range takes the reservation. An occupied one (EEXIST):
// - freed = the Vulkan memory was freed (unplace): only the driver's reservation may be there, all of the range and PROT_NONE (a driver that keeps the range after an unmap
//   with VK_MEMORY_UNMAP_RESERVE_BIT_EXT). Anything else (a mapping with access, a part unmapped: another thread's mmap(NULL), the driver's or libc's, which this library
//   does not see, given all or part of the hole) is [RED]. The text read costs 1-5 ms, under g_swmu, and a driver that keeps its reservations (Turnip) answers EEXIST
//   on every give-back (some 200 pools at a level's end: up to a second). So the driver is learned (g_resv): when the first RESV_LEARN freed give-backs all find the
//   whole range PROT_NONE, the driver keeps its reservations, no hole can open, and the rest of the run takes the msync shortcut below; a probe that finds the range
//   free (the driver took it down: the Adreno driver), or a [RED] after a free while learning, keeps the text check for the run. Decided once, logged with the reservation's line of the text. The check does not
//   look at the line's name (whether Turnip's reservation is unnamed is not known here; the logged line shows it), so another PROT_NONE mapping filling the whole hole
//   (a scudo or ART reservation) would pass
// - not freed (place's failure path, the remap experiment): the range may still hold the old pages or the driver's map; all of it mapped (msync answers ENOMEM for any
//   unmapped page) is taken as that, a part unmapped is [RED].
// The fixed map then replaces what is there (the guest's range), but not silently. (The window itself stays open, see unplace)
static int maps_line(FILE *f, char *ln, int n, int *err);
static void maps_line_of(uintptr_t a, char *out, int n) {   // the line of the text that holds a, or ""
    out[0] = 0; FILE *f = fopen("/proc/self/maps", "re"); if (!f) return;
    char ln[512]; int err = 0;
    while (maps_line(f, ln, sizeof ln, &err)) { unsigned long x, y; if (sscanf(ln, "%lx-%lx", &x, &y) == 2 && a >= x && a < y) { snprintf(out, (size_t)n, "%s", ln); break; } }
    fclose(f); char *nl = strchr(out, '\n'); if (nl) *nl = 0;
}
enum { RESV_LEARN = 4 };
static int g_resv = -1, g_resv_n;   // the driver after a free: -1 not known yet, 0 takes the range down, 1 keeps its reservation (under g_swmu)
static void sw_hole_check(uintptr_t lo, size_t n, int freed, const char *what) {
    const int freed_in = freed;   // the caller's: the Vulkan memory was freed (freed is cleared below once the driver is known to keep its reservations)
    long r = syscall(__NR_mmap, lo, n, PROT_NONE, MAP_PRIVATE | MAP_ANONYMOUS | MAP_NORESERVE | MAP_FIXED_NOREPLACE, -1, 0);
    if (r == (long)lo) {
        if (freed && g_resv < 0) { g_resv = 0; VLOG("placed memory: the driver's vkFreeMemory takes a pool's range down: each give-back checks the range against the text when it finds it occupied"); }
        return;
    }
    if (r != -1) { syscall(__NR_munmap, r, n); return; }   // a kernel before 4.17 took the flag as a hint
    if (freed && g_resv == 1) freed = 0;   // the driver keeps its reservations: no hole after a free
    if (errno != EEXIST || (!freed && !msync((void *)lo, n, MS_ASYNC))) return;
    prun pr[MAXRUN]; int k = prot_runs_text(lo, lo + n, pr, MAXRUN), i = 0;
    while (i < k && pr[i].prot == (freed ? PROT_NONE : pr[i].prot) && pr[i].prot >= 0) i++;   // the first piece that is not the expected mapping
    if (k && i == k) {
        if (freed && g_resv < 0 && k == 1 && ++g_resv_n >= RESV_LEARN) {
            char ln[512]; maps_line_of(lo, ln, sizeof ln); g_resv = 1;
            VLOG("placed memory: the driver keeps a pool's range reserved after vkFreeMemory (%d give-backs; its line: %s): no hole can open, the range is no longer checked against the text", RESV_LEARN, ln);
        }
        return;
    }
    g_sw_fail = 1;
    // An intruder after a free, seen while still learning the driver: the run keeps the text check (a later run of whole-range reservations must not turn it off).
    // Only a give-back after vkFreeMemory whose text read gave the range's pieces (k > 0) counts: the not-freed paths (place's failure path, a give-back whose wait
    // failed, DM_VK_UNPLACE_REMAP) and a failed text read say nothing about what the driver leaves after a free
    if (freed_in && k > 0 && g_resv < 0) {
        g_resv = 0; VLOG("placed memory: another mapping was found in a pool's range after vkFreeMemory while learning the driver: each give-back keeps checking the range against the text");
    }
    static _Atomic int nr; if (atomic_fetch_add(&nr, 1) < 8)
        VRED("%s %#lx+%#zx: the range is not as the driver left it (another mapping took all or part of it while it was not mapped; first odd piece %#lx-%#lx prot %d, %d pieces): the guest's pages replace it",
             what, (unsigned long)lo, n, i < k ? (unsigned long)pr[i].lo : 0ul, i < k ? (unsigned long)pr[i].hi : 0ul, i < k ? pr[i].prot : -2, k);
}
static void swap_nomark_begin(void) { g_sw_reads = atomic_load(&g_snap_reads); g_sw_fail = 0; }
// exact = the swap knows the range's protections and put them all back. Marked otherwise, when a call failed, or when a snapshot read ran during any part of the swap
// (it may hold the swap's passing read-only state): one began or ended meanwhile (the count moved), or one runs now (odd: it began before the swap and is still reading)
static void swap_nomark_end(uintptr_t lo, uintptr_t hi, int exact) {
    uint64_t r = atomic_load(&g_snap_reads);
    if (!exact || g_sw_fail || r != g_sw_reads || (r & 1)) prot_mark(lo, hi - lo);
}
// The memory calls of this library: the system call, then the mark (after it, so a snapshot read meanwhile is older than the mark)
// (A failed MAP_FIXED mmap or MREMAP_FIXED mremap may have unmapped its target already: marked too)
void *mmap(void *a, size_t n, int prot, int fl, int fd, off_t off) {
    long r = syscall(__NR_mmap, a, n, prot, fl, fd, off);
    if (r == -1) { if (fl & MAP_FIXED) prot_mark((uintptr_t)a, n); return MAP_FAILED; }
    prot_mark((uintptr_t)r, n); return (void *)r;
}
void *mmap64(void *a, size_t n, int prot, int fl, int fd, off64_t off) { return mmap(a, n, prot, fl, fd, (off_t)off); }
int munmap(void *a, size_t n) { long r = syscall(__NR_munmap, a, n); prot_mark((uintptr_t)a, n); return (int)r; }
int mprotect(void *a, size_t n, int prot) { long r = syscall(__NR_mprotect, a, n, prot); prot_mark((uintptr_t)a, n); return (int)r; }
void *mremap(void *a, size_t n, size_t nn, int fl, ...) {
    void *to = NULL; if (fl & MREMAP_FIXED) { va_list ap; va_start(ap, fl); to = va_arg(ap, void *); va_end(ap); }
    long r = syscall(__NR_mremap, a, n, nn, fl, to); prot_mark((uintptr_t)a, n);
    if (r == -1) { if (to) prot_mark((uintptr_t)to, nn); return MAP_FAILED; }
    prot_mark((uintptr_t)r, nn); return (void *)r;
}
static int prot_runs_text(uintptr_t lo, uintptr_t hi, prun *out, int max);
static uint64_t g_maps_lines;   // lines of /proc/self/maps read (placement phases, below)
static struct { prun *r; int n, cap; uint64_t gen; int ok, off; } g_snap;   // under g_snapmu
static pthread_mutex_t g_snapmu = PTHREAD_MUTEX_INITIALIZER;
// One line of /proc/self/maps into ln (a line longer than ln: its start, the rest skipped); 0 at the end or on an error (*err)
static int maps_line(FILE *f, char *ln, int n, int *err) {
    if (!fgets(ln, n, f)) { *err = ferror(f) != 0; return 0; }
    if (!strchr(ln, '\n')) { int c; while ((c = getc(f)) != EOF && c != '\n') {} if (ferror(f)) { *err = 1; return 0; } }
    return 1;
}
static int snap_read(void) {   // the guest block's runs from the text; caller holds g_snapmu. 0 = no snapshot (none is used until a read succeeds)
    g_snap.ok = 0;
    if (!atomic_load(&g_pblk)) {
        uint8_t *gb; size_t gs; void svc_guest_space(uint8_t **base, size_t *size); svc_guest_space(&gb, &gs);   // 3DECKER-NX: a 32-bit game's memory, as the standard tree (abda70601)
        if (!gb || !gs) return 0;
        g_pg_lo = (uintptr_t)gb & ~(((uintptr_t)1 << PBLK_SHIFT) - 1); g_pg_hi = (uintptr_t)gb + gs;
        _Atomic uint64_t *b = calloc(((g_pg_hi - g_pg_lo) >> PBLK_SHIFT) + 1, sizeof *b); if (!b) return 0;
        atomic_store_explicit(&g_pblk, b, memory_order_release);
    }
    atomic_fetch_add(&g_snap_reads, 1);
    uint64_t g0 = atomic_load_explicit(&g_pgen, memory_order_acquire);
    FILE *f = fopen("/proc/self/maps", "re"); if (!f) { atomic_fetch_add(&g_snap_reads, 1); return 0; }
    char ln[512]; int err = 0, ok = 1; g_snap.n = 0;
    while (maps_line(f, ln, sizeof ln, &err)) {
        unsigned long a, b; char pm[8];
        if (sscanf(ln, "%lx-%lx %7s", &a, &b, pm) != 3 || b <= g_pg_lo) continue;
        if (a >= g_pg_hi) break;
        int p = (pm[0] == 'r' ? PROT_READ : 0) | (pm[1] == 'w' ? PROT_WRITE : 0) | (pm[2] == 'x' ? PROT_EXEC : 0);
        if (g_snap.n && g_snap.r[g_snap.n - 1].prot == p && g_snap.r[g_snap.n - 1].hi == a) { g_snap.r[g_snap.n - 1].hi = b; continue; }
        if (g_snap.n == g_snap.cap) { int nc = g_snap.cap ? 2 * g_snap.cap : 4096; prun *nr = realloc(g_snap.r, (size_t)nc * sizeof *nr); if (!nr) { ok = 0; break; } g_snap.r = nr; g_snap.cap = nc; }
        g_snap.r[g_snap.n++] = (prun){a, b, p};
    }
    fclose(f);
    atomic_fetch_add(&g_snap_reads, 1);
    if (!ok || err) { g_snap.n = 0; return 0; }   // a truncated snapshot would answer "unmapped" for the rest (and the copy would zero those bytes)
    // A mark of generation g <= g0 took its number before g0 was loaded, after its call (prot_mark runs after the system call; the fetch_add and this acquire load are
    // ordered on g_pgen), so the text read after the load already shows that change: only marks above g0 make the snapshot stale. (With g0 itself the bound, the mark
    // that took g0 made every snapshot read right after it stale: a second read for nothing.)
    g_snap.gen = g0 + 1; g_snap.ok = 1;
    return 1;
}
static int snap_valid(uintptr_t lo, uintptr_t hi) {   // no block of [lo, hi) changed since the snapshot began (marked g_snap.gen or later)
    _Atomic uint64_t *b = atomic_load_explicit(&g_pblk, memory_order_acquire);
    if (!g_snap.ok || !b || lo < g_pg_lo || hi > g_pg_hi) return 0;
    for (uintptr_t x = lo; x < hi; x = ((x >> PBLK_SHIFT) + 1) << PBLK_SHIFT) if (atomic_load_explicit(&b[(x - g_pg_lo) >> PBLK_SHIFT], memory_order_acquire) >= g_snap.gen) return 0;
    return 1;
}
static int snap_runs(uintptr_t lo, uintptr_t hi, prun *out, int max) {   // [lo, hi) from the snapshot; 0 = more than max runs
    int a = 0, z = g_snap.n;   // the first run ending after lo
    while (a < z) { int m = (a + z) / 2; if (g_snap.r[m].hi <= lo) a = m + 1; else z = m; }
    int n = 0; uintptr_t at = lo;
    for (int i = a; i < g_snap.n && at < hi; i++) {
        const prun *r = &g_snap.r[i]; if (r->lo >= hi) break;
        if (r->lo > at) { if (n == max) return 0; out[n++] = (prun){at, r->lo, -1}; at = r->lo; }
        uintptr_t e = r->hi < hi ? r->hi : hi;
        if (n && out[n - 1].prot == r->prot && out[n - 1].hi == at) out[n - 1].hi = e; else { if (n == max) return 0; out[n++] = (prun){at, e, r->prot}; }
        at = e;
    }
    if (at < hi) { if (n == max) return 0; out[n++] = (prun){at, hi, -1}; }
    return n;
}
static int prot_runs(uintptr_t lo, uintptr_t hi, prun *out, int max) {
    if (!VKA_ENV_OPT("DM_VK_MAPS", "cache", 1)) return prot_runs_text(lo, hi, out, max);
    pthread_mutex_lock(&g_snapmu);
    static uint64_t nuse, nread, nhit; static int nfail;
    if (g_snap.off) { pthread_mutex_unlock(&g_snapmu); return prot_runs_text(lo, hi, out, max); }
    int hit = 1;
    if (!snap_valid(lo, hi)) {
        int rd = snap_read();
        if (rd) nfail = 0;
        else if (++nfail >= 8) { g_snap.off = 1; VRED("placed memory: the protections snapshot could not be read 8 times in a row: read from the text from now on"); }   // (else every answer reads the text twice)
        if (rd && (lo < g_pg_lo || hi > g_pg_hi)) VRED_ONCE("placed memory: %#lx-%#lx lies outside the game's memory %#lx-%#lx: its protections are read from the text each time (slow loads)",
                                                            (unsigned long)lo, (unsigned long)hi, (unsigned long)g_pg_lo, (unsigned long)g_pg_hi);
        if (!rd || !snap_valid(lo, hi)) { pthread_mutex_unlock(&g_snapmu); return prot_runs_text(lo, hi, out, max); }
        nread++; hit = 0;
    }
    int n = snap_runs(lo, hi, out, max); nuse++;
    // The check against the text, on hits only (a fresh read cannot be stale): the first 16, then every 64th. A difference is looked at up to 3 more times, 50 us apart:
    // another thread's call can be in the text before its mark (nvn_dirty's mprotect, then prot_mark); a later look finds it marked (snap_valid fails), which is no fault
    if (hit && (++nhit <= 16 || !(nhit & 63))) {
        prun o2[MAXRUN_]; int n2 = 0, d = 0, differs = 0;
        for (int pass = 0; pass < 4; pass++) {
            if (pass) { struct timespec ts = {0, 50000}; nanosleep(&ts, NULL); }
            n2 = prot_runs_text(lo, hi, o2, MAXRUN_);
            d = 0; while (d < n && d < n2 && out[d].lo == o2[d].lo && out[d].hi == o2[d].hi && out[d].prot == o2[d].prot) d++;   // the first run that differs (by field: prun has padding)
            differs = n2 && (d < n || d < n2);
            if (!differs || !snap_valid(lo, hi)) break;
        }
        if (differs && !snap_valid(lo, hi)) { memcpy(out, o2, (size_t)n2 * sizeof *out); n = n2; }   // changed meanwhile: the text's answer
        else if (differs) {
            g_snap.off = 1;
            VRED("placed memory: the protections snapshot of %#lx-%#lx (%d runs) differs from /proc/self/maps (%d runs) from run %d on: snapshot %#lx-%#lx prot %d, text %#lx-%#lx prot %d; read from the text from now on",
                 (unsigned long)lo, (unsigned long)hi, n, n2, d, d < n ? (unsigned long)out[d].lo : 0ul, d < n ? (unsigned long)out[d].hi : 0ul, d < n ? out[d].prot : -2,
                 d < n2 ? (unsigned long)o2[d].lo : 0ul, d < n2 ? (unsigned long)o2[d].hi : 0ul, d < n2 ? o2[d].prot : -2);
            memcpy(out, o2, (size_t)n2 * sizeof *out); n = n2;
        }
    }
    if (nuse == 64 || !(nuse & 4095)) VLOG("placed memory: protections from the snapshot, %llu reads of the text for %llu answers (%llu hits)", (unsigned long long)nread, (unsigned long long)nuse, (unsigned long long)nhit);
    pthread_mutex_unlock(&g_snapmu);
    return n;
}
static int prot_runs_text(uintptr_t lo, uintptr_t hi, prun *out, int max) {
    FILE *f = fopen("/proc/self/maps", "re"); if (!f) return 0;
    char ln[512]; int n = 0, err = 0; uintptr_t at = lo;
    while (at < hi && maps_line(f, ln, sizeof ln, &err)) {
        g_maps_lines++;
        unsigned long a, b; char pm[8];
        if (sscanf(ln, "%lx-%lx %7s", &a, &b, pm) != 3 || b <= at) continue;
        if (a >= hi) break;
        if (a > at) { if (n == max) break; out[n++] = (prun){at, a, -1}; at = a; }
        int p = (pm[0] == 'r' ? PROT_READ : 0) | (pm[1] == 'w' ? PROT_WRITE : 0) | (pm[2] == 'x' ? PROT_EXEC : 0);
        uintptr_t e = b < hi ? b : hi;
        if (n && out[n - 1].prot == p && out[n - 1].hi == at) out[n - 1].hi = e; else { if (n == max) break; out[n++] = (prun){at, e, p}; }
        at = e;
    }
    fclose(f);
    if (err) return 0;
    if (at < hi && n < max) out[n++] = (prun){at, hi, -1};
    return at >= hi || (n && out[n - 1].hi == hi) ? n : 0;
}

// The swap's protection changes (sw_mprotect: unmarked, failures noted). A swap maps its whole range read-write, so it leaves the range as a snapshot has it only when every
// run was mapped (no -1 run, which the new map fills) and the runs were read at all (prot_known)
static void prot_apply(const prun *r, int n) { for (int i = 0; i < n; i++) if (r[i].prot >= 0 && r[i].prot != (PROT_READ | PROT_WRITE)) sw_mprotect(r[i].lo, r[i].hi - r[i].lo, r[i].prot); }
static void prot_readonly(const prun *r, int n) { for (int i = 0; i < n; i++) if (r[i].prot >= 0 && (r[i].prot & PROT_WRITE)) sw_mprotect(r[i].lo, r[i].hi - r[i].lo, r[i].prot & ~PROT_WRITE); }
// Place and unplace read the runs before swap_begin and put them back at the end, so a protection the dirty tracker (nvn_dirty.c) changed in the range in between would be
// undone (a page it unprotected made read-only again: state NONE, read-only, a writer spins; one it protected made writable: its writes missed). Placing, the tracker is
// held over the range (nvn_dirty_hold: its protected pages released, none protected until the swap ends), since a pool is placed when the GPU first gets an address in it
// (mtl_pool_need), and its textures may be tracked by then. Unplace waits for fences before holding the tracker (the replay thread protects pages while advancing fences),
// then holds nvn_dirty_hold across prot_runs..swap_end so a concurrent unprotect or pool reuse cannot be overwritten with a stale PROT_READ (#1444).
// Open (narrow): the guest's permission SVCs on pool memory (vka_mem_release over a live pool no longer unplaces: the segment stays as a hole, and the release waits for a give-back already running over its range)
static int prot_known(prun *r, int *n, uintptr_t lo, uintptr_t hi) {   // 1 = the runs were read and all are mapped; with none read, [lo, hi) read-write is assumed (0)
    if (!*n) { r[0] = (prun){lo, hi, PROT_READ | PROT_WRITE}; *n = 1; return 0; }
    for (int i = 0; i < *n; i++) if (r[i].prot < 0) return 0;
    return 1;
}

// ---------- Placing and giving back ----------
static VkBuffer seg_buffer(VkDeviceSize n) {
    VkBufferCreateInfo bi = {VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO, .size = n,
        .usage = VK_BUFFER_USAGE_TRANSFER_SRC_BIT | VK_BUFFER_USAGE_TRANSFER_DST_BIT | VK_BUFFER_USAGE_UNIFORM_BUFFER_BIT | VK_BUFFER_USAGE_STORAGE_BUFFER_BIT |
                 VK_BUFFER_USAGE_INDEX_BUFFER_BIT | VK_BUFFER_USAGE_VERTEX_BUFFER_BIT | VK_BUFFER_USAGE_INDIRECT_BUFFER_BIT |
                 VK_BUFFER_USAGE_UNIFORM_TEXEL_BUFFER_BIT | VK_BUFFER_USAGE_STORAGE_TEXEL_BUFFER_BIT | (V.bda ? VK_BUFFER_USAGE_SHADER_DEVICE_ADDRESS_BIT : 0)};
    VkBuffer b = VK_NULL_HANDLE; VkResult r = vk.vkCreateBuffer(V.dev, &bi, NULL, &b);
    return r ? VK_NULL_HANDLE : b;
}
static void unmap_placed(VkDeviceMemory m) { VkMemoryUnmapInfoKHR ui = {VK_STRUCTURE_TYPE_MEMORY_UNMAP_INFO_KHR, .flags = V.unmap_reserve ? VK_MEMORY_UNMAP_RESERVE_BIT_EXT : 0, .memory = m}; vk.vkUnmapMemory2KHR(V.dev, &ui); }
// Diagnostic for the maps outside the guest block (issue #265: on Qualcomm's driver its /dev/kgsl maps there grew to 16,700, about what placed memory holds in bytes,
// several times its segments in count): whether the driver keeps the CPU map of a memory (the one a placement or a join copies through, made where the driver likes)
// after vkUnmapMemory. Its first page still mapped (msync answers 0, ENOMEM when nothing is mapped there) counts as kept. Counted, never changed: a map the driver keeps
// is the driver's to reuse. Reported in the maps thread's line ("CPU maps kept after vkUnmapMemory K of N")
static _Atomic uint64_t g_um_n, g_um_kept;
static void unmap_note(const void *p) { if (!p) return; atomic_fetch_add(&g_um_n, 1); if (!msync((void *)((uintptr_t)p & ~(vkfb_host_page() - 1)), 4096, MS_ASYNC)) atomic_fetch_add(&g_um_kept, 1); }
static void copy_readable(uint8_t *to, uintptr_t lo, const prun *r, int n) {   // the readable runs of [lo, ...) into to; the rest zero
    for (int i = 0; i < n; i++) { uint8_t *d = to + (r[i].lo - lo); size_t k = r[i].hi - r[i].lo; if (r[i].prot >= 0 && (r[i].prot & PROT_READ)) memcpy(d, (const void *)r[i].lo, k); else memset(d, 0, k); }
}

// Every page of a new placed map is faulted in at once, while the map is still one mapping. The Adreno 840's kernel driver (kgsl) fills a page of its mapping on the first
// touch, and in a mapping that mprotect has split it takes the page at the touch's distance from the start of that piece, not from the start of the allocation: after the dirty
// tracker had write-protected a texture's pages (nvn_dirty.c; each protection splits the mapping), the first touch of a page past such a split read and wrote the allocation's
// first pages instead of its own. The game's writes went to the wrong memory, the GPU read zeros where the CPU had written, and the CPU read another texture's bytes: Donkey Kong
// Bananza's textures uploaded with blocks of other textures (ASTC 5x4 storage holding 8x8 blocks, which the Adreno decodes to NaN: black cores with white bloom on lamps, rocks
// and signs; magenta and wrong colours elsewhere). A page already in the page table keeps its page through any split, so none is left to be filled later (measured with
// DM_VK_NANSCAN's placed memory test, vka_tex.c ptest). The driver's memory is committed when allocated, so this commits nothing more
// No log line here: it runs inside the swap, with the dirty tracker held (nvn_dirty_hold), and a log line takes stderr's lock, which another thread may hold while it waits
// for the tracker: the game thread's frame statistics hold it while their arguments are read (the texture counts wait for the replay's texture lock), and the replay thread
// holds that lock while it waits for the tracker (nvn_dirty_protect). Pokemon Pokopia stopped there, every thread and the log with it. prefault_line logs after the swap
static uint64_t g_pf_ns, g_pf_bytes; static int g_pf_nlog, g_pf_refused;
static void prefault_line(void) {
    static int nr; if (g_pf_refused && !nr++) VLOG("placed memory: MADV_POPULATE_READ refused (errno %d): pages touched one by one", g_pf_refused);
    if (g_pf_nlog < 4 || !(g_pf_nlog & 255)) VLOG("placed memory: %.1f MiB faulted in so far, %.1f ms", g_pf_bytes / 1048576.0, g_pf_ns / 1e6); }   // (caller holds g_pl)
static void prefault(uintptr_t lo, uintptr_t hi) {
    uint64_t t0 = mono_ns();
#ifndef MADV_POPULATE_READ
#define MADV_POPULATE_READ 22
#endif
    if (madvise((void *)lo, hi - lo, MADV_POPULATE_READ)) { g_pf_refused = errno ? errno : -1;
        for (uintptr_t a = lo; a < hi; a += 4096) (void)*(volatile const uint8_t *)a; }
    g_pf_ns += mono_ns() - t0; g_pf_bytes += hi - lo; g_pf_nlog++;
}

// The exported alias's GPU coherence, once at the first exported-alias placement (logged): vka_fd_probe checks only that the CPU sees the same bytes through the driver's
// map and the host's alias. Here the GPU fills a 64 KiB exported buffer and the CPU reads it through an alias, then the CPU writes through the alias and the GPU copies
// it into a host-visible buffer of the guest kind. A count under 16384 on either side means the alias does not see the GPU's writes (or the GPU the CPU's) without more:
// Kirby and the Forgotten Land on the Adreno 740's system driver never builds its title background (954 pipelines and 11 compute on Turnip at the title, 140 and 0
// there), as if a value the GPU writes and the game polls for never arrives (2026-11-13; open)
static void fd_alias_gpu_probe(void) {
    static int done; if (done) return; done = 1;
    const size_t n = 65536, nw = n / 4; vka_fd_memory ex; VkResult r = vka_fd_create(&vk, V.pd, V.dev, &V.memp, n, V.bda, &ex);
    if (r) { VLOG("exported alias GPU probe: no allocation (%d)", r); return; }
    volatile uint32_t *al = mmap(NULL, n, PROT_READ | PROT_WRITE, MAP_SHARED, ex.fd, 0);
    VkBuffer sb = VK_NULL_HANDLE; VkDeviceMemory sm = VK_NULL_HANDLE; volatile uint32_t *sp = NULL; VkCommandPool cp = VK_NULL_HANDLE; VkCommandBuffer cb = VK_NULL_HANDLE; VkFence fe = VK_NULL_HANDLE;
    int gpu_seen = -1, drv_seen = -1, cpu_seen = -1;
    if (al == MAP_FAILED) { VLOG("exported alias GPU probe: alias mmap failed (errno %d)", errno); vka_fd_destroy(&vk, V.dev, &ex); return; }
    VkBufferCreateInfo bi = {VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO, .size = n, .usage = VK_BUFFER_USAGE_TRANSFER_DST_BIT};
    r = vk.vkCreateBuffer(V.dev, &bi, NULL, &sb);
    VkMemoryRequirements mr = {0}; if (!r) vk.vkGetBufferMemoryRequirements(V.dev, sb, &mr);
    uint32_t t = vka_mem_type(mr.memoryTypeBits, VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT | VK_MEMORY_PROPERTY_HOST_COHERENT_BIT, 0);
    VkMemoryAllocateInfo ai = {VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO, .allocationSize = mr.size, .memoryTypeIndex = t};
    if (!r && t == UINT32_MAX) r = VK_ERROR_FEATURE_NOT_PRESENT;
    if (!r) r = vk.vkAllocateMemory(V.dev, &ai, NULL, &sm);
    if (!r) r = vk.vkBindBufferMemory(V.dev, sb, sm, 0);
    void *spv = NULL; if (!r) r = vk.vkMapMemory(V.dev, sm, 0, VK_WHOLE_SIZE, 0, &spv); sp = spv;
    VkCommandPoolCreateInfo pi = {VK_STRUCTURE_TYPE_COMMAND_POOL_CREATE_INFO, .flags = VK_COMMAND_POOL_CREATE_RESET_COMMAND_BUFFER_BIT, .queueFamilyIndex = V.qf};
    if (!r) r = vk.vkCreateCommandPool(V.dev, &pi, NULL, &cp);
    VkCommandBufferAllocateInfo ca = {VK_STRUCTURE_TYPE_COMMAND_BUFFER_ALLOCATE_INFO, .commandPool = cp, .level = VK_COMMAND_BUFFER_LEVEL_PRIMARY, .commandBufferCount = 1};
    if (!r) r = vk.vkAllocateCommandBuffers(V.dev, &ca, &cb);
    VkFenceCreateInfo fi = {VK_STRUCTURE_TYPE_FENCE_CREATE_INFO};
    if (!r) r = vk.vkCreateFence(V.dev, &fi, NULL, &fe);
    for (int pass = 0; pass < 2 && !r; pass++) {   // 0: the GPU fills, the CPU reads through the alias; 1: the CPU writes through the alias, the GPU copies
        if (pass == 0) for (size_t i = 0; i < nw; i++) al[i] = 0;
        else for (size_t i = 0; i < nw; i++) { al[i] = (uint32_t)i ^ 0x3c3c5a5au; sp[i] = 0; }
        VkCommandBufferBeginInfo cbi = {VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO, .flags = VK_COMMAND_BUFFER_USAGE_ONE_TIME_SUBMIT_BIT};
        vk.vkResetCommandBuffer(cb, 0); vk.vkBeginCommandBuffer(cb, &cbi);
        if (pass == 0) vk.vkCmdFillBuffer(cb, ex.buf, 0, n, 0xa5a5a5a5u);
        else { VkBufferCopy c = {0, 0, n}; vk.vkCmdCopyBuffer(cb, ex.buf, sb, 1, &c); }
        VkMemoryBarrier mb = {VK_STRUCTURE_TYPE_MEMORY_BARRIER, .srcAccessMask = VK_ACCESS_TRANSFER_WRITE_BIT, .dstAccessMask = VK_ACCESS_HOST_READ_BIT};
        vk.vkCmdPipelineBarrier(cb, VK_PIPELINE_STAGE_TRANSFER_BIT, VK_PIPELINE_STAGE_HOST_BIT, 0, 1, &mb, 0, NULL, 0, NULL);
        vk.vkEndCommandBuffer(cb);
        VkSubmitInfo si = {VK_STRUCTURE_TYPE_SUBMIT_INFO, .commandBufferCount = 1, .pCommandBuffers = &cb};
        vk.vkResetFences(V.dev, 1, &fe);
        pthread_mutex_lock(&V.qmu); r = vk.vkQueueSubmit(V.q, 1, &si, fe); pthread_mutex_unlock(&V.qmu);
        if (!r) r = vk.vkWaitForFences(V.dev, 1, &fe, VK_TRUE, 2000000000ull);
        if (r) break;
        if (pass == 0) { gpu_seen = drv_seen = 0; const volatile uint32_t *dm = ex.mapped; for (size_t i = 0; i < nw; i++) { gpu_seen += al[i] == 0xa5a5a5a5u; drv_seen += dm[i] == 0xa5a5a5a5u; } }
        else { cpu_seen = 0; for (size_t i = 0; i < nw; i++) cpu_seen += sp[i] == ((uint32_t)i ^ 0x3c3c5a5au); }
    }
    if (r) VLOG("exported alias GPU probe: failed (%d)", r);
    else if (gpu_seen == (int)nw && cpu_seen == (int)nw) VLOG("exported alias GPU probe: coherent both ways (the GPU's writes seen through the alias, the CPU's through the alias seen by the GPU; %zu words)", nw);
    else VRED("exported alias GPU probe: NOT coherent: the GPU's writes seen through the alias in %d of %zu words (through the driver's own map %d), the CPU's writes through the alias seen by the GPU in %d",
              gpu_seen, nw, drv_seen, cpu_seen);
    if (fe) vk.vkDestroyFence(V.dev, fe, NULL);
    if (sb) vk.vkDestroyBuffer(V.dev, sb, NULL);
    if (sm) vk.vkFreeMemory(V.dev, sm, NULL);
    munmap((void *)al, n); vka_fd_destroy(&vk, V.dev, &ex);   // (the pool and its command buffer stay: one of each for the run)
}
// Place [lo, hi) (no segment overlaps it; caller holds g_pl). 1 = placed, 0 = failed with the range as it was; *grow = the size the driver wants when it is larger than the range
// Where a placement's time goes (logged every 256 placements): buffer and allocation, the protections read, the copy, the maps, the prefault, the protections put back
static uint64_t g_ph[6], g_ph_n;
static __thread uint64_t t_place_bytes, t_pend_ns;   // this thread's bytes placed and time in pend_wait (mtl_pool_add's attribution: other threads place while it waits)
static void mali_range_align(VkDeviceSize off, VkDeviceSize len, VkDeviceSize alloc_sz, VkDeviceSize *out_off, VkDeviceSize *out_sz) {
    VkDeviceSize atom = V.props.limits.nonCoherentAtomSize;
    if (atom <= 1 || (atom & (atom - 1))) atom = atom <= 1 ? 1 : 256;
    VkDeviceSize a = off & ~(atom - 1);
    VkDeviceSize end = off + len;
    VkDeviceSize e = (end + atom - 1) & ~(atom - 1);
    *out_off = a;
    *out_sz = (e >= alloc_sz) ? VK_WHOLE_SIZE : (e - a);
}
static VkResult mali_flush_range(VkDeviceMemory mem, VkDeviceSize off, VkDeviceSize len, VkDeviceSize alloc_sz) {
    VkDeviceSize a, sz;
    mali_range_align(off, len, alloc_sz, &a, &sz);
    VkMappedMemoryRange mr = {VK_STRUCTURE_TYPE_MAPPED_MEMORY_RANGE, .memory = mem, .offset = a, .size = sz};
    return vk.vkFlushMappedMemoryRanges(V.dev, 1, &mr);
}
static VkResult mali_inval_range(VkDeviceMemory mem, VkDeviceSize off, VkDeviceSize len, VkDeviceSize alloc_sz) {
    VkDeviceSize a, sz;
    mali_range_align(off, len, alloc_sz, &a, &sz);
    VkMappedMemoryRange mr = {VK_STRUCTURE_TYPE_MAPPED_MEMORY_RANGE, .memory = mem, .offset = a, .size = sz};
    return vk.vkInvalidateMappedMemoryRanges(V.dev, 1, &mr);
}
static void mali_inval_boundary_atoms(VkDeviceMemory mem, VkDeviceSize off, VkDeviceSize len, VkDeviceSize alloc_sz) {
    VkDeviceSize atom = V.props.limits.nonCoherentAtomSize;
    if (atom <= 1 || (atom & (atom - 1))) return;
    VkMappedMemoryRange r[2];
    uint32_t n = 0;
    VkDeviceSize a = off & ~(atom - 1);
    if (off != a) {
        VkDeviceSize sz = (a + atom >= alloc_sz) ? VK_WHOLE_SIZE : atom;
        r[n++] = (VkMappedMemoryRange){VK_STRUCTURE_TYPE_MAPPED_MEMORY_RANGE, .memory = mem, .offset = a, .size = sz};
    }
    VkDeviceSize end = off + len;
    VkDeviceSize e_down = end & ~(atom - 1);
    if (end != e_down && e_down != a) {
        VkDeviceSize sz = (e_down + atom >= alloc_sz) ? VK_WHOLE_SIZE : atom;
        r[n++] = (VkMappedMemoryRange){VK_STRUCTURE_TYPE_MAPPED_MEMORY_RANGE, .memory = mem, .offset = e_down, .size = sz};
    }
    if (n) vk.vkInvalidateMappedMemoryRanges(V.dev, n, r);
}

#include "vka_ahb_alias.h"   // 3DECKER-NX: DM_VK_AHB_ALIAS
static int lock_whole(void) { static int v = -1; if (v < 0) { v = VKA_ENV("DM_VK_MEM_LOCK_WHOLE", 0) != 0; if (v) VLOG("DM_VK_MEM_LOCK_WHOLE=1: placements hold the segment table's write lock (lookups wait for them)"); } return v; }   // (Mali: kept over Peanuts 0.2.0)
// 3DECKER-NX: after Peanuts #3995 (GPL-3.0), with alloc_refused, ref_note and ref_held: a pool the driver refused memory for once stayed out of the GPU's sight for the whole run
// The smallest allocation the driver refused since this thread's place_pool began (0: none). Nothing of the range was touched by then, and the same allocation may be
// given once other memory is freed, so mtl_pool_need tries it again; the other failures (the memory's type or size, the placed map) are of the pool or the driver and stay
static __thread uint64_t t_refused;
static void alloc_refused(VkDeviceSize n) { if ((n <= V.max_alloc || !V.max_alloc) && (!t_refused || n < t_refused)) t_refused = n; }   // (a larger one goes in pieces next, cover)
static int place(uintptr_t lo, uintptr_t hi, VkDeviceSize *grow) {
    VkDeviceSize n = hi - lo; seg_t s = {lo, hi, .refs = 1}; VkResult r; uint64_t p0 = mono_ns(), p1, p2, p3, p4, p5;
    if (g_nsg == g_sgcap) {   // the table's room first: the insert below comes after the range is replaced. Segments are added only under g_pl, which the caller holds, so the room stays
        pthread_rwlock_wrlock(&g_rw); int room = sg_room(); pthread_rwlock_unlock(&g_rw);
        if (!room) { VRED("pool memory %#lx+%#llx: no memory for the segment table: not placed", (unsigned long)lo, (unsigned long long)n); return 0; }
    }
    // Mali shadow/staging buffer path (DM_VK_MALI_STAGING=1): allocate a host-visible shadow buffer and copy guest RAM into it.
    // The guest address [lo, hi) is never remapped or mprotect'd: Rule 1 (no HLE/CPU loader interference) is strictly observed.
    vka_fd_memory exported = {.fd = -1};
    if (V.mali_staging && ahb_take(lo, hi, &exported, &s.ahb)) { s.buf = exported.buf; s.mem = exported.mem; s.fd_alias = 1; }   // 3DECKER-NX: the buffer goes under the guest's own address below, as an exported alias does
    else if (V.mali_staging) {
        if (!(s.buf = seg_buffer(n))) { alloc_refused(n); VRED("pool memory %#lx+%#llx: Mali shadow buffer vkCreateBuffer failed", (unsigned long)lo, (unsigned long long)n); return 0; }
        VkMemoryRequirements mr; vk.vkGetBufferMemoryRequirements(V.dev, s.buf, &mr);
        int want_cached = VKA_ENV("DM_VK_MALI_HOST_CACHED", V.mali_policy >= 2 ? 1 : 0) != 0;
        uint32_t mt = UINT32_MAX, mt_cached = UINT32_MAX;
        for (uint32_t i = 0; i < V.memp.memoryTypeCount; i++) {
            if (!(mr.memoryTypeBits >> i & 1)) continue;
            VkMemoryPropertyFlags f = V.memp.memoryTypes[i].propertyFlags;
            if (want_cached && mt_cached == UINT32_MAX &&
                (f & (VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT | VK_MEMORY_PROPERTY_HOST_CACHED_BIT)) ==
                     (VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT | VK_MEMORY_PROPERTY_HOST_CACHED_BIT)) mt_cached = i;
            if (mt == UINT32_MAX &&
                (f & (VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT | VK_MEMORY_PROPERTY_HOST_COHERENT_BIT)) ==
                     (VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT | VK_MEMORY_PROPERTY_HOST_COHERENT_BIT)) mt = i;
        }
        if (want_cached && mt_cached != UINT32_MAX) {
            mt = mt_cached;
            s.mali_cached = !(V.memp.memoryTypes[mt].propertyFlags & VK_MEMORY_PROPERTY_HOST_COHERENT_BIT);
        }
        if (mt == UINT32_MAX) { VRED("pool memory %#lx+%#llx: Mali shadow buffer: no HOST_VISIBLE|HOST_COHERENT memory type (bits %#x)", (unsigned long)lo, (unsigned long long)n, mr.memoryTypeBits); vk.vkDestroyBuffer(V.dev, s.buf, NULL); return 0; }
        VkMemoryAllocateFlagsInfo af = {VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_FLAGS_INFO, .flags = VK_MEMORY_ALLOCATE_DEVICE_ADDRESS_BIT};
        VkMemoryAllocateInfo ai = {VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO, .pNext = V.bda ? &af : NULL, .allocationSize = mr.size, .memoryTypeIndex = mt};
        if ((r = vk.vkAllocateMemory(V.dev, &ai, NULL, &s.mem))) { alloc_refused(n); VRED("pool memory %#lx+%#llx: Mali shadow buffer vkAllocateMemory %d", (unsigned long)lo, (unsigned long long)n, r); vk.vkDestroyBuffer(V.dev, s.buf, NULL); return 0; }
        vk.vkBindBufferMemory(V.dev, s.buf, s.mem, 0);
        void *p = NULL;
        if ((r = vk.vkMapMemory(V.dev, s.mem, 0, VK_WHOLE_SIZE, 0, &p)) || !p) { VRED("pool memory %#lx+%#llx: Mali shadow buffer vkMapMemory %d", (unsigned long)lo, (unsigned long long)n, r); vk.vkDestroyBuffer(V.dev, s.buf, NULL); vk.vkFreeMemory(V.dev, s.mem, NULL); return 0; }
        // Initial fill: copy guest RAM into shadow buffer (lo is readable; guest pages are anonymous host-visible memory, Rule 1: no mprotect/remap)
        memcpy(p, (const void *)lo, n);
        s.mem_size = mr.size;
        if (s.mali_cached) mali_flush_range(s.mem, 0, n, s.mem_size);
        s.mali_mapped = p;
        if (V.bda) { VkBufferDeviceAddressInfo bai = {VK_STRUCTURE_TYPE_BUFFER_DEVICE_ADDRESS_INFO, .buffer = s.buf}; s.bda = vk.vkGetBufferDeviceAddress(V.dev, &bai); }
        if (!lock_whole()) pthread_rwlock_wrlock(&g_rw);
        sg_insert(&s);
        g_placed_bytes += n; if (g_placed_bytes > g_placed_peak) g_placed_peak = g_placed_bytes; t_place_bytes += n;
        if (!lock_whole()) pthread_rwlock_unlock(&g_rw);
        static _Atomic int ns_logged;
        if (atomic_fetch_add(&ns_logged, 1) < 4) VLOG("Mali shadow buffer %#lx+%#llx mapped at %p (DM_VK_MALI_STAGING, type %u %s)", (unsigned long)lo, (unsigned long long)n, p, mt, s.mali_cached ? "HOST_CACHED" : "HOST_COHERENT");
        vka_mem_grew(n);
        return 1;
    }
    if (s.ahb) {}   // (made above)
    else if (V.fd_alias) {
        fd_alias_gpu_probe();
        r = vka_fd_create(&vk, V.pd, V.dev, &V.memp, n, V.bda, &exported);
        if (r) {
            if (r != VK_ERROR_EXTENSION_NOT_PRESENT && r != VK_ERROR_FEATURE_NOT_PRESENT) alloc_refused(n);
            VRED("pool memory %#lx+%#llx: exported allocation %d", (unsigned long)lo, (unsigned long long)n, r); return 0;
        }
        s.buf = exported.buf; s.mem = exported.mem; s.fd_alias = 1;
    } else {
        if (!(s.buf = seg_buffer(n))) { alloc_refused(n); VRED("pool memory %#lx+%#llx: vkCreateBuffer failed", (unsigned long)lo, (unsigned long long)n); return 0; }
        VkMemoryRequirements mr; vk.vkGetBufferMemoryRequirements(V.dev, s.buf, &mr);
        if (V.guest_type == UINT32_MAX || !(mr.memoryTypeBits >> V.guest_type & 1)) {
            VRED("pool memory %#lx+%#llx: the buffer takes types %#x, not the guest type %u", (unsigned long)lo, (unsigned long long)n, mr.memoryTypeBits, V.guest_type);
            vk.vkDestroyBuffer(V.dev, s.buf, NULL); return 0;
        }
        if (mr.size > n && !V.placed_range) { if (grow) *grow = mr.size; vk.vkDestroyBuffer(V.dev, s.buf, NULL); return 0; }   // a whole-memory map would cover bytes past the range
        VkMemoryAllocateFlagsInfo af = {VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_FLAGS_INFO, .flags = VK_MEMORY_ALLOCATE_DEVICE_ADDRESS_BIT};
        VkMemoryAllocateInfo ai = {VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO, .pNext = V.bda ? &af : NULL, .allocationSize = mr.size, .memoryTypeIndex = V.guest_type};
        if ((r = vk.vkAllocateMemory(V.dev, &ai, NULL, &s.mem))) {
            if (n <= V.max_alloc || !V.max_alloc) VRED("pool memory %#lx+%#llx: vkAllocateMemory %d (%.2f GiB placed so far)", (unsigned long)lo, (unsigned long long)n, r, g_placed_bytes / 1073741824.0);
            alloc_refused(n); vk.vkDestroyBuffer(V.dev, s.buf, NULL); return 0;
        }
        vk.vkBindBufferMemory(V.dev, s.buf, s.mem, 0);
    }
    p1 = mono_ns(); g_ph[0] += p1 - p0;
    nvn_dirty_hold((const void *)lo, n);   // (see the note above prot_known; released after swap_end)
    prun pr[MAXRUN]; int npr = prot_runs(lo, hi, pr, MAXRUN), exact = prot_known(pr, &npr, lo, hi);
    p2 = mono_ns(); g_ph[1] += p2 - p1; p1 = p2;
    void *p = NULL; int ok = 0, replaced = 0;
    swap_begin(lo, hi);
    prot_readonly(pr, npr);   // writers wait in the fault hook from here
    if ((s.fd_alias ? (p = exported.mapped, 0) : vk.vkMapMemory(V.dev, s.mem, 0, VK_WHOLE_SIZE, 0, &p)) == 0 && p) {
        copy_readable(p, lo, pr, npr);
        p3 = mono_ns(); g_ph[2] += p3 - p2; p2 = p3;
        replaced = 1;   // (from here the range's pages are replaced: the placed map, or anonymous pages with the bytes after a failed one)
        if (s.fd_alias) {
            void *q = (void *)syscall(__NR_mmap, lo, (size_t)n, PROT_READ | PROT_WRITE, MAP_SHARED | MAP_FIXED, exported.fd, 0);
            ok = q == (void *)lo; r = ok ? VK_SUCCESS : VK_ERROR_MEMORY_MAP_FAILED;
            if (!ok) { sw_hole_check(lo, n, 0, "exported pool memory"); if (sw_mmap_fixed(lo, n) != MAP_FAILED) memcpy((void *)lo, p, n); }
        } else {
            vk.vkUnmapMemory(V.dev, s.mem); unmap_note(p);
            VkMemoryMapPlacedInfoEXT pi = {VK_STRUCTURE_TYPE_MEMORY_MAP_PLACED_INFO_EXT, .pPlacedAddress = (void *)lo};
            VkMemoryMapInfoKHR mi = {VK_STRUCTURE_TYPE_MEMORY_MAP_INFO_KHR, .pNext = &pi, .flags = VK_MEMORY_MAP_PLACED_BIT_EXT, .memory = s.mem, .offset = 0, .size = V.placed_range ? n : VK_WHOLE_SIZE};
            void *q = NULL;
            if (!(r = vk.vkMapMemory2KHR(V.dev, &mi, &q)) && q == (void *)lo) ok = 1;   // (the driver's own mmap: not marked, see swap_end_ok below)
            else {   // the range may be gone now: put anonymous pages back with the bytes, which the memory still holds
                if (!r) unmap_placed(s.mem);
                sw_hole_check(lo, n, 0, "pool memory");
                void *a = sw_mmap_fixed(lo, n);
                if (a != MAP_FAILED && !vk.vkMapMemory(V.dev, s.mem, 0, VK_WHOLE_SIZE, 0, &p)) { memcpy((void *)lo, p, n); vk.vkUnmapMemory(V.dev, s.mem); }
            }
        }
    }
    if (s.ahb) ahb_settle(&exported, n);
    if (exported.fd >= 0) close(exported.fd);
    static int pf = -1; if (pf < 0) { const char *e = getenv("DM_VK_PREFAULT"); pf = !(e && !strcmp(e, "0")); if (!pf) VLOG("DM_VK_PREFAULT=0: placed maps are not faulted in (a diagnostic: DM_VK_NANSCAN's placed memory test shows whether the driver needs it)"); }
    p3 = mono_ns();
    if (ok && pf) prefault(lo, hi);   // before any mprotect splits the mapping (see prefault)
    p4 = mono_ns();
    if (!ok) { for (int i = 0; i < npr; i++) if (pr[i].prot >= 0) sw_mprotect(pr[i].lo, pr[i].hi - pr[i].lo, pr[i].prot); }
    else prot_apply(pr, npr);   // the placed map is read-write: the protections the range had
    swap_end_ok(ok && exact);   // (marked if it failed, a call failed, the runs were not all known or a snapshot was read meanwhile)
    swap_end();
    nvn_dirty_unhold();
    if (ok && pf) prefault_line();
    if (replaced) fb_placed(lo, hi);   // (a file-backed piece under it: its pages were replaced with its bytes; its file range is punched)
    p5 = mono_ns();
    g_ph[3] += p3 - p2; g_ph[4] += p4 - p3; g_ph[5] += p5 - p4;
    if (!(++g_ph_n & 255)) VLOG("placed memory: %llu placements: allocation %.0f ms, protections read %.0f ms (%.0f lines of /proc/self/maps a read), copy %.0f ms, maps %.0f ms, prefault %.0f ms, protections back %.0f ms; %d memory maps of %d at the last count",
                               (unsigned long long)g_ph_n, g_ph[0] / 1e6, g_ph[1] / 1e6, (double)g_maps_lines / g_ph_n, g_ph[2] / 1e6, g_ph[3] / 1e6, g_ph[4] / 1e6, g_ph[5] / 1e6, atomic_load(&g_maps_n), atomic_load(&g_maps_max));
    if (!ok && s.ahb) {   // 3DECKER-NX: the range has anonymous pages with its bytes again: copied, as without the option
        ahb_free(s.buf, s.mem, s.ahb); ahb_map_failed(lo, hi);
        t_ahb_off = 1; int c = place(lo, hi, grow); t_ahb_off = 0; return c;
    }
    if (!ok) { VRED("pool memory %#lx+%#llx: placed map %d at %p", (unsigned long)lo, (unsigned long long)n, r, p); if (s.fd_alias) vk.vkUnmapMemory(V.dev, s.mem); vk.vkDestroyBuffer(V.dev, s.buf, NULL); vk.vkFreeMemory(V.dev, s.mem, NULL); return 0; }
    if (V.bda) { VkBufferDeviceAddressInfo bai = {VK_STRUCTURE_TYPE_BUFFER_DEVICE_ADDRESS_INFO, .buffer = s.buf}; s.bda = vk.vkGetBufferDeviceAddress(V.dev, &bai); }
    if (s.ahb) ahb_placed(lo, hi);
    pthread_rwlock_wrlock(&g_rw);
    sg_insert(&s);
    g_placed_bytes += n; if (g_placed_bytes > g_placed_peak) g_placed_peak = g_placed_bytes; t_place_bytes += n;
    pthread_rwlock_unlock(&g_rw);
    vka_mem_grew(n);   // (its log line outside the table's lock: no log line under a lock another logging thread may wait for)
    return 1;
}

// Segments taken out of the table, to be given back once the lock is dropped
typedef struct { seg_t *s; int n, cap; } segvec;
// Ranges detached and not yet given back (unplace_all runs without g_pl; the list is vka_pend.h). A placement over one of them (a pool sharing an alignment granule with a finalized one, the
// grow path) would put new memory there that the pending give-back then copies from, unmaps and frees (the free takes the new placed range down). cover waits until the
// give-backs over its range end (pend_wait). It drops g_pl while it waits (a give-back waits for fences: other placements must not stall behind it) and cover looks at
// the table again afterwards. vka_mem_release waits the same way (#1334). Lock order g_pl, g_rw, g_pend.mu
static vkpd_tab g_pend = VKPD_INIT;
// Caller holds g_pl; 1 = it waited, with it dropped meanwhile and taken again: the table may have changed
static int pend_wait_as(uintptr_t lo, uintptr_t hi, const char *what) {
    if (!vkpd_busy(&g_pend, lo, hi)) return 0;
    uint64_t t0 = mono_ns();
    pthread_mutex_unlock(&g_pl);
    vkpd_wait(&g_pend, lo, hi);
    pthread_mutex_lock(&g_pl);
    uint64_t dt = mono_ns() - t0; t_pend_ns += dt;
    static _Atomic int nl; if (atomic_fetch_add(&nl, 1) < 8) VLOG("pool memory %#lx+%#lx: waited %.1f ms for the give-back of an overlapping segment %s", (unsigned long)lo, (unsigned long)(hi - lo), dt / 1e6, what);
    return 1;
}
static int pend_wait(uintptr_t lo, uintptr_t hi) { return pend_wait_as(lo, hi, "before placing"); }
static void pend_done(uintptr_t lo, uintptr_t hi) { vkpd_done(&g_pend, lo, hi); }
static int pend_add(uintptr_t lo, uintptr_t hi) { return vkpd_add(&g_pend, lo, hi); }   // caller holds g_pl: a range becomes pending only under it; 0 = no memory to note it
static int detach(int i, segvec *v) {   // caller holds g_pl, and g_rw for writing; 0 = no memory to list it: the segment stays placed (red line)
    if (v->n == v->cap) {
        int c = v->cap ? v->cap * 2 : 8; seg_t *t = realloc(v->s, (size_t)c * sizeof *t);
        if (!t) { VRED_ONCE("pool memory %#lx+%#lx: no memory to give it back: it stays placed", (unsigned long)g_sg[i].lo, (unsigned long)(g_sg[i].hi - g_sg[i].lo)); return 0; }
        v->s = t; v->cap = c;
    }
    if (!vkpd_add(&g_pend, g_sg[i].lo, g_sg[i].hi)) VRED_ONCE("pool memory %#lx+%#lx: no memory to note its give-back: a placement or a release over it does not wait for it", (unsigned long)g_sg[i].lo, (unsigned long)(g_sg[i].hi - g_sg[i].lo));
    v->s[v->n++] = g_sg[i]; g_placed_bytes -= g_sg[i].hi - g_sg[i].lo;
    atomic_fetch_add(&g_sg_gen, 1);
    memmove(&g_sg[i], &g_sg[i + 1], (size_t)(g_nsg - i - 1) * sizeof *g_sg); g_nsg--;
    return 1;
}
// Give a detached segment back: anonymous memory with its bytes and protection over its range. Called without g_rw (a submission being recorded may hold it while its fence
// is reserved). The Vulkan memory is freed before the anonymous pages move in: the Adreno driver's vkFreeMemory takes the placed range down even after an unmap with
// VK_MEMORY_UNMAP_RESERVE_BIT_EXT, so freeing it later (once the GPU was past it) unmapped the game's heap pages there and the next access faulted (DKB, after its
// accessibility screen). So the GPU is waited for first; the game finalizes a pool only once its GPU work is done, so the wait is short. It comes before the range turns
// read-only: the completion thread writes events and counter reports into pools, and one that faults on this range would wait for the swap while the swap waits for it.
// Memory the GPU is not known to be done with (the wait ran into the hang time, or a GPU hang was declared) is never freed: it stays allocated (leaked) behind the anonymous pages,
// since a free under work the GPU still runs faults the GPU (freed anyway after 2 s before, on the way to a system restart on the phone)
_Atomic uint32_t vka_seg_gen;   // bumped whenever a segment's buffer is destroyed: views made over segment buffers (vka_tbuf.c) are made again
static void seg_free(const seg_t *s, int waited, uint64_t fence) {
    atomic_fetch_add(&vka_seg_gen, 1);
    if (s->ahb) waited = ahb_gone(s->lo, s->hi, waited);   // 3DECKER-NX
    if (waited && s->ahb) { ahb_free(s->buf, s->mem, s->ahb); return; }
    if (waited) {
        if (s->mali_mapped) vk.vkUnmapMemory(V.dev, s->mem);   // Mali shadow buffer: unmap before destroy
        else if (s->fd_alias) vk.vkUnmapMemory(V.dev, s->mem);
        vk.vkDestroyBuffer(V.dev, s->buf, NULL); vk.vkFreeMemory(V.dev, s->mem, NULL); return;
    }
    static _Atomic int nk; if (atomic_fetch_add(&nk, 1) < 8) VRED("giving back pool memory %#lx+%#zx: the GPU is not known to be done with it (fence %llu%s): its Vulkan memory is kept, not freed",
                                                               (unsigned long)s->lo, (size_t)(s->hi - s->lo), (unsigned long long)fence, vka_hung() ? ", GPU hang" : " not reached in the hang time");
}
// PEANUTS begin: Ranges given back inside placed memory (holes; the arithmetic is vka_holes.h).
// The replay joins segments that lie end to end into one (vka_mem_join_due, "placed memory coalesced"), and a joined segment stays while any of its pools lives: it
// still covers the range of a pool the game has finalized. The game then frees that memory and its allocator hands the pages back to the system (UnmapPhysicalMemory:
// Pokemon Brilliant Diamond does when a MapPhysicalMemory is refused with the application pool full), and vka_mem_release gave back every segment the range touched,
// whole: 256 KiB given back under a 208 MiB joined segment took all of it from the GPU, and nothing placed it again (its pools count as placed, mtl_pool_need skips
// them): vertex streams read zeros, storage buffers were not bound, draws were skipped for their index buffers, and models were missing for the rest of the session.
// Now only the range given back leaves: it is noted as a hole (g_hole) and the segment stays as it is, with its Vulkan memory, its buffer and its device address. So
// nothing the GPU or a command buffer being recorded uses is freed or made again (a split into two segments would need new buffers, and with them the replay thread
// and an idle queue, as a join does), and the release waits for no fence. The host then maps fresh inaccessible pages over the hole (hle_svc.c guest_release), which
// replaces that part of the driver's placed map; the Vulkan memory under it stays allocated until the segment goes or is joined. What a hole changes:
// - lookups (vka_addr, vka_addr_run, vka_mem_chunks) answer for the part of the segment between two holes, and "not placed" for an address in one: its CPU pages are
//   no longer the GPU's, whatever the game writes there after it maps the range again;
// - the hole is placed again (compact: the segment's CPU map taken down and mapped placed again in one piece, the hole filled with the bytes the CPU had there, zeros
//   where it was not mapped, which is what the host promises for pages it gave back) when the GPU is given an address in it (cover, from mtl_pool_need: a new pool at
//   that address), when the host maps the range again under a pool that is still live (dm_gfx_guest_open), or when the maps thread compacts the segment;
// - a join over it (join copies the CPU's bytes into the new memory) and the segment's own give-back (unplace copies the readable pages) end it too.
// A segment whose every byte was given back, or one the range covers whole, stays too, all holes, until the pools that reference it are finalized (vka_mem_release,
// below). DM_VK_RELEASE_PART=0: every segment the range touches goes, as before.
// Not done: the Vulkan memory under a hole is not freed (a 16 MiB hole keeps 16 MiB of driver memory until its segment goes or is joined again), and a segment of an
// exported alias (V.fd_alias; never joined) cannot map its hole again: the hole stays unplaced there ([RED] when the GPU is given an address in it).
// g_hole is changed under g_pl and g_rw for writing, read under either; g_nhole is its count for the checks without a lock
static vkh_tab g_hole; static _Atomic int g_nhole;
static int release_part(void) { static int v = -1; if (v < 0) { v = VKA_ENV("DM_VK_RELEASE_PART", 1) != 0; if (!v) VLOG("DM_VK_RELEASE_PART=0: guest memory given back under part of a placed segment takes the whole segment from the GPU"); } return v; }
static int holes_copy(uintptr_t lo, uintptr_t hi, vkh_range **out) {   // the holes in [lo, hi), clipped (caller holds g_pl or g_rw; frees *out); the count, -1 = no memory for them
    *out = NULL; int n = 0, i = vkh_find(&g_hole, lo), j = i; uint64_t a, e;
    while (j < g_hole.n && g_hole.r[j].lo < hi) j++;
    if (j == i) return 0;
    if (!(*out = malloc((size_t)(j - i) * sizeof **out))) return -1;
    while (vkh_next_hole(&g_hole, lo, hi, &i, &a, &e)) (*out)[n++] = (vkh_range){a, e};
    return n;
}
// The protections of the nh holes h in [lo, hi), each read on its own (a hole is the host's anonymous memory, a few runs; the segment around it is split by the dirty
// tracker into more runs than one read takes), into a list the caller frees; gaps: with the placed parts between them as one read-write run each (what an unread
// range is taken as, prot_known). *bad: a hole's runs could not be read, it is taken as inaccessible. NULL = no memory
enum { HOLERUN = 256 };
static prun *hole_runs(const vkh_range *h, int nh, uintptr_t lo, uintptr_t hi, int gaps, int *n_out, int *bad) {
    prun *out = NULL, tmp[HOLERUN]; int n = 0, cap = 0; uintptr_t at = lo; *bad = 0;
    for (int i = 0; i <= nh; i++) {
        uintptr_t gl = at, ge = i < nh ? (uintptr_t)h[i].lo : hi;   // the placed part before hole i (or after the last)
        int k = 0;
        if (i < nh && !(k = prot_runs((uintptr_t)h[i].lo, (uintptr_t)h[i].hi, tmp, HOLERUN))) { tmp[0] = (prun){(uintptr_t)h[i].lo, (uintptr_t)h[i].hi, PROT_NONE}; k = 1; *bad = 1; }
        if (n + k + 1 > cap) { cap = 2 * cap + k + 16; prun *nr = realloc(out, (size_t)cap * sizeof *nr); if (!nr) { free(out); return NULL; } out = nr; }
        if (gaps && ge > gl) out[n++] = (prun){gl, ge, PROT_READ | PROT_WRITE};
        memcpy(out + n, tmp, (size_t)k * sizeof *out); n += k;
        if (i < nh) at = (uintptr_t)h[i].hi;
    }
    *n_out = n;
    return out;
}
static void holes_cut(uintptr_t lo, uintptr_t hi) {   // no address of [lo, hi) is a hole any more; caller holds g_pl
    if (!g_hole.n) return;
    pthread_rwlock_wrlock(&g_rw);
    if (!vkh_cut(&g_hole, lo, hi)) VRED_ONCE("placed memory %#lx+%#lx: no memory to take its ranges given back out of the table: lookups there keep answering not placed", (unsigned long)lo, (unsigned long)(hi - lo));
    atomic_store(&g_nhole, g_hole.n); atomic_fetch_add(&g_sg_gen, 1);   // (the lookup caches hold parts between holes)
    pthread_rwlock_unlock(&g_rw);
}
static int compact(uintptr_t lo, uintptr_t hi);
// PEANUTS end
// 3DECKER-NX: the give-backs noted for a GPU hang's lines (vka_freed.h)
static vkfr_ring g_freed; static pthread_mutex_t g_freed_mu = PTHREAD_MUTEX_INITIALIZER;
typedef struct { seg_t s; uint64_t freed_id; } mali_gone;
static uint64_t freed_note(const seg_t *s, uint64_t fence) {
    pthread_mutex_lock(&g_freed_mu); uint64_t id = vkfr_add(&g_freed, s->bda, s->hi - s->lo, s->lo, fence, mono_ns()); pthread_mutex_unlock(&g_freed_mu); return id;
}
static void mali_seg_destroy(void *arg) {
    mali_gone *g = arg; seg_t *s = &g->s;
    if (g) {
        pthread_mutex_lock(&g_freed_mu); vkfr_done(&g_freed, g->freed_id); pthread_mutex_unlock(&g_freed_mu);
        if (s->mali_mapped) vk.vkUnmapMemory(V.dev, s->mem);
        vk.vkDestroyBuffer(V.dev, s->buf, NULL);
        vk.vkFreeMemory(V.dev, s->mem, NULL);
        free(g);
    }
}
// DM_VK_DEFER_FREE=1 (off by default): a give-back frees the pool's buffer and memory once the GPU is past the last fence (vka_after) instead of waiting for it first. The game
// finalizes a pool only once its own GPU work is done, so the wait is for later work (What Remains of Edith Finch: 20-35 ms a frame). Only on a driver learned to keep the
// range reserved after vkFreeMemory (g_resv 1, Turnip), where a late free leaves the guest's pages alone; the Adreno driver's free takes them down (seg_free, above)
static int defer_free_on(void) {
    static int v = -1;
    if (v < 0) {
        v = VKA_ENV("DM_VK_DEFER_FREE", 0) != 0;
        if (v) VLOG("DM_VK_DEFER_FREE=1: pool give-backs free their Vulkan memory once the GPU is past the last fence, without waiting, on a driver that keeps a pool's range reserved after vkFreeMemory");
    }
    return v;
}
typedef struct { VkBuffer buf; VkDeviceMemory mem; } seg_defer_t;
static void seg_free_defer_cb(void *arg) {
    seg_defer_t *d = arg;
    if (d->buf) vk.vkDestroyBuffer(V.dev, d->buf, NULL);
    if (d->mem) vk.vkFreeMemory(V.dev, d->mem, NULL);
    free(d);
}
// 3DECKER-NX begin: atomic give-back (DM_VK_GIVEBACK_ATOMIC; by default on for a game whose pools are given back on a worker, off for the others). The give-back below maps fresh read-write zero pages over the range and then copies the
// non-zero pages back into them: between the two, another guest thread reading the range sees zeros (no fault, so the swap's fault hook does not hold it), and a write it
// makes there is overwritten by the copy. Mario Kart 8 Deluxe crashed while a course loaded (reports #84, #133) on heap pointers that read as the start of the guest block
// plus a few KB: a zeroed or stale value of that kind, suspected from this window (segments that grow past their pool cover guest data other threads use, see cover).
// Atomic: the bytes go to the anonymous pages elsewhere as before (t), each run of one protection gets that protection there, and the runs are moved over the range one
// mremap each (MREMAP_FIXED): every page of the range is either still the hole or reservation the free left (a thread that touches it faults and waits in the fault hook
// until the swap ends) or the final page with its bytes and protection. Cost: no second copy (faster); a moved mapping keeps the page offset of where it was made, so it does
// not merge with its neighbours and each give-back leaves its own map (until the range is placed again): past GB_ATOMIC_MAPS_PCT of vm.max_map_count the copy is used.
// On the worker (giveback_async) the game runs on during the copy, so the window is open on every give-back: Peanuts Native ce4a1060c5 (#4034, GPL-3.0) found the same there
enum { GB_ATOMIC_MAPS_PCT = 60 };
static int giveback_atomic(void) {
    static int v = -1;
    if (v < 0) { v = VKA_ENV("DM_VK_GIVEBACK_ATOMIC", VKA_ENV("DM_VK_GIVEBACK_ASYNC", DM_GAME_POOL_GIVEBACK_ASYNC) != 0) != 0; if (v) VLOG("DM_VK_GIVEBACK_ATOMIC: pool give-backs move the pages with their bytes into place (mremap), so no thread sees the range as zeros meanwhile"); }
    return v;
}
static int maps_crowded(void) { int n = atomic_load(&g_maps_n), mx = atomic_load(&g_maps_max); return n >= 0 && mx > 0 && (long)n * 100 >= (long)mx * GB_ATOMIC_MAPS_PCT; }
static int gb_map_fixed(uintptr_t a, size_t n) { return sw_mmap_fixed(a, n) == MAP_FAILED; }
static void gb_protect(uintptr_t a, size_t n, int prot) { sw_mprotect(a, n, prot); }
// The move (vka_gbmove.h) over the range's runs. 1 = t is in place (gone), 0 = the caller copies (t as it was)
static int gb_move_in(uint8_t *t, uintptr_t lo, size_t n, const prun *pr, int npr) {
    vkgb_piece pc[2 * MAXRUN + 2];
    int np = vkgb_pieces(lo, lo + n, &pr[0].lo, &pr[0].hi, &pr[0].prot, npr, sizeof *pr, pc, (int)(sizeof pc / sizeof *pc));
    if (!np) return 0;
    static const vkgb_ops ops = {gb_map_fixed, gb_protect};
    int partial = 0, err = 0, r = vkgb_move_in(t, lo, n, pc, np, &ops, &partial, &err);
    if (!r || partial) g_sw_fail = 1;
    if (partial) VRED_ONCE("giving back pool memory %#lx+%#zx: moving piece %d of %d into place failed (errno %d): it and the rest were mapped and copied", (unsigned long)lo, n, partial, np, err);
    else if (!r) { static _Atomic int nl; if (atomic_fetch_add(&nl, 1) < 4) VRED("giving back pool memory %#lx+%#zx: the pages could not be moved into place (errno %d): copied", (unsigned long)lo, n, err); }
    return r;
}
// 3DECKER-NX end
static void unplace(const seg_t *sp) {
    seg_t s = *sp; size_t n = s.hi - s.lo;
    // Mali shadow/staging buffer path: no guest address was remapped, so there is nothing to swap back.
    // Defer Vulkan resource cleanup asynchronously via vka_after to avoid blocking/deadlock on in-flight submissions;
    // the guest pages at [lo, hi) remain intact (Rule 1).
    if (s.mali_mapped) {
        static int nl; if (nl++ < 4) VLOG("Mali shadow buffer %#lx+%#zx given back (DM_VK_MALI_STAGING)", (unsigned long)s.lo, n);
        vka_mali_sync_invalidate_range((uint64_t)s.lo, (uint64_t)n);
        atomic_fetch_add(&vka_seg_gen, 1);
        mali_gone *copy = malloc(sizeof *copy);
        if (copy) {
            copy->s = s; copy->freed_id = freed_note(&s, vka_fence_last());
            vka_after(vka_fence_last() + 1, mali_seg_destroy, copy);
        } else {
            uint64_t fence = vka_fence_last();
            int waited = vka_wait_done(fence, vka_hang_ns()) && !vka_hung();
            seg_free(&s, waited, fence);
        }
        return;
    }
    uint64_t fence = vka_fence_last();
    int defer = !s.fd_alias && defer_free_on() && __atomic_load_n(&g_resv, __ATOMIC_ACQUIRE) == 1 && !vka_hung();
    int waited = defer ? 0 : (vka_wait_done(fence, vka_hang_ns()) && !vka_hung());
    // PEANUTS begin: copy overlapping holes before nvn_dirty_hold (avoid g_rw under g_slot_mu), then hold the dirty tracker after vka_wait_done so unplace cannot snapshot or restore a stale PROT_READ (#1444)
    vkh_range *h = NULL; int nh = 0;
    if (atomic_load(&g_nhole)) { pthread_rwlock_rdlock(&g_rw); nh = holes_copy(s.lo, s.hi, &h); pthread_rwlock_unlock(&g_rw); }
    nvn_dirty_hold((const void *)s.lo, n);
    t_logq_on = 1;   // lines from here to the unhold are printed after it (logq_flush)
    // PEANUTS end
    prun pr0[MAXRUN], *pr = pr0; int npr = prot_runs(s.lo, s.hi, pr, MAXRUN), nread = npr, exact = prot_known(pr, &npr, s.lo, s.hi);   // PEANUTS: pr may be the list below
    // PEANUTS begin: runs that were not read are taken as readable, and the copy below would fault on a hole the host holds inaccessible (a segment split by the
    // tracker and by holes has more runs than one read takes): then each hole's own runs, the placed parts between them read-write as before
    prun *hpr = NULL; int hbad = 0;
    if (!nread && nh > 0) {
        int k = 0; if ((hpr = hole_runs(h, nh, s.lo, s.hi, 1, &k, &hbad))) { pr = hpr; npr = k; }
    }
    free(h);
    // PEANUTS end
    // PEANUTS begin: unplace sparse copy-back + single-pass read from placed memory
    uint64_t unp_t0 = mono_ns();
    size_t npages = n >> 12, nbm = (npages + 63) >> 6, nz_cnt = 0;
    uint64_t nz0[128], *nz = nbm <= 128 ? nz0 : calloc(nbm, sizeof *nz);
    if (nz == nz0) memset(nz0, 0, nbm * sizeof *nz0);
    // PEANUTS end
    swap_begin(s.lo, s.hi);
    prot_readonly(pr, npr);
    const int atom = giveback_atomic() && !maps_crowded();   // 3DECKER-NX: DM_VK_GIVEBACK_ATOMIC (gb_move_in; an exported alias too: the move replaces its map as the fixed map did): t is made like the guest block's pages (flags, name)
    uint8_t *t = mmap(NULL, n, PROT_READ | PROT_WRITE, atom ? PLAT_GUEST_MAP : MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
    if (atom && t != MAP_FAILED) plat_mem_name_guest(t, n);
    if (t != MAP_FAILED)
        for (int k = 0; k < npr; k++) {
            if (pr[k].prot < 0 || !(pr[k].prot & PROT_READ)) continue;
            for (uintptr_t a = pr[k].lo; a < pr[k].hi; a += 4096) {   // PEANUTS: single-pass read + non-zero bitmap
                uint64_t pg[512], o = 0; memcpy(pg, (const void *)a, 4096);
                for (int j = 0; j < 512 && !o; j++) o |= pg[j];
                if (o) {
                    size_t idx = (a - s.lo) >> 12;
                    memcpy(t + (a - s.lo), pg, 4096);
                    if (nz) nz[idx >> 6] |= 1ull << (idx & 63);
                    nz_cnt++;
                }
            }
        }
    if (!s.fd_alias) unmap_placed(s.mem);   // the exported alias is replaced below before its independent driver map is freed
    // DM_VK_UNPLACE_REMAP=1 (experiment, off): map the memory again where the driver likes, so that the address the driver keeps is outside the guest range, then move the
    // pages in before the free (no hole, if the driver's free takes down only its last map). Checked after the free: a range the free took down anyway is [RED]
    void *elsewhere = NULL;
    if (!s.fd_alias && waited && t != MAP_FAILED && VKA_ENV("DM_VK_UNPLACE_REMAP", 0) && (vk.vkMapMemory(V.dev, s.mem, 0, VK_WHOLE_SIZE, 0, &elsewhere) || !elsewhere)) elsewhere = NULL;
    if (!s.fd_alias && !elsewhere) {
        if (defer) {
            atomic_fetch_add(&vka_seg_gen, 1);
            seg_defer_t *d = malloc(sizeof *d);
            if (d) { *d = (seg_defer_t){s.buf, s.mem}; vka_after(fence, seg_free_defer_cb, d); }
            else seg_free(&s, vka_wait_done(fence, vka_hang_ns()) && !vka_hung(), fence);
        } else {
            seg_free(&s, waited, fence);
        }
    }
    // Open: from the driver's vkFreeMemory, which takes the range down (above), to this mremap the guest range has a hole, and another thread's mmap(NULL) (the driver's,
    // libc's malloc: calls this library does not see) could be given part of it. The window is the few microseconds between the two calls, and it cannot be closed here:
    // anything mapped into the range before the free (a reservation, these pages) is taken down by the free, and the free cannot wait until after (the bug above). What
    // is done: sw_hole_check reserves the range and says so ([RED]) when another mapping took part of it, which the mremap then replaces. A driver that keeps the range
    // reserved after an unmap with VK_MEMORY_UNMAP_RESERVE_BIT_EXT, as the extension specifies (the application owns the range from the unmap on), has no hole: the
    // mremap replaces that reservation. DM_VK_UNPLACE_REMAP is the experiment for a driver that does not (not yet tried on the phone)
    if (!s.fd_alias && t != MAP_FAILED) sw_hole_check(s.lo, n, waited && !elsewhere, "giving back pool memory");
    int moved = 0;   // 3DECKER-NX: gb_move_in put the protections back too
    if (t == MAP_FAILED) {
        VRED_ONCE("giving back pool memory %#lx+%#zx: no anonymous pages with its bytes: they are lost", (unsigned long)s.lo, n);
        sw_mmap_fixed(s.lo, n);
    } else if (atom && gb_move_in(t, s.lo, n, pr, npr)) {   // 3DECKER-NX: the pages moved into place with their bytes and protections (t is gone)
        moved = 1;
    } else {
        void *dst = sw_mmap_fixed(s.lo, n);
        if (dst == MAP_FAILED) {
            VRED_ONCE("giving back pool memory %#lx+%#zx: fixed map failed (errno %d)", (unsigned long)s.lo, n, errno);
        } else if (nz_cnt) {   // PEANUTS begin: copy only non-zero pages back into fresh anonymous memory
            if (!nz || nz_cnt == npages) memcpy(dst, t, n);
            else for (size_t w = 0; w < nbm; w++) {
                uint64_t bits = nz[w];
                while (bits) {
                    int b = __builtin_ctzll(bits); bits &= bits - 1;
                    size_t off = ((w << 6) + (size_t)b) << 12;
                    memcpy((uint8_t *)dst + off, t + off, 4096);
                }
            }
        }   // PEANUTS end
        munmap(t, n);
    }
    if (s.fd_alias) seg_free(&s, waited, fence);
    if (elsewhere) {
        vk.vkUnmapMemory(V.dev, s.mem); seg_free(&s, waited, fence);
        if (msync((void *)s.lo, n, MS_ASYNC)) {   // the free took the range down after all: the bytes are lost
            static int nr; if (nr++ < 4) VRED("DM_VK_UNPLACE_REMAP: the driver's vkFreeMemory took down pool memory %#lx+%#zx after the anonymous pages moved in: the experiment fails on this driver (the bytes are lost)", (unsigned long)s.lo, n);
            sw_mmap_fixed(s.lo, n);
        } else { static int nl; if (!nl++) VLOG("DM_VK_UNPLACE_REMAP: pool memory %#lx+%#zx freed after the anonymous pages moved in, and the range stayed mapped", (unsigned long)s.lo, n); }
    }
    for (int k = 0; k < npr && !moved; k++) if (pr[k].prot >= 0 && pr[k].prot != (PROT_READ | PROT_WRITE)) sw_mprotect(pr[k].lo, pr[k].hi - pr[k].lo, pr[k].prot);   // 3DECKER-NX: !moved
    swap_end_ok(t != MAP_FAILED && exact);   // (marked as well when a call failed, e.g. the mremap and its fallback map)
    swap_end();
    // PEANUTS begin: release dirty-page hold after swap_end and log any hole-read warning outside the hold (#1444)
    nvn_dirty_unhold();
    logq_flush();
    if (!nread && nh > 0 && (hbad || !hpr)) VRED("giving back pool memory %#lx+%#zx: the protections of the ranges given back inside it (%d) could not be read: %s", (unsigned long)s.lo, n, nh,
                                                 hpr ? "they are taken as inaccessible (bytes the game wrote there since are lost)" : "the whole range is taken as readable");
    // PEANUTS end
    // PEANUTS begin: free bitmap and log sparse give-back stats outside swap
    if (nz && nz != nz0) free(nz);
    static _Atomic uint64_t g_unp_n, g_unp_pg, g_unp_nz, g_unp_ns;
    uint64_t unp_n = atomic_fetch_add(&g_unp_n, 1) + 1;
    uint64_t unp_pg = atomic_fetch_add(&g_unp_pg, npages) + npages;
    uint64_t unp_nz = atomic_fetch_add(&g_unp_nz, nz_cnt) + nz_cnt;
    uint64_t unp_dt = mono_ns() - unp_t0;
    uint64_t unp_ns = atomic_fetch_add(&g_unp_ns, unp_dt) + unp_dt;
    static _Atomic uint64_t g_unp_mv; uint64_t unp_mv = moved ? atomic_fetch_add(&g_unp_mv, 1) + 1 : atomic_load(&g_unp_mv);   // 3DECKER-NX: DM_VK_GIVEBACK_ATOMIC's moves
    if (unp_n <= 4 || !(unp_n & 31))
        VLOG("placed memory: %llu give-backs: %.1f MiB non-zero of %.1f MiB (%.0f%% skipped), %.0f ms%s",
             (unsigned long long)unp_n, unp_nz / 256.0, unp_pg / 256.0,
             unp_pg ? 100.0 * (double)(unp_pg - unp_nz) / (double)unp_pg : 0.0, unp_ns / 1e6,
             giveback_atomic() ? (unp_mv == unp_n ? "; all moved into place (DM_VK_GIVEBACK_ATOMIC)" : "; some copied, not moved (DM_VK_GIVEBACK_ATOMIC: map count or a failed move)") : "");
    // PEANUTS end
    free(hpr);   // PEANUTS
    uint64_t left = vka_mem_placed_bytes(NULL);
    static int nlog; if (nlog++ < 4) VLOG("pool memory %#lx+%#zx given back as anonymous memory (%.2f GiB placed)", (unsigned long)s.lo, n, left / 1073741824.0);
}
// PEANUTS: the holes of a segment given back end with it (unplace reads them, so they stay until it is done; no placement comes to the range before pend_done)
static void holes_gone(uintptr_t lo, uintptr_t hi) { if (!atomic_load(&g_nhole)) return; pthread_mutex_lock(&g_pl); holes_cut(lo, hi); pthread_mutex_unlock(&g_pl); }
static void unplace_all(segvec *v) { for (int i = 0; i < v->n; i++) { unplace(&v->s[i]); holes_gone(v->s[i].lo, v->s[i].hi); pend_done(v->s[i].lo, v->s[i].hi); } free(v->s); *v = (segvec){0}; }   // PEANUTS: holes_gone

// The segments one pool holds references on (by start)
typedef struct { uintptr_t *lo; int n, cap; } seglist;
static int sl_room(seglist *l) {   // room for one more; 0 = no memory (red line, the list as it was)
    if (l->n < l->cap) return 1;
    int c = l->cap ? l->cap * 2 : 2; uintptr_t *t = realloc(l->lo, (size_t)c * sizeof *t);
    if (!t) { VRED_ONCE("pool memory: no memory to list the segments a pool holds (%d listed)", l->n); return 0; }
    l->lo = t; l->cap = c; return 1;
}
static int sl_add(seglist *l, uintptr_t lo) { if (!sl_room(l)) return 0; l->lo[l->n++] = lo; return 1; }
static int sl_has(const seglist *l, uintptr_t lo) { for (int i = 0; i < l->n; i++) if (l->lo[i] == lo) return 1; return 0; }
static int place_ref(uintptr_t lo, uintptr_t hi, VkDeviceSize *grow, seglist *l) { if (!sl_room(l) || !place(lo, hi, grow)) return 0; sl_add(l, lo); return 1; }   // (room first: a placed segment is always listed)
// Make [lo, hi) GPU-visible: segments over what no segment covers yet, references on the ones that do, all listed in l. 0 = some part is not placed. Caller holds g_pl
// (so the table changes under no one else here: it is read without g_rw, and written under it), except while pend_wait waits: then the step starts again at a.
// A segment l lists already (a pool placed by parts holds its earlier parts there) takes no second reference
// wait 0 (vka_pool_need_nowait): -1 where pend_wait would wait, with what was placed before that listed in l (peanuts-native #3954, GPL-3.0)
static int cover(uintptr_t lo, uintptr_t hi, seglist *l, int wait) {
    int ok = 1;
    for (uintptr_t a = lo; a < hi;) {
        int k = sg_find(a);
        if (k >= 0 && a < g_sg[k].hi) {
            // PEANUTS begin: a range given back inside this segment lies in the ask: its CPU pages are the host's, not the GPU's, until the segment's map is made whole
            if (atomic_load_explicit(&g_nhole, memory_order_relaxed) && vkh_over(&g_hole, a, hi < g_sg[k].hi ? hi : g_sg[k].hi) && !compact(g_sg[k].lo, g_sg[k].hi)) {
                static _Atomic int nred; if (atomic_fetch_add(&nred, 1) < 8) VRED("pool memory %#lx+%#lx: a range given back inside placed memory %#lx+%#lx lies in it and could not be placed again (%s): the GPU does not see that range",
                    (unsigned long)a, (unsigned long)(hi - a), (unsigned long)g_sg[k].lo, (unsigned long)(g_sg[k].hi - g_sg[k].lo), g_sg[k].fd_alias ? "an exported alias" : "its protections were not read, or no memory");
                ok = 0;
            }
            // PEANUTS end
            if (!sl_has(l, g_sg[k].lo)) {
                if (!sl_room(l)) ok = 0;   // (no reference taken: the pool does not hold this segment)
                else { pthread_rwlock_wrlock(&g_rw); g_sg[k].refs++; pthread_rwlock_unlock(&g_rw); sl_add(l, g_sg[k].lo); }
            }
            a = g_sg[k].hi; continue;
        }
        uintptr_t e = k + 1 < g_nsg && g_sg[k + 1].lo < hi ? g_sg[k + 1].lo : hi;   // the gap up to the next segment
        VkDeviceSize grow = 0;
        if (!wait && vkpd_busy(&g_pend, a, e)) return -1;
        if (pend_wait(a, e)) continue;
        if (place_ref(a, e, &grow, l)) { a = e; continue; }
        if (grow) {   // the driver wants more than the gap: take the bytes after it too, when nothing placed is there
            uintptr_t g = a + ((grow + pg_align() - 1) & ~(VkDeviceSize)(pg_align() - 1));
            if (!wait && vkpd_busy(&g_pend, a, g)) return -1;
            if (k + 1 >= g_nsg || g_sg[k + 1].lo >= g) { if (pend_wait(a, g)) continue; if (place_ref(a, g, NULL, l)) { a = g; continue; } }
            VRED("pool memory %#lx+%#lx: the driver wants %llu bytes, which would overlap placed memory: not placed", (unsigned long)a, (unsigned long)(e - a), (unsigned long long)grow);
            ok = 0; a = e; continue;
        }
        uintptr_t piece = V.max_alloc ? (uintptr_t)V.max_alloc & ~(pg_align() - 1) : 0;
        if (piece && e - a > piece) {   // larger than one allocation can be: pieces of maxMemoryAllocationSize (a lookup answers within one piece)
            VLOG("pool memory %#lx+%#lx is larger than one allocation: placed in pieces of %lu MiB", (unsigned long)a, (unsigned long)(e - a), (unsigned long)(piece >> 20));
            for (uintptr_t b = a; b < e; b += piece) ok &= place_ref(b, b + piece < e ? b + piece : e, NULL, l);
            a = e; continue;
        }
        ok = 0; a = e;
    }
    return ok;
}
// Drop a pool's references; segments no pool needs any more are given back. Caller holds g_pl and g_rw for writing
static void uncover(seglist *l, segvec *v) {
    for (int j = 0; j < l->n; j++) { int k = sg_find(l->lo[j]); if (k >= 0 && g_sg[k].lo == l->lo[j] && --g_sg[k].refs <= 0) detach(k, v); }
    free(l->lo); *l = (seglist){0};
}

// Without placed maps (an emulator's driver), host memory the GPU sees: one allocation of the guest type mapped wherever the driver maps it, entered as a segment at that address.
// For the selftest only (a game's pools must sit at their own addresses); it stays for the process's life
void *vka_mem_mapped(size_t n) {
    if (!vka_init()) return NULL;
    seg_t s = {.refs = 1 << 30}; void *p = NULL; VkMemoryRequirements mr;
    if (!(s.buf = seg_buffer(n))) return NULL;
    vk.vkGetBufferMemoryRequirements(V.dev, s.buf, &mr);
    VkMemoryAllocateFlagsInfo af = {VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_FLAGS_INFO, .flags = VK_MEMORY_ALLOCATE_DEVICE_ADDRESS_BIT};
    VkMemoryAllocateInfo ai = {VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO, .pNext = V.bda ? &af : NULL, .allocationSize = mr.size, .memoryTypeIndex = V.guest_type};
    if (V.guest_type == UINT32_MAX || !(mr.memoryTypeBits >> V.guest_type & 1) || vk.vkAllocateMemory(V.dev, &ai, NULL, &s.mem) || vk.vkBindBufferMemory(V.dev, s.buf, s.mem, 0)
        || vk.vkMapMemory(V.dev, s.mem, 0, VK_WHOLE_SIZE, 0, &p)) { vk.vkDestroyBuffer(V.dev, s.buf, NULL); if (s.mem) vk.vkFreeMemory(V.dev, s.mem, NULL); return NULL; }
    memset(p, 0, n);
    s.lo = (uintptr_t)p; s.hi = s.lo + n;
    if (V.bda) { VkBufferDeviceAddressInfo bdi = {VK_STRUCTURE_TYPE_BUFFER_DEVICE_ADDRESS_INFO, .buffer = s.buf}; s.bda = vk.vkGetBufferDeviceAddress(V.dev, &bdi); }
    pthread_mutex_lock(&g_pl); pthread_rwlock_wrlock(&g_rw); int in = sg_insert(&s); pthread_rwlock_unlock(&g_rw); pthread_mutex_unlock(&g_pl);
    if (!in) { VRED("mapped memory %p+%#zx: no memory for the segment table", p, n); vk.vkUnmapMemory(V.dev, s.mem); vk.vkDestroyBuffer(V.dev, s.buf, NULL); vk.vkFreeMemory(V.dev, s.mem, NULL); return NULL; }
    return p;
}

// The host gives [lo, hi) back (heap shrink, UnmapPhysicalMemory). A segment there stays, with what the range covers of it noted as a hole ("Ranges given back inside
// placed memory", above), also when the range covers all of it: a segment in the table is referenced by a pool that is live or being finalized, and it goes at that
// pool's finalize (mtl_pool_del), through the pool's own references. Xenoblade Chronicles X makes small pools (0x2000-0x5000) in a block it maps with
// MapPhysicalMemory, then its main thread unmaps the block while another thread finalizes the pools, in either order. Giving such a segment back here (as before)
// left the pools' references naming a segment that had gone: the finalize then dropped a reference on whatever segment sat at that address. Kept, the segment's Vulkan
// memory (a few pages there) stays allocated until the finalize; lookups answer "not placed" for all of it meanwhile.
// Before it looks, the release waits for give-backs over the range that another thread has started (mtl_pool_del: the segment left the table, unplace runs without
// g_pl): returning at once let the host map inaccessible pages over a range that unplace was still reading and mapping read-write again (#1334: SIGSEGV in unplace,
// a read of a page given back). The wait drops g_pl and g_rw. Lock order: the host holds its map lock (hle_svc.c g_map_lock) here, then g_pl, then g_pend.mu; a
// give-back takes g_rw, g_swmu, g_pl (holes_gone) and g_pend.mu, never the host's map lock, and its fence wait needs only the replay thread, which never takes the
// host's map lock either (hle_svc.c dm_guest_read_mapped). DM_VK_RELEASE_PART=0: every segment the range touches is taken from the GPU, as before holes
static void lazy_release_note(uintptr_t lo, uintptr_t hi);
static int pool_over(uintptr_t lo, uintptr_t hi, uintptr_t *mem, uint64_t *size);   // PEANUTS: a live pool over [lo, hi) (Pools, below)
static _Atomic uint64_t g_rel_live, g_rel_whole;   // give-backs under a live pool's segment kept as holes, and of those, the ones over a whole segment
int vka_mem_release(uintptr_t lo, uintptr_t hi) {
    if (!vka_ok() || hi <= lo) return 0;
    segvec v = {0};
    struct { uintptr_t lo, hi, slo, shi; int whole; } part[4]; int npart = 0, nholes = 0; uint64_t hbytes = 0;   // PEANUTS: the holes this call made (the first 4, for its lines)
    pthread_mutex_lock(&g_pl);
    while (pend_wait_as(lo, hi, "before the host gives the range back")) {}   // (detach runs under g_pl: none starts over the range after this but ours)
    fb_unwait(lo, hi);   // 3DECKER-NX: nor a move to the file (fb_gone below drops what was moved)
    pthread_rwlock_wrlock(&g_rw);
    int k = sg_find(lo); if (k < 0 || g_sg[k].hi <= lo) k++;
    while (k < g_nsg && g_sg[k].lo < hi) {
        uint64_t clo, chi; int plan = vkh_release_plan(&g_hole, g_sg[k].lo, g_sg[k].hi, lo, hi, release_part(), &clo, &chi);
        if (plan == VKH_NONE) { k++; continue; }
        if (plan == VKH_HOLE) {
            if (npart < 4) part[npart++] = (typeof(part[0])){(uintptr_t)clo, (uintptr_t)chi, g_sg[k].lo, g_sg[k].hi, vkh_covers(&g_hole, g_sg[k].lo, g_sg[k].hi)};
            atomic_fetch_add(&g_sg_gen, 1);   // (the lookup caches hold the segment, or its parts between the holes it had)
            k++; continue;
        }
        static _Atomic int nred; if (atomic_fetch_add(&nred, 1) < 8) VRED("guest memory %#lx+%#lx is given back under pool memory %#lx+%#lx (%s): that memory leaves the GPU, and a later finalize of its pool finds the segment gone",
                                                                          (unsigned long)lo, (unsigned long)(hi - lo), (unsigned long)g_sg[k].lo, (unsigned long)(g_sg[k].hi - g_sg[k].lo), release_part() ? "no memory to note it as a range given back" : "DM_VK_RELEASE_PART=0");
        if (!detach(k, &v)) k++;   // (no memory to give it back: it stays, and the walk goes on past it)
    }
    atomic_store(&g_nhole, g_hole.n); nholes = g_hole.n; hbytes = vkh_bytes(&g_hole);   // PEANUTS
    pthread_rwlock_unlock(&g_rw); pthread_mutex_unlock(&g_pl);
    unplace_all(&v);
    // PEANUTS begin: the lines of the holes made (outside the table's lock). Under a pool that is still live the game gave back memory its pool still names: the
    // segment stays until the pool is finalized (counted); with no live pool there it is the range of a finalized pool that a joined segment still held, or of a pool
    // being finalized right now
    for (int i = 0; i < npart; i++) {
        uintptr_t pm = 0; uint64_t psz = 0;
        static _Atomic int nlog; int c;
        if (part[i].whole ? pool_over(part[i].slo, part[i].shi, &pm, &psz) : pool_over(part[i].lo, part[i].hi, &pm, &psz)) {
            uint64_t n = atomic_fetch_add(&g_rel_live, 1) + 1, w = atomic_load(&g_rel_whole) + (part[i].whole ? 1 : 0); if (part[i].whole) atomic_fetch_add(&g_rel_whole, 1);
            if (n <= 8 || !(n & 63)) VLOG("guest memory %#lx+%#lx is given back under live pool memory %#lx+%#llx: %#lx+%#lx of placed memory %#lx+%#lx is not placed until it is mapped again%s (%llu such give-backs, %llu over a whole segment)",
                                          (unsigned long)lo, (unsigned long)(hi - lo), (unsigned long)pm, (unsigned long long)psz, (unsigned long)part[i].lo, (unsigned long)(part[i].hi - part[i].lo), (unsigned long)part[i].slo, (unsigned long)(part[i].shi - part[i].slo),
                                          part[i].whole ? "; the segment is kept until its pools are finalized" : ", the rest stays", (unsigned long long)n, (unsigned long long)w);
        } else if ((c = atomic_fetch_add(&nlog, 1)) < 8 || !(c & 63))
            VLOG("guest memory %#lx+%#lx is given back inside placed memory %#lx+%#lx (no live pool there): %#lx+%#lx is no longer placed, %s (%d ranges given back inside placed memory now, %.1f MiB)",
                 (unsigned long)lo, (unsigned long)(hi - lo), (unsigned long)part[i].slo, (unsigned long)(part[i].shi - part[i].slo), (unsigned long)part[i].lo, (unsigned long)(part[i].hi - part[i].lo),
                 part[i].whole ? "the segment goes when the pool being finalized drops it" : "the rest stays", nholes, hbytes / 1048576.0);
    }
    // PEANUTS end
    lazy_release_note(lo, hi);   // pools not placed yet over the range: their storage leaves the guest too
    fb_gone(lo, hi, 0);          // file-backed pieces there: dropped (the host maps fresh pages over the range next)
    return 0;
}

// The segments this thread found, by address block (the draws look up their vertex and uniform buffers, ~10 lookups a draw): valid while g_sg_gen stands.
// A segment is unplaced only after the last fence reserved has completed (unplace), so one still in a cache that the generation has not caught yet is not freed under
// a submission that uses it
enum { NLC = 1024 };   // direct-mapped by 64 KiB block of the address: the level's ~8,000 draws read buffers in ~1,000 segments
// 3DECKER-NX: DM_VK_MALI_LOOKUP=1 (default 0; read when the table changes), from dm/gfx/vk_android/vka_mem.c: an address also has a hashed slot, which takes its segment when another
// one holds the direct slot, and keeps the gap around the last address in no segment, [ng[0], ng[1]): those took the lock and the search every time. With it pool_need has its 1024
// slots by a hash instead of 64 by block, and vka_mem_chunks keeps its last answer
typedef struct { uint64_t gen; seg_t s[NLC]; uintptr_t ng[NLC][2]; int fast; } lcache;
_Static_assert(NLC == 1 << (64 - 54), "lookup hashes into the top 10 bits");
static _Atomic int g_lk_fast;
static __thread lcache *t_lc;
// The recording thread's cache outside TLS: a __thread variable of a dlopen'ed library is reached through the dynamic TLS descriptor resolver at every access, and the
// lookups run ~10 times a draw (profile p2: the lookup 8 % of the replay thread, the resolver in it). The first thread that records a submission (vka_mem_rec_thread) owns it
// for the life of the process; any other thread keeps its own TLS cache, so the global one is only ever touched by its owner (DM_VK_LC_GLOBAL=0: TLS for every thread)
static lcache g_rlc; static _Atomic(void *) g_rlc_tp;
void vka_mem_rec_thread(void) {
    void *tp = __builtin_thread_pointer(), *none = NULL;
    if (!atomic_load_explicit(&g_rlc_tp, memory_order_relaxed) && VKA_ENV("DM_VK_LC_GLOBAL", 1)) atomic_compare_exchange_strong(&g_rlc_tp, &none, tp);
}
static const seg_t *lookup(uintptr_t a, seg_t *tmp) {   // the segment holding a, or NULL
    lcache *c;
    if (__builtin_thread_pointer() == atomic_load_explicit(&g_rlc_tp, memory_order_relaxed)) c = &g_rlc;
    else { c = t_lc; if (!c) c = t_lc = calloc(1, sizeof *c); }
    uint64_t gen = atomic_load_explicit(&g_sg_gen, memory_order_acquire);
    seg_t *e = c ? &c->s[(a >> 16) & (NLC - 1)] : NULL;
    if (e && c->gen == gen && a >= e->lo && a < e->hi) return e;
    unsigned li = (unsigned)((uint64_t)(a >> 16) * 0x9E3779B97F4A7C15ull >> 54);
    if (c && c->fast && c->gen == gen) {
        const seg_t *h = &c->s[li];
        if (a >= h->lo && a < h->hi) return h;
        if (a >= c->ng[li][0] && a < c->ng[li][1]) return NULL;   // in the gap this slot last found
    }
    if (pthread_rwlock_tryrdlock(&g_rw)) {   // contended: a table edit holds it
        uint64_t t0 = mono_ns(); pthread_rwlock_rdlock(&g_rw);
        atomic_fetch_add_explicit(c == &g_rlc ? &g_lkw_rec_ns : &g_lkw_oth_ns, mono_ns() - t0, memory_order_relaxed);
    }
    gen = atomic_load_explicit(&g_sg_gen, memory_order_relaxed);
    if (c && c->gen != gen) {
        memset(c->s, 0, sizeof c->s); c->gen = gen; c->fast = VKA_ENV("DM_VK_MALI_LOOKUP", 0) > 0; atomic_store_explicit(&g_lk_fast, c->fast, memory_order_relaxed);
        if (c->fast) memset(c->ng, 0, sizeof c->ng);
    }
    int i = sg_find(a); const seg_t *r = NULL;
    if (i >= 0 && a < g_sg[i].hi) {
        *tmp = g_sg[i]; r = tmp;
        // PEANUTS begin: with ranges given back inside segments, the answer is the part of the segment around a that holds none (its start boff bytes into the buffer), and none for an address in one
        if (g_hole.n) {
            uint64_t plo, phi;
            if (!vkh_piece(&g_hole, tmp->lo, tmp->hi, a, &plo, &phi)) r = NULL;
            else { tmp->boff = plo - tmp->lo; if (tmp->bda) tmp->bda += tmp->boff; tmp->lo = (uintptr_t)plo; tmp->hi = (uintptr_t)phi; }
        }
        // PEANUTS end
        if (c && r) { seg_t *h = &c->s[li]; *(c->fast && e->hi && !h->hi ? h : e) = *tmp; }   // PEANUTS: the answer (was g_sg[i])
    } else if (c && c->fast) {   // in no segment: the gap from the segment before a to the one after it
        c->ng[li][0] = i >= 0 ? g_sg[i].hi : 0; c->ng[li][1] = i + 1 < g_nsg ? g_sg[i + 1].lo : UINTPTR_MAX;
    }
    pthread_rwlock_unlock(&g_rw);
    return r;
}
int vka_addr(uint64_t addr, uint64_t len, VkBuffer *buf, VkDeviceSize *off, VkDeviceAddress *bda) {
    seg_t tmp; const seg_t *g = lookup((uintptr_t)addr, &tmp);
    int ok = g && addr + len <= g->hi;
    if (ok) { if (buf) *buf = g->buf; if (off) *off = addr - g->lo + g->boff; if (bda) *bda = g->bda ? g->bda + (addr - g->lo) : 0; }   // PEANUTS: boff
    return ok;
}

// Diagnostics (DM_VK_NANSCAN): the segment holding addr and its neighbours
void vka_mem_describe(uint64_t addr, char *out, size_t n) {
    pthread_rwlock_rdlock(&g_rw);
    int i = sg_find((uintptr_t)addr); size_t o = 0;
    o += (size_t)snprintf(out + o, n - o, "%d segments; ", g_nsg);
    for (int k = i - 1; k <= i + 1 && o < n; k++) if (k >= 0 && k < g_nsg)
        o += (size_t)snprintf(out + o, n - o, "%s[%#lx-%#lx refs %d mem %#llx] ", k == i ? "*" : "", (unsigned long)g_sg[k].lo, (unsigned long)g_sg[k].hi, g_sg[k].refs, (unsigned long long)(uintptr_t)g_sg[k].mem);
    pthread_rwlock_unlock(&g_rw);
}
// 3DECKER-NX: from Swap2 Native 51b2fd2 by seedds (MIT; LICENSE and NOTICE): the placed segment whose buffer holds a GPU address, or the nearest below it (vka_dev.c mali_fault)
void vka_mem_describe_gpu(uint64_t va, char *out, size_t n) {
    pthread_rwlock_rdlock(&g_rw);
    int hit = -1, near = -1; uint64_t gap = ~0ull;
    for (int k = 0; k < g_nsg; k++) {
        uint64_t b = g_sg[k].bda, e = b + (g_sg[k].hi - g_sg[k].lo); if (!b) continue;
        if (va >= b && va < e) { hit = k; break; }
        if (va >= e && va - e < gap) { gap = va - e; near = k; }
    }
    if (hit >= 0) snprintf(out, n, "in placed segment [%#lx-%#lx] (device %#llx, +%#llx; refs %d)", (unsigned long)g_sg[hit].lo, (unsigned long)g_sg[hit].hi,
                           (unsigned long long)g_sg[hit].bda, (unsigned long long)(va - g_sg[hit].bda), g_sg[hit].refs);
    else if (near >= 0) snprintf(out, n, "no placed segment's buffer (%d segments; the nearest below, [%#lx-%#lx] device %#llx, ends %#llx before: an image, a freed segment or the driver's memory)",
                                 g_nsg, (unsigned long)g_sg[near].lo, (unsigned long)g_sg[near].hi, (unsigned long long)g_sg[near].bda, (unsigned long long)gap);
    else snprintf(out, n, "no placed segment's buffer (%d segments)", g_nsg);
    pthread_rwlock_unlock(&g_rw);
}
// 3DECKER-NX: the same for a GPU hang's fault address, with the memory given back last (FIFA 23 on Mali stops at a read of an address no line names: freed memory, or a bad
// argument?). The locks are only tried, for 20 ms: the thread that declares the hang may hold one
static int try_ms(int (*take)(void)) { for (int i = 0; i < 20; i++) { if (!take()) return 1; usleep(1000); } return 0; }
static int take_rw(void) { return pthread_rwlock_tryrdlock(&g_rw); }
static int take_freed(void) { return pthread_mutex_trylock(&g_freed_mu); }
void vka_mem_describe_fault(uint64_t va, char *out, size_t n) {
    size_t o = 0; out[0] = 0;
    if (try_ms(take_freed)) {
        const vkfr_ent *e = vkfr_find(&g_freed, va);
        if (e) o = (size_t)snprintf(out, n, "in pool memory given back %.3f s ago (guest %#llx+%#llx, +%#llx, after fence %llu, %s); now ", (mono_ns() - e->t_ns) / 1e9, (unsigned long long)e->guest,
                                    (unsigned long long)e->size, (unsigned long long)(va - e->bda), (unsigned long long)e->fence, e->freed ? "freed" : "not freed yet");
        else o = (size_t)snprintf(out, n, "in none of the last %llu pools given back; ", (unsigned long long)(g_freed.n < VKFR_N ? g_freed.n : VKFR_N));
        pthread_mutex_unlock(&g_freed_mu);
    }
    if (o >= n) return;
    if (!try_ms(take_rw)) { snprintf(out + o, n - o, "the segment table is busy"); return; }
    pthread_rwlock_unlock(&g_rw); vka_mem_describe_gpu(va, out + o, n - o);
}
// The words the GPU's copy of a guest address holds (an indirect draw's arguments), as the CPU sees them: 0 when it is not in a Mali segment
int vka_mem_gpu_words(uint64_t addr, uint32_t *w, int nw) {
    if (!try_ms(take_rw)) return 0;
    int i = sg_find((uintptr_t)addr), ok = i >= 0 && addr >= g_sg[i].lo && addr < g_sg[i].hi && (uint64_t)nw * 4 <= g_sg[i].hi - addr && g_sg[i].mali_mapped;
    if (ok) memcpy(w, (const uint8_t *)g_sg[i].mali_mapped + (addr - g_sg[i].lo), (size_t)nw * 4);
    pthread_rwlock_unlock(&g_rw); return ok;
}
uint64_t vka_addr_run(uint64_t addr, uint64_t len, VkBuffer *buf, VkDeviceSize *off) {
    seg_t tmp; const seg_t *g = lookup((uintptr_t)addr, &tmp); uint64_t n = 0;
    if (g) { n = g->hi - addr; if (n > len) n = len; *buf = g->buf; *off = addr - g->lo + g->boff; }   // PEANUTS: boff
    return n;
}

// PEANUTS begin: GPU bindings resolve NVN virtual pools, queue targeted cross-pool segment joins, and support CPU reads through virtual-pool mappings
static void rjoin_queue(uintptr_t a, uintptr_t e, const char *why);
uint64_t nvn_sparse_run(uint64_t addr, uint64_t len, uint64_t *physical);
// 3DECKER-NX: as the standard tree (3f2142f2d). // The replay thread's translations, remembered (DM_VK_GAR_MEMO, live, default 1): it translates the same few buffer ranges thousands of times a frame (DOOM Eternal binds
// ~67,000 buffer ranges a frame, 82 % of them the range the draw before bound). A translation depends only on the segment map and the virtual pools' maps, so a slot keyed
// by address, length and both generations answers a repeat without the segment and chunk lookups. The generations are read before translating: a change during it leaves
// a stale key. Only the thread that owns the global lookup cache (vka_mem_rec_thread) reads or writes the slots
typedef struct { uint64_t addr, len, sg, vp, run; VkBuffer buf; VkDeviceSize off; } gar_ent;
static gar_ent g_gar[4096];
static vksg_front g_gfront;
static uint64_t gpu_addr_run(uint64_t addr, uint64_t len, VkBuffer *buf, VkDeviceSize *off);
uint64_t vka_gpu_addr_run(uint64_t addr, uint64_t len, VkBuffer *buf, VkDeviceSize *off) {
    if (!len || __builtin_thread_pointer() != atomic_load_explicit(&g_rlc_tp, memory_order_relaxed) || !VKA_ENV("DM_VK_GAR_MEMO", 1)) return gpu_addr_run(addr, len, buf, off);
    uint64_t sg = atomic_load_explicit(&g_sg_gen, memory_order_acquire), vp = nvn_sparse_gen();
    uint64_t fb, fo, fr = vksg_run(&g_gfront, sg, addr, len, &fb, &fo);   // 3DECKER-NX: the last segments first (vka_segfront.h)
    if (fr) { *buf = (VkBuffer)fb; *off = fo; return fr; }
    gar_ent *e = &g_gar[(addr ^ (len << 32 | len >> 32)) * 0x9E3779B97F4A7C15ull >> 52];   // (52: the top 12 bits, 4,096 slots)
    if (e->addr == addr && e->len == len && e->sg == sg && e->vp == vp) { *buf = e->buf; *off = e->off; return e->run; }
    uint64_t run = gpu_addr_run(addr, len, buf, off);
    if (run) *e = (gar_ent){addr, len, sg, vp, run, *buf, *off};
    seg_t tmp; const seg_t *g = run ? lookup((uintptr_t)addr, &tmp) : NULL;   // (none: an address of a virtual pool, which only the table above keeps)
    if (g) vksg_put(&g_gfront, sg, (vksg_seg){g->lo, g->hi, (uint64_t)g->buf, g->boff});
    return run;
}
static uint64_t gpu_addr_run(uint64_t addr, uint64_t len, VkBuffer *buf, VkDeviceSize *off) {
    uint64_t run = vka_addr_run(addr, len, buf, off);
    if (run || !len) return run;
    uint64_t physical = 0;
    uint64_t mapped = nvn_sparse_run(addr, len, &physical);
    if (!mapped) return 0;
    mtl_pool_need((const void *)(uintptr_t)physical, mapped, "a buffer in an NVN virtual pool");
    run = vka_addr_run(physical, mapped, buf, off);
    if (run && run < mapped) {
        VkBuffer nb; VkDeviceSize no;
        if (vka_addr_run(physical + run, 1, &nb, &no))
            rjoin_queue((uintptr_t)physical, (uintptr_t)(physical + mapped), "virtual pool buffer");
    }
    static _Atomic int logged;
    if (!atomic_exchange(&logged, 1)) VLOG("virtual pool buffer %#llx resolves to %#llx (%llu of %llu bytes placed)",
                                           (unsigned long long)addr, (unsigned long long)physical, (unsigned long long)run, (unsigned long long)mapped);
    return run;
}
// Windows over a virtual pool: a range the game gives the GPU in one piece (a storage buffer) whose bytes lie in several runs of physical memory, which vka_gpu_addr_run cannot make
// one buffer range. A virtual pool is built from the game's physical pools, mapped at virtual offsets of their own, and a pool is placed as a segment (one VkDeviceMemory, one
// VkBuffer) of its own: Monster Hunter Rise maps 4 MiB pools one after another into a virtual range, and its allocator hands them out downwards, so virtual piece k + 1 lies
// 4 MiB below piece k in guest memory: adjacent, but in the opposite order, which no join of segments can make one range. A range of 10 to 24 MiB of such a pool was bound as its first 4 MiB
// and the shaders read past that (robustness is off): the shadow pixel shaders walk a tree in an 18.9 MiB window, so their loops ran on garbage and never ended (the GPU hung on both
// drivers), and the vertex and compute shaders that read the rest of such buffers (the characters') read garbage too.
// The window is one sparse buffer over the range (sparse binding and residency), whose granules are bound, in virtual order, to the memory the segments already hold: no copy, and
// the GPU's writes to it are the game's (the same bytes as the segment buffers). Binds go through vka_sparse.c's queue (before the next submission, which every later one waits
// for); the pieces are looked up again when the table of segments or the virtual pool's maps change (vka_gmem_gen). A gap with nothing mapped stays unbound and reads 0.
// DM_VK_VWIN=0 turns it off (then a storage buffer is cut at its first run, as before)
enum { VW_MAX = 24, VW_PIECES = 128, VW_GRAN = 65536 };
typedef struct { uint64_t v, n; VkDeviceMemory mem; VkDeviceSize moff; uint64_t seg; } vpiece;   // seg: the segment's id (vw_seg_id; 0: not told apart)
typedef struct { uint64_t lo, hi; VkBuffer buf; vka_gmem_gen_t gen; int np, ready; vpiece p[VW_PIECES]; } vwin;
// 3DECKER-NX: a piece is the same as before only if it is of the same segment. Pool memory given back and placed again can get the freed VkDeviceMemory's handle (drivers hand
// out pointers): the same handle, size and offset at the same virtual address looked like the binding the window had, so it stayed bound to the freed memory while the
// submissions after it read it. The Switch 2 engine tells segments apart already. Found with a GPU that lags (dm/tools/tests/test_vwin_freed_memory.py), not by a game's
// fault. DM_VK_VWIN_SEG=0 (restart): judged by the handle, as before
static int vw_seg_id(void) { static int on = -1; if (on < 0) on = VKA_ENV("DM_VK_VWIN_SEG", 1) != 0; return on; }
static vwin g_vw[VW_MAX]; static int g_nvw; static pthread_mutex_t g_vwmu = PTHREAD_MUTEX_INITIALIZER;
static uint64_t vw_up(uint64_t n) { return (n + VW_GRAN - 1) & ~(uint64_t)(VW_GRAN - 1); }
// The pieces of physical memory (each inside one segment) behind [lo, hi), by virtual address, merged where both the virtual and the memory offsets follow on; -1: a piece the granule
// cannot bind (its virtual start, its memory offset, or its rounded-up end past its segment)
static int vw_pieces(uint64_t lo, uint64_t hi, vpiece *out, int cap, char *why, size_t nw) {
    int np = 0; why[0] = 0;
    for (uint64_t pos = lo; pos < hi;) {
        uint64_t ph = 0, k = nvn_sparse_run(pos, hi - pos, &ph);
        if (!k) { pos += 4096; continue; }   // nothing mapped here
        mtl_pool_need((const void *)(uintptr_t)ph, k, "a buffer in an NVN virtual pool");
        for (uint64_t done = 0; done < k;) {
            seg_t tmp; const seg_t *g = lookup((uintptr_t)(ph + done), &tmp);
            if (!g) break;   // not placed (it stays unbound)
            uint64_t n = g->hi - (ph + done); if (n > k - done) n = k - done;
            VkDeviceSize moff = (ph + done) - g->lo + g->boff, segsz = g->hi - g->lo + g->boff;   // (a buffer is bound to its memory at 0)
            uint64_t v = pos + done;
            if ((v - lo) % VW_GRAN || moff % VW_GRAN || moff + vw_up(n) > segsz) {
                snprintf(why, nw, "piece at virtual +%#llx (%#llx bytes) is %#llx into its segment of %#llx bytes (sparse granule %u)", (unsigned long long)(v - lo), (unsigned long long)n, (unsigned long long)moff, (unsigned long long)segsz, VW_GRAN); return -1; }
            if (np && out[np - 1].mem == g->mem && out[np - 1].v + out[np - 1].n == v && out[np - 1].moff + out[np - 1].n == moff && !(out[np - 1].n % VW_GRAN)) out[np - 1].n += n;
            else { if (np == cap) { snprintf(why, nw, "more than %d pieces", cap); return -1; } out[np++] = (vpiece){v, n, g->mem, moff, vw_seg_id() ? g->id : 0}; }
            done += n;
        }
        pos += k;
    }
    return np;
}
#define VW_SAME(a, b) ((a).v == (b).v && (a).n == (b).n && (a).mem == (b).mem && (a).moff == (b).moff && (a).seg == (b).seg)
// Make the window's binds current (caller holds g_vwmu): the pieces it has that are gone are unbound, the new ones bound (both queued: vks_buf_bind); 1 = current
static int vw_sync(vwin *w) {
    vka_gmem_gen_t gen = vka_gmem_gen();   // (read before the pieces: a change while they are looked up makes the next call look again)
    if (w->ready && vka_gmem_gen_eq(w->gen, gen)) return 1;
    vpiece np[VW_PIECES]; char why[200]; int n = vw_pieces(w->lo, w->hi, np, VW_PIECES, why, sizeof why);
    if (n < 0) { static _Atomic int k; if (atomic_fetch_add(&k, 1) < 6) VRED("virtual window %#llx+%#llx: %s: the range stays cut at its first run", (unsigned long long)w->lo, (unsigned long long)(w->hi - w->lo), why); return 0; }
    for (int i = 0; i < w->np; i++) {
        int keep = 0; for (int j = 0; j < n && !keep; j++) keep = VW_SAME(w->p[i], np[j]) || (vw_seg_id() && w->p[i].v == np[j].v && w->p[i].n == np[j].n);   // 3DECKER-NX: or bound again over the same range below (no unbind of it in the same batch)
        if (!keep) vks_buf_bind(w->buf, w->p[i].v - w->lo, vw_up(w->p[i].n), VK_NULL_HANDLE, 0);
    }
    int nb = 0;
    for (int j = 0; j < n; j++) {
        int had = 0; for (int i = 0; i < w->np && !had; i++) had = VW_SAME(w->p[i], np[j]);
        if (!had) { vks_buf_bind(w->buf, np[j].v - w->lo, vw_up(np[j].n), np[j].mem, np[j].moff); nb++; }
    }
    static _Atomic int logged; if (nb && atomic_fetch_add(&logged, 1) < 16)
        VLOG("virtual window %#llx+%#llx: %d piece%s of physical memory bound as one buffer (%d new binds)", (unsigned long long)w->lo, (unsigned long long)(w->hi - w->lo), n, n == 1 ? "" : "s", nb);
    memcpy(w->p, np, (size_t)n * sizeof *np); w->np = n; w->gen = gen; w->ready = 1;
    return 1;
}
static vwin *vw_new(uint64_t lo, uint64_t hi) {
    if (g_nvw == VW_MAX) { VRED_ONCE("virtual windows: all %d in use, a range stays cut at its first run", VW_MAX); return NULL; }
    VkBufferCreateInfo bi = {VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO, .flags = VK_BUFFER_CREATE_SPARSE_BINDING_BIT | VK_BUFFER_CREATE_SPARSE_RESIDENCY_BIT, .size = hi - lo,
        .usage = VK_BUFFER_USAGE_TRANSFER_SRC_BIT | VK_BUFFER_USAGE_TRANSFER_DST_BIT | VK_BUFFER_USAGE_UNIFORM_BUFFER_BIT | VK_BUFFER_USAGE_STORAGE_BUFFER_BIT |
                 VK_BUFFER_USAGE_INDEX_BUFFER_BIT | VK_BUFFER_USAGE_VERTEX_BUFFER_BIT | VK_BUFFER_USAGE_INDIRECT_BUFFER_BIT |
                 VK_BUFFER_USAGE_UNIFORM_TEXEL_BUFFER_BIT | VK_BUFFER_USAGE_STORAGE_TEXEL_BUFFER_BIT};
    VkBuffer b = VK_NULL_HANDLE; VkResult r = vk.vkCreateBuffer(V.dev, &bi, NULL, &b);
    if (r) { VRED_ONCE("virtual window: vkCreateBuffer %d (%llu bytes): a range stays cut at its first run", r, (unsigned long long)(hi - lo)); return NULL; }
    VkMemoryRequirements mr; vk.vkGetBufferMemoryRequirements(V.dev, b, &mr);
    if (!mr.alignment || VW_GRAN % mr.alignment || V.guest_type == UINT32_MAX || !(mr.memoryTypeBits >> V.guest_type & 1)) {
        VRED_ONCE("virtual window: the sparse buffer needs alignment %llu and memory types %#x, not the guest type %u at %u: ranges stay cut at their first run", (unsigned long long)mr.alignment, mr.memoryTypeBits, V.guest_type, VW_GRAN);
        vk.vkDestroyBuffer(V.dev, b, NULL); return NULL;
    }
    vwin *w = &g_vw[g_nvw++]; memset(w, 0, sizeof *w); w->lo = lo; w->hi = hi; w->buf = b; return w;
}
// [addr, addr + len) of a virtual pool as one range of a sparse buffer (*buf at *off), len bytes of it; 0: not possible (the caller keeps what vka_gpu_addr_run gave)
uint64_t vka_vwin_run(uint64_t addr, uint64_t len, VkBuffer *buf, VkDeviceSize *off) {
    static int on = -1; if (on < 0) on = V.sparse_buf && VKA_ENV("DM_VK_VWIN", 1) && vks_timeline();
    if (!on || !len || vka_hung()) return 0;
    // The window starts at addr itself, not at its granule: a sparse buffer's offsets only have to follow the memory's (the pools are 2 MiB aligned), and a game's buffer may start
    // anywhere in the virtual granule (Monster Hunter Rise's at 32 KiB into it)
    uint64_t lo = addr, hi = addr + vw_up(len), r = 0;
    pthread_mutex_lock(&g_vwmu);
    vwin *w = NULL; for (int i = 0; i < g_nvw && !w; i++) if (g_vw[i].lo <= addr && addr + len <= g_vw[i].hi) w = &g_vw[i];
    if (!w) w = vw_new(lo, hi);
    if (w && vw_sync(w) && w->np > 0) { *buf = w->buf; *off = addr - w->lo; r = len; }   // no piece placed: 0, so the caller keeps the first run (or counts it unplaced)
    pthread_mutex_unlock(&g_vwmu);
    return r;
}
// 3DECKER-NX: an index buffer in several pieces of memory as one range of a sparse buffer (DM_VK_IB_VWIN; vka_vwidx.h): len bytes from addr, of which the first must have
// memory; 0: not possible, the caller keeps the first run. The window starts where the memory's granule does, not at addr (an index buffer starts anywhere). VWIX_KEEP
// windows stay for the storage buffers (vka_vwin_run), and an address that has no window is not looked at again until the memory's map changes
enum { VWIX_KEEP = 8, VWIX_MISS = 256 };
static int vwix_have(uint64_t lo, uint64_t hi, uint64_t addr, uint64_t must) {
    vpiece p[VW_PIECES]; vwix_piece q[VW_PIECES]; char why[200]; int n = vw_pieces(lo, hi, p, VW_PIECES, why, sizeof why);
    for (int i = 0; i < n; i++) q[i] = (vwix_piece){p[i].v, p[i].n};
    return n > 0 && vwix_holds(q, n, addr, must);
}
uint64_t vka_vwin_index(uint64_t addr, uint64_t len, uint64_t must, VkBuffer *buf, VkDeviceSize *off) {
    static int on = -1;
    if (on < 0) { on = V.sparse_buf && VKA_ENV("DM_VK_VWIN", 1) && vks_timeline(); VLOG("index buffers in several pieces of memory: %s", on ? "drawn through sparse windows (DM_VK_IB_VWIN)" : "this driver has no sparse buffers: such draws stay skipped or cut"); }
    if (!on || !len || must > len || vka_hung()) return 0;
    static struct { uint64_t addr, len; vka_gmem_gen_t gen; } miss[VWIX_MISS];
    uint64_t r = 0; vka_gmem_gen_t gen = vka_gmem_gen(); unsigned h = (unsigned)((addr >> 2) ^ (addr >> 13)) % VWIX_MISS;
    pthread_mutex_lock(&g_vwmu);
    if (miss[h].addr == addr && miss[h].len == len && vka_gmem_gen_eq(miss[h].gen, gen)) { pthread_mutex_unlock(&g_vwmu); return 0; }
    vwin *w = NULL; for (int i = 0; i < g_nvw && !w; i++) if (g_vw[i].lo <= addr && addr + len <= g_vw[i].hi) w = &g_vw[i];
    uint64_t ph = 0, p2 = 0;
    if (!w && g_nvw + VWIX_KEEP >= VW_MAX) { static _Atomic int k; if (!atomic_fetch_add(&k, 1)) VLOG("index buffers in several pieces: all %d windows are in use", VW_MAX - VWIX_KEEP); }
    else if (!w && nvn_sparse_run(addr, 1, &ph)) {
        seg_t tmp; const seg_t *g = lookup((uintptr_t)ph, &tmp);
        uint64_t phase = g ? (ph - g->lo + g->boff) % VW_GRAN : 0;
        if (g && (!phase || (nvn_sparse_run(addr - phase, phase + 1, &p2) > phase && p2 == ph - phase))) {   // (the granule's start is mapped to the same memory)
            uint64_t lo, hi, blo, bhi; vwix_small(addr, len, phase, VW_GRAN, &lo, &hi); blo = lo; bhi = hi; vwix_block(VW_GRAN, &blo, &bhi);
            if (vwix_have(blo, bhi, addr, must)) w = vw_new(blo, bhi);
            else if (vwix_have(lo, hi, addr, must)) w = vw_new(lo, hi);
        }
    }
    if (w && vw_sync(w)) {
        vwix_piece q[VW_PIECES]; for (int i = 0; i < w->np; i++) q[i] = (vwix_piece){w->p[i].v, w->p[i].n};
        if (vwix_holds(q, w->np, addr, must)) { *buf = w->buf; *off = addr - w->lo; r = len; }
    }
    if (!r) { miss[h].addr = addr; miss[h].len = len; miss[h].gen = gen; }
    pthread_mutex_unlock(&g_vwmu);
    return r;
}
int vka_gpu_addr(uint64_t addr, uint64_t len, VkBuffer *buf, VkDeviceSize *off) {
    return len != 0 && vka_gpu_addr_run(addr, len, buf, off) == len;
}
int plat_mem_read(uint64_t addr, void *buf, size_t len);
uint64_t dm_guest_unmapped(uintptr_t addr, uint64_t len);
int vka_cpu_read_gpu(uint64_t addr, uint64_t n, void *out) {
    if (!n) return 1;
    if (vka_addr(addr, n, NULL, NULL, NULL)) { if (out) memcpy(out, (const void *)(uintptr_t)addr, (size_t)n); return 1; }
    uint64_t done = 0;
    while (done < n) {
        uint64_t phys = 0;
        uint64_t k = nvn_sparse_run(addr + done, n - done, &phys);
        if (!k) return 0;
        if (out) {
            if (vka_addr(phys, k, NULL, NULL, NULL)) memcpy((uint8_t *)out + done, (const void *)(uintptr_t)phys, (size_t)k);
            else if (plat_mem_read(phys, (uint8_t *)out + done, (size_t)k)) return 0;
        } else if (!vka_addr(phys, k, NULL, NULL, NULL) && dm_guest_unmapped((uintptr_t)phys, k)) return 0;
        done += k;
    }
    return 1;
}
// PEANUTS end

// Raw global memory's sink (dmsh_abi.h DMSH_GMEM_MAP_*, entry 0's words 6 and 7; vk_android_spv.py gmem_sink): the device address of a buffer of its own that the library's
// branchless helpers load from and store to when an address lies in no pool, so such an access touches no guest memory (the translator's helpers skipped it in a branch).
// The buffer is 16 KiB, the sink the 8 KiB-aligned address in it. Made once; 0 without buffer device addresses or when it could not be made (logged)
uint64_t vka_mem_sink(void) {
    static uint64_t bda; static int tried;
    if (tried || !V.bda) return bda;
    tried = 1;
    VkBuffer b; VkDeviceMemory mem; VkMemoryRequirements mr;
    VkBufferCreateInfo bi = {VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO, .size = 2 * VKA_GMEM_SINK_ALIGN, .usage = VK_BUFFER_USAGE_STORAGE_BUFFER_BIT | VK_BUFFER_USAGE_SHADER_DEVICE_ADDRESS_BIT};
    if (vk.vkCreateBuffer(V.dev, &bi, NULL, &b)) { VRED("raw global memory sink: vkCreateBuffer failed"); return 0; }
    vk.vkGetBufferMemoryRequirements(V.dev, b, &mr);
    uint32_t t = vka_mem_type(mr.memoryTypeBits, VK_MEMORY_PROPERTY_DEVICE_LOCAL_BIT, 0);
    if (t == UINT32_MAX) t = vka_mem_type(mr.memoryTypeBits, 0, 0);
    VkMemoryAllocateFlagsInfo af = {VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_FLAGS_INFO, .flags = VK_MEMORY_ALLOCATE_DEVICE_ADDRESS_BIT};
    VkMemoryAllocateInfo ai = {VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO, .pNext = &af, .allocationSize = mr.size, .memoryTypeIndex = t};
    if (t == UINT32_MAX || vk.vkAllocateMemory(V.dev, &ai, NULL, &mem)) { VRED("raw global memory sink: no memory"); vk.vkDestroyBuffer(V.dev, b, NULL); return 0; }
    vk.vkBindBufferMemory(V.dev, b, mem, 0);
    VkBufferDeviceAddressInfo bdi = {VK_STRUCTURE_TYPE_BUFFER_DEVICE_ADDRESS_INFO, .buffer = b};
    bda = vka_gmem_sink_at(vk.vkGetBufferDeviceAddress(V.dev, &bdi));   // 8 KiB aligned inside the buffer: its low word never reads as a hint (vka_gmem.h)
    return bda;   // (kept for the process's life)
}

// The placed segments in address order (raw global memory's table, vka_draw.c gmem_map): at most max, the count returned
// Save states: the placed ranges, for a save state (hle_nvn.c nvn_ss_*): pools it makes again get no new buffer, so they are placed by it. At most max into v; how many there are
int vka_mem_placed_runs(uint64_t (*v)[2], int max) { pthread_rwlock_rdlock(&g_rw); int n = g_nsg; for (int i = 0; i < n && i < max; i++) { v[i][0] = g_sg[i].lo; v[i][1] = g_sg[i].hi; } pthread_rwlock_unlock(&g_rw); return n; }
static int chunks_walk(uint64_t *lo, uint64_t *hi, uint64_t *bda, int max);
// 3DECKER-NX: with DM_VK_MALI_LOOKUP=1 the last answer is kept per generation pair (the segment table's, holes included, and the virtual pools' maps) and max: the draws and the write
// logs ask several times a frame. The generations are read before the walk, so a change during it leaves a stale key and the next call walks again
int vka_mem_chunks(uint64_t *lo, uint64_t *hi, uint64_t *bda, int max) {
    if (!atomic_load_explicit(&g_lk_fast, memory_order_relaxed)) return chunks_walk(lo, hi, bda, max);
    static pthread_mutex_t mu = PTHREAD_MUTEX_INITIALIZER;
    static struct { uint64_t sg, sp, *v; size_t cap; int max, n; } c = {.max = -1};
    uint64_t sg = atomic_load_explicit(&g_sg_gen, memory_order_acquire), sp = nvn_sparse_gen();
    pthread_mutex_lock(&mu);
    int n;
    if (c.max == max && c.sg == sg && c.sp == sp) {
        n = c.n; size_t k = n > 0 ? (size_t)n : 0;
        if (k) { memcpy(lo, c.v, k * sizeof *lo); memcpy(hi, c.v + k, k * sizeof *hi); memcpy(bda, c.v + 2 * k, k * sizeof *bda); }
    } else {
        n = chunks_walk(lo, hi, bda, max); size_t k = n > 0 ? (size_t)n : 0;
        if (3 * k > c.cap) { uint64_t *v = realloc(c.v, 3 * k * sizeof *v); if (v) { c.v = v; c.cap = 3 * k; } }
        if (3 * k <= c.cap) {
            if (k) { memcpy(c.v, lo, k * sizeof *lo); memcpy(c.v + k, hi, k * sizeof *hi); memcpy(c.v + 2 * k, bda, k * sizeof *bda); }
            c.sg = sg; c.sp = sp; c.max = max; c.n = n;
        } else c.max = -1;   // (no memory for the copy: the next call walks again)
    }
    pthread_mutex_unlock(&mu);
    return n;
}
static int chunks_walk(uint64_t *lo, uint64_t *hi, uint64_t *bda, int max) {
    // PEANUTS begin: list already-placed NVN virtual-pool runs alongside direct segments and merge linearly (no mtl_pool_need here)
    int vcap = (max > 0 && nvn_sparse_has()) ? (max > 4096 ? 4096 : max) : 0;
    uint64_t *vbuf = vcap > 0 ? malloc((size_t)vcap * 3 * sizeof(uint64_t)) : NULL;
    int nvr = 0;
    if (vbuf) nvr = nvn_sparse_runs(vbuf, vbuf + vcap, vbuf + 2 * vcap, vcap);
    uint64_t *tmp = (nvr > 0 && max > 0) ? malloc((size_t)max * 6 * sizeof(uint64_t)) : NULL;
    uint64_t *dlo = tmp ? tmp : lo, *dhi = tmp ? tmp + max : hi, *dbda = tmp ? tmp + 2 * max : bda;
    uint64_t *mlo = tmp ? tmp + 3 * max : NULL, *mhi = tmp ? tmp + 4 * max : NULL, *mbda = tmp ? tmp + 5 * max : NULL;
    // PEANUTS end
    pthread_rwlock_rdlock(&g_rw);
    int n = 0; for (int i = 0; i < g_nsg && n < max; i++) if (g_sg[i].bda) {
        if (!g_hole.n || !vkh_over(&g_hole, g_sg[i].lo, g_sg[i].hi)) { dlo[n] = g_sg[i].lo; dhi[n] = g_sg[i].hi; dbda[n] = g_sg[i].bda; n++; continue; }   // PEANUTS: dlo/dhi/dbda
        // PEANUTS: a segment with ranges given back inside it: its parts between them (an access in one goes to the sink, as in no pool)
        for (uint64_t at = g_sg[i].lo, a, e; n < max && vkh_next_piece(&g_hole, g_sg[i].lo, g_sg[i].hi, &at, &a, &e);) { dlo[n] = a; dhi[n] = e; dbda[n] = g_sg[i].bda + (a - g_sg[i].lo); n++; }   // PEANUTS: dlo/dhi/dbda
    }
    // PEANUTS begin: resolve already-placed pieces of each virtual-pool run (skipping unplaced physical gaps) and merge linearly
    int nv = 0; uint64_t vbytes = 0;
    if (tmp && vbuf && nvr > 0) {
        uint64_t *vlo = vbuf, *vhi = vbuf + vcap, *plo = vbuf + 2 * vcap;
        for (int j = 0; j < nvr && nv < max; j++) {
            uint64_t cur_v = vlo[j], end_v = vhi[j], cur_p = plo[j];
            while (cur_v < end_v && nv < max) {
                int si = sg_find((uintptr_t)cur_p);
                if (si < 0 || cur_p >= g_sg[si].hi || !g_sg[si].bda) {
                    int nxt = si + 1;
                    while (nxt < g_nsg && !g_sg[nxt].bda) nxt++;
                    if (nxt >= g_nsg || g_sg[nxt].lo >= cur_p + (end_v - cur_v)) break;
                    uint64_t skip = g_sg[nxt].lo - cur_p;
                    cur_v += skip; cur_p += skip;
                    continue;
                }
                uint64_t take = g_sg[si].hi - cur_p;
                if (take > end_v - cur_v) take = end_v - cur_v;
                if (!g_hole.n || !vkh_over(&g_hole, cur_p, cur_p + take)) {
                    mlo[nv] = cur_v; mhi[nv] = cur_v + take; mbda[nv] = g_sg[si].bda + (cur_p - g_sg[si].lo); nv++; vbytes += take;
                } else {
                    for (uint64_t at = cur_p, a, e; nv < max && vkh_next_piece(&g_hole, cur_p, cur_p + take, &at, &a, &e);) {
                        uint64_t va = cur_v + (a - cur_p), ve = cur_v + (e - cur_p);
                        mlo[nv] = va; mhi[nv] = ve; mbda[nv] = g_sg[si].bda + (a - g_sg[si].lo); nv++; vbytes += (ve - va);
                    }
                }
                cur_v += take; cur_p += take;
            }
        }
    }
    int n_total = n + nv, nsg = g_nsg;   // (nsg: dev's check below, read under the lock)
    pthread_rwlock_unlock(&g_rw);
    free(vbuf);
    if (tmp) {
        if (nv > 0) {
            static _Atomic int vlogged;
            if (!atomic_exchange(&vlogged, 1))
                VLOG("gmem virtual pools: %d placed runs (%.1f MiB) merged into gmem_map (%d direct)", nv, vbytes / (1024.0 * 1024.0), n);
            n = vkp_merge_chunks(dlo, dhi, dbda, n, mlo, mhi, mbda, nv, lo, hi, bda, max);
        } else if (n > 0) {
            memcpy(lo, dlo, (size_t)n * sizeof *lo); memcpy(hi, dhi, (size_t)n * sizeof *hi); memcpy(bda, dbda, (size_t)n * sizeof *bda);
        }
        free(tmp);
    }
    // the direct segments or the virtual-pool runs did not all fit (max entries; nvn_sparse_runs lists at most vcap runs, capped at 4096, and drops what is past them)
    if ((n == max && (n < nsg || n < n_total)) || (vcap && nvr == vcap))
        VRED_ONCE("more than %d placed segments or %d virtual-pool runs (at most 4096): raw global memory sees the first %d segments and %d runs", max, vcap, n, nvr);
    // PEANUTS end
    return n;
}

// ---------- Pools ----------
// A pool becomes placed memory when the GPU is first given an address in it (mtl_pool_need: a buffer made on it, its buffer address, a texture's address, a linear texture,
// whose GPU content is copied back into the storage), not when the game makes it. Until then it stays anonymous guest memory, committed page by page as the CPU writes it:
// the replay reads textures from guest memory on the CPU (uploads into images of their own), and NVN hands the GPU no other address of a pool. Mario Kart World 1.8.0 makes
// 4,641 MiB of pools before its first frame, of which 765 MiB hold anything that is not zero: a 2.37 GiB texture heap that holds 349 MiB of textures and no buffer,
// 1,183 MiB of physical pools (GPU_NO_ACCESS) that only back virtual pools, 371 MiB of CPU_NO_ACCESS texture pools; placed at Initialize, all of it was committed
// (peanuts-docs/reference/memory.md "Placed pools commit what the game only reserved").
// Large pools are placed by parts (vka_place.h): a pool of at least DM_VK_PLACE_PART_MB (1024; 0 = whole pools, as before) becomes placed memory granule by granule
// (16 MiB, counted from the pool's start): the granules the GPU is given an address in, not the whole pool. Pokemon Pokopia makes a 3.4 GiB pool
// before its first frame and gives the GPU a buffer 38 MiB into it: placed whole, its 3.4 GiB of driver memory (committed when allocated) and the rest made the low-memory
// killer end the game before its first frame. NVN gives the GPU an address only by a buffer, a texture or the pool's own address (which places the rest of the pool),
// so a granule no buffer or texture lies in is one the GPU is never sent to. A range given to the GPU across a granule placed earlier and one placed now lies in two
// segments, and lookups over the whole range would fail there (vka_addr: index buffers, indirect arguments, storage buffers): the segments are joined into one at the
// replay's next submission (Joining parts, below)
typedef struct { uintptr_t mem; uint64_t size; seglist segs; int lazy, part; uint64_t id, pbytes; uint32_t nparts, nspan; uint64_t *gmap; uint8_t cpu_no_access; uint64_t refused; } pool_ent;   // gmap: a pool placed by parts, one bit a granule placed (under g_pmu)   // lazy: 1 not (wholly) placed yet, 2 being placed (mtl_pool_need); part: placed by parts (pbytes placed so far, in nparts placements); id: unique (two pools may share a start)
static pool_ent *g_pool; static int g_npool, g_poolcap;
static _Atomic int g_cna_pools;
static pthread_mutex_t g_pmu = PTHREAD_MUTEX_INITIALIZER; static pthread_cond_t g_lzcv = PTHREAD_COND_INITIALIZER;   // g_lzcv: a placement by mtl_pool_need ended
static _Atomic int g_nlazy; static uint64_t g_lazy_bytes, g_pool_id;   // pools not (wholly) placed yet and their bytes not placed (g_lazy_bytes, g_pool_id under g_pmu)
static _Atomic uint64_t g_lzgen = 1;   // bumped when a pool not placed yet comes (mtl_pool_add): mtl_pool_need's per-thread record of ranges with nothing left to place holds while it stands
// The default is 1024
// The default is 1024, or the profile's low_ram_place_part_mb on a low-RAM device (vka_lowram.h)
static uint64_t part_min(void) {
    static int64_t v = -1;
    if (v < 0) {
        int lr = vka_low_ram_place_part_mb();
        v = (int64_t)VKA_ENV("DM_VK_PLACE_PART_MB", lr ? lr : 1024) << 20; if (v < 0) v = 0;
        if (!v) VLOG("DM_VK_PLACE_PART_MB=0: every memory pool is placed whole");
        else if (lr && v == (int64_t)lr << 20) VLOG("memory pools of %d MiB or more are placed by parts (the profile's low_ram_place_part_mb on a low-RAM device)", lr);
    }
    return (uint64_t)v;
}
static uint64_t part_gran(void) {
    static int64_t v = -1;
    if (v < 0) { v = (int64_t)16 << 20; uintptr_t al = pg_align(); v = (v + (int64_t)al - 1) & ~(int64_t)(al - 1); }
    return (uint64_t)v;
}
static int can_place(uint64_t size) { return size && vka_ok() && placed_on() && (V.placed || V.fd_alias || V.mali_staging); }

// Mali shadow buffer sync helpers (DM_VK_MALI_STAGING=1).
// Copy the guest RAM region [addr, addr+size) into the Mali shadow buffer (to_gpu) or the reverse (from_gpu).
// No-ops when mali_staging is off or when addr is not in a Mali shadow segment (mali_mapped == NULL).
// Size is clamped to the segment's remaining bytes. Caller must NOT hold g_rw.

#define MALI_SYNC_CACHE_SIZE 1024
typedef struct {
    uint64_t lo;
    uint64_t hi;
    uint32_t epoch;
    uint8_t is_vpool;
} mali_sync_entry;

static _Atomic int g_m6e_opt_override = -1;
void vka_mali_set_upload_opt_override(int mode) { atomic_store_explicit(&g_m6e_opt_override, mode, memory_order_relaxed); }
int vka_mali_upload_opt_on(void) {
    if (!V.mali_staging) return 0;
    int ov = atomic_load_explicit(&g_m6e_opt_override, memory_order_relaxed);
    return ov >= 0 ? (ov != 0) : (VKA_ENV("DM_VK_MALI_UPLOAD_OPT", 0) != 0);
}
static _Atomic int g_m6f_arch_override = -1;
void vka_mali_set_arch_opt_override(int mode) { atomic_store_explicit(&g_m6f_arch_override, mode, memory_order_relaxed); }
int vka_mali_arch_opt_on(void) {
    if (!V.mali_staging) return 0;
    int ov = atomic_load_explicit(&g_m6f_arch_override, memory_order_relaxed);
    return ov >= 0 ? (ov != 0) : (VKA_ENV("DM_VK_MALI_ARCH_OPT", 0) != 0);
}
int vka_mali_bar_opt_on(void) {
    return V.mali_staging && VKA_ENV("DM_VK_MALI_BAR_OPT", 1) != 0;
}
int vka_mali_tbdr_opt_on(void) {
    return V.mali_staging && VKA_ENV("DM_VK_MALI_TBDR_OPT", 1) != 0;
}

static mali_sync_entry g_mali_sync_cache[MALI_SYNC_CACHE_SIZE];
static uint32_t g_mali_sync_cache_ep;   // 3DECKER-NX: the newest epoch an entry of it was written with (under g_mali_cache_mu)
static vkiv_list g_mali_ivs;
static _Thread_local int g_m6e_up_src = M6E_SRC_TEX_UP;
void vka_mali_up_src_set(int src) { g_m6e_up_src = (src >= 0 && src < M6E_SRC_N) ? src : M6E_SRC_TEX_UP; }
int vka_mali_up_src_get(void) { return g_m6e_up_src; }
// 3DECKER-NX: DM_VK_MALI_UPLOAD_HOT (live, default 0; with DM_VK_MALI_UPLOAD_OPT): 1 = a range the game writes before every submission is no longer write-protected each time (vka_upkeep.h)
static vkuk_tab g_mali_hot;   // (under g_mali_cache_mu)
static int mali_hot_on(void) { return vka_mali_upload_opt_on() && VKA_ENV("DM_VK_MALI_UPLOAD_HOT", 0); }
// 3DECKER-NX: the share of the copies that changed nothing, looked at in one submission of VKUS_EVERY (DM_VK_MALI_UP_SAMPLE, live, default 1): the replay thread's, published at each submission
static _Thread_local vkus g_up_look; static _Atomic uint64_t g_up_seen[VKUS_N], g_up_same[VKUS_N];
static void up_look_begin(uint32_t sub) {
    if (g_up_look.on) for (int i = 0; i < VKUS_N; i++) { atomic_store_explicit(&g_up_seen[i], g_up_look.seen[i], memory_order_relaxed); atomic_store_explicit(&g_up_same[i], g_up_look.same[i], memory_order_relaxed); }
    g_up_look.on = 0; if (VKA_ENV("DM_VK_MALI_UP_SAMPLE", 1)) vkus_begin(&g_up_look, sub);
}
static inline void up_look(const uint8_t *shadow, uint64_t from, uint64_t n) {
    if (!g_up_look.on) return;
    int s = g_m6e_up_src;
    vkus_look(&g_up_look, s == M6E_SRC_TEX_UP ? VKUS_TEX : s == M6E_SRC_UBO || s == M6E_SRC_SSBO ? VKUS_SHADER : s == M6E_SRC_TBUF || n >= 65536 ? VKUS_KEEP : VKUS_SMALL, shadow, (const uint8_t *)(uintptr_t)from, n, now_ns);
}
void vka_mali_up_share(char *b, size_t n) {   // for the "pace cost" line, over the run so far; "" before the first look
    uint64_t a = 0, s = 0, c[VKUS_N], d[VKUS_N]; b[0] = 0;
    for (int i = 0; i < VKUS_N; i++) { a += c[i] = atomic_load_explicit(&g_up_seen[i], memory_order_relaxed); s += d[i] = atomic_load_explicit(&g_up_same[i], memory_order_relaxed); }
    if (!a) return;
    #define PC(i) c[i] / 1048576.0, c[i] ? 100.0 * (double)d[i] / (double)c[i] : 0.0
    snprintf(b, n, "; copied again unchanged %.0f %% of %.0f MB looked at (large read-only %.0f MB %.0f %%, small %.0f MB %.0f %%, shader buffers %.0f MB %.0f %%, textures %.0f MB %.0f %%)",
             100.0 * (double)s / (double)a, a / 1048576.0, PC(VKUS_KEEP), PC(VKUS_SMALL), PC(VKUS_SHADER), PC(VKUS_TEX));
    #undef PC
}

static _Atomic uint32_t g_mali_sync_epoch = 1;
static _Atomic uint32_t g_mali_iv_gen = 1;
static pthread_mutex_t g_mali_cache_mu = PTHREAD_MUTEX_INITIALIZER;
vka_m5b_diag_t g_m5b_diag;

void vka_m5b_diag_log(const char *tag) {
    ahb_line(tag);   // 3DECKER-NX
    uint64_t hits = atomic_load_explicit(&g_m5b_diag.sync_cache_hits, memory_order_relaxed);
    uint64_t misses = atomic_load_explicit(&g_m5b_diag.sync_cache_misses, memory_order_relaxed);
    uint64_t tot = hits + misses;
    double hr = tot ? (100.0 * (double)hits / (double)tot) : 0.0;
    VLOG("M5B diag (%s): queue_idle %llu (%.1f ms), readback_wait %llu (%.1f ms), cache hit/miss/coll/reset/inval %llu/%llu (%.1f%%)/%llu/%llu/%llu, bytes_to_gpu %.2f MB, bytes_from_gpu %.2f MB, gw_syncs %llu, tex_reup gw/dirty/sparse/vid %llu/%llu/%llu/%llu",
         tag ? tag : "snap",
         (unsigned long long)atomic_load_explicit(&g_m5b_diag.queue_idle_calls, memory_order_relaxed),
         atomic_load_explicit(&g_m5b_diag.queue_idle_ns, memory_order_relaxed) / 1e6,
         (unsigned long long)atomic_load_explicit(&g_m5b_diag.readback_waits, memory_order_relaxed),
         atomic_load_explicit(&g_m5b_diag.readback_wait_ns, memory_order_relaxed) / 1e6,
         (unsigned long long)hits, (unsigned long long)misses, hr,
         (unsigned long long)atomic_load_explicit(&g_m5b_diag.sync_cache_collisions, memory_order_relaxed),
         (unsigned long long)atomic_load_explicit(&g_m5b_diag.sync_cache_resets, memory_order_relaxed),
         (unsigned long long)atomic_load_explicit(&g_m5b_diag.sync_cache_range_invals, memory_order_relaxed),
         atomic_load_explicit(&g_m5b_diag.bytes_to_gpu, memory_order_relaxed) / (1024.0 * 1024.0),
         atomic_load_explicit(&g_m5b_diag.bytes_from_gpu, memory_order_relaxed) / (1024.0 * 1024.0),
         (unsigned long long)atomic_load_explicit(&g_m5b_diag.gw_range_syncs, memory_order_relaxed),
         (unsigned long long)atomic_load_explicit(&g_m5b_diag.tex_reupload_gw, memory_order_relaxed),
         (unsigned long long)atomic_load_explicit(&g_m5b_diag.tex_reupload_dirty, memory_order_relaxed),
         (unsigned long long)atomic_load_explicit(&g_m5b_diag.tex_reupload_sparse, memory_order_relaxed),
         (unsigned long long)atomic_load_explicit(&g_m5b_diag.tex_reupload_video, memory_order_relaxed));
    VLOG("M6C rb_attrib (%s): tex_prep %llu (%.2f MB, no_img %llu / %.2f MB), mtl_wait %llu (%.2f MB), drop_pool %llu (%.2f MB), copy_bt %llu (%.2f MB), kinds copy/fill/upd/opq %.2f/%.2f/%.2f/%.2f MB (tbuf %.2f MB), opt att/acc/rej/fb %llu/%llu/%llu/%llu avoided %.2f MB",
         tag ? tag : "snap",
         (unsigned long long)atomic_load_explicit(&g_m5b_diag.rb_tex_prep_calls, memory_order_relaxed),
         atomic_load_explicit(&g_m5b_diag.rb_tex_prep_bytes, memory_order_relaxed) / (1024.0 * 1024.0),
         (unsigned long long)atomic_load_explicit(&g_m5b_diag.rb_tex_prep_no_img_calls, memory_order_relaxed),
         atomic_load_explicit(&g_m5b_diag.rb_tex_prep_no_img_bytes, memory_order_relaxed) / (1024.0 * 1024.0),
         (unsigned long long)atomic_load_explicit(&g_m5b_diag.rb_mtl_wait_calls, memory_order_relaxed),
         atomic_load_explicit(&g_m5b_diag.rb_mtl_wait_bytes, memory_order_relaxed) / (1024.0 * 1024.0),
         (unsigned long long)atomic_load_explicit(&g_m5b_diag.rb_drop_pool_calls, memory_order_relaxed),
         atomic_load_explicit(&g_m5b_diag.rb_drop_pool_bytes, memory_order_relaxed) / (1024.0 * 1024.0),
         (unsigned long long)atomic_load_explicit(&g_m5b_diag.rb_copy_bt_calls, memory_order_relaxed),
         atomic_load_explicit(&g_m5b_diag.rb_copy_bt_bytes, memory_order_relaxed) / (1024.0 * 1024.0),
         atomic_load_explicit(&g_m5b_diag.rb_kind_bytes[0], memory_order_relaxed) / (1024.0 * 1024.0),
         atomic_load_explicit(&g_m5b_diag.rb_kind_bytes[1], memory_order_relaxed) / (1024.0 * 1024.0),
         atomic_load_explicit(&g_m5b_diag.rb_kind_bytes[2], memory_order_relaxed) / (1024.0 * 1024.0),
         atomic_load_explicit(&g_m5b_diag.rb_kind_bytes[3], memory_order_relaxed) / (1024.0 * 1024.0),
         atomic_load_explicit(&g_m5b_diag.rb_tbuf_opaque_bytes, memory_order_relaxed) / (1024.0 * 1024.0),
         (unsigned long long)atomic_load_explicit(&g_m5b_diag.rb_opt_attempted, memory_order_relaxed),
         (unsigned long long)atomic_load_explicit(&g_m5b_diag.rb_opt_accepted, memory_order_relaxed),
         (unsigned long long)atomic_load_explicit(&g_m5b_diag.rb_opt_rejected, memory_order_relaxed),
         (unsigned long long)atomic_load_explicit(&g_m5b_diag.rb_opt_fallback, memory_order_relaxed),
         atomic_load_explicit(&g_m5b_diag.rb_opt_bytes_avoided, memory_order_relaxed) / (1024.0 * 1024.0));
    VLOG("M6D auth (%s): gpu_ranges %llu (peak %llu, %.2f MB / peak %.2f MB), evict %llu, surviving_resets %llu, stale_up_prev %llu (%.2f MB avoided), transitions %llu, fb_unk/alias %llu/%llu, cpu %.2f ms",
         tag ? tag : "snap",
         (unsigned long long)atomic_load_explicit(&g_m5b_diag.auth_gpu_ranges, memory_order_relaxed),
         (unsigned long long)atomic_load_explicit(&g_m5b_diag.auth_peak_ranges, memory_order_relaxed),
         atomic_load_explicit(&g_m5b_diag.auth_gpu_bytes, memory_order_relaxed) / (1024.0 * 1024.0),
         atomic_load_explicit(&g_m5b_diag.auth_peak_bytes, memory_order_relaxed) / (1024.0 * 1024.0),
         (unsigned long long)atomic_load_explicit(&g_m5b_diag.auth_evictions, memory_order_relaxed),
         (unsigned long long)atomic_load_explicit(&g_m5b_diag.auth_surviving_resets, memory_order_relaxed),
         (unsigned long long)atomic_load_explicit(&g_m5b_diag.auth_stale_uploads_prevented, memory_order_relaxed),
         atomic_load_explicit(&g_m5b_diag.auth_upload_bytes_avoided, memory_order_relaxed) / (1024.0 * 1024.0),
         (unsigned long long)atomic_load_explicit(&g_m5b_diag.auth_transitions, memory_order_relaxed),
         (unsigned long long)atomic_load_explicit(&g_m5b_diag.auth_unknown_fallbacks, memory_order_relaxed),
         (unsigned long long)atomic_load_explicit(&g_m5b_diag.auth_alias_fallbacks, memory_order_relaxed),
         atomic_load_explicit(&g_m5b_diag.auth_cpu_ns, memory_order_relaxed) / 1e6);
    if (VKA_ENV("DM_VK_MALI_UPLOAD_ATTRIB", 0)) {
        static const char *const k_src[M6E_SRC_N] = {"TEX_UP", "UBO", "SSBO", "TBUF", "VERTEX", "INDEX", "INDIRECT", "EXEC_COPY"};
        for (int s = 0; s < M6E_SRC_N; s++) {
            uint64_t calls = atomic_load_explicit(&g_m5b_diag.up_calls[s], memory_order_relaxed);
            uint64_t req = atomic_load_explicit(&g_m5b_diag.up_req_bytes[s], memory_order_relaxed);
            uint64_t xfer = atomic_load_explicit(&g_m5b_diag.up_xfer_bytes[s], memory_order_relaxed);
            uint64_t unch = atomic_load_explicit(&g_m5b_diag.up_unchanged_bytes[s], memory_order_relaxed);
            uint64_t cns = atomic_load_explicit(&g_m5b_diag.up_cpu_ns[s], memory_order_relaxed);
            if (!calls && !xfer) continue;
            VLOG("M6E up_attrib (%s) %-9s: calls %llu, req %.2f MB, xfer %.2f MB, unchanged %.2f MB (%.1f%%), cpu %.1f ms",
                 tag ? tag : "snap", k_src[s], (unsigned long long)calls,
                 req / (1024.0 * 1024.0), xfer / (1024.0 * 1024.0), unch / (1024.0 * 1024.0),
                 xfer ? (100.0 * (double)unch / (double)xfer) : 0.0, cns / 1e6);
        }
        VLOG("M6E tex_attrib (%s): gw_tbuf %llu (%.2f MB), dirty_scans %llu, imgs %llu (clean %llu, hits %llu)",
             tag ? tag : "snap",
             (unsigned long long)atomic_load_explicit(&g_m5b_diag.tex_gw_tbuf_calls, memory_order_relaxed),
             atomic_load_explicit(&g_m5b_diag.tex_gw_tbuf_bytes, memory_order_relaxed) / (1024.0 * 1024.0),
             (unsigned long long)atomic_load_explicit(&g_m5b_diag.tex_dirty_scans, memory_order_relaxed),
             (unsigned long long)atomic_load_explicit(&g_m5b_diag.tex_dirty_imgs, memory_order_relaxed),
             (unsigned long long)atomic_load_explicit(&g_m5b_diag.tex_dirty_clean, memory_order_relaxed),
             (unsigned long long)atomic_load_explicit(&g_m5b_diag.tex_dirty_hits, memory_order_relaxed));
    }
    if (vka_mali_upload_opt_on()) {
        VLOG("M6E upload_opt (%s): persist_hits %llu, dirty_misses %llu, avoided %.2f MB",
             tag ? tag : "snap",
             (unsigned long long)atomic_load_explicit(&g_m5b_diag.upload_opt_hits, memory_order_relaxed),
             (unsigned long long)atomic_load_explicit(&g_m5b_diag.upload_opt_dirty_misses, memory_order_relaxed),
             atomic_load_explicit(&g_m5b_diag.upload_opt_bytes_avoided, memory_order_relaxed) / (1024.0 * 1024.0));
    }
    if (vka_mali_arch_opt_on()) {
        VLOG("M6F arch_opt (%s): pass_splits_avoided %llu, chunk_splits_avoided %llu",
             tag ? tag : "snap",
             (unsigned long long)atomic_load_explicit(&g_m5b_diag.arch_opt_pass_splits_avoided, memory_order_relaxed),
             (unsigned long long)atomic_load_explicit(&g_m5b_diag.arch_opt_chunk_splits_avoided, memory_order_relaxed));
    }
    if (vka_mali_bar_opt_on() || vka_mali_tbdr_opt_on()) {
        VLOG("M8B tbdr (%s): bar_dedup %llu, store_dont_care %llu",
             tag ? tag : "snap",
             (unsigned long long)atomic_load_explicit(&g_m5b_diag.mali_bar_dedup, memory_order_relaxed),
             (unsigned long long)atomic_load_explicit(&g_m5b_diag.mali_tbdr_store_dont_care, memory_order_relaxed));
    }
}

enum { MALI_FT_CAP = 8192 };
typedef struct {
    uint64_t ts_ns, addr, size;
    uint32_t frame, tid;
    uint16_t op, flags;
} mali_ft_ev_t;
static mali_ft_ev_t *g_ft_buf;
static _Atomic uint32_t g_ft_head;
static _Atomic int g_ft_init;
static pthread_mutex_t g_ft_dump_mu = PTHREAD_MUTEX_INITIALIZER;

static int mali_ft_enabled(void) {
    int s = atomic_load_explicit(&g_ft_init, memory_order_acquire);
    if (s == 0) {
        int on = VKA_ENV("DM_VK_MALI_FAULT_TRACE", 0) ? 1 : -1;
        if (on > 0) {
            mali_ft_ev_t *b = calloc(MALI_FT_CAP, sizeof *b);
            if (b) {
                if (!__sync_bool_compare_and_swap(&g_ft_buf, NULL, b)) free(b);
            } else {
                on = -1;
            }
        }
        atomic_store_explicit(&g_ft_init, on, memory_order_release);
        s = on;
    }
    return s > 0;
}

uint64_t vka_frame(void);
void vka_mali_ft_rec(uint16_t op, uint16_t flags, uint64_t addr, uint64_t size) {
    if (!mali_ft_enabled() || !g_ft_buf) return;
    uint32_t idx = atomic_fetch_add_explicit(&g_ft_head, 1, memory_order_relaxed) & (MALI_FT_CAP - 1);
    g_ft_buf[idx] = (mali_ft_ev_t){
        .ts_ns = now_ns(),
        .addr = addr,
        .size = size,
        .frame = (uint32_t)vka_frame(),
        .tid = (uint32_t)gettid(),
        .op = op,
        .flags = flags
    };
}

void vka_mali_ft_dump(const char *why, uint32_t max_events) {
    if (!mali_ft_enabled() || !g_ft_buf) return;
    static const char *const k_names[] = {
        "NONE", "RESET", "MARK_GPU", "CLEAR_AUTH", "RECONCILE",
        "RO_SKIP", "PRES_SKIP", "RB_SKIP_W", "RB_SKIP_P", "RB_SYNC",
        "POOL_ADD", "POOL_DEL", "INDIRECT"
    };
    pthread_mutex_lock(&g_ft_dump_mu);
    uint32_t head = atomic_load_explicit(&g_ft_head, memory_order_relaxed);
    uint32_t n = max_events && max_events < MALI_FT_CAP ? max_events : 128;
    if (n > head) n = head;
    VLOG("M6DF fault_trace (%s): dumping last %u of %u events", why ? why : "dump", n, head);
    for (uint32_t i = n; i > 0; i--) {
        uint32_t idx = (head - i) & (MALI_FT_CAP - 1);
        mali_ft_ev_t e = g_ft_buf[idx];
        const char *nm = e.op < (sizeof k_names / sizeof k_names[0]) ? k_names[e.op] : "?";
        VLOG("  ft[-%u] f=%u tid=%u %s(%u) %#llx+%#llx",
             i, e.frame, e.tid, nm, e.flags, (unsigned long long)e.addr, (unsigned long long)e.size);
    }
    pthread_mutex_unlock(&g_ft_dump_mu);
}

enum { MALI_GPU_AUTH_MAX_IVS = 8192 };
typedef struct { uint64_t lo, hi; } mali_auth_iv_t;
static mali_auth_iv_t *g_gpu_auth;
static int g_gpu_auth_n, g_gpu_auth_cap;
static uint64_t g_gpu_auth_bytes;
static _Atomic int g_gpu_auth_cnt;
static pthread_mutex_t g_gpu_auth_mu = PTHREAD_MUTEX_INITIALIZER;

static int mali_auth_resolve_spans(uint64_t addr, uint64_t size, mali_auth_iv_t *out, int max_out, int *alias_fb) {
    if (!size || !out || max_out <= 0) return 0;
    uint64_t end = (size > UINT64_MAX - addr) ? UINT64_MAX : addr + size;
    if (vka_addr(addr, 1, NULL, NULL, NULL)) {
        out[0] = (mali_auth_iv_t){addr, end};
        return 1;
    }
    int n = 0;
    uint64_t cur = addr, rem = size;
    while (rem && n < max_out) {
        uint64_t phys = 0, mapped = nvn_sparse_run(cur, rem, &phys);
        if (!mapped) { if (alias_fb) *alias_fb = 1; break; }
        if (mapped > rem) mapped = rem;
        out[n++] = (mali_auth_iv_t){phys, phys + mapped};
        cur += mapped; rem -= mapped;
    }
    if (rem && alias_fb) *alias_fb = 1;
    return n;
}

static void mali_auth_insert_one(uint64_t lo, uint64_t hi) {
    if (hi <= lo) return;
    for (;;) {
        uint64_t evict_lo = 0, evict_hi = 0;
        pthread_mutex_lock(&g_gpu_auth_mu);
        int l = 0, r = g_gpu_auth_n;
        while (l < r) {
            int m = (l + r) / 2;
            if (g_gpu_auth[m].hi < lo) l = m + 1;
            else r = m;
        }
        int first = l, last = l;
        uint64_t mlo = lo, mhi = hi, old_bytes = 0;
        while (last < g_gpu_auth_n && g_gpu_auth[last].lo <= hi) {
            mali_auth_iv_t iv = g_gpu_auth[last];
            old_bytes += iv.hi - iv.lo;
            if (iv.lo < mlo) mlo = iv.lo;
            if (iv.hi > mhi) mhi = iv.hi;
            last++;
        }
        int removed = last - first, delta = 1 - removed;
        if (g_gpu_auth_n + delta > MALI_GPU_AUTH_MAX_IVS && g_gpu_auth_n > 0) {
            /* Evict index 0 and reconcile to guest RAM before dropping authority metadata */
            evict_lo = g_gpu_auth[0].lo;
            evict_hi = g_gpu_auth[0].hi;
            g_gpu_auth_bytes -= (evict_hi - evict_lo);
            g_gpu_auth_n--;
            if (g_gpu_auth_n > 0) memmove(&g_gpu_auth[0], &g_gpu_auth[1], (size_t)g_gpu_auth_n * sizeof *g_gpu_auth);
            atomic_store_explicit(&g_gpu_auth_cnt, g_gpu_auth_n, memory_order_relaxed);
            atomic_store_explicit(&g_m5b_diag.auth_gpu_ranges, (uint64_t)g_gpu_auth_n, memory_order_relaxed);
            atomic_store_explicit(&g_m5b_diag.auth_gpu_bytes, g_gpu_auth_bytes, memory_order_relaxed);
            pthread_mutex_unlock(&g_gpu_auth_mu);
            atomic_fetch_add_explicit(&g_m5b_diag.auth_evictions, 1, memory_order_relaxed);
            atomic_fetch_add_explicit(&g_m5b_diag.auth_unknown_fallbacks, 1, memory_order_relaxed);
            vka_mali_sync_from_gpu(evict_lo, evict_hi - evict_lo);
            continue;
        }
        if (g_gpu_auth_n + delta > g_gpu_auth_cap) {
            int ncap = g_gpu_auth_cap ? g_gpu_auth_cap * 2 : 128;
            if (ncap < g_gpu_auth_n + delta) ncap = g_gpu_auth_n + delta;
            void *all = realloc(g_gpu_auth, (size_t)ncap * sizeof *g_gpu_auth);
            if (!all) die("no memory for the list of what the GPU wrote (%d ranges)", ncap);   // 3DECKER-NX
            g_gpu_auth = all;
            g_gpu_auth_cap = ncap;
        }
        if (delta != 0 && last < g_gpu_auth_n)
            memmove(&g_gpu_auth[first + 1], &g_gpu_auth[last], (size_t)(g_gpu_auth_n - last) * sizeof *g_gpu_auth);
        g_gpu_auth[first] = (mali_auth_iv_t){mlo, mhi};
        g_gpu_auth_n += delta;
        g_gpu_auth_bytes = g_gpu_auth_bytes - old_bytes + (mhi - mlo);
        atomic_store_explicit(&g_gpu_auth_cnt, g_gpu_auth_n, memory_order_relaxed);
        atomic_store_explicit(&g_m5b_diag.auth_gpu_ranges, (uint64_t)g_gpu_auth_n, memory_order_relaxed);
        atomic_store_explicit(&g_m5b_diag.auth_gpu_bytes, g_gpu_auth_bytes, memory_order_relaxed);
        uint64_t pr = atomic_load_explicit(&g_m5b_diag.auth_peak_ranges, memory_order_relaxed);
        if ((uint64_t)g_gpu_auth_n > pr) atomic_store_explicit(&g_m5b_diag.auth_peak_ranges, (uint64_t)g_gpu_auth_n, memory_order_relaxed);
        uint64_t pb = atomic_load_explicit(&g_m5b_diag.auth_peak_bytes, memory_order_relaxed);
        if (g_gpu_auth_bytes > pb) atomic_store_explicit(&g_m5b_diag.auth_peak_bytes, g_gpu_auth_bytes, memory_order_relaxed);
        atomic_fetch_add_explicit(&g_m5b_diag.auth_transitions, 1, memory_order_relaxed);
        pthread_mutex_unlock(&g_gpu_auth_mu);
        break;
    }
}

static void mali_auth_clear_one(uint64_t lo, uint64_t hi) {
    if (hi <= lo || !atomic_load_explicit(&g_gpu_auth_cnt, memory_order_relaxed)) return;
    pthread_mutex_lock(&g_gpu_auth_mu);
    if (!g_gpu_auth_n) { pthread_mutex_unlock(&g_gpu_auth_mu); return; }
    int l = 0, r = g_gpu_auth_n;
    while (l < r) {
        int m = (l + r) / 2;
        if (g_gpu_auth[m].hi <= lo) l = m + 1;
        else r = m;
    }
    if (l >= g_gpu_auth_n || g_gpu_auth[l].lo >= hi) {
        pthread_mutex_unlock(&g_gpu_auth_mu);
        return;
    }
    int first = l, last = l;
    uint64_t old_bytes = 0;
    mali_auth_iv_t left_iv = {0, 0}, right_iv = {0, 0};
    int has_left = 0, has_right = 0;
    while (last < g_gpu_auth_n && g_gpu_auth[last].lo < hi) {
        mali_auth_iv_t iv = g_gpu_auth[last];
        old_bytes += iv.hi - iv.lo;
        if (iv.lo < lo) { has_left = 1; left_iv = (mali_auth_iv_t){iv.lo, lo}; }
        if (iv.hi > hi) { has_right = 1; right_iv = (mali_auth_iv_t){hi, iv.hi}; }
        last++;
    }
    int removed = last - first;
    int added = has_left + has_right;
    int delta = added - removed;
    if (g_gpu_auth_n + delta > g_gpu_auth_cap) {
        int ncap = g_gpu_auth_cap ? g_gpu_auth_cap * 2 : 128;
        if (ncap < g_gpu_auth_n + delta) ncap = g_gpu_auth_n + delta;
        void *all = realloc(g_gpu_auth, (size_t)ncap * sizeof *g_gpu_auth);
            if (!all) die("no memory for the list of what the GPU wrote (%d ranges)", ncap);   // 3DECKER-NX
            g_gpu_auth = all;
        g_gpu_auth_cap = ncap;
    }
    if (delta != 0 && last < g_gpu_auth_n)
        memmove(&g_gpu_auth[first + added], &g_gpu_auth[last], (size_t)(g_gpu_auth_n - last) * sizeof *g_gpu_auth);
    int pos = first;
    uint64_t new_bytes = 0;
    if (has_left) { g_gpu_auth[pos++] = left_iv; new_bytes += left_iv.hi - left_iv.lo; }
    if (has_right) { g_gpu_auth[pos++] = right_iv; new_bytes += right_iv.hi - right_iv.lo; }
    g_gpu_auth_n += delta;
    g_gpu_auth_bytes = g_gpu_auth_bytes - old_bytes + new_bytes;
    atomic_store_explicit(&g_gpu_auth_cnt, g_gpu_auth_n, memory_order_relaxed);
    atomic_store_explicit(&g_m5b_diag.auth_gpu_ranges, (uint64_t)g_gpu_auth_n, memory_order_relaxed);
    atomic_store_explicit(&g_m5b_diag.auth_gpu_bytes, g_gpu_auth_bytes, memory_order_relaxed);
    atomic_fetch_add_explicit(&g_m5b_diag.auth_transitions, 1, memory_order_relaxed);
    pthread_mutex_unlock(&g_gpu_auth_mu);
}

void vka_mali_auth_mark_gpu(uint64_t addr, uint64_t size) {
    if (!V.mali_staging || !size) return;
    vka_mali_ft_rec(M6DF_FT_MARK_GPU, 0, addr, size);
    uint64_t t0 = now_ns();
    mali_auth_iv_t sp[16]; int afb = 0;
    int n = mali_auth_resolve_spans(addr, size, sp, 16, &afb);
    if (afb) atomic_fetch_add_explicit(&g_m5b_diag.auth_alias_fallbacks, 1, memory_order_relaxed);
    if (afb && n) { uint64_t had = 0; for (int i = 0; i < n; i++) had += sp[i].hi - sp[i].lo; vka_ss_gap(addr + had, size - had); }   // 3DECKER-NX: only its first pieces are noted
    for (int i = 0; i < n; i++) mali_auth_insert_one(sp[i].lo, sp[i].hi);
    atomic_fetch_add_explicit(&g_m5b_diag.auth_cpu_ns, now_ns() - t0, memory_order_relaxed);
}

void vka_mali_auth_clear_range(uint64_t addr, uint64_t size) {
    if (!V.mali_staging || !size || !atomic_load_explicit(&g_gpu_auth_cnt, memory_order_relaxed)) return;
    vka_mali_ft_rec(M6DF_FT_CLEAR_AUTH, 0, addr, size);
    uint64_t t0 = now_ns();
    mali_auth_iv_t sp[16]; int afb = 0;
    int n = mali_auth_resolve_spans(addr, size, sp, 16, &afb);
    if (afb) atomic_fetch_add_explicit(&g_m5b_diag.auth_alias_fallbacks, 1, memory_order_relaxed);
    for (int i = 0; i < n; i++) mali_auth_clear_one(sp[i].lo, sp[i].hi);
    atomic_fetch_add_explicit(&g_m5b_diag.auth_cpu_ns, now_ns() - t0, memory_order_relaxed);
}

void vka_mali_auth_reconcile(uint64_t addr, uint64_t size) {
    if (!V.mali_staging || !size || !atomic_load_explicit(&g_gpu_auth_cnt, memory_order_relaxed)) return;
    vka_mali_ft_rec(M6DF_FT_RECONCILE, 0, addr, size);
    uint64_t t0 = now_ns();
    mali_auth_iv_t sp[16]; int afb = 0;
    int nsp = mali_auth_resolve_spans(addr, size, sp, 16, &afb);
    if (afb) atomic_fetch_add_explicit(&g_m5b_diag.auth_alias_fallbacks, 1, memory_order_relaxed);
    mali_auth_iv_t rec[32]; int nrec = 0;
    pthread_mutex_lock(&g_gpu_auth_mu);
    for (int si = 0; si < nsp && nrec < 32; si++) {
        uint64_t lo = sp[si].lo, hi = sp[si].hi;
        int l = 0, r = g_gpu_auth_n;
        while (l < r) { int m = (l + r) / 2; if (g_gpu_auth[m].hi <= lo) l = m + 1; else r = m; }
        for (int i = l; i < g_gpu_auth_n && g_gpu_auth[i].lo < hi && nrec < 32; i++) {
            uint64_t rlo = g_gpu_auth[i].lo > lo ? g_gpu_auth[i].lo : lo;
            uint64_t rhi = g_gpu_auth[i].hi < hi ? g_gpu_auth[i].hi : hi;
            if (rhi > rlo) rec[nrec++] = (mali_auth_iv_t){rlo, rhi};
        }
    }
    pthread_mutex_unlock(&g_gpu_auth_mu);
    atomic_fetch_add_explicit(&g_m5b_diag.auth_cpu_ns, now_ns() - t0, memory_order_relaxed);
    for (int i = 0; i < nrec; i++) vka_mali_sync_from_gpu(rec[i].lo, rec[i].hi - rec[i].lo);
}

static void mali_sync_dir(uint64_t addr, uint64_t size, int to_gpu);

static void mali_sync_ro_subtract_gpu_auth(uint64_t addr, uint64_t size) {
    if (!size) return;
    if (!atomic_load_explicit(&g_gpu_auth_cnt, memory_order_relaxed)) {
        mali_sync_dir(addr, size, 1);
        return;
    }
    uint64_t t0 = now_ns();
    mali_auth_iv_t sp[16]; int afb = 0;
    int nsp = mali_auth_resolve_spans(addr, size, sp, 16, &afb);
    if (afb) atomic_fetch_add_explicit(&g_m5b_diag.auth_alias_fallbacks, 1, memory_order_relaxed);
    mali_auth_iv_t up[64]; int nup = 0;
    uint64_t avoided = 0, prevented = 0;
    pthread_mutex_lock(&g_gpu_auth_mu);
    for (int si = 0; si < nsp; si++) {
        uint64_t cur = sp[si].lo, end = sp[si].hi;
        int l = 0, r = g_gpu_auth_n;
        while (l < r) { int m = (l + r) / 2; if (g_gpu_auth[m].hi <= cur) l = m + 1; else r = m; }
        for (int i = l; i < g_gpu_auth_n && cur < end; i++) {
            if (g_gpu_auth[i].lo >= end) break;
            if (g_gpu_auth[i].lo > cur) {
                if (nup == 64) {
                    pthread_mutex_unlock(&g_gpu_auth_mu);
                    for (int k = 0; k < nup; k++) mali_sync_dir(up[k].lo, up[k].hi - up[k].lo, 1);
                    nup = 0;
                    pthread_mutex_lock(&g_gpu_auth_mu);
                    l = 0; r = g_gpu_auth_n;
                    while (l < r) { int m = (l + r) / 2; if (g_gpu_auth[m].hi <= cur) l = m + 1; else r = m; }
                    i = l - 1;
                    continue;
                }
                up[nup++] = (mali_auth_iv_t){cur, g_gpu_auth[i].lo};
            }
            uint64_t ov_lo = g_gpu_auth[i].lo > cur ? g_gpu_auth[i].lo : cur;
            uint64_t ov_hi = g_gpu_auth[i].hi < end ? g_gpu_auth[i].hi : end;
            if (ov_hi > ov_lo) { avoided += ov_hi - ov_lo; prevented++; }
            if (g_gpu_auth[i].hi > cur) cur = g_gpu_auth[i].hi;
        }
        if (cur < end) {
            if (nup == 64) {
                pthread_mutex_unlock(&g_gpu_auth_mu);
                for (int k = 0; k < nup; k++) mali_sync_dir(up[k].lo, up[k].hi - up[k].lo, 1);
                nup = 0;
                pthread_mutex_lock(&g_gpu_auth_mu);
            }
            up[nup++] = (mali_auth_iv_t){cur, end};
        }
    }
    pthread_mutex_unlock(&g_gpu_auth_mu);
    if (prevented) {
        atomic_fetch_add_explicit(&g_m5b_diag.auth_stale_uploads_prevented, prevented, memory_order_relaxed);
        vka_mali_ft_rec(M6DF_FT_RO_SKIP_AUTH, (uint16_t)prevented, addr, avoided);
    }
    if (avoided) atomic_fetch_add_explicit(&g_m5b_diag.auth_upload_bytes_avoided, avoided, memory_order_relaxed);
    atomic_fetch_add_explicit(&g_m5b_diag.auth_cpu_ns, now_ns() - t0, memory_order_relaxed);
    for (int i = 0; i < nup; i++) mali_sync_dir(up[i].lo, up[i].hi - up[i].lo, 1);
}

uint32_t vka_mali_iv_gen(void) { return atomic_load_explicit(&g_mali_iv_gen, memory_order_relaxed); }

void vka_mali_sync_reset(void) {
    vka_mali_ft_rec(M6DF_FT_RESET, (uint16_t)atomic_load_explicit(&g_gpu_auth_cnt, memory_order_relaxed), 0, 0);
    if (atomic_load_explicit(&g_gpu_auth_cnt, memory_order_relaxed) > 0)
        atomic_fetch_add_explicit(&g_m5b_diag.auth_surviving_resets, 1, memory_order_relaxed);
    atomic_fetch_add_explicit(&g_m5b_diag.sync_cache_resets, 1, memory_order_relaxed);
    atomic_fetch_add_explicit(&g_mali_sync_epoch, 1, memory_order_relaxed);
    up_look_begin(atomic_load_explicit(&g_mali_sync_epoch, memory_order_relaxed));   // 3DECKER-NX
    int keep_dirty = vka_mali_upload_opt_on();
    pthread_mutex_lock(&g_mali_cache_mu);
    if (keep_dirty) {
        int out = 0;
        for (int i = 0; i < g_mali_ivs.n; i++) {
            vkiv_t iv = g_mali_ivs.v[i];
            if (iv.stamp != 0) {
                int dirty = iv.is_vpool
                    ? nvn_sparse_since(NULL, iv.lo, iv.hi - iv.lo, iv.vgen, iv.stamp)
                    : nvn_dirty_since_span(iv.span, (const void *)(uintptr_t)iv.lo, (size_t)(iv.hi - iv.lo), iv.stamp);
                if (!dirty) {
                    g_mali_ivs.v[out++] = iv;
                } else {
                    atomic_fetch_add_explicit(&g_m5b_diag.upload_opt_dirty_misses, 1, memory_order_relaxed);
                }
            }
        }
        g_mali_ivs.n = out;
    } else {
        g_mali_ivs.n = 0;
    }
    vkiv_count(&g_mali_ivs);
    atomic_fetch_add_explicit(&g_mali_iv_gen, 1, memory_order_relaxed);
    pthread_mutex_unlock(&g_mali_cache_mu);
}

static void mali_invalidate_range_one(uint64_t addr, uint64_t size) {
    uint64_t end = (size > UINT64_MAX - addr) ? UINT64_MAX : addr + size;
    uint32_t ep = atomic_load_explicit(&g_mali_sync_epoch, memory_order_relaxed);
    pthread_mutex_lock(&g_mali_cache_mu);
    atomic_fetch_add_explicit(&g_mali_iv_gen, 1, memory_order_relaxed);
    // 3DECKER-NX: DM_VK_MALI_INVAL_BSEARCH (live, default 1; 0: both tables walked whole, as before): the entries below hold nothing of this epoch while the list of ranges
    // is in use (DM_VK_MALI_INTERVAL_CACHE, the default), and in the list only the ranges touched are looked at (vka_ivlist.h). The same tables either way
    int quick = VKA_ENV("DM_VK_MALI_INVAL_BSEARCH", 1) != 0, keep_vp = vka_mali_upload_opt_on();
    if (!quick || (int32_t)(g_mali_sync_cache_ep - ep) >= 0) for (int i = 0; i < MALI_SYNC_CACHE_SIZE; i++) {
        if (g_mali_sync_cache[i].epoch == ep &&
            (g_mali_sync_cache[i].is_vpool || (g_mali_sync_cache[i].lo < end && addr < g_mali_sync_cache[i].hi))) {
            g_mali_sync_cache[i].epoch = 0;
        }
    }
    if (quick) vkiv_cut(&g_mali_ivs, addr, end, keep_vp); else vkiv_cut_all(&g_mali_ivs, addr, end, keep_vp);
    pthread_mutex_unlock(&g_mali_cache_mu);
    atomic_fetch_add_explicit(&g_m5b_diag.sync_cache_range_invals, 1, memory_order_relaxed);
}

void vka_mali_sync_invalidate_range(uint64_t addr, uint64_t size) {
    if (!V.mali_staging || !size) return;
    if (!VKA_ENV("DM_VK_MALI_RANGE_INVAL", 1)) {
        vka_mali_sync_reset();
        return;
    }
    mali_invalidate_range_one(addr, size);
    /* If addr is in a virtual pool, also invalidate its resolved physical range(s) so physical-VA cache entries stay coherent. */
    pthread_rwlock_rdlock(&g_rw);
    int si = sg_find((uintptr_t)addr);
    int in_sg = (si >= 0 && (uintptr_t)addr < g_sg[si].hi);
    pthread_rwlock_unlock(&g_rw);
    if (!in_sg) {
        uint64_t cur = addr, rem = size;
        while (rem) {
            uint64_t physical = 0;
            uint64_t mapped = nvn_sparse_run(cur, rem, &physical);
            if (!mapped) break;
            if (mapped > rem) mapped = rem;
            if (physical != cur) mali_invalidate_range_one(physical, mapped);
            cur += mapped;
            rem -= mapped;
        }
    }
}

static inline void mali_up_copy(uint8_t *to, const void *from, size_t n) {   // 3DECKER-NX: the large copies' time, for the pace cost and [longframe] lines: FIFA 23 copies 115-156 MB a frame, and no line said how long it takes
    if (n < 65536) { memcpy(to, from, n); return; }
    uint64_t t0 = now_ns(); memcpy(to, from, n);
    atomic_fetch_add_explicit(&g_m5b_diag.up_big_ns, now_ns() - t0, memory_order_relaxed); atomic_fetch_add_explicit(&g_m5b_diag.up_big_n, 1, memory_order_relaxed);
}
static void mali_sync_dir(uint64_t addr, uint64_t size, int to_gpu) {
    if (!V.mali_staging || !size) return;
    uint64_t cur = addr, rem = size;
    while (rem) {
        pthread_rwlock_rdlock(&g_rw);
        int i = sg_find((uintptr_t)cur);
        if (i >= 0 && (uintptr_t)cur < g_sg[i].hi) {
            if (g_sg[i].mali_mapped) {
                uint64_t seg_hi = g_sg[i].hi;
                if (atomic_load_explicit(&g_nhole, memory_order_relaxed)) {
                    uint64_t plo = 0, phi = 0;
                    if (!vkh_piece(&g_hole, g_sg[i].lo, g_sg[i].hi, (uintptr_t)cur, &plo, &phi)) {
                        int hi_idx = vkh_find(&g_hole, (uintptr_t)cur);
                        uint64_t skip_to = (hi_idx < g_hole.n && g_hole.r[hi_idx].lo <= (uintptr_t)cur && g_hole.r[hi_idx].hi > (uintptr_t)cur)
                                           ? g_hole.r[hi_idx].hi : g_sg[i].hi;
                        pthread_rwlock_unlock(&g_rw);
                        uint64_t step = skip_to - cur;
                        if (!step || step >= rem) break;
                        cur += step; rem -= step;
                        continue;
                    }
                    seg_hi = phi;
                }
                uint64_t avail = seg_hi - (uintptr_t)cur;
                uint64_t chunk = rem < avail ? rem : avail;
                VkDeviceSize off = (VkDeviceSize)((uintptr_t)cur - g_sg[i].lo);
                uint8_t *shadow = (uint8_t *)g_sg[i].mali_mapped + off;
                if (to_gpu) {
                    if (g_sg[i].mali_cached) mali_inval_boundary_atoms(g_sg[i].mem, off, chunk, g_sg[i].mem_size);
                    if (VKA_ENV("DM_VK_MALI_UPLOAD_ATTRIB", 0)) {
                        int src = vka_mali_up_src_get();
                        atomic_fetch_add_explicit(&g_m5b_diag.up_xfer_bytes[src], chunk, memory_order_relaxed);
                        if (memcmp(shadow, (const void *)(uintptr_t)cur, (size_t)chunk) == 0)
                            atomic_fetch_add_explicit(&g_m5b_diag.up_unchanged_bytes[src], chunk, memory_order_relaxed);
                    }
                    up_look(shadow, cur, chunk);   // 3DECKER-NX
                    mali_up_copy(shadow, (const void *)(uintptr_t)cur, (size_t)chunk);
                    if (g_sg[i].mali_cached) mali_flush_range(g_sg[i].mem, off, chunk, g_sg[i].mem_size);
                    atomic_fetch_add_explicit(&g_m5b_diag.bytes_to_gpu, chunk, memory_order_relaxed);
                } else {
                    int hold = vka_mali_upload_opt_on();
                    if (hold) nvn_dirty_hold((const void *)(uintptr_t)cur, (size_t)chunk);
                    if (g_sg[i].mali_cached) mali_inval_range(g_sg[i].mem, off, chunk, g_sg[i].mem_size);
                    memcpy((void *)(uintptr_t)cur, shadow, (size_t)chunk);
                    if (hold) nvn_dirty_unhold();
                    atomic_fetch_add_explicit(&g_m5b_diag.bytes_from_gpu, chunk, memory_order_relaxed);
                }
                pthread_rwlock_unlock(&g_rw);
                cur += chunk; rem -= chunk;
                continue;
            }
            uint64_t past = g_sg[i].ahb ? g_sg[i].hi - cur : 0;   // 3DECKER-NX: an alias is not copied; what follows it may be
            pthread_rwlock_unlock(&g_rw);
            if (past && past < rem) { cur += past; rem -= past; continue; }
            break;
        }
        pthread_rwlock_unlock(&g_rw);

        uint64_t physical = 0;
        uint64_t mapped = nvn_sparse_run(cur, rem, &physical);
        if (!mapped) break;
        mtl_pool_need((const void *)(uintptr_t)physical, mapped, "Mali shadow buffer sync in virtual pool");
        pthread_rwlock_rdlock(&g_rw);
        int j = sg_find((uintptr_t)physical);
        if (j >= 0 && (uintptr_t)physical < g_sg[j].hi && g_sg[j].mali_mapped) {
            uint64_t avail = g_sg[j].hi - (uintptr_t)physical;
            uint64_t chunk = mapped < avail ? mapped : avail;
            if (chunk > rem) chunk = rem;
            VkDeviceSize off = (VkDeviceSize)((uintptr_t)physical - g_sg[j].lo);
            uint8_t *shadow = (uint8_t *)g_sg[j].mali_mapped + off;
            if (to_gpu) {
                if (g_sg[j].mali_cached) mali_inval_boundary_atoms(g_sg[j].mem, off, chunk, g_sg[j].mem_size);
                if (VKA_ENV("DM_VK_MALI_UPLOAD_ATTRIB", 0)) {
                    int src = vka_mali_up_src_get();
                    atomic_fetch_add_explicit(&g_m5b_diag.up_xfer_bytes[src], chunk, memory_order_relaxed);
                    if (memcmp(shadow, (const void *)(uintptr_t)physical, (size_t)chunk) == 0)
                        atomic_fetch_add_explicit(&g_m5b_diag.up_unchanged_bytes[src], chunk, memory_order_relaxed);
                }
                up_look(shadow, physical, chunk);   // 3DECKER-NX
                mali_up_copy(shadow, (const void *)(uintptr_t)physical, (size_t)chunk);
                if (g_sg[j].mali_cached) mali_flush_range(g_sg[j].mem, off, chunk, g_sg[j].mem_size);
                atomic_fetch_add_explicit(&g_m5b_diag.bytes_to_gpu, chunk, memory_order_relaxed);
            } else {
                int hold = vka_mali_upload_opt_on();
                if (hold) nvn_dirty_hold((const void *)(uintptr_t)physical, (size_t)chunk);
                if (g_sg[j].mali_cached) mali_inval_range(g_sg[j].mem, off, chunk, g_sg[j].mem_size);
                memcpy((void *)(uintptr_t)physical, shadow, (size_t)chunk);
                if (hold) nvn_dirty_unhold();
                atomic_fetch_add_explicit(&g_m5b_diag.bytes_from_gpu, chunk, memory_order_relaxed);
            }
            pthread_rwlock_unlock(&g_rw);
            cur += chunk; rem -= chunk;
        } else {
            uint64_t past = j >= 0 && (uintptr_t)physical < g_sg[j].hi && g_sg[j].ahb ? g_sg[j].hi - physical : 0;   // 3DECKER-NX: as above
            pthread_rwlock_unlock(&g_rw);
            if (past > mapped) past = mapped;
            if (past && past < rem) { cur += past; rem -= past; continue; }
            break;
        }
    }
}

void vka_mali_sync_to_gpu(uint64_t addr, uint64_t size) {
    uint64_t t0 = VKA_ENV("DM_VK_MALI_UPLOAD_ATTRIB", 0) ? now_ns() : 0;
    if (t0) {
        int src = vka_mali_up_src_get();
        atomic_fetch_add_explicit(&g_m5b_diag.up_calls[src], 1, memory_order_relaxed);
        atomic_fetch_add_explicit(&g_m5b_diag.up_req_bytes[src], size, memory_order_relaxed);
    }
    vka_mali_auth_clear_range(addr, size);
    mali_sync_dir(addr, size, 1);
    if (t0) atomic_fetch_add_explicit(&g_m5b_diag.up_cpu_ns[vka_mali_up_src_get()], now_ns() - t0, memory_order_relaxed);
}

void vka_mali_sync_to_gpu_preserve_auth(uint64_t addr, uint64_t size) {
    if (!V.mali_staging || !size) return;
    mali_sync_ro_subtract_gpu_auth(addr, size);
}

static void mali_iv_insert_locked(uint64_t lo, uint64_t hi, uint64_t stamp, uint64_t vgen, const void *span, uint8_t is_vpool) {
    if (vkiv_add(&g_mali_ivs, lo, hi, stamp, vgen, span, is_vpool, mali_hot_on())) atomic_fetch_add_explicit(&g_m5b_diag.sync_cache_collisions, 1, memory_order_relaxed);
}

void vka_mali_sync_ro(uint64_t addr, uint64_t size) {
    if (!V.mali_staging || !size) return;

    if (VKA_ENV("DM_VK_MALI_INTERVAL_CACHE", 1)) {
        uint64_t end = (size > UINT64_MAX - addr) ? UINT64_MAX : addr + size;
        int upload_opt = vka_mali_upload_opt_on(), hot = mali_hot_on(), src = vka_mali_up_src_get();
        int keep = upload_opt && (src == M6E_SRC_TBUF || size >= 65536) && src != M6E_SRC_UBO && src != M6E_SRC_SSBO;
        uint64_t gaps_lo[16], gaps_hi[16];
        int ngaps = 0;
        uint32_t gen_before = 0;

        pthread_mutex_lock(&g_mali_cache_mu);
        gen_before = atomic_load_explicit(&g_mali_iv_gen, memory_order_relaxed);
        int l = 0, r = g_mali_ivs.n;
        while (l < r) {
            int m = (l + r) / 2;
            if (g_mali_ivs.v[m].hi <= addr) l = m + 1;
            else r = m;
        }
        if (l < g_mali_ivs.n && g_mali_ivs.v[l].lo <= addr && g_mali_ivs.v[l].hi >= end) {
            uint64_t st = g_mali_ivs.v[l].stamp;
            if (hot && keep && st) vkuk_hit(&g_mali_hot, addr, end, atomic_load_explicit(&g_mali_sync_epoch, memory_order_relaxed));   // 3DECKER-NX
            pthread_mutex_unlock(&g_mali_cache_mu);
            atomic_fetch_add_explicit(&g_m5b_diag.sync_cache_hits, 1, memory_order_relaxed);
            if (upload_opt && st) {
                atomic_fetch_add_explicit(&g_m5b_diag.upload_opt_hits, 1, memory_order_relaxed);
                atomic_fetch_add_explicit(&g_m5b_diag.upload_opt_bytes_avoided, size, memory_order_relaxed);
            }
            return;
        }
        uint64_t cur = addr;
        for (int i = l; i < g_mali_ivs.n && cur < end; i++) {
            if (g_mali_ivs.v[i].lo >= end) break;
            if (g_mali_ivs.v[i].lo > cur) {
                if (ngaps < 15) {
                    gaps_lo[ngaps] = cur;
                    gaps_hi[ngaps] = g_mali_ivs.v[i].lo;
                    ngaps++;
                } else {
                    gaps_lo[ngaps] = cur;
                    gaps_hi[ngaps] = end;
                    ngaps++;
                    cur = end;
                    break;
                }
            }
            if (g_mali_ivs.v[i].hi > cur) cur = g_mali_ivs.v[i].hi;
        }
        if (cur < end) {
            gaps_lo[ngaps] = cur;
            gaps_hi[ngaps] = end;
            ngaps++;
        }
        if (hot && keep) keep = vkuk_protect(&g_mali_hot, addr, end, atomic_load_explicit(&g_mali_sync_epoch, memory_order_relaxed));   // 3DECKER-NX
        pthread_mutex_unlock(&g_mali_cache_mu);
        atomic_fetch_add_explicit(&g_m5b_diag.sync_cache_misses, 1, memory_order_relaxed);

        pthread_rwlock_rdlock(&g_rw);
        int si = sg_find((uintptr_t)addr);
        uint8_t is_vp = !(si >= 0 && (uintptr_t)addr < g_sg[si].hi && g_sg[si].mali_mapped && (uintptr_t)end <= g_sg[si].hi);
        pthread_rwlock_unlock(&g_rw);

        uint64_t st = 0, vg = 0;
        const void *sp = NULL;
        /* Write-protect TBUF and large (>=64 KiB) read-mostly buffers (physical or virtual-pool) for
         * cross-submission persistence; small dynamic VERTEX/INDEX/UBO and RW SSBO use same-submission caching only. */
        if (keep) {
            if (!is_vp) {
                sp = nvn_dirty_span((const void *)(uintptr_t)addr, (size_t)size);
                if (sp) {
                    st = nvn_dirty_now();
                    nvn_dirty_protect((const void *)(uintptr_t)addr, (size_t)size);
                }
            } else {
                vg = nvn_sparse_gen();
                st = nvn_dirty_now();
                nvn_sparse_protect(NULL, addr, size);
            }
        }

        // 3DECKER-NX: a range kept past this submission is copied whole after its stamp. The parts copied before (a smaller range of the same buffer) were left out here, and a
        // write of the game to them between that copy and the stamp was then older than the stamp: no later submission copied it, until the next write to those pages
        if (st) { gaps_lo[0] = addr; gaps_hi[0] = end; ngaps = 1; }
        for (int g = 0; g < ngaps; g++)
            mali_sync_ro_subtract_gpu_auth(gaps_lo[g], gaps_hi[g] - gaps_lo[g]);

        pthread_mutex_lock(&g_mali_cache_mu);
        if (gen_before == atomic_load_explicit(&g_mali_iv_gen, memory_order_relaxed))
            mali_iv_insert_locked(addr, end, st, vg, sp, is_vp);
        pthread_mutex_unlock(&g_mali_cache_mu);
        return;
    }

    uint32_t ep = atomic_load_explicit(&g_mali_sync_epoch, memory_order_relaxed);
    uint32_t h = (uint32_t)(((addr >> 6) ^ (addr >> 14)) & (MALI_SYNC_CACHE_SIZE - 1));

    pthread_mutex_lock(&g_mali_cache_mu);
    uint32_t victim = (h + (ep & 3)) & (MALI_SYNC_CACHE_SIZE - 1);
    for (int k = 0; k < 4; k++) {
        uint32_t idx = (h + k) & (MALI_SYNC_CACHE_SIZE - 1);
        if (g_mali_sync_cache[idx].epoch == ep &&
            g_mali_sync_cache[idx].lo <= addr &&
            g_mali_sync_cache[idx].hi >= (addr + size)) {
            pthread_mutex_unlock(&g_mali_cache_mu);
            atomic_fetch_add_explicit(&g_m5b_diag.sync_cache_hits, 1, memory_order_relaxed);
            return;
        }
        if (g_mali_sync_cache[idx].epoch != ep) victim = idx;
    }
    pthread_mutex_unlock(&g_mali_cache_mu);
    atomic_fetch_add_explicit(&g_m5b_diag.sync_cache_misses, 1, memory_order_relaxed);

    mali_sync_ro_subtract_gpu_auth(addr, size);

    pthread_rwlock_rdlock(&g_rw);
    int si = sg_find((uintptr_t)addr);
    uint8_t is_vp = !(si >= 0 && (uintptr_t)addr < g_sg[si].hi && g_sg[si].mali_mapped);
    pthread_rwlock_unlock(&g_rw);

    pthread_mutex_lock(&g_mali_cache_mu);
    if (g_mali_sync_cache[victim].epoch == ep)
        atomic_fetch_add_explicit(&g_m5b_diag.sync_cache_collisions, 1, memory_order_relaxed);
    g_mali_sync_cache[victim].lo = addr;
    g_mali_sync_cache[victim].hi = addr + size;
    g_mali_sync_cache[victim].epoch = ep;
    if ((int32_t)(ep - g_mali_sync_cache_ep) > 0) g_mali_sync_cache_ep = ep;
    g_mali_sync_cache[victim].is_vpool = is_vp;
    pthread_mutex_unlock(&g_mali_cache_mu);
}

void vka_mali_sync_from_gpu(uint64_t addr, uint64_t size) {
    if (!V.mali_staging || !size) return;
    atomic_fetch_add_explicit(&g_m5b_diag.gw_range_syncs, 1, memory_order_relaxed);
    vka_mali_sync_invalidate_range(addr, size);
    mali_sync_dir(addr, size, 0);
    vka_mali_auth_clear_range(addr, size);
}

// 3DECKER-NX: save states in the copy mode (vka_ss_copy.h; vka_tex.c vka_ss_bring, vka_ss_send)
#ifdef NX_SAVESTATES
static _Atomic(const char *) g_ss_lost;
const char *vka_ss_lost(void) { return atomic_load(&g_ss_lost); }
void vka_ss_untracked(uint64_t addr, uint64_t size, const char *what) {   // stays for the run: nothing tells when such bytes are the game's again
    if (!V.mali_staging || !size || !dm_ss_on() || atomic_load_explicit(&g_ss_lost, memory_order_relaxed)) return;
    pthread_rwlock_rdlock(&g_rw); int i = sg_find((uintptr_t)addr), shared = i >= 0 && addr < g_sg[i].hi && !g_sg[i].mali_mapped && size <= g_sg[i].hi - addr; pthread_rwlock_unlock(&g_rw);
    if (shared) return;   // (the GPU works on the game's memory itself there)
    const char *none = NULL; if (atomic_compare_exchange_strong(&g_ss_lost, &none, what)) VLOG("save states: no more in this run: the GPU writes %#llx (%llu bytes) and nothing follows it: %s", (unsigned long long)addr, (unsigned long long)size, what);
}
void vka_ss_gap(uint64_t a, uint64_t n) {   // (the copies back stop at an unmapped part: mali_sync_dir)
    if (!V.mali_staging || !dm_ss_on() || atomic_load_explicit(&g_ss_lost, memory_order_relaxed)) return;
    for (uint64_t e = a + n, p; a < e; a = (a & ~0xffffull) + 0x10000) if (nvn_sparse_run(a, 1, &p)) { vka_ss_untracked(a, e - a, "a range of a virtual pool in too many pieces, or with a gap in it"); return; }
}
int vka_ss_find(uint64_t a, uint64_t n, uint64_t *run, uint64_t *phys) {
    uint64_t p = a, r = n; int k = VKSS_NONE, mapped = 0;
    pthread_rwlock_rdlock(&g_rw); int i = sg_find((uintptr_t)a), in = i >= 0 && a < g_sg[i].hi; pthread_rwlock_unlock(&g_rw);
    if (!in) {   // a virtual pool's address, or nothing
        uint64_t m = nvn_sparse_run(a, n, &p);
        if (m) { mapped = 1; r = m; } else { p = a; uint64_t e = 0x10000 - (a & 0xffff); r = e < n ? e : n; }
    }
    pthread_rwlock_rdlock(&g_rw); i = sg_find((uintptr_t)p);
    if (i >= 0 && p < g_sg[i].hi) {
        uint64_t lo, hi = g_sg[i].hi; int hole = 0;
        if (atomic_load_explicit(&g_nhole, memory_order_relaxed) && !vkh_piece(&g_hole, g_sg[i].lo, g_sg[i].hi, p, &lo, &hi)) { int h = vkh_find(&g_hole, p); hole = 1; hi = g_hole.r[h].hi < g_sg[i].hi ? g_hole.r[h].hi : g_sg[i].hi; }
        if (hi - p < r) r = hi - p;
        k = hole ? VKSS_NONE : g_sg[i].mali_mapped ? VKSS_COPY : VKSS_SHARED;
    } else if (mapped) { if (i + 1 < g_nsg && g_sg[i + 1].lo - p < r) r = g_sg[i + 1].lo - p; }
    else if (i + 1 < g_nsg && g_sg[i + 1].lo > a && g_sg[i + 1].lo - a < r) r = g_sg[i + 1].lo - a;
    pthread_rwlock_unlock(&g_rw);
    *run = r; *phys = p; return k;
}
int vka_ss_move(uint64_t a, uint64_t n, int to_gpu) {
    enum { STEP = 4 << 20 }; int ok = 1;
    for (uint64_t o = 0; o < n && ok; ) {
        uint64_t at = a + o, k = n - o < STEP ? n - o : STEP; int gone = 0;
        if (!to_gpu) {   // pages the game has not mapped are inaccessible and in no state: left out
            if (dm_guest_unmapped((uintptr_t)at, (size_t)k)) { uint64_t e = 0x1000 - (at & 0xfff); if (e < k) k = e; gone = dm_guest_unmapped((uintptr_t)at, (size_t)k) != 0; }
            if (!gone) dm_guest_write_prepare((void *)(uintptr_t)at, (size_t)k);   // (before the lock: another thread's swap of these pages may need it)
        }
        pthread_rwlock_rdlock(&g_rw); int i = sg_find((uintptr_t)at);
        if (i < 0 || at >= g_sg[i].hi || k > g_sg[i].hi - at || !g_sg[i].mali_mapped) ok = 0;
        else if (!gone) {
            const seg_t *s = &g_sg[i]; VkDeviceSize off = at - s->lo; uint8_t *copy = (uint8_t *)s->mali_mapped + off;
            if (to_gpu) { if (s->mali_cached) mali_inval_boundary_atoms(s->mem, off, k, s->mem_size); dm_guest_read_mapped(copy, (uintptr_t)at, (size_t)k); if (s->mali_cached && mali_flush_range(s->mem, off, k, s->mem_size)) ok = 0; }
            else { if (s->mali_cached && mali_inval_range(s->mem, off, k, s->mem_size)) ok = 0; else memcpy((void *)(uintptr_t)at, copy, (size_t)k); }
        }
        pthread_rwlock_unlock(&g_rw); o += k;
    }
    return ok;
}
void vka_ss_auth(vkss_list *l) { pthread_mutex_lock(&g_gpu_auth_mu); for (int i = 0; i < g_gpu_auth_n; i++) vkss_add(l, g_gpu_auth[i].lo, g_gpu_auth[i].hi); pthread_mutex_unlock(&g_gpu_auth_mu); }
void vka_ss_auth_none(void) {
    pthread_mutex_lock(&g_gpu_auth_mu); g_gpu_auth_n = 0; g_gpu_auth_bytes = 0; atomic_store(&g_gpu_auth_cnt, 0);
    atomic_store_explicit(&g_m5b_diag.auth_gpu_ranges, 0, memory_order_relaxed); atomic_store_explicit(&g_m5b_diag.auth_gpu_bytes, 0, memory_order_relaxed); pthread_mutex_unlock(&g_gpu_auth_mu);
}
void vka_ss_segs(vkss_list *l) { pthread_rwlock_rdlock(&g_rw); for (int i = 0; i < g_nsg; i++) if (g_sg[i].mali_mapped) vkss_add(l, g_sg[i].lo, g_sg[i].hi); pthread_rwlock_unlock(&g_rw); }
void vka_ss_sent(void) {   // nothing uploaded before counts any more: neither the list of ranges nor the older table
    vka_ss_auth_none(); pthread_mutex_lock(&g_mali_cache_mu); g_mali_ivs.n = 0; vkiv_count(&g_mali_ivs); pthread_mutex_unlock(&g_mali_cache_mu); vka_mali_sync_reset();
}
#else
void vka_ss_untracked(uint64_t addr, uint64_t size, const char *what) { (void)addr; (void)size; (void)what; }
void vka_ss_gap(uint64_t addr, uint64_t size) { (void)addr; (void)size; }
#endif

void mtl_pool_set_cpu_no_access(const void *mem, uint64_t size, int no_access) {
    if (!mem || !size) return;
    pthread_mutex_lock(&g_pmu);
    for (int i = g_npool - 1; i >= 0; i--) {
        if (g_pool[i].mem == (uintptr_t)mem && g_pool[i].size == size) {
            uint8_t want = no_access ? 1 : 0;
            if (g_pool[i].cpu_no_access != want) {
                g_pool[i].cpu_no_access = want;
                if (want) atomic_fetch_add_explicit(&g_cna_pools, 1, memory_order_relaxed);
                else atomic_fetch_sub_explicit(&g_cna_pools, 1, memory_order_relaxed);
            }
            break;
        }
    }
    pthread_mutex_unlock(&g_pmu);
}

int vka_mem_is_cpu_no_access(uint64_t addr, uint64_t size) {
    if (!size || !atomic_load_explicit(&g_cna_pools, memory_order_relaxed)) return 0;
    uint64_t end = (size > UINT64_MAX - addr) ? UINT64_MAX : addr + size;
    int hit = 0;
    pthread_mutex_lock(&g_pmu);
    for (int i = 0; i < g_npool; i++) {
        if (g_pool[i].cpu_no_access && g_pool[i].mem <= addr && end <= g_pool[i].mem + g_pool[i].size) {
            hit = 1;
            break;
        }
    }
    pthread_mutex_unlock(&g_pmu);
    return hit;
}

// Place [mem, mem+size) (page aligned out): its segments into *l (which may list some already: they take no second reference). Caller holds g_pl. *lg: the placed total
// crossed a 256 MiB step since the last line (*tot). *mine: the bytes this call placed
static int place_pool(uintptr_t mem, uint64_t size, seglist *l, int *lg, uint64_t *tot, uint64_t *mine_out, int wait) {   // (cover's answer)
    uintptr_t al = pg_align(), lo = mem & ~(al - 1), hi = (mem + size + al - 1) & ~(al - 1);
    t_refused = 0;
    // The placement's own time and bytes: from here (not the wait for another placement), less the time cover waited for give-backs (pend_wait, which lets other
    // placements run: their bytes are theirs)
    uint64_t b0 = t_place_bytes, tw = mono_ns(); t_pend_ns = 0;
    int placed = cover(lo, hi, l, wait); *tot = g_placed_bytes;
    uint64_t mine = t_place_bytes - b0, waitns = t_pend_ns;
    if (*tot >= g_placed_logged + (256ull << 20) || *tot + (256ull << 20) <= g_placed_logged) { g_placed_logged = *tot; *lg = 1; }
    if (mine) { atomic_fetch_add(&g_place_bytes, mine); atomic_fetch_add(&g_place_n, 1); }
    atomic_fetch_add(&g_place_ns, mono_ns() - tw - waitns);
    if (mine_out) *mine_out = mine;
    return placed;
}
static void placed_line(uint64_t tot) {
    pthread_mutex_lock(&g_pmu); int n = g_npool, nl = atomic_load(&g_nlazy), np = 0; uint64_t lb = g_lazy_bytes;
    for (int i = 0; i < g_npool; i++) if (g_pool[i].lazy && g_pool[i].pbytes) np++;
    pthread_mutex_unlock(&g_pmu);
    VLOG("%.2f GiB of memory pools is placed Vulkan memory (%d pools whole, %d by parts; %d pools, %.2f GiB not placed: no GPU address taken in them yet, or no memory for them)", tot / 1073741824.0, n - nl, np, nl, lb / 1073741824.0);
}
static void maps_start(void);
static void rss_start(void);
void mtl_pool_add(const void *mem, uint64_t size) {
    vka_need_up(); swap_hooks(); maps_start(); rss_start();
    int placed = 0, lazy = 0, part = 0; uint64_t t0 = mono_ns(); seglist l = {0};
    if (can_place(size)) { lazy = 1; part = vkp_by_parts(size, part_min(), part_gran()); }
    else placed = vka_addr((uintptr_t)mem, size, NULL, NULL, NULL);   // the selftest's mapped allocation
    pthread_mutex_lock(&g_pmu);
    if (g_npool == g_poolcap) {
        int c = g_poolcap ? g_poolcap * 2 : 64; pool_ent *t = realloc(g_pool, (size_t)c * sizeof *t);
        if (!t) { pthread_mutex_unlock(&g_pmu); VRED("memory pool %p+%#llx: no memory to note it: the GPU does not see it", mem, (unsigned long long)size); return; }
        g_pool = t; g_poolcap = c;
    }
    g_pool[g_npool++] = (pool_ent){(uintptr_t)mem, size, l, lazy, part, ++g_pool_id, 0, 0, 0, part ? calloc((size_t)(size / part_gran() / 64 + 1), 8) : NULL, 0};
    if (lazy) { atomic_fetch_add(&g_nlazy, 1); g_lazy_bytes += size; atomic_fetch_add(&g_lzgen, 1); }
    static int nlog; int first = nlog++ < 8;
    pthread_mutex_unlock(&g_pmu);
    if (lazy) {
        static _Atomic int once, oncep;
        if (!atomic_exchange(&once, 1)) VLOG("memory pool %p+%#llx: placed when the GPU is first given an address in it", mem, (unsigned long long)size);
        if (part && !atomic_exchange(&oncep, 1)) VLOG("memory pool %p+%#llx: placed by parts of %llu MiB, those the GPU is given an address in (pools of %llu MiB and more; DM_VK_PLACE_PART_MB)",
                                                      mem, (unsigned long long)size, (unsigned long long)(part_gran() >> 20), (unsigned long long)(part_min() >> 20));
        return;
    }
    VkDeviceAddress bda = 0; vka_addr((uintptr_t)mem, 1, NULL, NULL, &bda);
    if (!placed) { static _Atomic int nred; if (size && atomic_fetch_add(&nred, 1) < 8) VRED("memory pool %p+%#llx is not in placed memory: the GPU does not see it", mem, (unsigned long long)size); }
    else if (first) VLOG("memory pool %p+%#llx placed at device address %#llx (%.1f ms)", mem, (unsigned long long)size, (unsigned long long)bda, (mono_ns() - t0) / 1e6);
}
// The GPU is given [addr, addr+len) (why: by what): every pool not placed yet that overlaps it is placed now, whole (its other addresses follow from this one), or, for a
// pool placed by parts, the granules [addr, addr+len) touches. Returns once they are placed, also when another thread is placing one of them
// Ranges a thread asked for with nothing left to place (no pool not placed yet overlaps them, or the parts they touch are placed), while g_lzgen stands (direct-mapped by
// A range the driver refused memory for is recorded as well, until it may be tried again (t_neg_until)
// 64 KiB block): the asks that keep missing one placed segment (a buffer past its pool's end, one across two segments, a buffer of a sparse virtual pool) skip the scan of every pool
enum { NNEG = 1024, NNEG_DIRECT = 64, NDONE = 8 };   // 3DECKER-NX: 1024 by a hash with DM_VK_MALI_LOOKUP=1, else the first 64 by block
_Static_assert(NNEG == 1 << (64 - 54), "pool_need hashes into the top 10 bits");
// [a, e) of pool p (placed by parts) lies in granules all placed already: nothing to place, and no wait for a placement of another part (caller holds g_pmu)
static int parts_placed(const pool_ent *p, uintptr_t a, uintptr_t e) {
    if (!p->gmap) return 0;
    uint64_t g = part_gran(), s = a > p->mem ? a - p->mem : 0, t = (e < p->mem + p->size ? e : p->mem + p->size) - p->mem;
    if (t <= s) return 1;
    for (uint64_t k = s / g; k <= (t - 1) / g; k++) if (!(p->gmap[k >> 6] >> (k & 63) & 1)) return 0;
    return 1;
}
static void parts_mark(pool_ent *p, uintptr_t lo, uintptr_t hi) {   // caller holds g_pmu
    if (!p->gmap || hi <= lo) return;
    uint64_t g = part_gran();
    for (uint64_t k = (lo - p->mem) / g; k <= (hi - 1 - p->mem) / g; k++) p->gmap[k >> 6] |= 1ull << (k & 63);
}
// Joining parts. A range the GPU is given across a part placed earlier and one placed now lies in two segments (two VkDeviceMemory, two VkBuffers, device addresses
// that do not follow on), and lookups that need it in one piece fail: an index buffer or indirect arguments skip the draw, a storage buffer is cut at the first
// segment's end. Pokemon Pokopia's 3.4 GiB pool met it about once a run, and four draws a frame skipped for an index buffer in it 168 s in were a Pokemon with missing
// textures (v0.2.6). So the ask that makes such a range (mtl_pool_need) queues its segments to be joined: one new allocation over all of them, mapped placed over their
// range with their bytes, and the old ones freed. The join cannot be made where the ask is: the GPU may still read or write the old memory (a write after the copy
// would be lost, a CPU write after the swap unseen by work recorded before it), and the replay thread may be recording commands that name the old buffers. So it is
// made on the replay thread at the start of a submission (vka_mem_join_due from vka_rp_sub_begin), where nothing recorded is held back (every part, submission and
// upload batch was handed to the queue: commits are synchronous, the upload batch is flushed first) and the queue is waited idle. The game reaches the new range
// only by the buffer it just made, and its commands that name it come in a later submission, which begins with the join. Every cache of segment handles or device
// addresses (the lookup caches, raw global memory's table, the descriptor memo) is keyed by the table's generation, which the join bumps.
// Not taken: VK_EXT_map_memory_placed maps one allocation at one address, so a segment cannot grow in place; a sparse buffer over the whole pool (one VkBuffer, its
// parts bound granule by granule) needs sparseResidencyBuffer and queue binds ordered with the replay, which the drivers in use do not all have; copying the range into
// scratch for each draw would need render passes broken for the copy and still leave storage buffers written across the parts.
// Cost: a wait for the queue once per submission that has joins to make (they are rare: the parts are 16 MiB granules and most buffers are small), and for a moment the
// joined bytes twice (the new allocation before the old ones are freed): at most the join cap a join (half of MemAvailable past the texture cache's reserve, 256 to 2048 MiB, 256 under memory pressure, or a fixed DM_VK_PLACE_JOIN_MB); a larger run stays in parts ([RED], as before;
// 0 = no joins). Only segments the pool alone holds are joined (a segment shared with another pool keeps its own memory). Pools placed whole after parts are not
// joined either (a whole-pool ask: every range across the parts' ends; their bytes would be the whole pool twice)
enum { NJOIN = 32 };
static struct { uint64_t id; uintptr_t a, e; const char *why; } g_join[NJOIN];   // the asks across parts, by pool (under g_pmu)
static int g_njoin; static _Atomic int g_join_n;   // (g_join_n: the count, read without the lock by vka_mem_join_due)
// The cap is measured (vka_place.h vkp_join_cap_auto): half of what MemAvailable holds past the texture cache's reserve when the join is decided, 256 to 2048 MiB, and
// 256 MiB while memory is under pressure as the texture cache reads it (vka_tex.c vka_tex_join_mem), read again at most every 500 ms (joins are rare).
// DM_VK_PLACE_JOIN_MB (read once) fixes it instead; DM_VK_PLACE_JOIN_MB=-1 is the measured cap
static pthread_once_t g_join_once = PTHREAD_ONCE_INIT;
static int64_t g_join_fixed;   // set once under g_join_once: -1 measured, else the fixed cap in bytes (0 = joins off)
typedef struct { uint64_t avail, reserve, cap, ns; int pressed; } join_mem_t;   // one reading of the measured cap's inputs and the cap they give
static pthread_mutex_t g_join_mu = PTHREAD_MUTEX_INITIALIZER;   // (a leaf lock: taken under g_pmu or g_pl, takes nothing)
static join_mem_t g_join_mem;
static join_mem_t join_mem(void) {   // the measured cap and its inputs, at most 500 ms old
    pthread_mutex_lock(&g_join_mu);
    uint64_t now = mono_ns();
    if (!g_join_mem.ns || now - g_join_mem.ns >= 500000000ull) {
        join_mem_t m = {.ns = now};
        vka_tex_join_mem(&m.avail, &m.reserve, &m.pressed);
        m.cap = vkp_join_cap_auto(m.avail, m.reserve, m.pressed);
        g_join_mem = m;
    }
    join_mem_t r = g_join_mem;
    pthread_mutex_unlock(&g_join_mu);
    return r;
}
static void join_cap_init(void) {
    char e[32]; int set = vka_env_str("DM_VK_PLACE_JOIN_MB", e, sizeof e) && e[0];
    int64_t m = vkp_join_mode(set, set ? strtod(e, NULL) : 0);   // (at most VKP_JOIN_MAX_MB: the shift stays in range)
    g_join_fixed = m < 0 ? -1 : m << 20;
    if (!g_join_fixed) VLOG("DM_VK_PLACE_JOIN_MB=0: parts of a pool that a range given to the GPU lies across are not joined");
    else if (g_join_fixed < 0) { join_mem_t j = join_mem();
        VLOG("memory pool joins: up to half the memory available past the texture cache's reserve when a join is decided, 256 MiB under memory pressure (256 to 2048 MiB, now %llu MiB: %llu MiB available, reserve %llu MiB%s; DM_VK_PLACE_JOIN_MB=<MiB> fixes it)",
             (unsigned long long)(j.cap >> 20), (unsigned long long)(j.avail >> 20), (unsigned long long)(j.reserve >> 20), j.pressed ? ", under pressure" : ""); }
    else VLOG("memory pool joins: up to %lld MiB (DM_VK_PLACE_JOIN_MB)", (long long)(g_join_fixed >> 20));
}
static int join_measured(void) { pthread_once(&g_join_once, join_cap_init); return g_join_fixed < 0; }
// The cap in bytes; m (may be NULL): the reading a measured cap came from, so a decision and the reason it logs are the same reading
static uint64_t join_cap_m(join_mem_t *m) {
    if (!join_measured()) { if (m) *m = (join_mem_t){.cap = (uint64_t)g_join_fixed}; return (uint64_t)g_join_fixed; }
    join_mem_t j = join_mem(); if (m) *m = j;
    return j.cap;
}
static uint64_t join_cap(void) { return join_cap_m(NULL); }
static const char *join_cap_why(const join_mem_t *m) {
    return !join_measured() ? "more than DM_VK_PLACE_JOIN_MB" : m->pressed ? "more than 256 MiB while memory is under pressure (DM_VK_PLACE_JOIN_MB)"
         : "more than half the memory available past the texture cache's reserve (DM_VK_PLACE_JOIN_MB)";
}
static int join_queue(uint64_t id, uintptr_t a, uintptr_t e, const char *why) {   // caller holds g_pmu; 0 = not queued
    for (int j = 0; j < g_njoin; j++) if (g_join[j].id == id && g_join[j].a == a && g_join[j].e == e) return 1;   // (queued already)
    if (!join_cap() || g_njoin == NJOIN) return 0;
    g_join[g_njoin++] = (typeof(g_join[0])){id, a, e, why}; atomic_store(&g_join_n, g_njoin);
    return 1;
}
// PEANUTS begin: targeted cross-pool segment joins for virtual-pool buffers spanning contiguous physical pools (with gen-keyed refusal cache)
enum { NRJOIN_NEG = 64 };
static struct { uintptr_t a, e; const char *why; } g_rjoin[NJOIN];
static int g_nrjoin; static _Atomic int g_rjoin_n;
static vkp_rjoin_neg_t g_rjoin_neg[NRJOIN_NEG]; static int g_rjoin_neg_w;
static const char *rjoin_reason(int plan, const join_mem_t *m) {   // m: the reading the plan's cap came from (join_cap_m)
    return plan == -1 ? "placed and exported-alias parts mixed"
         : plan == -2 ? join_cap_why(m)
         : plan == -3 ? "more than one allocation can be"
         : plan == -4 ? "parts are not end to end"
         : "the join failed";
}
static void rjoin_queue(uintptr_t a, uintptr_t e, const char *why) {
    join_mem_t jm; uint64_t cap = join_cap_m(&jm);
    if (!cap || e <= a || e - a > cap || (V.max_alloc && e - a > V.max_alloc)) return;
    uint64_t gen = atomic_load_explicit(&g_sg_gen, memory_order_acquire);
    pthread_mutex_lock(&g_pmu);
    for (int j = 0; j < g_nrjoin; j++) if (g_rjoin[j].a <= a && g_rjoin[j].e >= e) { pthread_mutex_unlock(&g_pmu); return; }
    if (vkp_rjoin_neg_hit(g_rjoin_neg, NRJOIN_NEG, gen, a, e)) { pthread_mutex_unlock(&g_pmu); return; }
    pthread_mutex_unlock(&g_pmu);
    pthread_rwlock_rdlock(&g_rw);
    gen = atomic_load_explicit(&g_sg_gen, memory_order_relaxed);
    int k0 = 0, k1 = 0;
    int plan = vkp_rjoin_plan(g_sg, sizeof *g_sg, offsetof(seg_t, fd_alias), g_nsg, a, e, cap, V.max_alloc, &k0, &k1);
    pthread_rwlock_unlock(&g_rw);
    if (plan == 0) return;   // already in one segment
    if (plan < 0) {
        pthread_mutex_lock(&g_pmu);
        vkp_rjoin_neg_put(g_rjoin_neg, NRJOIN_NEG, &g_rjoin_neg_w, gen, a, e);
        pthread_mutex_unlock(&g_pmu);
        static _Atomic int nref;
        if (atomic_fetch_add(&nref, 1) < 8)
            VRED("virtual pool range %#lx+%#lx (%s): cross-pool join refused (%s)", (unsigned long)a, (unsigned long)(e - a), why, rjoin_reason(plan, &jm));
        return;
    }
    pthread_mutex_lock(&g_pmu);
    for (int j = 0; j < g_nrjoin; j++) if (g_rjoin[j].a <= a && g_rjoin[j].e >= e) { pthread_mutex_unlock(&g_pmu); return; }
    if (g_nrjoin < NJOIN) { g_rjoin[g_nrjoin++] = (typeof(g_rjoin[0])){a, e, why}; atomic_store(&g_rjoin_n, g_nrjoin); }
    pthread_mutex_unlock(&g_pmu);
}
// PEANUTS end
typedef struct { uint64_t gen; uintptr_t a, e; int join; } negent;   // PEANUTS(upstream-candidate): join, 1 = the recorded ask was a joining one (vka_place.h vkp_neg_hit)
static __thread negent t_neg[NNEG];
static __thread uint64_t t_neg_until[NNEG];   // the driver refused memory for the recorded range: the record holds up to this time only (0: while g_lzgen stands)
// Memory the driver refused is asked for again when the game asks for the range again, which can be at every draw: REF_MIN after the refusal, then after twice the time of the
// wait before, up to REF_MAX. One wait for all pools (g_pmu), since it is the same memory they lack: while it runs, an ask that was refused before is held back when it takes as
// much as g_ref_bytes, the smallest allocation refused in it. A smaller one is tried, and so is a first ask (a pool's, or for a pool placed by parts a range's), which may be the only one
static const uint64_t REF_MIN = 250000000ull, REF_MAX = 8000000000ull;
static uint64_t g_ref_until, g_ref_wait, g_ref_bytes;
static void ref_note(uint64_t bytes, uint64_t now) {
    if (now >= g_ref_until) { g_ref_wait = !g_ref_wait ? REF_MIN : g_ref_wait < REF_MAX / 2 ? g_ref_wait * 2 : REF_MAX; g_ref_until = now + g_ref_wait; g_ref_bytes = bytes; }
    else if (bytes < g_ref_bytes) g_ref_bytes = bytes;
}
static int ref_held(const pool_ent *p, uintptr_t a, uintptr_t e, int again) {   // again: this thread's last ask for the range was refused
    uint64_t lo, hi;
    if (!g_ref_until || mono_ns() >= g_ref_until) return 0;
    if (!p->part) return p->refused && p->refused >= g_ref_bytes;
    return again && (vkp_part(p->mem, p->size, a, e, part_gran(), &lo, &hi) ? hi - lo : p->size - p->pbytes) >= g_ref_bytes;
}
// [a, e) lies in parts of pool *p that were all placed by earlier asks (a buffer made over two parts that two other buffers placed): no placement, but it may lie across
// two of them as well. Called without the locks
static void join_placed(const pool_ent *p, uintptr_t a, uintptr_t e, const char *why) {
    uintptr_t sa = a > p->mem ? a : p->mem, se = e < p->mem + p->size ? e : p->mem + p->size;
    if (se <= sa || vka_addr(sa, se - sa, NULL, NULL, NULL)) return;
    pthread_mutex_lock(&g_pmu); int q = join_queue(p->id, sa, se, why); pthread_mutex_unlock(&g_pmu);
    static _Atomic int n; int k = atomic_fetch_add(&n, 1);
    if (q && (k < 4 || !(k & 63))) VLOG("memory pool %#lx+%#llx (placed by parts): the GPU is given %#lx+%#lx (%s) across parts placed earlier: they are joined into one at the replay's next submission",
                                        (unsigned long)p->mem, (unsigned long long)p->size, (unsigned long)a, (unsigned long)(e - a), why);
    else if (!q && k < 8) VRED("memory pool %#lx+%#llx (placed by parts): the GPU is given %#lx+%#lx (%s) across parts placed earlier, which are not joined (%s): lookups over the whole range fail (draws that need it in one piece are skipped)",
                               (unsigned long)p->mem, (unsigned long long)p->size, (unsigned long)a, (unsigned long)(e - a), why, join_cap() ? "more than 32 joins waiting" : "DM_VK_PLACE_JOIN_MB=0");
}
// PEANUTS(upstream-candidate) begin: placed for the GPU, joined only for one that needs the range in one piece. A texture's own storage is never looked up in one piece
// (vka_tex.c reads it on the CPU through staging; raw global memory finds each address's segment on its own; a linear texture's write-back and a buffer texture ask for
// themselves, hle_nvn.c), so its ask places the parts and queues no join: Kirby and the Forgotten Land's 1.4 GiB shader-code pool grew one segment to 352 MiB by
// joins for textures, each join longer than the last (17 to 84 ms of a frame), until one more was past DM_VK_PLACE_JOIN_MB and refused ([RED] … which are not joined).
// A command that names an address in the range still asks with join (mtl_pool_need), and joins its own range then
static int pool_need(const void *addr, uint64_t len, const char *why, int join, int wait);
void mtl_pool_need(const void *addr, uint64_t len, const char *why) { pool_need(addr, len, why, 1, 1); }
void mtl_pool_place(const void *addr, uint64_t len, const char *why) { pool_need(addr, len, why, 0, 1); }
// mtl_pool_need for the replay thread while it records a submission (peanuts-native #3954 by thehobbit85, GPL-3.0): 0 = not now, the pool is as it was. A give-back over
// the range waits for the last fence reserved, which can be the one of the submission being recorded: waiting for it here would hold that fence back until the hang time.
// 1 = nothing to ask again for: the range is placed, is to be joined at the next submission, or could not be placed
int vka_pool_need_nowait(const void *addr, uint64_t len, const char *why) { return pool_need(addr, len, why, 1, 0); }
static int pool_need(const void *addr, uint64_t len, const char *why, int join, int wait) {
// PEANUTS(upstream-candidate) end
    if (!atomic_load_explicit(&g_nlazy, memory_order_relaxed)) return 1;
    uintptr_t a = (uintptr_t)addr, e = a + (len ? len : 1);
    if (e < a) e = UINTPTR_MAX;
    if (vka_addr(a, e - a, NULL, NULL, NULL)) return 1;   // placed already (the common case: one lookup, cached per thread)
    negent *ng = &t_neg[atomic_load_explicit(&g_lk_fast, memory_order_relaxed) ? (uint64_t)(a >> 12) * 0x9E3779B97F4A7C15ull >> 54 : (a >> 16) & (NNEG_DIRECT - 1)];
    uint64_t *ngu = &t_neg_until[ng - t_neg];
    int again = *ngu && a >= ng->a && e <= ng->e;
    if (again && mono_ns() >= *ngu) ng->gen = 0;   // (no generation: the record ran out)
    uint64_t gen = atomic_load_explicit(&g_lzgen, memory_order_acquire);
    if (vkp_neg_hit(ng->gen, ng->a, ng->e, ng->join, gen, a, e, join)) return 1;   // PEANUTS(upstream-candidate): a record left by mtl_pool_place does not answer a joining ask
    uint64_t done[NDONE]; int ndone = 0;   // pools placed by parts this call has placed its part of (each is still not wholly placed: the scan skips it)
    ng->gen = *ngu = 0;   // the old record goes: the scan writes the new one, with a time in *ngu when the driver refused memory
    for (;;) {
        pthread_mutex_lock(&g_pmu);
        int k = -1, busy = 0; pool_ent cp = {0};   // cp: a pool whose parts [a, e) lies in are all placed (one segment, or a join to queue)
        for (int i = 0; i < g_npool; i++) if (g_pool[i].lazy && g_pool[i].mem < e && a < g_pool[i].mem + (g_pool[i].size ? g_pool[i].size : 1)) {
            int skip = 0; for (int j = 0; j < ndone; j++) if (done[j] == g_pool[i].id) skip = 1;
            if (skip) continue;
            if (parts_placed(&g_pool[i], a, e)) { if (!cp.id && g_pool[i].lazy == 1) cp = g_pool[i]; continue; }
            if (g_pool[i].lazy == 2) busy = 1;
            else if (ref_held(&g_pool[i], a, e, again)) *ngu = g_ref_until;
            else { k = i; break; }
        }
        if (k < 0 && busy && !wait) { pthread_mutex_unlock(&g_pmu); return 0; }
        if (k < 0 && busy) { pthread_cond_wait(&g_lzcv, &g_pmu); pthread_mutex_unlock(&g_pmu); continue; }
        if (k < 0) { *ng = (negent){gen, a, e, join}; pthread_mutex_unlock(&g_pmu); if (cp.id && join) join_placed(&cp, a, e, why); return 1; }   // PEANUTS(upstream-candidate): join   // (gen read before the scan: a pool added since bumped it)
        if (ndone == NDONE) { pthread_mutex_unlock(&g_pmu); static _Atomic int nr; if (!atomic_fetch_add(&nr, 1)) VRED("the GPU is given %#lx+%#lx across more than %d memory pools placed by parts: the rest is not placed", (unsigned long)a, (unsigned long)(e - a), NDONE); return 1; }
        pool_ent pe = g_pool[k]; g_pool[k].lazy = 2;
        pthread_mutex_unlock(&g_pmu);
        uint64_t plo = pe.mem, phi = pe.mem + pe.size;
        int whole = !(pe.part && vkp_part(pe.mem, pe.size, a, e, part_gran(), &plo, &phi));
        seglist l = pe.segs; int lg = 0, span = 0, joinq = 0; uint64_t tot = 0, t0 = mono_ns(), mine = 0;   // (l: the parts it holds already)
        uintptr_t sa = a > pe.mem ? a : pe.mem, se = e < pe.mem + pe.size ? e : pe.mem + pe.size;   // the ask in the pool
        pthread_mutex_lock(&g_pl);
        int placed = place_pool(plo, phi - plo, &l, &lg, &tot, &mine, wait), later = placed < 0;   // later: a give-back runs over the range (wait 0)
        if (later) placed = 0;
        if (placed && !whole && join) span = !vka_addr(sa, se - sa, NULL, NULL, NULL);   // PEANUTS(upstream-candidate): join (no ask to join, nothing to report)
        pthread_mutex_unlock(&g_pl);
        pthread_mutex_lock(&g_pmu);   // (mtl_pool_del waits while the pool is being placed: it is still in the table)
        uint32_t nparts = 0, nspan = 0;
        uint64_t ref = placed ? 0 : t_refused;
        if (ref) { ref_note(ref, mono_ns()); *ngu = g_ref_until; whole = 0; }   // whole: it stays not placed, for a later ask
        else if (placed && mine >= g_ref_bytes) g_ref_until = g_ref_wait = g_ref_bytes = 0;   // (memory is there again)
        for (int i = 0; i < g_npool; i++) if (g_pool[i].id == pe.id) {
            pool_ent *p = &g_pool[i]; p->segs = l;
            if (whole && !later && (placed || !pe.part)) { g_lazy_bytes -= pe.size - (pe.pbytes < pe.size ? pe.pbytes : pe.size); p->lazy = 0; atomic_fetch_sub(&g_nlazy, 1); }
            else {   // a part, or a whole placement of a pool placed by parts that failed: it stays not wholly placed, what was placed counted
                uint64_t m = mine < pe.size - p->pbytes ? mine : pe.size - p->pbytes; p->pbytes += m; g_lazy_bytes -= m; p->lazy = 1;
                if (placed && !whole) parts_mark(p, plo, phi);
            }
            if (mine) p->nparts++;
            if (span) { p->nspan++; joinq = join_queue(pe.id, sa, se, why); }
            nparts = p->nparts; nspan = span ? p->nspan : 0;
            p->refused = ref;
            break;
        }
        if ((!whole || pe.part) && ndone < NDONE) done[ndone++] = pe.id;
        pthread_cond_broadcast(&g_lzcv);
        static int nlog; int first = nlog++ < 8 || (whole && (pe.pbytes || pe.refused));
        pthread_mutex_unlock(&g_pmu);
        if (later) return 0;
        if (!placed) { static _Atomic int nred; if (atomic_fetch_add(&nred, 1) < 8) VRED("memory pool %#lx+%#llx is not in placed memory: the GPU does not see it", (unsigned long)pe.mem, (unsigned long long)pe.size); }
        else if (whole && pe.pbytes) VLOG("memory pool %#lx+%#llx placed whole after %u parts (%.0f MiB) when the GPU was given %#lx+%#lx (%s; %.1f ms): ranges across the parts' ends lie in two segments",
                                         (unsigned long)pe.mem, (unsigned long long)pe.size, nparts, pe.pbytes / 1048576.0, (unsigned long)a, (unsigned long)(e - a), why, (mono_ns() - t0) / 1e6);
        else if (whole && first) VLOG("memory pool %#lx+%#llx placed when the GPU was given %#lx+%#lx (%s; %.1f ms)", (unsigned long)pe.mem, (unsigned long long)pe.size, (unsigned long)a, (unsigned long)(e - a), why, (mono_ns() - t0) / 1e6);
        else if (!whole && mine && (nparts <= 8 || !(nparts & 63)))
            VLOG("memory pool %#lx+%#llx: part %u, %#llx+%#llx (%.0f MiB), placed when the GPU was given %#lx+%#lx (%s; %.1f ms; %.0f MiB of the pool placed)", (unsigned long)pe.mem, (unsigned long long)pe.size, nparts,
                 (unsigned long long)plo, (unsigned long long)(phi - plo), mine / 1048576.0, (unsigned long)a, (unsigned long)(e - a), why, (mono_ns() - t0) / 1e6, (pe.pbytes + mine) / 1048576.0);
        if (span && joinq && (nspan <= 4 || !(nspan & 63))) VLOG("memory pool %#lx+%#llx (placed by parts): the GPU is given %#lx+%#lx (%s) across two of its parts: they are joined into one at the replay's next submission (%u so far)",
                                                               (unsigned long)pe.mem, (unsigned long long)pe.size, (unsigned long)a, (unsigned long)(e - a), why, nspan);
        else if (span && !joinq) { static _Atomic int nr; if (atomic_fetch_add(&nr, 1) < 8) VRED("memory pool %#lx+%#llx (placed by parts): the GPU is given %#lx+%#lx (%s) across two of its parts, which are not joined (%s): lookups over the whole range fail (draws that need it in one piece are skipped)",
                                     (unsigned long)pe.mem, (unsigned long long)pe.size, (unsigned long)a, (unsigned long)(e - a), why, join_cap() ? "more than 32 joins waiting" : "DM_VK_PLACE_JOIN_MB=0"); }
        if (lg) placed_line(tot);
    }
}
// 3DECKER-NX: DM_VK_MALI_JOIN (live; default the profile's mali_copy_join, the games whose reports show the fault): 1 = the copy mode joins a pool's parts (join_shadow), 0 = it joins nothing, as before
static int join_shadow_on(void) { return VKA_ENV("DM_VK_MALI_JOIN", DM_GAME_MALI_COPY_JOIN) != 0; }
// 3DECKER-NX begin: the replay thread found [a, a + n), which the GPU is given, in more than one segment (vka_draw.c short_fix): its parts are asked to be joined again, after a
// growing wait (vka_short.h), when it lies in one pool. An ask made earlier may have been refused for memory, or dropped, and pool_need's record of the asks with nothing left to
// place kept this thread from asking again. A range across the pools of the game is left as it is: joining neighbours would make one segment of pools that come and go
// on their own. 1 = in one pool
int vka_mem_short(uint64_t a, uint64_t n, const char *why) {
    static vksr_ask tab[VKSR_ASKS];
    int due, found = 0; int rj = 0, np = 0; if (!n || n > VKSR_JOIN_MAX) return 0;
    vksr_ask *k = vksr_at(tab, a, n, mono_ns(), &due); if (!k) return 0;
    if (!due) return k->in;
    int q = 0, joins = (!V.mali_staging || join_shadow_on()) && VKA_ENV("DM_VK_SHORT_RANGE", 1) != 3;   // (the copy mode without joins: an ask would only wait the queue idle to be refused)
    pthread_mutex_lock(&g_pmu);
    for (int i = 0; i < g_npool && !found; i++) if (g_pool[i].mem <= a && a + n <= g_pool[i].mem + g_pool[i].size) {
        found = 1; if (!joins) break;
        if (g_pool[i].lazy == 1 && parts_placed(&g_pool[i], (uintptr_t)a, (uintptr_t)(a + n))) q = join_queue(g_pool[i].id, (uintptr_t)a, (uintptr_t)(a + n), why);
        else if (g_pool[i].lazy == 1) np = 1;   // (a part of it not placed yet)
        else if (!g_pool[i].lazy) rj = 1;       // (placed whole after parts, which drops the joins its asks queued)
    }
    pthread_mutex_unlock(&g_pmu);
    k->in = found;
    if (rj) rjoin_queue((uintptr_t)a, (uintptr_t)(a + n), why);
    if (np) vka_pool_need_nowait((const void *)(uintptr_t)a, n, why);
    if (q) { static _Atomic int nl; if (atomic_fetch_add(&nl, 1) < 8) VLOG("%#llx+%#llx (%s) lies across parts of its memory pool when it is used: they are asked to be joined (ask %d)", (unsigned long long)a, (unsigned long long)n, why, k->tries); }
    return found;
}
// 3DECKER-NX end
// PEANUTS: 1 = a pool the game has not finalized overlaps [lo, hi) (the first found into *mem, *size); takes g_pmu
static int pool_over(uintptr_t lo, uintptr_t hi, uintptr_t *mem, uint64_t *size) {
    int live = 0;
    pthread_mutex_lock(&g_pmu);
    for (int j = 0; j < g_npool && !live; j++) if (g_pool[j].mem < hi && lo < g_pool[j].mem + g_pool[j].size) { live = 1; if (mem) *mem = g_pool[j].mem; if (size) *size = g_pool[j].size; }
    pthread_mutex_unlock(&g_pmu);
    return live;
}
static void lazy_release_note(uintptr_t lo, uintptr_t hi) {
    pthread_mutex_lock(&g_pmu);   // pools not placed yet over the range: their storage leaves the guest too
    for (int i = 0; i < g_npool; i++) if (g_pool[i].lazy && g_pool[i].mem < hi && lo < g_pool[i].mem + g_pool[i].size) {
        static _Atomic int nred; if (atomic_fetch_add(&nred, 1) < 8) VRED("guest memory %#lx+%#lx is given back under live pool memory %#lx+%#llx (not placed): its textures read zeros there", (unsigned long)lo, (unsigned long)(hi - lo), (unsigned long)g_pool[i].mem, (unsigned long long)g_pool[i].size);
    }
    pthread_mutex_unlock(&g_pmu);
}
// Asynchronous give-back (DM_VK_GIVEBACK_ASYNC=1, or game.tsv pool_giveback async): a finalized pool's segments are detached from the table on the game's thread as before
// (so no lookup finds them and a placement over their range waits in pend_wait), and the give-back itself (unplace: the wait for the GPU, the copy of the bytes into anonymous
// pages, the free) runs on one worker thread, in order. DRAGON BALL FighterZ (Unreal Engine 4.19) finalizes an 8 MiB pool every few seconds in battle; given back on its
// render thread that cost 8-19 ms and a dropped frame each time. The game may touch the range meanwhile: reads and writes reach the placed memory until unplace turns the
// range read-only (writers then wait in the fault hook until the swap ends), and the copy is made after that, so no write is lost. A release of guest memory over a range
// still being given back (vka_mem_release) waits for it first, since the host maps fresh pages there next
typedef struct gb_job { struct gb_job *next; segvec v; uintptr_t lo, hi; } gb_job;
static gb_job *g_gb_head, *g_gb_tail; static pthread_mutex_t g_gbmu = PTHREAD_MUTEX_INITIALIZER; static pthread_cond_t g_gbcv = PTHREAD_COND_INITIALIZER;
// 3DECKER-NX: what waits for the worker has a limit (vka_pend.h vkgq_*, under g_gbmu). Until its job runs a pool still holds its GPU memory, and Mortal Kombat 11 makes and finalizes some
// 13,700 pools of 2 MiB while it starts (27 GB in all), faster than one thread gives them back: past the limit the thread that finalizes the pool gives it back itself, as without the worker. Only where the
// option turned the worker on: a game whose profile asks for it (pool_giveback async) has no limit, as before
static uint64_t g_gb_bytes;
static int giveback_async(void) {
    static int v = -1;
    if (v < 0) { v = VKA_ENV("DM_VK_GIVEBACK_ASYNC", DM_GAME_POOL_GIVEBACK_ASYNC) != 0; if (v) VLOG("pool give-backs on a worker thread (DM_VK_GIVEBACK_ASYNC=1, or this game's default)"); }
    return v;
}
static void *gb_worker(void *arg) {
    (void)arg;
    for (;;) {
        pthread_mutex_lock(&g_gbmu);
        while (!g_gb_head) pthread_cond_wait(&g_gbcv, &g_gbmu);
        gb_job *j = g_gb_head; g_gb_head = j->next; if (!g_gb_head) g_gb_tail = NULL;
        pthread_mutex_unlock(&g_gbmu);
        unplace_all(&j->v);
        fb_gone(j->lo, j->hi, 1);
        pend_done(j->lo, j->hi);   // (the job's own entry, made at mtl_pool_del: a release of the range waits until here)
        pthread_mutex_lock(&g_gbmu); vkgq_end(&g_gb_bytes, j->hi - j->lo); pthread_mutex_unlock(&g_gbmu);   // 3DECKER-NX
        free(j);
    }
    return NULL;
}
static int g_gb_ok;
static void gb_start(void) {
    pthread_t t; pthread_attr_t a; pthread_attr_init(&a); pthread_attr_setdetachstate(&a, PTHREAD_CREATE_DETACHED);
    int r = pthread_create(&t, &a, gb_worker, NULL); pthread_attr_destroy(&a); g_gb_ok = !r;
    if (g_gb_ok) pthread_setname_np(t, "dm-giveback"); else VRED("pool give-backs: no worker thread (error %d): given back on the game's thread", r);
}
static int giveback_queue(segvec *v, uintptr_t lo, uintptr_t hi) {   // 1 = queued for the worker (v taken), 0 = give it back here (3DECKER-NX: also when too much waits)
    static pthread_once_t once = PTHREAD_ONCE_INIT;
    pthread_once(&once, gb_start);
    if (!g_gb_ok) return 0;
    gb_job *j = malloc(sizeof *j); if (!j) return 0;
    pthread_mutex_lock(&g_gbmu);
    if (!vkgq_take(&g_gb_bytes, hi - lo, DM_GAME_POOL_GIVEBACK_ASYNC ? 0 : VKGQ_MAX)) {   // 3DECKER-NX: the worker is behind: v stays the caller's. No limit for a profile that asks for the worker
        pthread_mutex_unlock(&g_gbmu); free(j);
        static _Atomic int nl; if (!atomic_fetch_add(&nl, 1)) VLOG("pool give-backs: %d MiB wait for the worker thread: the next ones are given back on the game's thread until it catches up", (int)(VKGQ_MAX >> 20));
        return 0;
    }
    *j = (gb_job){NULL, *v, lo, hi}; *v = (segvec){0};
    if (g_gb_tail) g_gb_tail->next = j; else g_gb_head = j;
    g_gb_tail = j;
    pthread_cond_signal(&g_gbcv); pthread_mutex_unlock(&g_gbmu);
    return 1;
}
void mtl_pool_del(const void *mem) {
    pool_ent e = {0};
    pthread_mutex_lock(&g_pmu);
    for (int i = 0; i < g_npool; i++) if (g_pool[i].mem == (uintptr_t)mem) {
        if (g_pool[i].lazy == 2) { pthread_cond_wait(&g_lzcv, &g_pmu); i = -1; continue; }   // being placed (mtl_pool_need): its segments are given back below once it is
        e = g_pool[i]; g_pool[i] = g_pool[--g_npool];
        if (e.lazy == 1) { atomic_fetch_sub(&g_nlazy, 1); g_lazy_bytes -= e.size - (e.pbytes < e.size ? e.pbytes : e.size); }   // (a pool placed by parts: its parts are in segs)
        break;
    }
    pthread_mutex_unlock(&g_pmu);
    if (e.cpu_no_access) atomic_fetch_sub_explicit(&g_cna_pools, 1, memory_order_relaxed);
    free(e.gmap);
    if (V.mali_staging && e.size) {
        vka_tex_gw_drop_pool_range((uint64_t)(uintptr_t)mem, e.size);
        /* Only clear GPU authority when a physical pool (placed directly at mem) is destroyed;
         * unmapping a virtual pool alias must not discard authority still needed by other live aliases. */
        if (e.segs.n > 0 || vka_addr((uintptr_t)mem, 1, NULL, NULL, NULL))
            vka_mali_auth_clear_range((uint64_t)(uintptr_t)mem, e.size);
    }
    if (!e.segs.n) {
        free(e.segs.lo);
        if (atomic_load(&g_fbw_n)) { pthread_mutex_lock(&g_pl); fb_unwait((uintptr_t)mem, (uintptr_t)mem + e.size); pthread_mutex_unlock(&g_pl); }   // 3DECKER-NX
        fb_gone((uintptr_t)mem, (uintptr_t)mem + e.size, 1); return;
    }
    segvec v = {0}; uint64_t t0 = mono_ns();
    // Asynchronous: the pool's whole range becomes pending too, in the same step as its segments (under g_pl), and stays so until the worker is done with the job,
    // its file-backed pieces included (fb_gone runs after the segments' own entries end)
    pthread_mutex_lock(&g_pl);
    fb_unwait((uintptr_t)mem, (uintptr_t)mem + e.size);   // 3DECKER-NX: here and not on the worker: a new pool may wait at this address by then
    pthread_rwlock_wrlock(&g_rw); uncover(&e.segs, &v);
    int job = v.n && giveback_async() && pend_add((uintptr_t)mem, (uintptr_t)mem + e.size);   // (no memory to note the range: given back here)
    pthread_rwlock_unlock(&g_rw); pthread_mutex_unlock(&g_pl);
    if (job && giveback_queue(&v, (uintptr_t)mem, (uintptr_t)mem + e.size)) { atomic_fetch_add(&g_give_ns, mono_ns() - t0); return; }   // (fb_gone and the entry's end on the worker)
    unplace_all(&v);
    atomic_fetch_add(&g_give_ns, mono_ns() - t0);
    fb_gone((uintptr_t)mem, (uintptr_t)mem + e.size, 1);
    if (job) pend_done((uintptr_t)mem, (uintptr_t)mem + e.size);   // (no worker: given back here)
}
// Joining parts (see above). Segments k0..k1 (end to end, held by this pool alone: l) into one: a new allocation of the guest type mapped placed over their range with
// their bytes. Caller holds g_pl, on the replay thread at a submission's start with the queue idle (vka_mem_join_due). 1 = joined, 0 = not (the parts as they were)
static void join_finish(seg_t *sp, seg_t *old, int cnt, seglist *l);
// 3DECKER-NX begin: joining parts in the copy mode (DM_VK_MALI_STAGING): one buffer over the parts with the parts' bytes. The guest's pages are its own there and stay as they are;
// what moves is the GPU's copy, which can hold bytes the guest does not have yet (g_gpu_auth), so it is read from the old buffers and not from the guest. The tables of what
// is current (g_mali_ivs, g_gpu_auth) go by address and stay true. The table's write lock is held from the first byte read to the new segment in the table, so no CPU copy
// into an old buffer is lost. Only parts in cached memory (reading back the other kind is far too slow), without a range given back inside. Before this the copy mode joined nothing: a
// draw whose indices lay across two parts was skipped for good, and a storage buffer or vertex stream there was cut (Pirate Warriors 4 #3629, Three Houses #3335, Kirby #1271).
// Only for the games that ask for it (join_shadow_on): no Mali phone here to see what a join costs in the others
static int join_shadow(int k0, int k1, seglist *l) {
    if (!join_shadow_on()) return 0;
    uintptr_t lo = g_sg[k0].lo, hi = g_sg[k1].hi; size_t n = hi - lo; int cnt = k1 - k0 + 1;
    for (int k = k0; k <= k1; k++) if (!g_sg[k].mali_mapped || g_sg[k].ahb || g_sg[k].fd_alias) return 0;
    if (!VKA_ENV("DM_VK_MALI_HOST_CACHED", V.mali_policy >= 2 ? 1 : 0)) return 0;
    seg_t s = {lo, hi, .refs = 1}; VkMemoryRequirements mr; void *p = NULL; uint32_t mt = UINT32_MAX;
    if (!(s.buf = seg_buffer(n))) return 0;
    vk.vkGetBufferMemoryRequirements(V.dev, s.buf, &mr);
    for (uint32_t i = 0; i < V.memp.memoryTypeCount && mt == UINT32_MAX; i++)
        if (mr.memoryTypeBits >> i & 1 && (V.memp.memoryTypes[i].propertyFlags & VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT) && (V.memp.memoryTypes[i].propertyFlags & VK_MEMORY_PROPERTY_HOST_CACHED_BIT)) mt = i;   // (as place)
    VkMemoryAllocateFlagsInfo af = {VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_FLAGS_INFO, .flags = VK_MEMORY_ALLOCATE_DEVICE_ADDRESS_BIT};
    VkMemoryAllocateInfo ai = {VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO, .pNext = V.bda ? &af : NULL, .allocationSize = mr.size, .memoryTypeIndex = mt};
    seg_t *old = malloc((size_t)cnt * sizeof *old);
    if (!old || mt == UINT32_MAX || vk.vkAllocateMemory(V.dev, &ai, NULL, &s.mem)) {
        VRED("joining pool memory %#lx+%#zx (copy mode): no allocation for it (%.2f GiB placed): its %d parts stay apart", (unsigned long)lo, n, g_placed_bytes / 1073741824.0, cnt);
        vk.vkDestroyBuffer(V.dev, s.buf, NULL); free(old); return 0;
    }
    vk.vkBindBufferMemory(V.dev, s.buf, s.mem, 0);
    if (vk.vkMapMemory(V.dev, s.mem, 0, VK_WHOLE_SIZE, 0, &p) || !p) { vk.vkDestroyBuffer(V.dev, s.buf, NULL); vk.vkFreeMemory(V.dev, s.mem, NULL); free(old); return 0; }
    s.mali_cached = !(V.memp.memoryTypes[mt].propertyFlags & VK_MEMORY_PROPERTY_HOST_COHERENT_BIT); s.mem_size = mr.size; s.mali_mapped = p;
    if (V.bda) { VkBufferDeviceAddressInfo bai = {VK_STRUCTURE_TYPE_BUFFER_DEVICE_ADDRESS_INFO, .buffer = s.buf}; s.bda = vk.vkGetBufferDeviceAddress(V.dev, &bai); }
    pthread_rwlock_wrlock(&g_rw);
    if (vkh_over(&g_hole, lo, hi)) { pthread_rwlock_unlock(&g_rw); vk.vkUnmapMemory(V.dev, s.mem); vk.vkDestroyBuffer(V.dev, s.buf, NULL); vk.vkFreeMemory(V.dev, s.mem, NULL); free(old); return 0; }
    memcpy(old, &g_sg[k0], (size_t)cnt * sizeof *old);
    for (int i = 0; i < cnt; i++) {
        size_t m = old[i].hi - old[i].lo;
        if (old[i].mali_cached && mali_inval_range(old[i].mem, 0, m, old[i].mem_size)) { pthread_rwlock_unlock(&g_rw); vk.vkUnmapMemory(V.dev, s.mem); vk.vkDestroyBuffer(V.dev, s.buf, NULL); vk.vkFreeMemory(V.dev, s.mem, NULL); free(old); return 0; }
        memcpy((uint8_t *)p + (old[i].lo - lo), old[i].mali_mapped, m);
    }
    if (s.mali_cached) mali_flush_range(s.mem, 0, n, s.mem_size);
    atomic_fetch_add(&g_sg_gen, 1); atomic_fetch_add(&vka_seg_gen, 1);
    memmove(&g_sg[k0], &g_sg[k1 + 1], (size_t)(g_nsg - k1 - 1) * sizeof *g_sg); g_nsg -= cnt;
    sg_insert(&s);
    pthread_rwlock_unlock(&g_rw);
    for (int i = 0; i < cnt; i++) {   // (the queue is idle; a copy another thread is recording may still name a part: freed with the submission that begins now, as unplace does)
        mali_gone *c = malloc(sizeof *c); if (c) { c->s = old[i]; c->freed_id = freed_note(&old[i], vka_fence_last()); vka_after(vka_fence_last() + 1, mali_seg_destroy, c); } else seg_free(&old[i], 1, 0); }
    join_finish(&s, old, cnt, l);
    return 1;
}
// 3DECKER-NX end
static int join(int k0, int k1, seglist *l) {
    if (V.mali_staging || g_sg[k0].mali_mapped) return join_shadow(k0, k1, l);   // 3DECKER-NX
    uintptr_t lo = g_sg[k0].lo, hi = g_sg[k1].hi; size_t n = hi - lo; int cnt = k1 - k0 + 1;
    seg_t s = {lo, hi, .refs = 1}; VkMemoryRequirements mr; VkResult r; void *p = NULL;
    if (!(s.buf = seg_buffer(n))) return 0;
    vk.vkGetBufferMemoryRequirements(V.dev, s.buf, &mr);
    VkMemoryAllocateFlagsInfo af = {VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_FLAGS_INFO, .flags = VK_MEMORY_ALLOCATE_DEVICE_ADDRESS_BIT};
    VkMemoryAllocateInfo ai = {VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO, .pNext = V.bda ? &af : NULL, .allocationSize = mr.size, .memoryTypeIndex = V.guest_type};
    if (V.guest_type == UINT32_MAX || !(mr.memoryTypeBits >> V.guest_type & 1) || (mr.size > n && !V.placed_range) || (r = vk.vkAllocateMemory(V.dev, &ai, NULL, &s.mem))) {
        VRED("joining pool memory %#lx+%#zx: no allocation for it (%.2f GiB placed): its %d parts stay apart", (unsigned long)lo, n, g_placed_bytes / 1073741824.0, cnt);
        vk.vkDestroyBuffer(V.dev, s.buf, NULL); return 0;
    }
    vk.vkBindBufferMemory(V.dev, s.buf, s.mem, 0);
    if (vk.vkMapMemory(V.dev, s.mem, 0, VK_WHOLE_SIZE, 0, &p) || !p) { VRED("joining pool memory %#lx+%#zx: vkMapMemory failed", (unsigned long)lo, n); vk.vkDestroyBuffer(V.dev, s.buf, NULL); vk.vkFreeMemory(V.dev, s.mem, NULL); return 0; }
    seg_t *old = malloc((size_t)cnt * sizeof *old); if (!old) { vk.vkUnmapMemory(V.dev, s.mem); vk.vkDestroyBuffer(V.dev, s.buf, NULL); vk.vkFreeMemory(V.dev, s.mem, NULL); return 0; }
    memcpy(old, &g_sg[k0], (size_t)cnt * sizeof *old);
    nvn_dirty_hold((const void *)lo, n);   // (as place: no protection of the tracker's in the range until the swap ends)
    prun pr[MAXRUN]; int npr = prot_runs(lo, hi, pr, MAXRUN);
    if (!prot_known(pr, &npr, lo, hi)) {   // every page is placed memory, so every run is mapped: runs not known are not copied blind (a page with no access would fault here)
        nvn_dirty_unhold(); free(old); vk.vkUnmapMemory(V.dev, s.mem); vk.vkDestroyBuffer(V.dev, s.buf, NULL); vk.vkFreeMemory(V.dev, s.mem, NULL);
        VRED("joining pool memory %#lx+%#zx: its protections could not be read: its %d parts stay apart", (unsigned long)lo, n, cnt); return 0;
    }
    // Out of the table first: a lookup meanwhile misses (and a CPU access waits in the swap's fault hook) rather than taking a buffer about to be freed
    pthread_rwlock_wrlock(&g_rw);
    atomic_fetch_add(&g_sg_gen, 1);
    memmove(&g_sg[k0], &g_sg[k1 + 1], (size_t)(g_nsg - k1 - 1) * sizeof *g_sg); g_nsg -= cnt;
    if (g_hole.n) { vkh_cut(&g_hole, lo, hi); atomic_store(&g_nhole, g_hole.n); }   // PEANUTS: ranges given back inside the parts end here: the new memory gets the CPU's bytes for the whole range, zeros from pages with no access
    pthread_rwlock_unlock(&g_rw);
    swap_begin(lo, hi);
    prot_readonly(pr, npr);   // writers wait in the fault hook from here
    for (int i = 0; i < npr; i++) if (!(pr[i].prot & PROT_READ)) sw_mprotect(pr[i].lo, pr[i].hi - pr[i].lo, PROT_READ);   // (a page with no access: its bytes are the GPU's too)
    memcpy(p, (const void *)lo, n);
    vk.vkUnmapMemory(V.dev, s.mem); unmap_note(p);
    // The old memory freed before the new is mapped over its range: the Adreno driver's vkFreeMemory takes the placed range down even after an unmap with
    // VK_MEMORY_UNMAP_RESERVE_BIT_EXT (unplace), so freed later it would take the new map down. The queue is idle: nothing on the GPU uses it
    atomic_fetch_add(&vka_seg_gen, 1);   // (views over the old buffers are made again, vka_tbuf.c)
    for (int i = 0; i < cnt; i++) { unmap_placed(old[i].mem); vk.vkDestroyBuffer(V.dev, old[i].buf, NULL); vk.vkFreeMemory(V.dev, old[i].mem, NULL); }
    sw_hole_check(lo, n, 1, "joining pool memory");
    int ok = 0;
    for (int t = 0; t < 2 && !ok; t++) {
        VkMemoryMapPlacedInfoEXT pi = {VK_STRUCTURE_TYPE_MEMORY_MAP_PLACED_INFO_EXT, .pPlacedAddress = (void *)lo};
        VkMemoryMapInfoKHR mi = {VK_STRUCTURE_TYPE_MEMORY_MAP_INFO_KHR, .pNext = &pi, .flags = VK_MEMORY_MAP_PLACED_BIT_EXT, .memory = s.mem, .offset = 0, .size = V.placed_range ? n : VK_WHOLE_SIZE};
        void *q = NULL;
        if (!(r = vk.vkMapMemory2KHR(V.dev, &mi, &q)) && q == (void *)lo) ok = 1;
        else if (!r) unmap_placed(s.mem);
    }
    // The parts are freed and the bytes are only in the new memory: without its map the CPU would lose them (as compact)
    if (!ok) die("joining pool memory %#lx+%#zx: the placed map failed (%d) after its parts were freed", (unsigned long)lo, n, r);
    prefault(lo, hi);   // before any protection splits it (see prefault)
    prot_apply(pr, npr);
    swap_end_ok(0);   // (the read-only pass over pages with no access is not in a snapshot: marked)
    swap_end();
    nvn_dirty_unhold();
    prefault_line();
    join_finish(&s, old, cnt, l);
    return 1;
}
// The table and the pools' lists after a join: the new segment in, every pool that referenced a part referencing it instead (caller holds g_pl; frees old)
static void join_finish(seg_t *sp, seg_t *old, int cnt, seglist *l) {
    seg_t s = *sp; uintptr_t lo = s.lo;
    if (V.bda) { VkBufferDeviceAddressInfo bai = {VK_STRUCTURE_TYPE_BUFFER_DEVICE_ADDRESS_INFO, .buffer = s.buf}; s.bda = vk.vkGetBufferDeviceAddress(V.dev, &bai); }
    pthread_mutex_lock(&g_pmu);
    int nrefs = 0;
    for (int p = 0; p < g_npool; p++) {
        seglist *sl = &g_pool[p].segs;
        int hit = 0, w = 0;
        for (int j = 0; j < sl->n; j++) {
            int gone = 0;
            for (int i = 0; i < cnt; i++) if (sl->lo[j] == old[i].lo) { gone = 1; hit = 1; break; }
            if (!gone) sl->lo[w++] = sl->lo[j];
        }
        sl->n = w;
        if (hit) { sl_add(sl, lo); nrefs++; }
    }
    pthread_mutex_unlock(&g_pmu);
    s.refs = nrefs > 0 ? nrefs : 1;
    pthread_rwlock_wrlock(&g_rw);
    { int at = sg_find(lo); if (at >= 0 && at < g_nsg && g_sg[at].lo == lo) g_sg[at].refs = s.refs; else sg_insert(&s); }   // 3DECKER-NX: join_shadow's is in the table already   // (the placed bytes are the same)
    pthread_rwlock_unlock(&g_rw);
    if (l) {
        int w = 0; for (int j = 0; j < l->n; j++) { int gone = 0; for (int i = 0; i < cnt; i++) if (l->lo[j] == old[i].lo) gone = 1; if (!gone) l->lo[w++] = l->lo[j]; }
        l->n = w;
        if (!sl_add(l, lo)) VRED_ONCE("joined pool memory %#lx+%#lx: not listed for the pool being placed: it stays placed after that pool is finalized", (unsigned long)lo, (unsigned long)(s.hi - lo));
    }
    free(old);
}
// Joining parts on a driver without placed maps (the exported alias, vka_fd_alias.h: the host maps the memory's fd at the guest address itself): one new exported
// allocation over the range, the bytes copied into its driver map, its fd mapped over the range (MAP_FIXED replaces the parts' own maps), then the parts freed (their
// driver maps live elsewhere, so freeing them takes nothing in the guest range down). The swap as in join. Before this, a range the GPU is given across two parts of a
// pool placed by parts stayed apart on such a driver: Kirby and the Forgotten Land on the Adreno 740's system driver skipped the draws of textures in its 1.4 GiB pool
// that lie across a 16 MiB part's end (missing background textures; `which are not joined (a part is an exported alias)`, 2026-11-13)
static int join_alias(int k0, int k1, seglist *l) {
    if (V.mali_staging) return 0;   // 3DECKER-NX: the copy mode joins its own copies (join_shadow), not its aliases
    uintptr_t lo = g_sg[k0].lo, hi = g_sg[k1].hi; size_t n = hi - lo; int cnt = k1 - k0 + 1;
    vka_fd_memory ex; VkResult r = vka_fd_create(&vk, V.pd, V.dev, &V.memp, n, V.bda, &ex);
    if (r) { VRED("joining pool memory %#lx+%#zx (exported alias): no allocation for it (%d; %.2f GiB placed): its %d parts stay apart", (unsigned long)lo, n, r, g_placed_bytes / 1073741824.0, cnt); return 0; }
    seg_t s = {lo, hi, .mem = ex.mem, .buf = ex.buf, .refs = 1, .fd_alias = 1};
    seg_t *old = malloc((size_t)cnt * sizeof *old); if (!old) { vka_fd_destroy(&vk, V.dev, &ex); return 0; }
    memcpy(old, &g_sg[k0], (size_t)cnt * sizeof *old);
    nvn_dirty_hold((const void *)lo, n);
    prun pr[MAXRUN]; int npr = prot_runs(lo, hi, pr, MAXRUN);
    if (!prot_known(pr, &npr, lo, hi)) {
        nvn_dirty_unhold(); free(old); vka_fd_destroy(&vk, V.dev, &ex);
        VRED("joining pool memory %#lx+%#zx (exported alias): its protections could not be read: its %d parts stay apart", (unsigned long)lo, n, cnt); return 0;
    }
    pthread_rwlock_wrlock(&g_rw);
    atomic_fetch_add(&g_sg_gen, 1);
    memmove(&g_sg[k0], &g_sg[k1 + 1], (size_t)(g_nsg - k1 - 1) * sizeof *g_sg); g_nsg -= cnt;
    pthread_rwlock_unlock(&g_rw);
    swap_begin(lo, hi);
    prot_readonly(pr, npr);   // writers wait in the fault hook from here
    for (int i = 0; i < npr; i++) if (!(pr[i].prot & PROT_READ)) sw_mprotect(pr[i].lo, pr[i].hi - pr[i].lo, PROT_READ);
    memcpy(ex.mapped, (const void *)lo, n);
    void *q = (void *)syscall(__NR_mmap, lo, n, PROT_READ | PROT_WRITE, MAP_SHARED | MAP_FIXED, ex.fd, 0);
    // A failed MAP_FIXED may have taken the parts' maps down already, and the bytes are in the new memory only: as join, the host stops rather than lose them
    if (q != (void *)lo) die("joining pool memory %#lx+%#zx (exported alias): the map of the new memory over the range failed (errno %d)", (unsigned long)lo, n, errno);
    close(ex.fd);
    for (int i = 0; i < cnt; i++) seg_free(&old[i], 1, 0);   // (the queue is idle: vka_mem_join_due)
    prefault(lo, hi);
    prot_apply(pr, npr);
    swap_end_ok(0);
    swap_end();
    nvn_dirty_unhold();
    prefault_line();
    join_finish(&s, old, cnt, l);
    return 1;
}
// Contiguous segments are joined only under memory-map pressure: the process's maps at the last count (maps_tick) at DM_VK_COALESCE_PCT (default 40, the share where
// the dirty tracker starts coarsening) of vm.max_map_count or more; 0 = always, as before. A join saves one map a segment and costs a copy of all its bytes on the
// replay thread with the queue idle: Kirby and the Forgotten Land places its 1.4 GiB pool in 16 MiB parts as the player walks, and joining them (up to 256 MiB, 32 a
// submission) held the frame 100-700 ms at the same two spots of the first path at 7 % of the limit (130,000-770,000 page faults on the replay thread, 2026-11-13).
// Ocarina of Time's thousands of small pools, which the joins are for, pass the share long before the 75 % budget. Not counted yet (the first count, DM_VK_MAPS=0): no joins
static int coalesce_pressure(void) {
    int pct = VKA_ENV("DM_VK_COALESCE_PCT", 40); if (pct <= 0) return 1;
    int n = atomic_load(&g_maps_n), mx = atomic_load(&g_maps_max);
    return n > 0 && mx > 0 && (int64_t)n * 100 >= (int64_t)mx * pct;
}
static int contiguous_segs_due(void) {
    if (!coalesce_pressure()) return 0;
    pthread_rwlock_rdlock(&g_rw);
    int due = 0;
    for (int i = 0; i < g_nsg - 1; i++) {
        if (g_sg[i].hi == g_sg[i + 1].lo && !g_sg[i].fd_alias && !g_sg[i + 1].fd_alias && !g_sg[i].mali_mapped && !g_sg[i + 1].mali_mapped) { due = 1; break; }
    }
    pthread_rwlock_unlock(&g_rw);
    return due;
}
// The time vka_mem_join_due waited for the queue (the upload batch's flush and vka_queue_idle; cumulative ns, the replay thread's): the pace cost line puts it apart
// from the joins' scan and work (vka_exec_begin_parts times the whole call)
static uint64_t g_join_idle_ns;
void vka_mem_join_stats(uint64_t *idle_ns) { *idle_ns = g_join_idle_ns; }
// At the start of a submission (vka_rp_sub_begin, the replay thread; nothing recorded is held back there): the joins the asks queued (Joining parts). The queue is
// waited idle once for all of them. A pool being placed (lazy 2) keeps its joins for the next submission; one finalized or placed whole since drops them
void vka_mem_join_due(void) {
    int has_join = atomic_load_explicit(&g_join_n, memory_order_relaxed);
    int has_rjoin = atomic_load_explicit(&g_rjoin_n, memory_order_relaxed);   // PEANUTS: targeted cross-pool virtual-pool joins
    int has_contig = contiguous_segs_due();
    if (!has_join && !has_rjoin && !has_contig) return;   // PEANUTS
    if (has_join) {
        pthread_mutex_lock(&g_pmu);
        int any = 0;
        for (int j = 0; j < g_njoin && !any; j++) for (int i = 0; i < g_npool; i++) if (g_pool[i].id == g_join[j].id && g_pool[i].lazy == 1) { any = 1; break; }
        if (!any) {   // all for pools gone, placed whole, or being placed: drop the first two kinds
            int w = 0; for (int j = 0; j < g_njoin; j++) { int keep = 0; for (int i = 0; i < g_npool; i++) if (g_pool[i].id == g_join[j].id && g_pool[i].lazy == 2) keep = 1; if (keep) g_join[w++] = g_join[j]; }
            g_njoin = w; atomic_store(&g_join_n, w);
            pthread_mutex_unlock(&g_pmu);
            if (!has_rjoin && !has_contig) return;   // PEANUTS
        } else {
            pthread_mutex_unlock(&g_pmu);
        }
    }
    uint64_t t0 = mono_ns();
    vka_up_flush();   // an open upload batch to the queue: it may name a part's buffer
    int idle = vka_queue_idle(); g_join_idle_ns += mono_ns() - t0;
    if (!idle) return;   // (a GPU hang, or not idle in the hang time: tried again at the next submission)
    uint64_t t1 = mono_ns();
    for (;;) {
        pthread_mutex_lock(&g_pmu);
        int r = -1, pi = -1;
        for (int j = 0; j < g_njoin && r < 0;) {
            int k = -1; for (int i = 0; i < g_npool; i++) if (g_pool[i].id == g_join[j].id) { k = i; break; }
            if (k < 0 || !g_pool[k].lazy) { g_join[j] = g_join[--g_njoin]; continue; }   // finalized, or placed whole since
            if (g_pool[k].lazy == 1) { r = j; pi = k; } else j++;
        }
        if (r < 0) { atomic_store(&g_join_n, g_njoin); pthread_mutex_unlock(&g_pmu); break; }
        typeof(g_join[0]) q = g_join[r]; g_join[r] = g_join[--g_njoin]; atomic_store(&g_join_n, g_njoin);
        pool_ent pe = g_pool[pi]; g_pool[pi].lazy = 2;   // (as a placement: mtl_pool_need and mtl_pool_del wait for it)
        pthread_mutex_unlock(&g_pmu);
        seglist l = pe.segs; uintptr_t jlo = 0, jhi = 0; int k0 = 0, k1 = 0, c, done = 0, shared = 0, across = 0, alias = 0; uint64_t tj = mono_ns();
        join_mem_t jm; uint64_t cap = join_cap_m(&jm);   // read once: the decision and the [RED] reason below are the same reading
        pthread_mutex_lock(&g_pl);
        _Static_assert(sizeof(uintptr_t) == 8 && offsetof(seg_t, lo) == 0 && offsetof(seg_t, hi) == 8, "vkp_join reads a segment's bounds as two uint64_t");
        c = vkp_join(g_sg, sizeof *g_sg, g_nsg, q.a, q.e, &k0, &k1);
        if (c > 1) {
            jlo = g_sg[k0].lo; jhi = g_sg[k1].hi;
            int nalias = 0; for (int k = k0; k <= k1; k++) { nalias += g_sg[k].fd_alias; if (g_sg[k].refs != 1 || !sl_has(&l, g_sg[k].lo)) shared = 1; }
            alias = nalias && nalias != c;   // (placed and exported-alias parts mixed: not joined)
            int fits = jhi - jlo <= cap && (!V.max_alloc || jhi - jlo <= V.max_alloc);
            if (fits && join_measured() && jhi - jlo > ((uint64_t)VKP_JOIN_MIN_MB << 20)) {   // a join the old fixed 256 MiB refused ([RED] … which are not joined)
                static _Atomic int nbig; if (atomic_fetch_add(&nbig, 1) < 8) VLOG("memory pool %#lx+%#llx: a join of %llu MiB, past the old 256 MiB cap, taken: %llu MiB available, the texture cache's reserve %llu MiB",
                                                                                  (unsigned long)pe.mem, (unsigned long long)pe.size, (unsigned long long)((jhi - jlo) >> 20),
                                                                                  (unsigned long long)(jm.avail >> 20), (unsigned long long)(jm.reserve >> 20)); }
            // A part shared with another pool is joined as the contiguous joins do (join with no list: every pool that references the parts takes the new segment),
            // since the range is one the GPU is given now. These were left to the contiguous joins at each submission's start, which ran whatever the memory-map count
            // and are now kept for map pressure (DM_VK_COALESCE_PCT): without this, Kirby and the Forgotten Land's textures in a shader-code pool that lie across a
            // part shared with another pool were skipped (missing textures, `which are not joined (a part is shared with another pool)`, 2026-11-13)
            if (!alias && fits) { seglist *lp = shared ? NULL : &l; done = nalias ? join_alias(k0, k1, lp) : join(k0, k1, lp); across = done && shared; }
        }
        pthread_mutex_unlock(&g_pl);
        pthread_mutex_lock(&g_pmu);
        for (int i = 0; i < g_npool; i++) if (g_pool[i].id == pe.id) { if (!across) g_pool[i].segs = l; g_pool[i].lazy = 1; break; }   // (a join across pools updated every pool's list itself)
        pthread_cond_broadcast(&g_lzcv);
        pthread_mutex_unlock(&g_pmu);
        static uint64_t nj; static _Atomic int nred;
        if (done) { if (++nj <= 16 || !(nj & 63)) VLOG("memory pool %#lx+%#llx: %d parts joined into one%s, %#lx+%#lx, for %#lx+%#lx (%s; queue idle %.1f ms, join %.1f ms; %llu joins)", (unsigned long)pe.mem, (unsigned long long)pe.size, c,
                                                      across ? " with the other pools that share them" : "", (unsigned long)jlo, (unsigned long)(jhi - jlo), (unsigned long)q.a, (unsigned long)(q.e - q.a), q.why, (t1 - t0) / 1e6, (mono_ns() - tj) / 1e6, (unsigned long long)nj); }
        else if (c > 1 && atomic_fetch_add(&nred, 1) < 8)
            VRED("memory pool %#lx+%#llx: %#lx+%#lx (%s) lies across %d of its parts, %#lx+%#lx, which are not joined (%s): lookups over the whole range fail (draws that need it in one piece are skipped)",
                 (unsigned long)pe.mem, (unsigned long long)pe.size, (unsigned long)q.a, (unsigned long)(q.e - q.a), q.why, c, (unsigned long)jlo, (unsigned long)(jhi - jlo),
                 alias ? "placed and exported-alias parts mixed" : jhi - jlo > cap ? join_cap_why(&jm) : (V.max_alloc && jhi - jlo > V.max_alloc) ? "more than one allocation can be" : "the join failed");
    }
    // PEANUTS begin: process targeted cross-pool joins queued for virtual-pool buffers (placed or exported-alias; record refusals by segment gen)
    if (has_rjoin) {
        for (;;) {
            pthread_mutex_lock(&g_pmu);
            if (!g_nrjoin) { atomic_store(&g_rjoin_n, 0); pthread_mutex_unlock(&g_pmu); break; }
            typeof(g_rjoin[0]) rq = g_rjoin[--g_nrjoin]; atomic_store(&g_rjoin_n, g_nrjoin);
            pthread_mutex_unlock(&g_pmu);
            pthread_mutex_lock(&g_pl);
            int k0 = 0, k1 = 0, done = 0, cnt = 0;
            uintptr_t clo = 0, chi = 0;
            join_mem_t jm; uint64_t cap = join_cap_m(&jm);
            int plan = vkp_rjoin_plan(g_sg, sizeof *g_sg, offsetof(seg_t, fd_alias), g_nsg, rq.a, rq.e, cap, V.max_alloc, &k0, &k1);
            if (plan > 0) {
                cnt = k1 - k0 + 1; clo = g_sg[k0].lo; chi = g_sg[k1].hi;
                done = plan == 2 ? join_alias(k0, k1, NULL) : join(k0, k1, NULL);
            }
            uint64_t gen = atomic_load_explicit(&g_sg_gen, memory_order_acquire);
            pthread_mutex_unlock(&g_pl);
            if (done) {
                static uint64_t n_rjoin;
                if (++n_rjoin <= 16 || !(n_rjoin & 63))
                    VLOG("virtual pool range join: %d segments joined into %#lx+%#lx for %#lx+%#lx (%s; total: %llu)",
                         cnt, (unsigned long)clo, (unsigned long)(chi - clo), (unsigned long)rq.a, (unsigned long)(rq.e - rq.a), rq.why, (unsigned long long)n_rjoin);
            } else if (plan != 0) {
                pthread_mutex_lock(&g_pmu);
                vkp_rjoin_neg_put(g_rjoin_neg, NRJOIN_NEG, &g_rjoin_neg_w, gen, rq.a, rq.e);
                pthread_mutex_unlock(&g_pmu);
                static _Atomic int nred;
                if (atomic_fetch_add(&nred, 1) < 8)
                    VRED("virtual pool range %#lx+%#lx (%s): cross-pool join refused (%s)",
                         (unsigned long)rq.a, (unsigned long)(rq.e - rq.a), rq.why, rjoin_reason(plan, &jm));
            }
        }
    }
    // PEANUTS end
    if (contiguous_segs_due()) {
        pthread_mutex_lock(&g_pl);
        for (int it = 0; it < 32 && g_nsg > 1; it++) {
            int k0 = -1, k1 = -1;
            for (int i = 0; i < g_nsg - 1; i++) {
                if (g_sg[i].hi == g_sg[i + 1].lo && !g_sg[i].fd_alias && !g_sg[i + 1].fd_alias) {
                    k0 = i; k1 = i + 1;
                    while (k1 + 1 < g_nsg && g_sg[k1].hi == g_sg[k1 + 1].lo && !g_sg[k1 + 1].fd_alias
                           && (g_sg[k1 + 1].hi - g_sg[k0].lo) <= join_cap()
                           && (!V.max_alloc || (g_sg[k1 + 1].hi - g_sg[k0].lo) <= V.max_alloc)
                           && (k1 + 1 - k0 < 32)) {
                        k1++;
                    }
                    break;
                }
            }
            if (k0 < 0) break;
            uintptr_t clo = g_sg[k0].lo, chi = g_sg[k1].hi; int ccnt = k1 - k0 + 1;
            if (!join(k0, k1, NULL)) break;
            static uint64_t n_cjoin;
            if (++n_cjoin <= 16 || !(n_cjoin & 63))
                VLOG("placed memory coalesced: %d contiguous segments joined into one %#lx+%#lx (total: %llu)", ccnt, (unsigned long)clo, (unsigned long)(chi - clo), (unsigned long long)n_cjoin);
        }
        pthread_mutex_unlock(&g_pl);
    }
}
// The live memory pools (the frame capture's regions, vka_capture.c): at most max of them, the count returned
int vka_pools(uint64_t *lo, uint64_t *size, int max) {
    pthread_mutex_lock(&g_pmu);
    int n = g_npool; for (int i = 0; i < n && i < max; i++) { lo[i] = g_pool[i].mem; size[i] = g_pool[i].size; }
    pthread_mutex_unlock(&g_pmu);
    return n;
}
int vka_pool_bda(uint64_t addr, VkDeviceAddress *bda) { VkDeviceAddress b = 0; if (!vka_addr(addr, 1, NULL, NULL, &b) || !b) return 0; *bda = b; return 1; }
void mtl_alias_drop_pool(const void *pool) { vka_tex_drop_pool(pool); }
int mtl_addr(uint64_t addr, uint64_t len, void **buf, uint64_t *off) {
    VkBuffer b; VkDeviceSize o;
    if (!vka_addr(addr, len, &b, &o, NULL)) { if (off) *off = 0; return 0; }
    if (buf) *buf = (void *)b; if (off) *off = o; return 1;
}
uint64_t vka_mem_placed_nolock(void) { return g_placed_bytes; }
uint64_t vka_mem_placed_bytes(uint64_t *peak) { pthread_rwlock_rdlock(&g_rw); uint64_t n = g_placed_bytes; if (peak) *peak = g_placed_peak; pthread_rwlock_unlock(&g_rw); return n; }

// ---------- The process's memory maps ----------
// Linux lets a process have vm.max_map_count mappings (65,530); past it every mmap, mprotect or munmap that needs one more fails with ENOMEM, in any thread: the alias
// region's MapPhysicalMemory (hle_svc.c: FATAL SVC 0x2c mprotect … errno=12), scudo, the garbage collector. The dirty-page tracker's write protections split placed
// memory, and the GPU driver's mappings (kgsl) never merge again: each split stays until the segment goes. Blocks (nvn_dirty.c, DM_DIRTY_BLOCK_KB) bound the splits
// to a placed pool's bytes / 64 KiB, which is still more than the limit for a game with gigabytes of placed texture pools that it writes over a long session (Mario Kart
// World: 34-36k maps at its title, the limit after about seven minutes of racing). So a thread reads the count every 5 seconds, with the pieces of
// each placed segment (vka_mapbudget.h vkmb_line), and
// - makes the tracker coarser as the count climbs (vkmb_block: blocks from 40 % of the limit, 4 times larger at 50, 60 and 70 %): new splits land on fewer boundaries;
// - past DM_VK_MAPS_BUDGET percent (75) makes the CPU map of the segments with the most pieces again in one piece (compact), down to 55 %. That is a swap like a
//   placement's: the tracker is held over the segment (its protected pages released and stamped: their textures upload again), the CPU map is taken down and the
//   same memory mapped placed again at the same address, faulted in before any protection splits it (see prefault), the range's other protections put back. The
//   memory, its buffer and its GPU address stay: the GPU does not see it. Threads that touch the range meanwhile wait in the swap's fault hook. At most every 20 s
//   and 8 segments a round. DM_VK_MAPS=2 turns it off (counts only); DM_VK_MAPS=0 the whole thread.
// Open: between the unmap and the placed map (microseconds) a system call that reads or writes the range (not through the host's pre-write hook) fails with EFAULT
// instead of waiting, as during a give-back (unplace)
typedef struct { long total, guest, placed, out_kgsl; } mscan;
static uint64_t *g_ms_lo, *g_ms_hi; static int *g_ms_pc, *g_ms_fa, g_ms_cap;   // the segments as the scan saw them, their pieces, exported alias or not (the maps thread's own)
static vkmb_hist g_ms_hist;   // the maps outside the guest block by (name, permissions, size), when DM_VK_MAPS_HIST is on (the maps thread's own)
static int maps_scan(mscan *o, int nseg, uintptr_t glo, uintptr_t ghi, vkmb_hist *hist) {
    memset(o, 0, sizeof *o); if (nseg) memset(g_ms_pc, 0, (size_t)nseg * sizeof *g_ms_pc);
    if (hist) vkmb_hist_reset(hist);
    int fd = open("/proc/self/maps", O_RDONLY | O_CLOEXEC); if (fd < 0) return 0;
    static char b[131072]; size_t have = 0; ssize_t k = 0;
    for (;;) {
        if (have == sizeof b) { k = -1; break; }   // a line longer than the buffer: not the maps' text
        if ((k = read(fd, b + have, sizeof b - have)) <= 0) break;
        have += (size_t)k; size_t s = 0;
        for (size_t i = 0; i < have; i++) if (b[i] == '\n') {
            uint64_t a; int kg;
            if (vkmb_line(b + s, i - s, &a, &kg)) {
                o->total++;
                if (a >= glo && a < ghi) { o->guest++; int g = vkmb_seg(g_ms_lo, g_ms_hi, nseg, a); if (g >= 0) { o->placed++; g_ms_pc[g]++; } }
                else { o->out_kgsl += kg; if (hist) vkmb_hist_add(hist, b + s, i - s); }
            }
            s = i + 1;
        }
        memmove(b, b + s, have - s); have -= s;
    }
    close(fd);
    return k == 0;
}
// One segment's CPU map made again in one piece (see above). Caller holds g_pl. 1 = done, 0 = the segment is no longer there as the scan saw it
// PEANUTS: it also ends the ranges given back inside the segment ("Ranges given back inside placed memory"): the map taken down and made again puts the Vulkan memory
// back under them, so the bytes the CPU has there (the host's pages: what the game wrote since it mapped them again, nothing where they are still given back) are
// kept aside first and written into the memory after, zeros where the CPU had no access. 0 as well when the holes' protections could not be read or there is no memory for their bytes (the segment and its holes as they were)
static int compact(uintptr_t lo, uintptr_t hi) {
    int k = sg_find(lo); if (k < 0 || g_sg[k].lo != lo || g_sg[k].hi != hi) return 0;   // given back (or placed again) since the scan
    // An exported alias (vka_fd_alias.h) is the host's own mmap of the memory's fd, and the driver's map of it lives elsewhere: unmap_placed would take that map
    // down and a placed map is not what the alias is (on a driver without placed maps it lands elsewhere and the host stops). The maps thread never picks one
    if (g_sg[k].fd_alias || g_sg[k].mali_mapped || V.mali_staging) return 0;
    VkDeviceMemory mem = g_sg[k].mem; size_t n = hi - lo;
    nvn_dirty_hold((const void *)lo, n);   // (as place: no protection of the tracker's in the range until the swap ends)
    prun pr[MAXRUN]; int npr = prot_runs(lo, hi, pr, MAXRUN), exact = prot_known(pr, &npr, lo, hi);
    // PEANUTS begin: the holes, their protections and room for their bytes (hsave: the holes end to end, zero pages where nothing is copied)
    vkh_range *h = NULL; prun *hr = NULL; uint8_t *hsave = MAP_FAILED; size_t hbytes = 0; uint64_t ht0 = mono_ns();
    int nh = atomic_load(&g_nhole) ? holes_copy(lo, hi, &h) : 0, nhr = 0, hbad = 0;
    if (nh) {
        for (int i = 0; i < nh; i++) hbytes += h[i].hi - h[i].lo;
        if (nh > 0) hr = hole_runs(h, nh, lo, hi, 0, &nhr, &hbad);
        if (hr && !hbad) hsave = mmap(NULL, hbytes, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
        if (hsave == MAP_FAILED) { nvn_dirty_unhold(); free(h); free(hr); return 0; }
    }
    // PEANUTS end
    swap_begin(lo, hi);
    // PEANUTS begin: the holes read-only (a writer waits in the fault hook from here, as in place), then their readable bytes aside; a run lies in one hole
    for (int i = 0, j = 0; i < nhr; i++) {
        size_t off = 0; while (j < nh && hr[i].lo >= h[j].hi) j++;
        for (int q = 0; q < j; q++) off += h[q].hi - h[q].lo;
        if (hr[i].prot < 0 || j == nh) continue;
        if (hr[i].prot & PROT_WRITE) sw_mprotect(hr[i].lo, hr[i].hi - hr[i].lo, hr[i].prot & ~PROT_WRITE);
        if (hr[i].prot & PROT_READ) memcpy(hsave + off + (hr[i].lo - h[j].lo), (const void *)hr[i].lo, hr[i].hi - hr[i].lo);
    }
    // PEANUTS end
    unmap_placed(mem);   // (the bytes stay in the memory: nothing to copy, and a write before this is not lost)
    sw_hole_check(lo, n, 0, "compacting pool memory");
    int ok = 0; VkResult r = VK_SUCCESS;
    for (int t = 0; t < 2 && !ok; t++) {
        VkMemoryMapPlacedInfoEXT pi = {VK_STRUCTURE_TYPE_MEMORY_MAP_PLACED_INFO_EXT, .pPlacedAddress = (void *)lo};
        VkMemoryMapInfoKHR mi = {VK_STRUCTURE_TYPE_MEMORY_MAP_INFO_KHR, .pNext = &pi, .flags = VK_MEMORY_MAP_PLACED_BIT_EXT, .memory = mem, .offset = 0, .size = V.placed_range ? n : VK_WHOLE_SIZE};
        void *q = NULL;
        if (!(r = vk.vkMapMemory2KHR(V.dev, &mi, &q)) && q == (void *)lo) ok = 1;
        else if (!r) unmap_placed(mem);
    }
    // The memory was mapped at this address before; without its map the GPU and the CPU would see different bytes (the segment's lookups still name it)
    if (!ok) die("compacting pool memory %#lx+%#zx: the placed map at the same address failed (%d)", (unsigned long)lo, n, r);
    { size_t off = 0; for (int i = 0; i < nh; i++) { memcpy((void *)(uintptr_t)h[i].lo, hsave + off, h[i].hi - h[i].lo); off += h[i].hi - h[i].lo; } }   // PEANUTS: the holes' bytes into the memory (the map is whole and read-write here)
    prefault(lo, hi);   // before any protection splits it (see prefault)
    prot_apply(pr, npr);
    if (nh) prot_apply(hr, nhr);   // PEANUTS: the holes' protections (the segment's runs may not have been read: more than one read takes)
    swap_end_ok(exact && !nh);     // PEANUTS: marked with holes (their read-only pass is in no snapshot)
    swap_end();
    nvn_dirty_unhold();
    // PEANUTS begin: no hole in the segment any more (lines after the swap, see prefault)
    if (nh) {
        holes_cut(lo, hi); munmap(hsave, hbytes); free(h); free(hr);
        static _Atomic int nlog; int c = atomic_fetch_add(&nlog, 1);
        if (c < 8 || !(c & 63)) VLOG("placed memory %#lx+%#zx: %d ranges given back inside it (%.1f MiB) are placed again with the bytes the CPU had there (%.1f ms; %d left elsewhere)", (unsigned long)lo, n, nh, hbytes / 1048576.0, (mono_ns() - ht0) / 1e6, atomic_load(&g_nhole));
    }
    // PEANUTS end
    return 1;
}
// The largest groups of maps outside the guest block (vka_mapbudget.h vkmb_hist), from DM_VK_MAPS_HIST percent of vm.max_map_count (40, the share where the dirty
// tracker starts coarsening; 0 off): when the count climbs past it, at each further 10 % step, and every 30 s while it stays over. The count falls and climbs again
// in cycles, so each climb past the share gets its own lines
static void maps_hist_log(const mscan *m, int pct, int step, int hist_pct, uint64_t now) {
    static int armed = 1, last_step = -1; static uint64_t last_ns;
    if (hist_pct <= 0) return;
    if (pct < hist_pct) { armed = 1; last_step = -1; return; }
    if (!armed && step <= last_step && now - last_ns < 30000000000ull) return;
    const vkmb_hist *h = &g_ms_hist; int idx[10], n = vkmb_hist_top(h, idx, 10), groups = 0;
    for (int i = 0; i < VKMB_HCAP; i++) groups += h->e[i].used;
    VLOG("memory maps outside the guest block: %ld of %ld in all (%d %% of the limit), %.0f MiB, in %d groups of (name, permissions, size)%s; the largest by maps (DM_VK_MAPS_HIST):",
         m->total - m->guest, m->total, pct, h->bytes / 1048576.0, groups, h->dropped ? ", some not sorted: the table is full" : "");
    for (int j = 0; j < n; j++) {
        const vkmb_hent *e = &h->e[idx[j]];
        VLOG("  maps outside #%d: %ld maps (%.1f %%), %.1f MiB: %s %s %s", j + 1, e->n, h->lines ? e->n * 100.0 / h->lines : 0.0, e->bytes / 1048576.0,
             e->perms, vkmb_bucket_name[e->bucket], e->name);
    }
    if (h->dropped) VLOG("  maps outside: %ld maps not sorted (more than %d groups)", h->dropped, VKMB_HCAP);
    void vka_pso_builds_log(void); vka_pso_builds_log();   // the compiles running now (the driver's compiler is the suspect for the scudo secondary maps)
    armed = 0; last_step = step; last_ns = now;
}
static void maps_tick(int *line_due) {
    static uint64_t last_compact_ns, last_line_ns; static int last_step = -1, nred_read, nred_cover;
    int mx = 0; plat_maps_count(&mx);   // (vm.max_map_count, read once)
    uint8_t *gb; size_t gs; void svc_guest_range(uint8_t **base, size_t *size); svc_guest_range(&gb, &gs);
    pthread_rwlock_rdlock(&g_rw);
    int nseg = g_nsg;
    if (nseg > g_ms_cap) {   // (an array that grew keeps its new size; the capacity moves only when all four did)
        int c = nseg + nseg / 2 + 64;
        uint64_t *lo2 = realloc(g_ms_lo, (size_t)c * 8); if (lo2) g_ms_lo = lo2;
        uint64_t *hi2 = realloc(g_ms_hi, (size_t)c * 8); if (hi2) g_ms_hi = hi2;
        int *pc2 = realloc(g_ms_pc, (size_t)c * sizeof *g_ms_pc); if (pc2) g_ms_pc = pc2;
        int *fa2 = realloc(g_ms_fa, (size_t)c * sizeof *g_ms_fa); if (fa2) g_ms_fa = fa2;
        if (!lo2 || !hi2 || !pc2 || !fa2) { pthread_rwlock_unlock(&g_rw); VRED_ONCE("memory maps: no memory for the list of %d segments: the maps budget skips this check", nseg); return; }
        g_ms_cap = c;
    }
    for (int i = 0; i < nseg; i++) { g_ms_lo[i] = g_sg[i].lo; g_ms_hi[i] = g_sg[i].hi; g_ms_fa[i] = g_sg[i].fd_alias; }
    pthread_rwlock_unlock(&g_rw);
    int hist_pct = VKA_ENV("DM_VK_MAPS_HIST", 40);
    mscan m; uint64_t t0 = mono_ns();
    if (!maps_scan(&m, nseg, (uintptr_t)gb, (uintptr_t)gb + gs, hist_pct > 0 ? &g_ms_hist : NULL) || !m.total) { if (!nred_read++) VRED("memory maps: /proc/self/maps could not be read: the maps budget is off"); return; }
    double scan_ms = (mono_ns() - t0) / 1e6;
    atomic_store(&g_maps_n, (int)m.total); atomic_store(&g_maps_max, mx);
    int pct = (int)(m.total * 100 / mx), step = pct / 10, act = 0;
    size_t want = vkmb_block(m.total, mx, 64 << 10), had = nvn_dirty_block_bytes();
    if (want > had) { nvn_dirty_block_at_least(want); act = 1; }
    long shed = vkmb_shed(m.total, mx, VKA_ENV("DM_VK_MAPS_BUDGET", VKMB_BUDGET_PCT), VKMB_TARGET_PCT);
    int npieced = 0; long inseg = 0; for (int i = 0; i < nseg; i++) if (g_ms_pc[i] > 1) { npieced++; inseg += g_ms_pc[i] - 1; }
    if (shed > 0 && VKA_ENV("DM_VK_MAPS", 1) < 2 && mono_ns() - last_compact_ns >= 20000000000ull) {
        enum { maxn = 8 };
        int idx[maxn]; long covered = 0, shed_done = 0; int k = vkmb_pick(g_ms_pc, g_ms_fa, nseg, shed, idx, maxn, &covered), done = 0;
        uint64_t c0 = mono_ns(), bytes = 0;
        for (int j = 0; j < k; j++) {
            pthread_mutex_lock(&g_pl);
            if (compact((uintptr_t)g_ms_lo[idx[j]], (uintptr_t)g_ms_hi[idx[j]])) { done++; shed_done += g_ms_pc[idx[j]] - 1; bytes += g_ms_hi[idx[j]] - g_ms_lo[idx[j]]; }
            pthread_mutex_unlock(&g_pl);
        }
        last_compact_ns = mono_ns(); act = 1;
        VLOG("memory maps: %ld of %d (%d %%), over the budget: %d placed segments (%.0f MiB) made one piece each again, about %ld maps fewer, %.1f ms (their textures upload again)",
             m.total, mx, pct, done, bytes / 1048576.0, shed_done, (mono_ns() - c0) / 1e6);
        if (covered < shed && nred_cover < 4) { nred_cover++;
            VRED("memory maps: %ld of %d, %ld over the target: placed memory's pieces cover only %ld of them (%ld maps in placed memory, %ld more in the guest block, %ld outside it)",
                 m.total, mx, shed, covered, m.placed, m.guest - m.placed, m.total - m.guest); }
        if (covered < shed && (m.guest - m.placed) > 2000) {
            nvn_dirty_release_all();
            act = 1;
            VLOG("memory maps: released dirty tracking protections across all pools to merge %ld guest anonymous maps", m.guest - m.placed);
        }
    }
    uint64_t now = mono_ns();
    if (*line_due || act || step != last_step || now - last_line_ns >= 60000000000ull) {
        VLOG("memory maps: %ld of %d (vm.max_map_count, %d %%): placed memory %ld in %d segments (%d split, %ld pieces more than one each), guest block anonymous %ld, outside the guest block %ld (%ld of them kgsl); dirty tracking by %s%zu KiB; read in %.1f ms (DM_VK_MAPS); the driver's CPU maps kept after vkUnmapMemory %llu of %llu",
             m.total, mx, pct, m.placed, nseg, npieced, inseg, m.guest - m.placed, m.total - m.guest, m.out_kgsl,
             nvn_dirty_block_bytes() ? "blocks of " : "pages of ", nvn_dirty_block_bytes() ? nvn_dirty_block_bytes() >> 10 : (size_t)getpagesize() >> 10, scan_ms,
             (unsigned long long)atomic_load(&g_um_kept), (unsigned long long)atomic_load(&g_um_n));
        last_line_ns = now; last_step = step; *line_due = 0;
    }
    maps_hist_log(&m, pct, step, hist_pct, now);
}
static void *maps_main(void *arg) {
    (void)arg; pthread_setname_np(pthread_self(), "vk-maps");
    int line_due = 1;
    for (;;) {
        sleep(5);
        maps_tick(&line_due);
    }
    return NULL;
}
static void maps_start_once(void) {
    if (!VKA_ENV("DM_VK_MAPS", 1)) { VLOG("DM_VK_MAPS=0: the memory maps are not counted (no budget for the dirty tracker, no compaction)"); return; }
    pthread_t th; if (pthread_create(&th, NULL, maps_main, NULL)) { VRED("memory maps: the counting thread did not start"); return; }
    pthread_detach(th);
}
static void maps_start(void) { static pthread_once_t o = PTHREAD_ONCE_INIT; pthread_once(&o, maps_start_once); }

// The `[mem] rss:` line (vka_rsslog.h; from BananaNative, MIT, with its 20c35629f): where the process's RAM is, by category (the GPU driver's maps, the pools in files,
// the guest block, files, other anonymous memory), with MemAvailable and zram swap: every DM_MEM_RSSLOG seconds (60; 0 off), at the first frame the game presents, and
// when RSS grew 1 GiB or more in a few seconds (vkrs_growth: the categories of a fast climb toward a low-memory kill). Its own thread, never the render thread:
// /proc/self/smaps costs tens of ms with tens of thousands of maps and holds the address space's lock for each read, so it is read on the timer or after rapid RSS
// growth, in one pass of 128 KiB reads with no allocation
static void rss_slurp(const char *path, char *b, size_t n) {
    b[0] = 0; int fd = open(path, O_RDONLY | O_CLOEXEC); if (fd < 0) return;
    size_t have = 0; ssize_t k; while (have + 1 < n && (k = read(fd, b + have, n - 1 - have)) > 0) have += (size_t)k;
    close(fd); b[have] = 0;
}
static void rss_log(const char *why) {
    uint8_t *gb; size_t gs; void svc_guest_range(uint8_t **base, size_t *size); svc_guest_range(&gb, &gs);
    static char buf[131072], roll[2048], mi[4096], line[1536];
    vkrs_t st; vkrs_init(&st);
    int fd = open("/proc/self/smaps", O_RDONLY | O_CLOEXEC); if (fd < 0) return;
    size_t have = 0; ssize_t k; uint64_t t0 = mono_ns();
    for (;;) {
        if (have == sizeof buf) have = 0;   // a line longer than the buffer is not smaps' text: dropped
        if ((k = read(fd, buf + have, sizeof buf - have)) <= 0) break;
        have += (size_t)k; size_t s = 0;
        for (size_t i = 0; i < have; i++) if (buf[i] == '\n') { vkrs_line(&st, (uint64_t)(uintptr_t)gb, (uint64_t)(uintptr_t)gb + gs, buf + s, i - s); s = i + 1; }
        memmove(buf, buf + s, have - s); have -= s;
    }
    close(fd);
    double ms = (mono_ns() - t0) / 1e6;
    rss_slurp("/proc/self/smaps_rollup", roll, sizeof roll); rss_slurp("/proc/meminfo", mi, sizeof mi);
    vkrs_format(line, sizeof line, &st, roll, mi);
    VLOG("[mem] rss: %s; read in %.0f ms (%s, DM_MEM_RSSLOG)", line, ms, why);
}
static void *rss_main(void *arg) {
    (void)arg; pthread_setname_np(pthread_self(), "vk-rss");
    const char *e = getenv("DM_MEM_RSSLOG"); int period = e && *e ? atoi(e) : 60;
    if (period <= 0) return NULL;
    uint64_t vka_frame(void); int first = 0; uint64_t last = mono_ns(), baseline = 0;
    void vka_pso_builds_log(void); uint64_t av0 = 0; int low = 0, falls = 0;   // 3DECKER-NX: MemAvailable, every 250 ms (vkrs_avail_fell)
    for (int tick = 1;; tick++) {
        usleep(250000);
        uint64_t now = mono_ns();
        char status[2048];
        rss_slurp("/proc/meminfo", status, sizeof status);
        uint64_t av = vkrs_kb(status, "MemAvailable");
        int fell = first && vkrs_avail_fell(av0, av, now - last, low, falls);
        if (!fell && tick % 4) continue;
        rss_slurp("/proc/self/status", status, sizeof status);
        uint64_t rss = vkrs_kb(status, "VmRSS");
        const char *why;
        if (!first && vka_frame() > 0) { first = 1; why = "first frame"; }
        else if (now - last >= (uint64_t)period * 1000000000ull) why = "periodic";
        else if (first && vkrs_growth(baseline, rss, now - last)) why = "RSS growth";
        else if (fell) why = "MemAvailable fell";
        else continue;
        if (fell) { falls++; if (av < VKRS_LOW_KB) low = 1; vka_pso_builds_log(); }   // (what compiles at that moment, before the slower read below)
        last = now; baseline = rss; av0 = av;
        rss_log(why);
    }
    return NULL;
}
static void rss_start_once(void) { pthread_t th; if (!pthread_create(&th, NULL, rss_main, NULL)) pthread_detach(th); }
static void rss_start(void) { static pthread_once_t o = PTHREAD_ONCE_INIT; pthread_once(&o, rss_start_once); }

// The hook hle_svc.c calls when it gives guest memory back (weak no-op there for the Apple builds; its region and open hooks stay the weak no-ops)   // PEANUTS: the open hook is below
// hle_svc.c, at the limit of memory maps: the tracker's protections go, so the pieces they made of the guest's anonymous memory join again (their textures upload again). The
// host holds its map lock here; this takes the tracker's own lock alone
void dm_gfx_maps_relief(void) { nvn_dirty_block_at_least((size_t)4 << 20); nvn_dirty_release_all(); }
int dm_gfx_guest_release(uintptr_t lo, uintptr_t hi) { return vka_mem_release(lo, hi); }
// PEANUTS begin: the open hook (hle_svc.c calls it before it makes [lo, lo + n) accessible: MapPhysicalMemory, a growing heap). A range given back inside a placed
// segment that the game maps again under a pool that is still live becomes placed again here: that pool counts as placed, so no ask of mtl_pool_need would do it,
// and the game's buffers there would stay unseen. With no live pool over it the hole stays (plain guest memory, as any memory outside a pool) until the GPU is given
// an address in it (cover). Without holes it is one load. The host holds its map lock here, as when it calls the release hook, which takes g_pl too
void dm_gfx_guest_open(void *lo, size_t n) {
    if (!n || !atomic_load_explicit(&g_nhole, memory_order_relaxed)) return;
    uintptr_t a = (uintptr_t)lo, e = a + n;
    pthread_rwlock_rdlock(&g_rw); int over = vkh_over(&g_hole, a, e); pthread_rwlock_unlock(&g_rw);
    if (!over) return;   // (the usual map, somewhere else: it does not wait behind a placement for g_pl)
    pthread_mutex_lock(&g_pl);
    // A segment with holes being given back keeps them until unplace ends (holes_gone): the host must not map pages there that unplace then replaces (as vka_mem_release)
    while (pend_wait_as(a, e, "before the host maps the range again")) {}
    for (uintptr_t at = a; at < e;) {
        int i = vkh_find(&g_hole, at); uint64_t hl, he;
        if (!vkh_next_hole(&g_hole, at, e, &i, &hl, &he)) break;
        at = (uintptr_t)he;
        int k = sg_find((uintptr_t)hl);
        if (k < 0 || hl >= g_sg[k].hi) continue;   // (its segment is being given back)
        if (he > g_sg[k].hi) he = g_sg[k].hi;      // (a hole across two segments: the rest at the next turn)
        at = (uintptr_t)he;
        if (pool_over((uintptr_t)hl, (uintptr_t)he, NULL, NULL) && !compact(g_sg[k].lo, g_sg[k].hi)) { static _Atomic int nred; if (atomic_fetch_add(&nred, 1) < 8) VRED("guest memory %#lx+%#lx is mapped again under a live pool, inside placed memory %#lx+%#lx, and could not be placed again: the GPU does not see it",
                                                               (unsigned long)hl, (unsigned long)(he - hl), (unsigned long)g_sg[k].lo, (unsigned long)(g_sg[k].hi - g_sg[k].lo)); }
    }
    pthread_mutex_unlock(&g_pl);
}
// PEANUTS end
// A guest code address as module and offset (log lines; vka_draw.c's dispatch census): 0 = in no module
int vka_mod_off(uint64_t addr, const char **name, uint64_t *off) {
    module_t *m = addr ? module_of((const void *)(uintptr_t)addr) : NULL;
    if (!m) return 0;
    *name = m->name; *off = addr - (uint64_t)(uintptr_t)m->base; return 1;
}
// ---------- File-backed pools (DM_MEM_FILEBACK; vka_fileback.h) ----------
// From Anka Native (EddizEge's MIT fork, v0.2.2; NOTICE.md). DM_MEM_FILEBACK (read once; default 1 with the shader kind, every game; 0 turns it off; the launcher's
// per-game "RAM saver (uses storage)" sets DM_MEM_FILEBACK_KINDS=shader,texture): a memory pool of the kinds DM_MEM_FILEBACK_KINDS names (default "shader";
// "shader,texture" adds the large ones) becomes, at
// nvnMemoryPoolInitialize (hle_nvn.c, after mtl_pool_add), a MAP_SHARED mapping of an unlinked sparse file in TMPDIR (the app's cache folder) instead of private anonymous
// memory, by the swap the placements use: the range read-only (writers wait in the fault hook and the pre-write hook), the pages that hold data copied into the file's
// mapping elsewhere, that mapping moved over the range with mremap, the protections put back. Why: a pool the GPU is not given is written once and read rarely on the CPU
// (the host hashes shader code, vka_tex.c reads texture storage to make its images), and as anonymous memory under pressure it sits in zram, which keeps ~0.6-0.7 of each
// byte in RAM; as clean file pages the kernel drops it and reads it back from flash when touched. Only pools the GPU has not been given: one placed later (mtl_pool_need)
// has its pages replaced by the placed map as any pool's (the bytes copied first), and that part of the file is punched out (fb_placed). At nvnMemoryPoolFinalize
// (mtl_pool_del) what is still the file's goes back to anonymous memory with its bytes (the file's data extents) and the file range is punched; a release of guest memory
// under it (vka_mem_release) drops it (the host maps fresh pages there next). Kinds: shader = NVN_MEMORY_POOL_FLAGS_SHADER_CODE; texture = any other pool of
// 64 MiB or more that is neither virtual, physical nor compressible (a game's large texture pools: each area load writes what it streams into them to
// flash, so only when chosen). The shader kind needs a shader-code pool that stays unplaced: hle_nvn.c "Shader-code pools" (DM_VK_PLACE_SHADER_POOLS=0, the default)
// places one only for a command that hands the GPU data in it, not for the program addresses the game takes; with DM_VK_PLACE_SHADER_POOLS=1 its address places it and
// punches it out of the file at once, so the kind is off then (the copy and the flash writes would be for nothing). Shader code is written once per load and read on the
// CPU only (keys_hash), so its flash writes are about the game's shader code a boot. A failure
// leaves the range anonymous with its bytes ([RED] line), never half moved. Logged: each pool moved and given back (the first 8, then every 64th), the MiB moved and read
// back, the file's blocks on disk, the process's write_bytes since the first move (all of its writes to storage, not only these), the failures
// 3DECKER-NX (thehobbit85, igawa6/peanuts-native #3940): when a pool goes. One of 64 MiB or more at nvnMemoryPoolInitialize. A smaller one (shader code only) waits first
// (vka_filewait.h) and goes once it has lived DM_MEM_FILEBACK_WAIT_MS (read once; 0, the default until an 8 GB phone has run it: at Initialize too, as before; 5000 is the value meant) and was not placed, finalized or released meanwhile:
// Unreal Engine makes and finalizes several such pools a frame for data the GPU reads, and each was copied to flash and back for nothing on the game's thread. A thread of its
// own moves what is due (fb_mover), at most FB_SLICE bytes for each hold of g_pl, without waiting for flash. A range leaves the waiting pools under g_pl (fb_unwait: fb_placed,
// mtl_pool_del, vka_mem_release), so a slice being moved there ends first, and none starts on memory that is finalized or given back
static pthread_mutex_t g_fbmu = PTHREAD_MUTEX_INITIALIZER;   // the table and the file's size; lock order g_pl, then g_fbmu (never held across a swap)
static vkfb_tab g_fb; static _Atomic int g_fb_n;            // pieces still mapped from the file (g_fb_n: their count, read without the lock)
static vkfw_tab g_fbw;                                      // 3DECKER-NX: pools that wait for their move; a range leaves only with g_pl held too, or for a new pool over it
static pthread_cond_t g_fbcv; static int g_fbm_up;          // 3DECKER-NX: the mover sleeps here (on the monotonic clock: fb_mover_start); 1 = it runs
enum { FB_LARGE = 64 << 20, FB_SLICE = 4 << 20 };           // 3DECKER-NX: a pool of this size does not wait; the most moved for one hold of g_pl
static int g_fb_fd = -2, g_fb_pm = -2, g_fb_err; static uint64_t g_fb_next;
static struct { uint64_t pools, moved, back, cut, fails, back_fails, gone, never; int64_t wb0; } g_fbs = {.wb0 = -1};   // never: pools that went while they waited
static uint64_t fb_wait_ns(void) {   // 3DECKER-NX: how long a small pool lives before it goes to the file; 0 (the default) = moved at Initialize
    static int64_t v = -1; if (v < 0) { const char *e = getenv("DM_MEM_FILEBACK_WAIT_MS"); long long ms = e && *e ? atoll(e) : 0; v = ms > 0 ? ms * 1000000ll : 0; }
    return (uint64_t)v;
}
// Bytes of the pools mapped from the file now. Their pages sit in the page cache, which /proc/meminfo counts in MemAvailable, but the game reads them every area load:
// the texture cache's RAM rule takes them out of MemAvailable (vka_tex.c img_limit_update), or it grows into memory the low-memory killer sees as used
uint64_t vka_fb_bytes(void) {
    if (!atomic_load_explicit(&g_fb_n, memory_order_relaxed)) return 0;
    uint64_t b = 0; pthread_mutex_lock(&g_fbmu); for (int i = 0; i < g_fb.n; i++) b += g_fb.p[i].hi - g_fb.p[i].lo; pthread_mutex_unlock(&g_fbmu);
    return b;
}// Textures in storage by default where RAM is short (the Asterwake 1.0.12 idea: large texture pools in a cache file): always in Cherry Native Mali and Legacy
// (weak phones; Mali's copy mode keeps each pool twice), else on a phone of 12 GiB or less. DM_MEM_FILEBACK_KINDS still wins
static int fb_ram_small(void) {
#if defined(NX_VK_MALI) || defined(NX_VK_LEGACY)
    return 1;
#else
    long pg = sysconf(_SC_PHYS_PAGES), sz = sysconf(_SC_PAGESIZE); return pg > 0 && sz > 0 && (uint64_t)pg * (uint64_t)sz <= (12ull << 30) + (512ull << 20);
#endif
}
// Room on the file's storage for a pool of size bytes: the free space after it stays at DM_MEM_FILEBACK_RESERVE_MB (1024) or more; otherwise the pool stays in RAM
static int fb_room(int fd, uint64_t size) {
    struct statvfs s; if (fd < 0 || fstatvfs(fd, &s) != 0) return 1;   // (unknown: vkfb_alloc's own ENOSPC still keeps it in RAM)
    static int64_t res = -1; if (res < 0) { const char *e = getenv("DM_MEM_FILEBACK_RESERVE_MB"); res = e && *e ? atoll(e) : 1024; }
    uint64_t fr = (uint64_t)s.f_bavail * (uint64_t)s.f_frsize;
    return fr >= size + ((uint64_t)res << 20);
}
static int fb_kinds(void) {   // bit 1 shader, bit 2 texture; 0 off
    static int v = -1;
    if (v >= 0) return v;
    const char *e = getenv("DM_MEM_FILEBACK"), *k = getenv("DM_MEM_FILEBACK_KINDS");
    // PEANUTS: default on (the shader kind) only on a phone with less than DM_MEM_FILEBACK_RAM_GB (9) GiB of RAM, or when DM_MEM_FILEBACK_KINDS is set (the launcher's
    // RAM saver): on the Thor (15 GiB, ~10 GiB available) DBZ Kakarot's boot and first loads moved 258 MiB of shader pools through the file and wrote ~350 MB to flash
    // for 8 MiB file-backed at the end, and 18 frames of 0.1-0.6 s took 200-20,000 major faults each; with it off none did and pool placement fell 1.2 -> 0.7 s (2026-11-21)
    int on;
    if (e && *e) on = atoi(e) > 0;
    else if (k && *k) on = 1;
    else if (!DM_GAME_MEM_FILEBACK) { on = 0; VLOG("file-backed pools off for this game (DM_MEM_FILEBACK=1 turns them on)"); }
    else {
        long long kb = 0; FILE *mf = fopen("/proc/meminfo", "re"); char ml[128];
        while (mf && fgets(ml, sizeof ml, mf)) if (sscanf(ml, "MemTotal: %lld kB", &kb) == 1) break;
        if (mf) fclose(mf);
        const char *g = getenv("DM_MEM_FILEBACK_RAM_GB"); long long lim = (g && *g ? atoll(g) : 9) << 20;   // PEANUTS
        on = !kb || kb < lim;
        if (!on) VLOG("file-backed pools: off by default, %.1f GiB of RAM (DM_MEM_FILEBACK=1 or the RAM saver turns them on; DM_MEM_FILEBACK_RAM_GB=%lld)", kb / 1048576.0, lim >> 20);
    }
    v = 0;
    if (on) { const char *ks = k && *k ? k : (fb_ram_small() ? "shader,texture" : "shader"); v = (strstr(ks, "shader") ? 1 : 0) | (strstr(ks, "texture") ? 2 : 0);
              if ((v & 1) && !nvn_shader_pools_deferred()) { v &= ~1; VLOG("file-backed pools: shader kind off: DM_VK_PLACE_SHADER_POOLS=1 places shader-code pools for their address"); }
              if (v) VLOG("file-backed pools (DM_MEM_FILEBACK): %s%s%s (DM_MEM_FILEBACK_KINDS=%s), an unlinked file in %s", v & 1 ? "shader-code pools" : "", v == 3 ? " and " : "",
                   v & 2 ? "texture pools (large: flash writes at every area load)" : "", ks, getenv("TMPDIR") ? getenv("TMPDIR") : "(no TMPDIR: off)");
              if (!v && !strstr(ks, "shader") && !strstr(ks, "texture")) VRED("DM_MEM_FILEBACK_KINDS=%s names no kind (shader, texture): file-backed pools stay off", ks); }
    return v;
}
// DM_MEM_FILEBACK_KEEP_MB (default 2048; 0: every move drops its pages, as before 335). A pool moved to the file keeps its pages in RAM when MemAvailable, less the pool's
// size, stays at or above this: the drop made the game's thread wait for flash at the move and every later read or placement fault the bytes back from flash in the area
// load (the Asterwake 1.0.12 rule, rewritten here). Kept pages are clean file pages once written back: the kernel still drops them when it needs the room
static uint64_t g_fbs_kept;
static int64_t fb_avail_mb(void) {
    int fd = open("/proc/meminfo", O_RDONLY | O_CLOEXEC); if (fd < 0) return -1;
    char b[1024]; ssize_t n = read(fd, b, sizeof b - 1); close(fd); if (n <= 0) return -1; b[n] = 0;
    const char *p = strstr(b, "MemAvailable:"); return p ? atoll(p + 13) / 1024 : -1;
}
static int fb_keep(uint64_t size, int64_t *avail_out) {
    static int64_t mb = -1, avail = -1; static uint64_t t_read;
    if (mb < 0) { const char *e = getenv("DM_MEM_FILEBACK_KEEP_MB"); mb = e && *e && atoll(e) >= 0 ? atoll(e) : 2048; }
    uint64_t now = mono_ns();
    if (mb > 0 && (!t_read || now - t_read >= 1000000000ull)) { avail = fb_avail_mb(); t_read = now; }
    *avail_out = avail;
    return mb > 0 && avail >= 0 && avail - (int64_t)((size + (1u << 20) - 1) >> 20) >= mb;
}
static int64_t proc_write_bytes(void) {   // /proc/self/io write_bytes, -1 unknown
    FILE *f = fopen("/proc/self/io", "re"); if (!f) return -1;
    char ln[128]; long long v = -1; while (fgets(ln, sizeof ln, f)) if (sscanf(ln, "write_bytes: %lld", &v) == 1) break;
    fclose(f); return v;
}
static void fb_line(char *b, size_t n) {   // (caller holds g_fbmu) the state for the log lines
    int64_t d = g_fb_fd >= 0 ? vkfb_disk(g_fb_fd) : -1, wb = proc_write_bytes();
    snprintf(b, n, "%d pieces, %.1f MiB file-backed; moved %.1f MiB in %llu pools, read back %.1f MiB, %.1f MiB cut by placements or releases; file blocks %.1f MiB (reserved at each move, written or not); process write_bytes %.1f MiB since the first; %llu failures; %d small pools wait for their move, %llu went before it; kept in RAM at the move %.1f MiB (DM_MEM_FILEBACK_KEEP_MB)",
             g_fb.n, vkfb_tab_bytes(&g_fb) / 1048576.0, g_fbs.moved / 1048576.0, (unsigned long long)g_fbs.pools, g_fbs.back / 1048576.0, g_fbs.cut / 1048576.0, d >= 0 ? d / 1048576.0 : -1.0,
             wb >= 0 && g_fbs.wb0 >= 0 ? (wb - g_fbs.wb0) / 1048576.0 : -1.0, (unsigned long long)(g_fbs.fails + g_fbs.back_fails), g_fbw.n, (unsigned long long)g_fbs.never, g_fbs_kept / 1048576.0);
}
int dm_gfx_fileback_line(char *b, size_t n) {   // hle_nvn.c shp_report: the totals line (0: no pool was moved, none failed and none waited)
    pthread_mutex_lock(&g_fbmu);
    int any = g_fbs.pools || g_fbs.fails || g_fbs.never || g_fbw.n; if (any) fb_line(b, n);
    pthread_mutex_unlock(&g_fbmu);
    return any;
}
// The readable runs of a range (vka_fileback.h's copies): 0 = a run is not mapped or the runs were not read (not moved then)
static int fb_runs(uintptr_t lo, uintptr_t hi, prun *pr, int *npr, vkfb_run *rr, int *nrr) {
    *npr = prot_runs(lo, hi, pr, MAXRUN); *nrr = 0;
    if (!prot_known(pr, npr, lo, hi)) return 0;
    for (int i = 0; i < *npr; i++) if (pr[i].prot & PROT_READ) rr[(*nrr)++] = (vkfb_run){pr[i].lo, pr[i].hi};
    return 1;
}
// 3DECKER-NX begin: one move, of a whole pool or of a slice of one that waited (#3940)
// Moves [lo, hi) to the file; waited: the next slice of the pools that waited instead (0 = none is due), which stays in their list until it is a piece of the file
static int fb_move(uintptr_t lo, uintptr_t hi, const char *what, int waited) {
    uint64_t t0 = mono_ns();
    pthread_mutex_lock(&g_pl);   // no placement over it meanwhile, and no Finalize or release of a range that waits
    pthread_mutex_lock(&g_fbmu);
    if (waited) {
        int due = vkfw_slice(&g_fbw, t0, FB_SLICE, &lo, &hi), busy = due && vkpd_busy(&g_pend, lo, hi);
        if (busy) vkfw_later(&g_fbw, lo, hi, t0 + 1000000000ull);   // (the placed memory a finalized pool had there is still being given back: looked at again in a second)
        if (!due || busy) { pthread_mutex_unlock(&g_fbmu); pthread_mutex_unlock(&g_pl); return due; }
    }
    uint64_t size = hi - lo;
    int si = sg_find(hi - 1), placed = si >= 0 && g_sg[si].hi > lo;   // (the last segment starting below hi: segments are disjoint and sorted)
    int over = 0; for (int i = 0; i < g_fb.n; i++) over |= g_fb.p[i].lo < hi && lo < g_fb.p[i].hi;
    if (g_fb_fd == -2) {
        const char *dir = getenv("TMPDIR"); g_fb_fd = dir && *dir ? vkfb_open(dir, &g_fb_err) : (g_fb_err = ENOENT, -1);
        g_fb_pm = vkfb_pagemap(); g_fbs.wb0 = proc_write_bytes();
        if (g_fb_fd < 0) VRED("file-backed pools: no unlinked file in TMPDIR %s (%s): pools stay anonymous memory", dir ? dir : "(unset)", strerror(g_fb_err));
        else VLOG("file-backed pools: unlinked file in %s (descriptor %d)%s", dir, g_fb_fd, g_fb_pm < 0 ? "; /proc/self/pagemap not readable: every readable page of a pool is looked at (zero pages still skipped)" : "");
    }
    int full = g_fb_fd >= 0 && !placed && !over && !fb_room(g_fb_fd, size);
    int64_t off = g_fb_fd < 0 || placed || over || full ? -1 : vkfb_alloc(g_fb_fd, &g_fb_next, size);
    if (off < 0) {
        if (g_fb_fd >= 0 && !placed && !over && !full) g_fbs.fails++;
        if (waited) { g_fbs.never += (uint64_t)vkfw_cut(&g_fbw, lo, hi); atomic_store(&g_fbw_n, g_fbw.n); }
        pthread_mutex_unlock(&g_fbmu); pthread_mutex_unlock(&g_pl);
        if (full) { static _Atomic int n; if (atomic_fetch_add(&n, 1) < 8) VLOG("file-backed pools: pool %#lx+%#llx (%s): the storage is nearly full (DM_MEM_FILEBACK_RESERVE_MB): stays in RAM", (unsigned long)lo, (unsigned long long)size, what); }
        else if (g_fb_fd >= 0 && (placed || over)) { static _Atomic int n; if (atomic_fetch_add(&n, 1) < 8) VLOG("file-backed pools: pool %#lx+%#llx (%s) %s: stays as it is", (unsigned long)lo, (unsigned long long)size, what,
                                                                                     placed ? "is placed memory already" : "overlaps a file-backed piece"); }
        else if (g_fb_fd >= 0) { static _Atomic int n; if (atomic_fetch_add(&n, 1) < 8) VRED("file-backed pools: pool %#lx+%#llx (%s): the file did not grow (%s): stays anonymous memory", (unsigned long)lo, (unsigned long long)size, what, strerror((int)-off)); }
        return 1;
    }
    pthread_mutex_unlock(&g_fbmu);
    nvn_dirty_hold((const void *)lo, size);   // (as place: the tracker's protections must not change under the swap)
    prun pr[MAXRUN]; vkfb_run rr[MAXRUN]; int npr, nrr, r = -EFAULT, lost = 0; uint64_t copied = 0;
    int known = fb_runs(lo, hi, pr, &npr, rr, &nrr), exact = known;
    if (known) {
        swap_begin(lo, hi);
        prot_readonly(pr, npr);   // writers wait in the fault hook from here
        int64_t kav = -1; int keep = fb_keep(size, &kav);   // (a slice that waited is never waited for)
        r = vkfb_to_file_keep(g_fb_fd, (uint64_t)off, lo, size, rr, nrr, g_fb_pm, &copied, &lost, keep || waited);
        if (keep) g_fbs_kept += copied;
        if (lost > 0) plat_mem_name_guest((void *)lo, size);   // (mapped again as anonymous memory from the copy)
        if (!r || lost > 0) prot_apply(pr, npr);   // the new mapping is read-write: the protections the range had
        else if (!lost) for (int i = 0; i < npr; i++) sw_mprotect(pr[i].lo, pr[i].hi - pr[i].lo, pr[i].prot);   // not moved: the old pages, their protections back
        swap_end_ok(exact && !lost);
        swap_end();
    }
    nvn_dirty_unhold();
    pthread_mutex_lock(&g_fbmu);
    int notab = !r && !vkfb_tab_add(&g_fb, lo, hi, (uint64_t)off);   // (not in the table: it would never go back; a table that cannot grow is a failure, the range is moved back now.
                                                                     //  Its own flag: a move that failed with ENOMEM was taken for this, and its bytes were read back from a file that held none)
    // From BananaNative 76ec7bba3 (MIT): a failed move that left the range unmapped (lost < 0) has its only copy in the file: the range stays recorded, never punched
    if (r && lost < 0) vkfb_tab_add(&g_fb, lo, hi, (uint64_t)off);
    else if (r) vkfb_punch(g_fb_fd, (uint64_t)off, size);
    atomic_store(&g_fb_n, g_fb.n);
    pthread_mutex_unlock(&g_fbmu);
    int r2 = 0, l2 = 0;
    if (notab) {   // moved, but not recorded: back to anonymous memory now
        uint64_t c2; nvn_dirty_hold((const void *)lo, size); swap_begin(lo, hi); prot_readonly(pr, npr);
        r2 = vkfb_to_anon(g_fb_fd, (uint64_t)off, lo, size, rr, nrr, &c2, &l2); if (!r2 || l2 > 0) plat_mem_name_guest((void *)lo, size); if (l2 >= 0) prot_apply(pr, npr); swap_end_ok(0); swap_end(); nvn_dirty_unhold();
        if (!r2 || l2 > 0) vkfb_punch(g_fb_fd, (uint64_t)off, size);
    }
    pthread_mutex_lock(&g_fbmu);
    int first = 1, ok = !r && !notab;
    if (waited) { if (ok) first = vkfw_done(&g_fbw, lo, hi); else g_fbs.never += (uint64_t)vkfw_cut(&g_fbw, lo, hi); atomic_store(&g_fbw_n, g_fbw.n); }   // (after g_fb_n: a Finalize that sees no pool wait sees the piece)
    if (ok) { g_fbs.pools += (uint64_t)first; g_fbs.moved += copied; } else g_fbs.fails++;
    int nlog = ok && first && (g_fbs.pools <= 8 || !(g_fbs.pools & 63));
    pthread_mutex_unlock(&g_fbmu); pthread_mutex_unlock(&g_pl);
    char st[560] = ""; if (nlog || r) { pthread_mutex_lock(&g_fbmu); fb_line(st, sizeof st); pthread_mutex_unlock(&g_fbmu); }
    if (notab) {
        VRED("file-backed pools: pool %#lx+%#llx (%s): no room in the table: %s", (unsigned long)lo, (unsigned long long)size, what, !r2 || l2 > 0 ? "moved back to anonymous memory" :
             l2 < 0 ? "UNMAPPED after a failed move back (its bytes stay in the file)" : "STAYS FILE-BACKED, not in the table");
    } else if (r && lost < 0) { VRED("file-backed pools: pool %#lx+%#llx (%s): a failed move took the range down and it could not be mapped again (%s): its bytes stay in the file, kept", (unsigned long)lo, (unsigned long long)size, what, strerror(-r));
    } else if (r) { static _Atomic int n; if (atomic_fetch_add(&n, 1) < 8)
        VRED("file-backed pools: pool %#lx+%#llx (%s) not moved: %s%s; it stays anonymous memory with its bytes. %s", (unsigned long)lo, (unsigned long long)size, what,
             known ? strerror(-r) : "its protections were not read or a page of it is not mapped", lost ? " (the range was taken down by the failed mremap and mapped again from the copy)" : "", st); }
    else if (nlog) VLOG("file-backed pools: pool %#lx+%.1f MiB (%s): %.1f MiB of data moved to the file (%.1f ms); %s", (unsigned long)lo, size / 1048576.0, what, copied / 1048576.0, (mono_ns() - t0) / 1e6, st);
    if (ok) sync_file_range(g_fb_fd, off, (off64_t)size, SYNC_FILE_RANGE_WRITE);   // its dirty pages start to go to flash now (no wait), so they are clean, and droppable, sooner
    return 1;
}
static void *fb_mover(void *arg) {   // moves the pools whose wait is over
    (void)arg;
    for (;;) {
        pthread_mutex_lock(&g_fbmu);
        for (int i; (i = vkfw_first(&g_fbw)) < 0 || g_fbw.p[i].due > mono_ns();) {
            if (i < 0) { pthread_cond_wait(&g_fbcv, &g_fbmu); continue; }
            uint64_t d = g_fbw.p[i].due; struct timespec ts = {(time_t)(d / 1000000000ull), (long)(d % 1000000000ull)};
            pthread_cond_timedwait(&g_fbcv, &g_fbmu, &ts);
        }
        pthread_mutex_unlock(&g_fbmu);
        if (fb_move(0, 0, "shader code, after its wait, by slices of 4 MiB", 1)) usleep(2000);   // (a game thread that waits for g_pl gets it between two slices)
    }
    return NULL;
}
static void fb_mover_start(void) {
    pthread_condattr_t ca; pthread_condattr_init(&ca); pthread_condattr_setclock(&ca, CLOCK_MONOTONIC); pthread_cond_init(&g_fbcv, &ca); pthread_condattr_destroy(&ca);
    pthread_t t; int r = pthread_create(&t, NULL, fb_mover, NULL); g_fbm_up = !r;
    if (r) VRED("file-backed pools: the thread that moves them did not start (error %d): small shader-code pools are moved at Initialize", r);
    else { pthread_setname_np(t, "vk-fileback"); pthread_detach(t); }
}
void dm_gfx_pool_fileback(const void *mem, uint64_t size, int kind) {   // hle_nvn.c nvnMemoryPoolInitialize, after mtl_pool_add; kind 1 shader code, 2 other
    int k = fb_kinds(); if (!(k & kind) || !size) return;
    if (kind == 2 && size < FB_LARGE) return;
    uintptr_t lo = (uintptr_t)mem, hi = lo + size;
    if ((lo | size) & (vkfb_host_page() - 1)) { static _Atomic int n; if (atomic_fetch_add(&n, 1) < 4) VLOG("file-backed pools: pool %#lx+%#llx is not page aligned: stays anonymous", (unsigned long)lo, (unsigned long long)size); return; }
    if (size < FB_LARGE && fb_wait_ns()) {
        static pthread_once_t once = PTHREAD_ONCE_INIT; pthread_once(&once, fb_mover_start);
        if (g_fbm_up) {
            pthread_mutex_lock(&g_fbmu);
            int idle = !g_fbw.n, never; vkfw_add(&g_fbw, lo, hi, mono_ns() + fb_wait_ns(), &never); g_fbs.never += (uint64_t)never; atomic_store(&g_fbw_n, g_fbw.n);
            if (idle) pthread_cond_signal(&g_fbcv);   // (else the mover wakes for a pool that is due before this one)
            pthread_mutex_unlock(&g_fbmu);
            return;
        }
    }
    fb_move(lo, hi, kind == 1 ? "shader code" : "texture", 0);
}
static void fb_unwait(uintptr_t lo, uintptr_t hi) {
    if (!atomic_load(&g_fbw_n)) return;
    pthread_mutex_lock(&g_fbmu); g_fbs.never += (uint64_t)vkfw_cut(&g_fbw, lo, hi); atomic_store(&g_fbw_n, g_fbw.n); pthread_mutex_unlock(&g_fbmu);
}
// 3DECKER-NX end
// A placement replaced [lo, hi) (caller holds g_pl): file-backed pieces there are no longer mapped; their file ranges are punched (the bytes went into the placed memory)
static void fb_placed(uintptr_t lo, uintptr_t hi) {
    fb_unwait(lo, hi);   // 3DECKER-NX
    if (!atomic_load_explicit(&g_fb_n, memory_order_relaxed)) return;
    pthread_mutex_lock(&g_fbmu);
    vkfb_piece cut[16]; int k = vkfb_cut(&g_fb, lo, hi, cut, 16);
    for (int i = 0; i < k && i < 16; i++) { vkfb_punch(g_fb_fd, cut[i].off, cut[i].hi - cut[i].lo); g_fbs.cut += cut[i].hi - cut[i].lo; }
    int bad = k < 0 || k > 16; atomic_store(&g_fb_n, g_fb.n);
    pthread_mutex_unlock(&g_fbmu);
    if (bad) { static _Atomic int n; if (atomic_fetch_add(&n, 1) < 4) VRED("file-backed pools: placement %#lx-%#lx over %d pieces (or the table could not grow): some file ranges are not punched (disk space only)", (unsigned long)lo, (unsigned long)hi, k); }
    else if (k) { static _Atomic int n; if (atomic_fetch_add(&n, 1) < 8) VLOG("file-backed pools: placement %#lx-%#lx took %d file-backed piece%s (punched out of the file)", (unsigned long)lo, (unsigned long)hi, k, k == 1 ? "" : "s"); }
}
// [lo, hi) finalized (back: its pieces go back to anonymous memory, with their bytes) or released by the host (back 0: dropped, the host maps fresh pages there)
static void fb_gone(uintptr_t lo, uintptr_t hi, int back) {
    if (!atomic_load_explicit(&g_fb_n, memory_order_relaxed) || hi <= lo) return;
    uint64_t t0 = mono_ns();
    if (back) pthread_mutex_lock(&g_pl);   // (no placement over it meanwhile; a release runs with the range going away)
    pthread_mutex_lock(&g_fbmu);
    // From BananaNative 76ec7bba3 (MIT), address reuse: a release must take its pieces out of the table even when the list cannot be allocated, or a later pool at the
    // same address would get the released pool's old bytes back from the file at its finalization. A finalization that cannot allocate leaves the pieces as they are
    // (still the file's, still recorded): its bytes stay intact
    vkfb_piece cut16[16]; int cap = g_fb.n + 1; vkfb_piece *cut = malloc((size_t)cap * sizeof *cut);
    if (!cut && !back) { cut = cut16; cap = 16; }   // (pieces past 16 leave the table unpunched: disk space only)
    int k = cut ? vkfb_cut(&g_fb, lo, hi, cut, cap) : 0;
    if (!cut && atomic_load_explicit(&g_fb_n, memory_order_relaxed)) VRED("file-backed pools: %#lx-%#lx finalized: no memory for the list of its pieces: they stay file-backed with their bytes", (unsigned long)lo, (unsigned long)hi);
    if (k < 0) { static _Atomic int n; if (atomic_fetch_add(&n, 1) < 4) VRED("file-backed pools: %#lx-%#lx: the table could not grow while it was cut: some pieces stay file-backed, unrecorded (their bytes intact)", (unsigned long)lo, (unsigned long)hi); k = 0; }
    if (k > cap) k = cap;
    if (!back) for (int i = 0; i < k; i++) { vkfb_punch(g_fb_fd, cut[i].off, cut[i].hi - cut[i].lo); g_fbs.cut += cut[i].hi - cut[i].lo; }
    atomic_store(&g_fb_n, g_fb.n);
    pthread_mutex_unlock(&g_fbmu);
    uint64_t rb = 0; int failed = 0, lostn = 0;
    for (int i = 0; back && i < k; i++) {
        uintptr_t a = cut[i].lo, e = cut[i].hi; prun pr[MAXRUN]; vkfb_run rr[MAXRUN]; int npr, nrr, l = 0, r = -EFAULT; uint64_t c = 0;
        int known = fb_runs(a, e, pr, &npr, rr, &nrr);
        if (known) {
            swap_begin(a, e); prot_readonly(pr, npr);
            r = vkfb_to_anon(g_fb_fd, cut[i].off, a, e - a, rr, nrr, &c, &l);
            if (!r || l > 0) plat_mem_name_guest((void *)a, e - a);   // (named as the guest block again, as sw_mmap_fixed does: it merges with its neighbours)
            if (!r || l > 0) prot_apply(pr, npr); else if (!l) for (int j = 0; j < npr; j++) sw_mprotect(pr[j].lo, pr[j].hi - pr[j].lo, pr[j].prot);
            swap_end_ok(!r && !l); swap_end();
        }
        if (l < 0) VRED("file-backed pools: guest range %#lx-%#lx unmapped after a failed move back: its bytes stay in the file, kept", (unsigned long)a, (unsigned long)e);
        pthread_mutex_lock(&g_fbmu);
        if (!r || l > 0) { vkfb_punch(g_fb_fd, cut[i].off, e - a); rb += c; lostn += l; }   // (l < 0: kept in the table below, never punched)
        else { failed++; vkfb_tab_add(&g_fb, a, e, cut[i].off); atomic_store(&g_fb_n, g_fb.n); }   // still the file's: kept in the table (a later release or this range's next pool finds it)
        pthread_mutex_unlock(&g_fbmu);
    }
    if (back) pthread_mutex_unlock(&g_pl);
    if (cut != cut16) free(cut);
    if (!k) return;
    char st[560]; pthread_mutex_lock(&g_fbmu); g_fbs.back += rb; g_fbs.back_fails += (uint64_t)failed; g_fbs.gone++; uint64_t ng = g_fbs.gone; fb_line(st, sizeof st); pthread_mutex_unlock(&g_fbmu);
    if (failed) VRED("file-backed pools: %#lx-%#lx: %d of %d pieces did not go back to anonymous memory (a mapping or the protections failed): they stay file-backed with their bytes. %s", (unsigned long)lo, (unsigned long)hi, failed, k, st);
    else if (ng <= 8 || !(ng & 63) || lostn) VLOG("file-backed pools: %#lx-%#lx %s: %d piece%s, %.1f MiB read back (%.1f ms)%s; %s", (unsigned long)lo, (unsigned long)hi, back ? "finalized, back to anonymous memory" : "released (dropped)",
                                                  k, k == 1 ? "" : "s", rb / 1048576.0, (mono_ns() - t0) / 1e6, lostn ? " (a failed mremap took a range down: mapped again from the copy)" : "", st);
}
#endif
