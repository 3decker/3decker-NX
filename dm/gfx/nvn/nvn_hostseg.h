// Which guest bytes a host-lent command memory segment hangs off, and when they are dead (hle_nvn.c "Host-supplied segment", hostseg_take, hostseg_release).
// By grant (every game's rule): the segment goes back when the game gives out memory over those bytes. By write (profile key cmd_reclaim write): when a record is written over
// them. Super Mario Maker 2 packs small prerecorded lists side by side and grants max(measured size, 512) bytes for each, so a grant reaches over neighbours that are still
// called: by grant their segments were lent again while the lists still jumped into them. After zkkzkk/nx-pocket (MIT, a fork of seedds/nxnative), found on that game.
// Tested by dm/host/tests/t_nvn_hostseg.c
#ifndef NVN_HOSTSEG_H
#define NVN_HOSTSEG_H
#include <stddef.h>
#include <stdint.h>
enum { NVN_SEG_JUMP = 16 };
// recording: 1 with a record, 2 none yet; begin: its first record; cur: the write position, where the JUMP into the segment goes; used: its bytes in the last grant.
// [*lo, *hi) = 0, 0: no guest byte is this recording's own, so nothing says when it is dead and the segment stays
static inline void nvn_hostseg_origin(int by_write, int recording, uintptr_t begin, uintptr_t cur, uint64_t used, uintptr_t *lo, uintptr_t *hi) {
    *lo = *hi = 0;
    if (!recording || !cur) return;
    // by write, a recording with no record yet gets no origin: no JUMP is written for it (cmd_new_segment), and the bytes at cur may be the next list's
    if (by_write && recording != 1) return;
    *lo = recording == 1 && begin && begin <= cur ? begin : cur;
    // AddCommandMemory can switch to a disjoint guest block mid-list. begin still names the first block, but used
    // was reset at the last guest grant. A grant in the gap must not release the segment holding this list's tail.
    if (cur - *lo > used) *lo = cur - used;
    *hi = cur + NVN_SEG_JUMP;
}
// The bytes to lend once much is lent already (hle_nvn.c HOSTSEG_ROOMY). A game that keeps thousands of short prerecorded lists, each a little over the memory it measured for it, holds one
// segment for each: Splatoon 3 had 4,096 of 256 KB in use, all with a guest range, and reached the cap in two minutes (report #2587). There a list starts with a small segment, and only one
// that outgrows it gets four times as much each time, up to full. from: the segment it outgrew, 0 its first; want: bytes that must fit, less than full
enum { NVN_SEG_FIRST = 16 << 10 };
static inline size_t nvn_hostseg_lend(size_t full, size_t from, size_t want) {
    size_t n = from ? from * 4 : NVN_SEG_FIRST;
    while (n < want + NVN_SEG_JUMP && n < full) n *= 4;
    return n < full ? n : full;
}
static inline int nvn_hostseg_dead(uintptr_t org_lo, uintptr_t org_hi, uintptr_t lo, uintptr_t hi) { return org_hi > lo && org_lo < hi; }
#endif
