// 3DECKER-NX: the register an AArch64 load or store takes its address from. An access the memory system refuses (a synchronous external abort) reaches the process as SIGBUS / BUS_OBJERR
// with si_addr 0, so the crash report looked up address 0 and said nothing of the memory at fault (reports 2909, 2911). -1: w is no load or store, or one relative to pc
#pragma once
#include <stdint.h>
static inline int crash_ldst_base(uint32_t w) {
    if ((w >> 27 & 1) == 0 || (w >> 25 & 1)) return -1;   // bits 28..25 are x1x0 in the loads and stores
    if ((w >> 27 & 7) == 3 && (w >> 24 & 3) == 0) return -1;   // LDR (literal)
    return (int)(w >> 5 & 31);   // Rn: 31 is sp
}
static inline int crash_ldst_excl(uint32_t w) {   // an exclusive or an atomic one: what memory that is not cached may refuse
    if ((w & 0x3F000000u) == 0x08000000u) return !(w >> 23 & 1) || (w >> 21 & 1);   // LDXR, STXR, LDXP, CASP; CAS. Not LDAR / STLR
    return (w & 0x3B200C00u) == 0x38200000u;   // LDADD, SWP and the like
}
