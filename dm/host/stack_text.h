// 3DECKER-NX: the text of Unreal's own fatal error, looked for on the stack of the thread that stops. The engine formats "LowLevelFatalError [File:...] [Line: N] ..." into a
// buffer there as UTF-16 and then calls nn::diag's abort with empty strings, so the log named no reason (Little Nightmares II #2802, Demon Slayer #1220: their dumps show the
// text's first words). Free of the host so a test can check it (tests/t_stack_text.c)
#ifndef STACK_TEXT_H
#define STACK_TEXT_H
#include <stdint.h>
#include <stddef.h>
#include <string.h>
enum { STACK_TEXT_SCAN = 0x10000 };   // bytes looked at from the frame up
typedef int (*stack_text_read)(uint64_t addr, void *out, size_t len);   // 0 = read (plat_mem_read)

// The first such text in [from, from + STACK_TEXT_SCAN) as ASCII ('?' for the rest, a line break as a space) in out, its length returned; 0 = none. Ends at the first unreadable page
static inline size_t stack_text_find(uint64_t from, stack_text_read rd, char *out, size_t cap) {
    static const char *const k[] = {"LowLevelFatalError", "Fatal error", "Assertion failed"};
    if (!cap) return 0;
    out[0] = 0; from = (from + 7) & ~7ull;
    uint16_t w[256 + 32];   // a block and the longest start of the next one
    for (uint64_t a = from; a < from + STACK_TEXT_SCAN; a += 512) {
        size_t have = 256;
        if (rd(a, w, 512)) return 0;
        if (!rd(a + 512, w + 256, 64)) have += 32;
        for (size_t i = 0; i < 256; i++) for (size_t j = 0; j < sizeof k / sizeof *k; j++) {
            size_t n = strlen(k[j]), m = 0;
            while (m < n && i + m < have && w[i + m] == (uint8_t)k[j][m]) m++;
            if (m < n) continue;
            size_t o = 0; uint16_t c;
            for (uint64_t p = a + i * 2; o + 1 < cap && !rd(p, &c, 2) && c; p += 2) out[o++] = c >= 0x20 && c < 0x7f ? (char)c : c == '\n' || c == '\r' || c == '\t' ? ' ' : '?';
            out[o] = 0; return o;
        }
    }
    return 0;
}
#endif
