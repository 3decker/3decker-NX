// 3DECKER-NX: which {Name} codes of a cheat file run although no cheat is on (hle_cheats.c; peanuts-docs/reference/cheats.md, "A master code with no cheat on").
// A "master code" is the code the file's other cheats jump into: it fills places of main its author thought unused. With no cheat on it does nothing but take that risk.
#pragma once
#include <ctype.h>
#include <stdint.h>
#include <string.h>

// Does the name say it is there for the other cheats ("Mastercode", "Master Code", "master codes by …")? Any other {Name} may be an effect of its own and always runs
static inline int cm_support(const char *name) {
    for (; *name; name++) { int i = 0; while ("master"[i] && tolower((unsigned char)name[i]) == "master"[i]) i++; if (!"master"[i]) return 1; }
    return 0;
}

// A code of the public cheat lists known to break the build it is listed for, told by the build and its words (count, first place, first and last word): off, with the reason
static inline const char *cm_wrong(const char *build, const uint32_t *ins, int n) {
    static const struct { char build[17]; int n; uint32_t at, first, last; } k[] = {
        // Kirby and the Forgotten Land 1.1.0: nx-cheats-db lists 1.0.0's master code for it. 1.1.0 has the function that frees a thread's storage at main+0x808b34, inside
        // the place it fills, and the first thread to end crashes there (reports 1435, 6418, 6434, 6901). No cheat of the 1.1.0 list jumps into it
        {"A6CE40DC3AEDB1BE", 30, 0x00808B20, 0xF9428009, 0x17F5168D},
        // LEGO Star Wars: The Skywalker Saga 1.10.0: nx-cheats-db lists for it, word for word, the eight codes of build FD65326219EC426C. None of their places is in the list
        // another author made for 1.10.0. The master code fills main+0x60deb00 and turns main+0x111b044 into a call there: with it the game draws nothing (reports 6921, 7275)
        {"EC593A5F9552100A", 48, 0x060DEB00, 0xB9447A60, 0x953F0EAF},   // Mastercode
        {"EC593A5F9552100A", 24, 0x0311DE7C, 0x52800000, 0xD65F03C0},   // Can Afford upgrades
        {"EC593A5F9552100A", 3, 0x060DEB3C, 0x00000001, 0x00000001},    // Inf Health
        {"EC593A5F9552100A", 3, 0x060DEB40, 0x00000001, 0x00000001},    // Instant Kill
        {"EC593A5F9552100A", 12, 0x04E66990, 0x2A0903F3, 0x2A0903E0},   // Studs Multiplier
        {"EC593A5F9552100A", 3, 0x041766A0, 0xD503201F, 0xD503201F},    // Inf Race Time
        {"EC593A5F9552100A", 3, 0x01014450, 0x52801A49, 0x52801A49},    // Inf ProtonTorpedo
        {"EC593A5F9552100A", 8, 0x0509E158, 0x1E232842, 0x20000000},    // Moonjump
    };
    if (n < 3) return NULL;
    for (unsigned i = 0; i < sizeof k / sizeof *k; i++)
        if (n == k[i].n && !strcmp(build, k[i].build) && ins[1] == k[i].at && ins[2] == k[i].first && ins[n - 1] == k[i].last) return "made for another version of the game";
    return NULL;
}
