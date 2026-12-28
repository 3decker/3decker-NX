// 3DECKER-NX: the address register of the instruction a crash stands on (dm/host/crash_insn.h). The words are clang's
#include <stdio.h>
#include "../crash_insn.h"
int main(void) {
    static const struct { uint32_t w; int base, excl; const char *s; } t[] = {
        {0x885F7D09, 8, 1, "ldxr w9, [x8]"}, {0x885FFD09, 8, 1, "ldaxr w9, [x8]"}, {0x880AFD09, 8, 1, "stlxr w10, w9, [x8]"}, {0xC87F2909, 8, 1, "ldxp x9, x10, [x8]"},
        {0x88A97D0A, 8, 1, "cas w9, w10, [x8]"}, {0xB829010A, 8, 1, "ldadd w9, w10, [x8]"}, {0xB829810A, 8, 1, "swp w9, w10, [x8]"},
        {0x88DFFD09, 8, 0, "ldar w9, [x8]"}, {0x889FFD09, 8, 0, "stlr w9, [x8]"},
        {0xB9400109, 8, 0, "ldr w9, [x8]"}, {0xF81F8109, 8, 0, "stur x9, [x8, #-8]"}, {0xB86A6909, 8, 0, "ldr w9, [x8, x10]"}, {0xA9402909, 8, 0, "ldp x9, x10, [x8]"},
        {0x3DC00100, 8, 0, "ldr q0, [x8]"}, {0x4C407900, 8, 0, "ld1 {v0.4s}, [x8]"}, {0xF94003E9, 31, 0, "ldr x9, [sp]"},
        {0x58000049, -1, 0, "ldr x9, #8"}, {0x9C000040, -1, 0, "ldr q0, #8"}, {0x8B090108, -1, 0, "add x8, x8, x9"}, {0xD65F03C0, -1, 0, "ret"}, {0x1E222820, -1, 0, "fadd s0, s1, s2"}, {0xD503201F, -1, 0, "nop"},
    };
    int bad = 0;
    for (unsigned i = 0; i < sizeof t / sizeof *t; i++) {
        int b = crash_ldst_base(t[i].w), x = b >= 0 && crash_ldst_excl(t[i].w);
        if (b != t[i].base || x != t[i].excl) { bad++; printf("FAIL %s: base %d, exclusive %d\n", t[i].s, b, x); }
    }
    printf(bad ? "t_crash_insn: %d wrong\n" : "t_crash_insn: ok\n", bad); return bad != 0;
}
