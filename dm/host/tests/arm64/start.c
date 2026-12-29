// Linked into every arm64 test. Bionic keeps the slot at tpidr_el0 + 0x10 for the app (TLS_SLOT_APP, plat_android.c's thread slots). With glibc a program's own thread variables begin
// there, unless one of them is aligned to more: then the bytes between are nobody's. This one is, and the check says so before a test runs
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
_Alignas(64) __thread volatile char arm64_tls_align[64] = {1};
__attribute__((constructor)) static void check(void) {
    char *tp; __asm__ volatile("mrs %0, tpidr_el0" : "=r"(tp));
    if (((uintptr_t)&arm64_tls_align[0] & 63) || *(void **)(tp + 16)) { fprintf(stderr, "arm64 tests: tpidr_el0 + 0x10 is in use here: the thread slots cannot be tested\n"); abort(); }
    arm64_tls_align[0] = 0;
}
