// The abort report's lines (dm/gfx/vk_android/vka_abortnote.h) and that crash.c asks for them once, for SIGABRT alone. Run by dm/tools/tests/test_vka_abort_note.py too
#include "../../gfx/vk_android/vka_abortnote.h"
#include <signal.h>
#include <stdatomic.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
static char got[8192]; static size_t at; static int lines;
static void out(const char *s, size_t n) {
    if (n > VKAN_LINE || !n || s[n - 1] != '\n' || memchr(s, 0, n) || memchr(s, '\n', n - 1) || at + n >= sizeof got) { puts("a bad line"); exit(1); }
    memcpy(got + at, s, n); at += n; got[at] = 0; lines++;
}
static void is(const char *want) { if (strcmp(got, want)) { printf("got:\n%swant:\n%s", got, want); exit(1); } at = 0; lines = 0; got[0] = 0; }
static int notes; static void note(void) { notes++; }
#ifdef CRASH_NOTE
#include CRASH_NOTE   // crash.c's own lines, cut out by the test
#endif
int main(void) {
    const uint64_t S = 1000000000ull, now = 172 * S;
    vkan_build b[16] = {0}; vkan_count maps = {66083, 65530, now - 2 * S}, gate = {32764, 65530, now - S / 4}, none = {-1, 0, 0};
    b[1] = (vkan_build){"compute pipeline", 0x0342ab5e045200eeull, 0, now - 18 * S - 390000000, 0xc13};
    b[3] = (vkan_build){"compute pipeline", 0xfedcba9876543210ull, ~0ull, now + S, 0xc11};   // (a start after now: 0.0 s)
    vkan_note(b, 16, &maps, &gate, 0xc11, now, out);
    is("[dm] abort vk: memory maps, last counts: 66083 of 65530 2.0 s before (maps thread), 32764 of 65530 0.2 s before (compile gate); pipelines being made: 2\n"
       "[dm] abort vk: being made for 18.3 s: compute pipeline, shaders 0342ab5e045200ee / 0000000000000000, thread 0xc13\n"
       "[dm] abort vk: being made for 0.0 s: compute pipeline, shaders fedcba9876543210 / ffffffffffffffff, thread 0xc11 (the one that aborted)\n");
    memset(b, 0, sizeof b); vkan_note(b, 16, &none, &none, 1, now, out);
    is("[dm] abort vk: memory maps, last counts: not counted yet (maps thread), not counted yet (compile gate); pipelines being made: 0\n");
    char big[400]; memset(big, 'x', sizeof big - 1); big[sizeof big - 1] = 0;   // every slot in use, every field at its longest: whole lines, 17 at most
    maps = gate = (vkan_count){2147483647, 2147483647, 1};
    for (int i = 0; i < 16; i++) b[i] = (vkan_build){i ? big : NULL, ~0ull, ~0ull, 0, 0xffffffffu};
    vkan_note(b, 16, &maps, &gate, 0xffffffffu, ~0ull, out);
    if (lines != 17 || !strstr(got, "s: ?, shaders ") || !strstr(got, "pipelines being made: 16\n") || !strstr(got, "0xffffffff (the one that aborted)\n")) { printf("%d lines:\n%s", lines, got); return 1; }
#ifdef CRASH_NOTE
    crash_abort_note(SIGABRT); if (notes) return 1;   // nothing registered: nothing said, and not counted as said
    crash_set_abort_note(note);
    crash_abort_note(SIGSEGV); if (notes) { puts("a fault is not an abort"); return 1; }
    crash_abort_note(SIGABRT); crash_abort_note(SIGABRT); if (notes != 1) { printf("said %d times\n", notes); return 1; }
#else
    (void)note;
#endif
    puts("The abort report's lines passed");
}
