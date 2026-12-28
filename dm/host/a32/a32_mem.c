/* See a32_mem.h. */
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/prctl.h>
#include <unistd.h>
#include "a32_mem.h"

#define TOP 0x100000000ull

static int by_size(const void *a, const void *b) {
    const a32_gap *x = a, *y = b;
    uint32_t sx = x->hi - x->lo, sy = y->hi - y->lo;
    return sx < sy ? 1 : sx > sy ? -1 : (x->lo > y->lo) - (x->lo < y->lo);
}

int a32_mem_gaps(a32_gap *out, int max) {
    FILE *f = fopen("/proc/self/maps", "r");
    if (!f) return 0;
    int n = 0;
    unsigned long long prev = A32_MEM_FLOOR, lo, hi;
    char line[512];
    for (;;) {
        int got = fgets(line, sizeof line, f) && sscanf(line, "%llx-%llx", &lo, &hi) == 2;
        if (!got) lo = hi = TOP;
        if (lo > prev && prev < TOP && n < max) {
            unsigned long long end = lo < TOP ? lo : TOP;
            if (end > prev) out[n++] = (a32_gap){(uint32_t)prev, end == TOP ? 0xFFFFF000u : (uint32_t)end};
        }
        if (hi > prev) prev = hi;
        if (!got || prev >= TOP) break;
    }
    fclose(f);
    qsort(out, (size_t)n, sizeof *out, by_size);
    return n;
}

int a32_mem_has_sentinel(void) {
    FILE *f = fopen("/proc/self/maps", "r");
    if (!f) return 0;
    char line[512], prot[8]; unsigned long long lo, hi; int is = 0;
    while (!is && fgets(line, sizeof line, f))
        is = sscanf(line, "%llx-%llx %7s", &lo, &hi, prot) == 3 && lo == A32_ART_SENTINEL && hi - lo == (unsigned long long)sysconf(_SC_PAGESIZE) && !strncmp(prot, "---p", 4);
    fclose(f);
    return is;
}
int a32_mem_drop_sentinel(void) { return a32_mem_has_sentinel() && !munmap((void *)(uintptr_t)A32_ART_SENTINEL, (size_t)sysconf(_SC_PAGESIZE)); }

/* /proc/self/pagemap, or -1. Its mode is 0400 and its owner is root while the process is not dumpable, which is every app that is not debuggable: the published APK cannot open
   it and a debuggable build can (reports' "file-backed pools: ... pagemap not readable"). The flag is set for the open alone, as Android's own crash handler does, and put back */
static int pagemap_open(void) {
    int fd = open("/proc/self/pagemap", O_RDONLY | O_CLOEXEC);
    if (fd >= 0 || errno != EACCES || prctl(PR_GET_DUMPABLE, 0, 0, 0, 0) == 1 || prctl(PR_SET_DUMPABLE, 1, 0, 0, 0)) return fd;
    fd = open("/proc/self/pagemap", O_RDONLY | O_CLOEXEC);
    int e = errno; prctl(PR_SET_DUMPABLE, 0, 0, 0, 0); errno = e;
    return fd;
}

/* The lowest address from which [that, hi) has no page in memory or swapped out, lo at the least (/proc/self/pagemap: bits 63 and 62), read from the top down.
   Without pagemap (*how 0): mincore, which sees only the pages in memory */
static uint64_t untouched_from(uint64_t lo, uint64_t hi, int *how) {
    uint64_t pg = (uint64_t)sysconf(_SC_PAGESIZE), e[512];
    int fd = pagemap_open();
    *how = fd >= 0;
    while (hi > lo) {
        size_t n = (size_t)((hi - lo) / pg); if (n > 512) n = 512;
        uint64_t at = hi - n * pg; int touched = -1;
        if (fd >= 0) {
            if (pread(fd, e, n * 8, (off_t)(at / pg * 8)) != (ssize_t)(n * 8)) break;
            for (size_t i = n; i-- > 0 && touched < 0;) if (e[i] >> 62) touched = (int)i;
        } else {
            unsigned char v[512];
            if (mincore((void *)(uintptr_t)at, n * pg, v)) break;
            for (size_t i = n; i-- > 0 && touched < 0;) if (v[i] & 1) touched = (int)i;
        }
        if (touched >= 0) { hi = at + (uint64_t)(touched + 1) * pg; break; }
        hi = at;
    }
    if (fd >= 0) close(fd);
    return hi;
}

uint64_t a32_mem_touched(uint32_t lo, uint32_t size, int *how) {
    uint64_t pg = (uint64_t)sysconf(_SC_PAGESIZE), e[512], got = 0, at = lo, hi = (uint64_t)lo + size;
    int fd = pagemap_open(), h = fd >= 0;
    if (how) *how = h;
    while (at < hi) {
        size_t n = (size_t)((hi - at) / pg); if (n > 512) n = 512; if (!n) break;
        if (fd >= 0) {
            if (pread(fd, e, n * 8, (off_t)(at / pg * 8)) != (ssize_t)(n * 8)) break;
            for (size_t i = 0; i < n; i++) if (e[i] >> 62) got += pg;
        } else {
            unsigned char v[512];
            if (mincore((void *)(uintptr_t)at, n * pg, v)) { at += n * pg; continue; }   /* a part not mapped (given back): none of it in memory */
            for (size_t i = 0; i < n; i++) if (v[i] & 1) got += pg;
        }
        at += n * pg;
    }
    if (fd >= 0) close(fd);
    return got;
}

#define LOS_NAME "[anon:dalvik-free list large object space]"
#define LOS_STEP 0x200000u

uint32_t a32_mem_take_los(uint32_t want, uint32_t min, char *why, size_t why_size) {
    a32_gap g[256]; FILE *f; char tmp[8];
    if (!why || !why_size) { why = tmp; why_size = sizeof tmp; }
    *why = 0;
    if (!a32_mem_gaps(g, 256) || !(f = fopen("/proc/self/maps", "r"))) { snprintf(why, why_size, "/proc/self/maps unreadable"); return 0; }
    char line[512], below[512] = "", los[512] = ""; unsigned long long lo, hi, llo = 0, lhi = 0; int adjacent = 0;
    while (fgets(line, sizeof line, f)) {
        if (sscanf(line, "%llx-%llx", &lo, &hi) != 2) continue;
        line[strcspn(line, "\n")] = 0;
        int is = strstr(line, LOS_NAME) != NULL;
        if (hi == g[0].lo) { snprintf(below, sizeof below, "%s", line); adjacent = is; }
        if (is && (!*los || hi == g[0].lo)) { snprintf(los, sizeof los, "%s", line); llo = lo; lhi = hi; }
    }
    fclose(f);
    if (!adjacent) {
        snprintf(why, why_size, "below the largest free range (%#x) lies %s; the large object space: %s", g[0].lo, *below ? below : "nothing", *los ? los : "none below 4 GB");
        return 0;
    }
    uint64_t cap = want, half = (lhi - llo) / 2;
    if (cap > half) cap = half;
    cap &= ~(uint64_t)(LOS_STEP - 1);
    int how; uint64_t from = untouched_from(lhi - cap, lhi, &how), take = (lhi - from) & ~(uint64_t)(LOS_STEP - 1);
    if (!cap || take < min) {
        snprintf(why, why_size, "%s: %llu MB of it, its upper %llu MB at most (half), %llu MB of its top untouched (%s), %u MB the least taken", los,
                 (lhi - llo) >> 20, (unsigned long long)(cap >> 20), (unsigned long long)((lhi - from) >> 20), how ? "pagemap" : "mincore, no pagemap", min >> 20);
        return 0;
    }
    if (munmap((void *)(uintptr_t)(lhi - take), (size_t)take)) { snprintf(why, why_size, "%s: munmap of its upper %llu MB failed", los, (unsigned long long)(take >> 20)); return 0; }
    if (take < want) snprintf(why, why_size, "%s: %llu MB of it, %llu MB of its top taken (%s)", los, (lhi - llo) >> 20, (unsigned long long)(take >> 20), how ? "pagemap" : "mincore, no pagemap");
    return (uint32_t)take;
}

#define REGION_NAME "[anon:dalvik-main space (region space)]"

int a32_mem_region_tail(uint32_t keep, uint32_t *lo, uint32_t *hi, const char **why) {
    const char *none; if (!why) why = &none;
    *why = "/proc/self/maps unreadable";
    FILE *f = fopen("/proc/self/maps", "r"); if (!f) return 0;
    char line[512]; unsigned long long a, b, flo = 0, fhi = 0; int n = 0;
    while (fgets(line, sizeof line, f)) if (strstr(line, REGION_NAME) && sscanf(line, "%llx-%llx", &a, &b) == 2) { flo = a; fhi = b; n++; }
    fclose(f);
    *why = !n ? "there is none" : n > 1 ? "it is more than one mapping" : "it is not below 4 GB, or not much larger than what the runtime keeps";
    if (n != 1 || fhi > TOP || fhi - flo < (unsigned long long)keep + 0x4000000u) return 0;   /* one mapping, as the runtime makes it; under 64 MB past keep is not worth it */
    int how; uint64_t from = untouched_from(flo + keep, fhi, &how);
    *why = !how ? "/proc/self/pagemap cannot be read" : "its end was in use";
    if (!how || from != flo + keep) return 0;
    *why = "";
    *lo = (uint32_t)from; *hi = fhi == TOP ? 0xFFFFF000u : (uint32_t)fhi;
    return 1;
}

int a32_mem_give_back(uint32_t lo, uint32_t hi) { return hi > lo && !munmap((void *)(uintptr_t)lo, hi - lo); }

static int by_lo(const void *a, const void *b) { const a32_gap *x = a, *y = b; return (x->lo > y->lo) - (x->lo < y->lo); }
uint32_t a32_mem_largest_joined(a32_gap *f, int n) {
    uint32_t best = 0, lo = 0, hi = 0;
    qsort(f, (size_t)n, sizeof *f, by_lo);
    for (int i = 0; i < n; i++) {
        if (!hi || f[i].lo > hi) { lo = f[i].lo; hi = f[i].hi; } else if (f[i].hi > hi) hi = f[i].hi;
        if (hi - lo > best) best = hi - lo;
    }
    return best;
}

a32_after a32_mem_after(const a32_gap *f, int n, a32_gap page, int before, const a32_block *b, int m) {
    a32_gap g[A32_AFTER_MAX + 1]; a32_after r = {0, 0, 0};
    if (n < 1 || m < 0 || n + m > A32_AFTER_MAX) return r;
    memcpy(g, f, (size_t)n * sizeof *g);
    for (int j = 0; j <= m; j++) {
        if (j == before) {   /* the page is given back: one range with those that touch it */
            g[n++] = page; qsort(g, (size_t)n, sizeof *g, by_lo);
            int k = 0;
            for (int i = 1; i < n; i++) if (g[i].lo <= g[k].hi) { if (g[i].hi > g[k].hi) g[k].hi = g[i].hi; } else g[++k] = g[i];
            n = k + 1;
        }
        if (j == m) break;
        int at = -1; uint32_t a = 0;   /* as a32_mem_reserve: the smallest range it fits in, the highest of equal ones */
        for (int i = 0; i < n; i++) {
            uint64_t lo = ((uint64_t)g[i].lo + b[j].align - 1) & ~(uint64_t)(b[j].align - 1); uint32_t sz = g[i].hi - g[i].lo;
            if (lo + b[j].size > g[i].hi) continue;
            if (at < 0 || sz < g[at].hi - g[at].lo || (sz == g[at].hi - g[at].lo && g[i].lo > g[at].lo)) { at = i; a = (uint32_t)lo; }
        }
        if (at < 0) return r;
        g[n++] = (a32_gap){a + b[j].size, g[at].hi}; g[at].hi = a;
    }
    for (int i = 0; i < n; i++) {
        uint32_t sz = g[i].hi - g[i].lo;
        if (sz > r.size) { r.second = r.size; r.size = sz; r.lo = g[i].lo; } else if (sz > r.second) r.second = sz;
    }
    return r;
}

int a32_mem_sentinel_first(const a32_gap *f, int n, a32_gap page, uint32_t enough, uint32_t spare, a32_after *was, a32_after *now) {
    static const a32_block k[] = {{A32_BRIDGE_SIZE, 0x10000}, {A32_PROXIES_SIZE, 0x10000}, {A32_MODULES_ROOM, 0x200000},
                                  {A32_STACK_REGION, 0x200000}, {A32_ALIAS_REGION, 0x200000}, {A32_HOST_ROOM, 0x10000}};
    enum { M = sizeof k / sizeof *k, STEP = 0x200000 };
    *was = a32_mem_after(f, n, page, 2, k, M); *now = a32_mem_after(f, n, page, 0, k, M);
    if (!was->size || was->size >= enough || now->size < was->size + STEP) return 0;
    if (now->lo != was->lo && now->size - was->size < A32_LOS_WANT) return 0;
    return now->second >= spare || now->second >= was->second;
}

uint32_t a32_mem_reserve(uint32_t size, uint32_t align) {
    if (!size || !align || (align & (align - 1))) return 0;
    for (int tries = 0; tries < 8; tries++) {   /* another thread may map into a range between reading maps and mmap */
        a32_gap g[256];
        int n = a32_mem_gaps(g, 256), raced = 0;
        for (int i = n - 1; i >= 0; i--) {   /* the smallest range it fits in: the largest one is the game's heap */
            uint64_t a = ((uint64_t)g[i].lo + align - 1) & ~(uint64_t)(align - 1);
            if (a + size > g[i].hi) continue;
            void *p = mmap((void *)(uintptr_t)a, size, PROT_NONE, MAP_PRIVATE | MAP_ANONYMOUS | MAP_NORESERVE | MAP_FIXED_NOREPLACE, -1, 0);
            if (p == (void *)(uintptr_t)a) return (uint32_t)a;
            if (p != MAP_FAILED) munmap(p, size);   /* an old kernel without NOREPLACE placed it elsewhere */
            if (p == MAP_FAILED && errno == EEXIST) { raced = 1; break; }
        }
        if (!raced) return 0;
    }
    return 0;
}

int a32_mem_commit(uint32_t addr, uint32_t size, int prot) {
    return mprotect((void *)(uintptr_t)addr, size, prot);
}
