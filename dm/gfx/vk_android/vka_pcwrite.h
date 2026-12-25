// 3DECKER-NX: a pipeline cache file written in pieces with rests while the game runs (DM_VK_PCACHE_PACE), after Banana Native 6b8b20700 and 80b04b6e2 (MIT, NOTICE).
// A save gave the storage the whole file at once: 110 MB kept their microSD card busy for 3-9 s, and a game thread that read a file meanwhile stood still behind it (freezes
// of 1-7 s, their measurement; not measured here). The file is still a temporary one, synced and renamed by the caller: only how its bytes get there changes.
// Added here: the file systems that stand in front of another one (FUSE, sdcardfs), where sync_file_range waits for nothing, and the copy's pages given back as they are written.
// The same file in vk_android and vk_android_mali (dm/tools/tests/test_pcache_pace.py)
#ifndef VKA_PCWRITE_H
#define VKA_PCWRITE_H
#include <errno.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <time.h>
#include <unistd.h>
#ifdef __linux__
#include <sys/mman.h>
#include <sys/syscall.h>
#include <sys/vfs.h>
#endif

enum { VKA_PCW_PIECE = 1 << 20 };
// pct: the share of the time meant for writing (1-99; anything else: all at once). A target, not a bound: a rest is 1 s at most. *hurry (may be NULL) above 0: a thread waits
// for this write, no more rests. drop: nobody reads the data after this write, its pages are given back piece by piece. paced_ns: out, the time the pieces and rests took
typedef struct { int pct; _Atomic int *hurry; int drop; uint64_t paced_ns; } vka_pcw_pace;

static inline uint64_t vka_pcw_now(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return (uint64_t)t.tv_sec * 1000000000ull + (uint64_t)t.tv_nsec; }
static inline int vka_pcw_paces(const vka_pcw_pace *p) { return p && p->pct > 0 && p->pct < 100 && !(p->hurry && atomic_load(p->hurry) > 0); }
// The rest after a piece that took took_ns: the piece is pct of both together; 2 ms to 1 s
static inline uint64_t vka_pcw_rest_ns(uint64_t took_ns, int pct) {
    if (pct < 1 || pct > 99) return 0;
    uint64_t r = took_ns / (uint64_t)pct * (uint64_t)(100 - pct);
    return r < 2000000ull ? 2000000ull : r > 1000000000ull ? 1000000000ull : r;
}
// Seconds the next save keeps from one whose pieces took paced_ns: four times as long, so a slow card is not written all the time (a fast storage: 0), 10 minutes at most
static inline int vka_pcw_gap_s(uint64_t paced_ns) { uint64_t s = paced_ns / 250000000ull; return s > 600 ? 600 : (int)s; }
// One piece on the storage: 1, or 0 when the storage refused it. A system or file system without the call writes when it likes, as before: 1
static inline int vka_pcw_sync(int fd, size_t at, size_t n) {
#if defined(__linux__) && defined(SYS_sync_file_range)
    struct statfs fs;
    if (!fstatfs(fd, &fs) && ((uint32_t)fs.f_type == 0x65735546u || (uint32_t)fs.f_type == 0x5dca2df5u)) {   // FUSE, sdcardfs: the pages wait in the file system below
        int r; do r = fdatasync(fd); while (r && errno == EINTR);
        return !r || errno == EINVAL || errno == ENOSYS;
    }
    while (syscall(SYS_sync_file_range, fd, (long long)at, (long long)n, 7u)) {   // WAIT_BEFORE | WRITE | WAIT_AFTER
        if (errno == EINTR) continue;
        return errno == ENOSYS || errno == EINVAL || errno == ESPIPE || errno == EOPNOTSUPP || errno == EPERM;
    }
#else
    (void)fd; (void)at; (void)n;
#endif
    return 1;
}
static inline void vka_pcw_drop(const void *data, size_t from, size_t to) {   // whole pages only, those of [from, to) of data
#ifdef __linux__
    uintptr_t pg = (uintptr_t)sysconf(_SC_PAGESIZE), a = ((uintptr_t)data + from + pg - 1) & ~(pg - 1), b = ((uintptr_t)data + to) & ~(pg - 1);
    if (b > a) madvise((void *)a, b - a, MADV_DONTNEED);
#else
    (void)data; (void)from; (void)to;
#endif
}
// data to f, all of it: 1. In pieces while p asks for it, what is left at once as soon as it does not. The caller flushes, syncs, closes and renames
static inline int vka_pcw_write(FILE *f, const void *data, size_t len, vka_pcw_pace *p) {
    const char *d = data; size_t at = 0, dropped = 0;
    while (len - at > VKA_PCW_PIECE && vka_pcw_paces(p)) {
        uint64_t t0 = vka_pcw_now();
        if (fwrite(d + at, 1, VKA_PCW_PIECE, f) != VKA_PCW_PIECE || fflush(f) || !vka_pcw_sync(fileno(f), at, VKA_PCW_PIECE)) return 0;
        at += VKA_PCW_PIECE;
        if (p->drop) { vka_pcw_drop(d, dropped, at); dropped = at & ~(size_t)0xffff; }   // (a page the piece ended in goes with the next)
        uint64_t t = vka_pcw_now(), end = t + vka_pcw_rest_ns(t - t0, p->pct);
        while ((t = vka_pcw_now()) < end && vka_pcw_paces(p)) {   // short sleeps: a hurry is seen within 10 ms
            uint64_t left = end - t; struct timespec ts = {0, (long)(left > 10000000ull ? 10000000ull : left)}; nanosleep(&ts, NULL);
        }
        p->paced_ns += vka_pcw_now() - t0;
    }
    return at == len || fwrite(d + at, 1, len - at, f) == len - at;
}
#endif
