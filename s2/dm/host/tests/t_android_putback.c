// SPDX-License-Identifier: GPL-3.0-or-later
// After Alpine 2.0.840 (dm/host/tests/t_android_putback.c), GPL-3.0-or-later
// A give-back's bytes put behind closed pages (vka_putback.h) while another thread writes and reads the range as a game does that has the memory again: no write lost, no old
// byte or zero seen in place of the range's. With "old" as an argument: the way before 2.0.748 (a writable map, then the copy), which loses writes
#define _GNU_SOURCE
#include <pthread.h>
#include <sched.h>
#include <signal.h>
#include <stdatomic.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include "../../gfx/vk_android/vka_putback.h"
#define CK(c) do { if (!(c)) { printf("FAIL %s:%d: %s\n", __FILE__, __LINE__, #c); exit(1); } } while (0)
enum { N = 2 << 20 };
static uint8_t *g; static _Atomic int in_swap, stop; static _Atomic uint64_t lost, zero; static _Atomic uint64_t waits;
static void onsegv(int s, siginfo_t *i, void *c) { (void)s; (void)c; uint8_t *a = i->si_addr; if (a < g || a >= g + N) _exit(3); atomic_fetch_add(&waits, 1); while (atomic_load(&in_swap)) sched_yield(); }
enum { NT = 4 };
static void *game(void *v) {   // word 0 of each page is its counter; word 1 never changes. Pauses between the writes: one that comes before the gap waits it out
    int id = (int)(intptr_t)v; static uint64_t want[N / 4096]; uint64_t k = 0; uint32_t rs = 77u + (uint32_t)id;
    while (!atomic_load(&stop)) {
        rs = rs * 1664525u + 1013904223u; for (uint32_t i = 0, e = (rs >> 16) * 32; i < e; i++) __asm__ volatile("" ::: "memory");
        size_t p = (size_t)(k++ * 7919 % (N / 4096 / NT)) * NT + (size_t)id; volatile uint64_t *w = (volatile uint64_t *)(g + p * 4096);
        if (w[0] != want[p]) { atomic_fetch_add(&lost, 1); }
        if (w[1] != 0xff57a593ff57a593ull) atomic_fetch_add(&zero, 1);
        w[0] = want[p] = k;
    }
    return NULL;
}
int main(int ac, char **av) {
    int old = ac > 1 && !strcmp(av[1], "old"), fd = vkpb_fd(), refused = 0;
    g = mmap(NULL, N, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS | MAP_NORESERVE, -1, 0); CK(g != MAP_FAILED);
    for (size_t p = 0; p < N / 4096; p++) ((uint64_t *)(g + p * 4096))[1] = 0xff57a593ff57a593ull;
    struct sigaction sa = {.sa_sigaction = onsegv, .sa_flags = SA_SIGINFO}; sigaction(SIGSEGV, &sa, NULL); sigaction(SIGBUS, &sa, NULL);
    pthread_t th[NT]; for (int i = 0; i < NT; i++) CK(!pthread_create(&th[i], NULL, game, (void *)(intptr_t)i));
    for (int r = 0; r < 300; r++) {
        atomic_store(&in_swap, 1); CK(!mprotect(g, N, PROT_READ));
        uint8_t *t = mmap(NULL, N, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0); CK(t != MAP_FAILED); memcpy(t, g, N);
        CK(mmap(g, N, old ? PROT_READ | PROT_WRITE : PROT_NONE, MAP_PRIVATE | MAP_ANONYMOUS | MAP_NORESERVE | MAP_FIXED, -1, 0) == g);
        if (old) memcpy(g, t, N);
        else if (!vkpb_fill(fd, (uintptr_t)g, t, N)) { refused++; CK(mremap(t, N, N, MREMAP_MAYMOVE | MREMAP_FIXED, g) == g); t = NULL; }
        CK(!mprotect(g, N, PROT_READ | PROT_WRITE)); atomic_store(&in_swap, 0);
        if (t) munmap(t, N);
        sched_yield();
    }
    atomic_store(&stop, 1); for (int i = 0; i < NT; i++) pthread_join(th[i], NULL);
    printf("t_android_putback%s: %llu writes lost, %llu wrong reads, %llu waits, %d of 300 by moved pages\n", old ? " (old way)" : "", (unsigned long long)lost, (unsigned long long)zero, (unsigned long long)waits, refused);
    if (old) return lost || zero ? 0 : 1;
    CK(!lost && !zero); return 0;
}
