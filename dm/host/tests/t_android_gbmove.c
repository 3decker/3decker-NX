// 3DECKER-NX: the atomic give-back (vka_gbmove.h; vka_mem.c unplace, DM_VK_GIVEBACK_ATOMIC=1) against threads that use the range meanwhile.
// Scene: a range of NPG pages holds a pattern (every 8-byte word non-zero). A give-back copies the bytes to pages elsewhere, takes the range down (the Vulkan free that
// leaves a hole), and puts pages with the bytes back. During it a reader thread checks the words and a writer thread bumps a counter in the last page; a fault in the
// range while the swap runs waits until it ends and retries (as vka_mem.c swap_fault does).
// The copy path (fresh read-write zero pages, then the copy) runs in a forked child with a pause between the two steps and must be caught: the reader sees a zero or the
// writer's bump is lost, so the test is shown to see the window. The move path must lose nothing over many give-backs, and must put each piece's protection back
// (a read-only piece in the middle refuses a write, a PROT_NONE piece refuses a read). Also the pieces' arithmetic. Linux and Android (build with the NDK's clang and
// run on the phone: make -C dm/host/tests android-gbmove, or see the build line there)
#include "../../gfx/vk_android/vka_gbmove.h"
#include <pthread.h>
#include <setjmp.h>
#include <signal.h>
#include <stdatomic.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/wait.h>

enum { NPG = 64 };
static size_t PG;
static uint8_t *range;
static _Atomic int in_swap, stop, probing;
static _Atomic long zeros_seen, lost_writes, reads;
static sigjmp_buf probe_jb;

static int in_range(uintptr_t a) { return a >= (uintptr_t)range && a < (uintptr_t)range + NPG * PG; }
static void on_segv(int sig, siginfo_t *si, void *uc) {
    (void)sig; (void)uc;
    if (atomic_load(&probing)) siglongjmp(probe_jb, 1);
    if (in_range((uintptr_t)si->si_addr)) { while (atomic_load(&in_swap)) sched_yield(); return; }   // swap_fault: wait, retry (a fault the swap's end overtook retries at once; alarm ends a loop)
    static const char m[] = "fault outside the range\n"; write(2, m, sizeof m - 1); _exit(5);
}
static uint64_t pat(size_t w) { return 0x9e3779b97f4a7c15ull * (w + 1) | 1; }
static void fill(void) { volatile uint64_t *p = (volatile uint64_t *)range; for (size_t w = 0; w < (NPG - 1) * PG / 8; w++) p[w] = pat(w); }

static void *reader(void *u) {
    (void)u; volatile uint64_t *p = (volatile uint64_t *)range; size_t nw = (NPG - 1) * PG / 8;
    while (!atomic_load(&stop)) { for (size_t w = 0; w < nw; w += 61) if (p[w] != pat(w)) atomic_fetch_add(&zeros_seen, 1); atomic_fetch_add(&reads, 1); usleep(50); }   // (a thread that touches the range now and then: one always reading would wait in the hole and never meet the window)
    return NULL;
}
static void *writer(void *u) {   // the last page: a counter only this thread writes; a write lost to the copy shows as a counter that went back
    (void)u; volatile uint64_t *c = (volatile uint64_t *)(range + (NPG - 1) * PG);
    for (uint64_t k = 1; !atomic_load(&stop); k++) { if (*c != k - 1) { atomic_fetch_add(&lost_writes, 1); k = *c + 1; } *c = k; usleep(50); }
    return NULL;
}

static int map_fixed(uintptr_t a, size_t n) { return mmap((void *)a, n, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS | MAP_FIXED, -1, 0) == MAP_FAILED; }
static void protect(uintptr_t a, size_t n, int prot) { mprotect((void *)a, n, prot); }
static const vkgb_ops ops = {map_fixed, protect};

// One give-back. copy: the copy path (with a pause in its window); else the move with pieces pc
static int giveback(int copy, const vkgb_piece *pc, int np) {
    size_t n = NPG * PG; uintptr_t lo = (uintptr_t)range;
    atomic_store(&in_swap, 1);
    mprotect(range, n, PROT_READ);   // prot_readonly: writers wait from here
    uint8_t *t = mmap(NULL, n, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
    if (t == MAP_FAILED) return 0;
    memcpy(t, range, n);
    munmap(range, n);   // the Vulkan free: a hole
    int ok = 1;
    if (copy) {
        map_fixed(lo, n); usleep(2000); memcpy(range, t, n); munmap(t, n);
    } else {
        int partial = 0, err = 0;
        ok = vkgb_move_in(t, lo, n, pc, np, &ops, &partial, &err) && !partial;
        if (!ok) fprintf(stderr, "move failed: partial %d errno %d\n", partial, err);
    }
    atomic_store(&in_swap, 0);
    return ok;
}

static int race(int copy, int rounds) {
    vkgb_piece pc[1] = {{(uintptr_t)range, (uintptr_t)range + NPG * PG, VKGB_RW}};
    pthread_t r, w; pthread_create(&r, NULL, reader, NULL); pthread_create(&w, NULL, writer, NULL);
    while (atomic_load(&reads) < 10) sched_yield();
    for (int i = 0; i < rounds; i++) { if (!giveback(copy, pc, 1)) return -1; usleep(200); }
    atomic_store(&stop, 1); pthread_join(r, NULL); pthread_join(w, NULL);
    printf("%s: %d give-backs, %ld reads, %ld wrong words seen, %ld lost writes\n", copy ? "copy path" : "move path", rounds, atomic_load(&reads), atomic_load(&zeros_seen), atomic_load(&lost_writes));
    return atomic_load(&zeros_seen) + atomic_load(&lost_writes) > 0;
}

static int probe(void *a, int write) {   // 1 = the access faulted
    volatile int faulted = 0; atomic_store(&probing, 1);
    if (!sigsetjmp(probe_jb, 1)) { if (write) *(volatile uint8_t *)a = 1; else (void)*(volatile uint8_t *)a; } else faulted = 1;
    atomic_store(&probing, 0); return faulted;
}

static int fails;
#define CHECK(c, ...) do { if (!(c)) { fails++; printf("FAIL %s:%d: ", __FILE__, __LINE__); printf(__VA_ARGS__); printf("\n"); } } while (0)

int main(void) {
    PG = (size_t)sysconf(_SC_PAGESIZE); setvbuf(stdout, NULL, _IONBF, 0); alarm(120);
    struct sigaction sa = {0}; sa.sa_sigaction = on_segv; sa.sa_flags = SA_SIGINFO | SA_NODEFER; sigaction(SIGSEGV, &sa, NULL); sigaction(SIGBUS, &sa, NULL);
    range = mmap(NULL, NPG * PG, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
    if (range == MAP_FAILED) return 2;

    // the pieces: runs with a gap, an unmapped run, neighbours of one protection
    {
        typedef struct { uintptr_t lo, hi; int prot; } run;
        uintptr_t L = 0x10000, H = L + 10 * 0x1000;
        run rs[] = {{L, L + 0x1000, VKGB_RW}, {L + 0x1000, L + 0x3000, PROT_READ}, {L + 0x4000, L + 0x5000, -1}, {L + 0x5000, L + 0x6000, VKGB_RW}, {L + 0x6000, L + 0x8000, PROT_NONE}};
        vkgb_piece pc[16]; int np = vkgb_pieces(L, H, &rs[0].lo, &rs[0].hi, &rs[0].prot, 5, sizeof *rs, pc, 16);
        CHECK(np == 5, "pieces %d, want 5", np);
        if (np == 5) {
            CHECK(pc[0].a == L && pc[0].b == L + 0x1000 && pc[0].prot == VKGB_RW, "piece 0");
            CHECK(pc[1].a == L + 0x1000 && pc[1].b == L + 0x3000 && pc[1].prot == PROT_READ, "piece 1");
            CHECK(pc[2].a == L + 0x3000 && pc[2].b == L + 0x6000 && pc[2].prot == VKGB_RW, "piece 2 (gap, unmapped and read-write joined)");
            CHECK(pc[3].a == L + 0x6000 && pc[3].b == L + 0x8000 && pc[3].prot == PROT_NONE, "piece 3");
            CHECK(pc[4].a == L + 0x8000 && pc[4].b == H && pc[4].prot == VKGB_RW, "piece 4 (the gap at the end)");
        }
        CHECK(vkgb_pieces(L, H, &rs[0].lo, &rs[0].hi, &rs[0].prot, 5, sizeof *rs, pc, 4) == 0, "too many pieces: 0");
        vkgb_piece one[2]; CHECK(vkgb_pieces(L, H, &rs[0].lo, &rs[0].hi, &rs[0].prot, 0, sizeof *rs, one, 2) == 1 && one[0].prot == VKGB_RW, "no runs: one read-write piece");
    }

    // the copy path loses bytes (a child, so its threads and state go with it)
    fill();
    pid_t c = fork();
    if (!c) _exit(race(1, 50) == 1 ? 0 : 1);
    int st = 0; waitpid(c, &st, 0);
    CHECK(WIFEXITED(st) && WEXITSTATUS(st) == 0, "the copy path was not caught: the test does not see the window (status %#x)", st);

    // the move path loses nothing
    fill();
    CHECK(race(0, 1000) == 0, "the move path showed a reader a wrong word or lost a write");

    // protections: read-only and PROT_NONE pieces in the middle
    {
        fill(); uintptr_t lo = (uintptr_t)range;
        vkgb_piece pc[4] = {{lo, lo + 8 * PG, VKGB_RW}, {lo + 8 * PG, lo + 12 * PG, PROT_READ}, {lo + 12 * PG, lo + 13 * PG, PROT_NONE}, {lo + 13 * PG, lo + NPG * PG, VKGB_RW}};
        CHECK(giveback(0, pc, 4), "the move with pieces failed");
        CHECK(!probe(range + 9 * PG, 0) && probe(range + 9 * PG, 1), "read-only piece: a read works, a write faults");
        CHECK(probe(range + 12 * PG, 0), "PROT_NONE piece: a read faults");
        CHECK(!probe(range + 20 * PG, 1), "read-write piece: a write works");
        CHECK(*(uint64_t *)(range + 9 * PG) == pat(9 * PG / 8), "read-only piece kept its bytes");
        CHECK(*(uint64_t *)(range + 20 * PG + 8) == pat((20 * PG + 8) / 8), "read-write piece kept its bytes");
    }
    printf(fails ? "t_android_gbmove: %d FAILED\n" : "t_android_gbmove: OK\n", fails);
    return fails != 0;
}
