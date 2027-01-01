// The game's code as its file has it, for a companion's reads (peanuts.c; GPL-3.0-or-later). The process runs each module rewritten (dm/tools/patch_nso.py: x18 sites, cuts,
// patches), so the bytes in memory differ from the file's at the runs of <module>.changed.tsv; <module>.orig.bin has the file's bytes of those runs, in the table's order.
// main has one table, loaded at the start. An extra module (an NRO: nro<i>) gets its own the first time something reads its code: a game can have over a thousand of them
// (Final Fantasy X/X-2), and most games have none. Plain C over stdio, so dm/host/tests/t_peanuts_origcode.c runs it on a PC.
#pragma once
#include <fcntl.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

typedef struct { uint64_t a; uint32_t len, pos; int ordered; } orig_run;   // ordered: exclusive loads and stores that only gained their ordering (the table's o runs)
typedef struct { orig_run *r; int n; uint8_t *bytes; uint64_t lo, hi; } orig_table;   // n 0: no table
enum { ORIG_OK, ORIG_NO_TABLE, ORIG_NO_BYTES, ORIG_WRONG_SIZE, ORIG_NO_MEMORY };

// The table of one module at base: ORIG_OK, or why there is none (t stays empty, *runs and *size still say what the list asks for)
static int orig_load(orig_table *t, const char *dir, const char *name, uint64_t base, int *runs, uint32_t *size) {
    char p[1100], line[128]; int cap = 0, n = 0; orig_run *r = NULL; uint32_t pos = 0;
    *runs = 0; *size = 0;
    snprintf(p, sizeof p, "%s/%s.changed.tsv", dir, name);
    FILE *f = fopen(p, "r"); if (!f) return ORIG_NO_TABLE;
    while (fgets(line, sizeof line, f)) {
        if (line[0] == '#') continue;
        char *e; uint64_t off = strtoull(line, &e, 16); if (e == line) continue;
        uint64_t len = strtoull(e, NULL, 16); if (!len || len > (1u << 24)) continue;
        if (n == cap) { cap = cap ? cap * 2 : 1024; orig_run *nr = realloc(r, (size_t)cap * sizeof *r); if (!nr) { free(r); fclose(f); return ORIG_NO_MEMORY; } r = nr; }
        r[n++] = (orig_run){base + off, (uint32_t)len, pos, strstr(e, "\to") != NULL}; pos += (uint32_t)len;
    }
    fclose(f);
    *runs = n; *size = pos;
    if (!n) { free(r); return ORIG_NO_TABLE; }   // nothing of it was rewritten: memory has the file's bytes
    snprintf(p, sizeof p, "%s/%s.orig.bin", dir, name);
    int fd = open(p, O_RDONLY); if (fd < 0) { free(r); return ORIG_NO_BYTES; }
    uint8_t *b = malloc(pos); ssize_t got = b ? read(fd, b, pos) : -1; char one; int more = b && read(fd, &one, 1) == 1;
    close(fd);
    if (got != (ssize_t)pos || more) { int none = !b; free(b); free(r); return none ? ORIG_NO_MEMORY : ORIG_WRONG_SIZE; }
    *t = (orig_table){r, n, b, r[0].a, r[n - 1].a + r[n - 1].len};
    return ORIG_OK;
}
static int orig_first_after(const orig_table *t, uint64_t addr) {   // the first rewritten run that ends after addr (n when none does)
    int lo = 0, hi = t->n;
    while (lo < hi) { int mid = (lo + hi) / 2; if (t->r[mid].a + t->r[mid].len <= addr) lo = mid + 1; else hi = mid; }
    return lo;
}
static void orig_apply(const orig_table *t, uint64_t addr, uint8_t *buf, size_t len) {   // buf holds [addr, addr + len) as memory has it
    if (!t->n || addr >= t->hi || addr + len <= t->lo) return;
    for (int i = orig_first_after(t, addr); i < t->n && t->r[i].a < addr + len; i++) {
        uint64_t a = t->r[i].a > addr ? t->r[i].a : addr, b = t->r[i].a + t->r[i].len < addr + len ? t->r[i].a + t->r[i].len : addr + len;
        memcpy(buf + (a - addr), t->bytes + t->r[i].pos + (a - t->r[i].a), (size_t)(b - a));
    }
}
// Whether a direct pointer to [addr, addr + len) would show rewritten code: the caller then reads instead
static int orig_covers(const orig_table *t, uint64_t addr, size_t len) { return t->n && addr < t->hi && addr + len > (t->lo & ~(uint64_t)0xfff); }

// The extra modules: where each one's code is, by address, and its table once it was asked for. Filled once (orig_extra_add, orig_extra_ready) before any read
typedef struct { uint64_t lo, hi; char name[16]; _Atomic int looked; orig_table t; } orig_extra;
typedef struct { orig_extra *m; int n, cap; const char *dir; void (*said)(const char *name, int why, int runs, uint32_t size); pthread_mutex_t mu; } orig_extras;
static int orig_extra_add(orig_extras *x, const char *name, uint64_t code, uint64_t end) {
    if (end <= code) return 0;
    if (x->n == x->cap) { int c = x->cap ? x->cap * 2 : 16; orig_extra *m = realloc(x->m, (size_t)c * sizeof *m); if (!m) return 0; x->m = m; x->cap = c; }
    orig_extra *e = &x->m[x->n++]; memset(e, 0, sizeof *e);
    e->lo = code; e->hi = end; snprintf(e->name, sizeof e->name, "%s", name);
    return 1;
}
static int orig_extra_cmp(const void *a, const void *b) { uint64_t x = ((const orig_extra *)a)->lo, y = ((const orig_extra *)b)->lo; return x < y ? -1 : x > y; }
static void orig_extra_ready(orig_extras *x) { if (x->n) qsort(x->m, (size_t)x->n, sizeof *x->m, orig_extra_cmp); }
static int orig_extra_first(const orig_extras *x, uint64_t addr) {   // the first module whose code ends after addr
    int lo = 0, hi = x->n;
    while (lo < hi) { int mid = (lo + hi) / 2; if (x->m[mid].hi <= addr) lo = mid + 1; else hi = mid; }
    return lo;
}
static const orig_table *orig_extra_table(orig_extras *x, orig_extra *e) {
    if (!atomic_load_explicit(&e->looked, memory_order_acquire)) {
        pthread_mutex_lock(&x->mu);
        if (!atomic_load_explicit(&e->looked, memory_order_relaxed)) {
            int runs; uint32_t size; int why = orig_load(&e->t, x->dir, e->name, e->lo, &runs, &size);
            if (x->said) x->said(e->name, why, runs, size);
            atomic_store_explicit(&e->looked, 1, memory_order_release);
        }
        pthread_mutex_unlock(&x->mu);
    }
    return &e->t;
}
static void orig_extra_apply(orig_extras *x, uint64_t addr, uint8_t *buf, size_t len) {
    if (!x->n || addr >= x->m[x->n - 1].hi || addr + len <= x->m[0].lo) return;
    for (int i = orig_extra_first(x, addr); i < x->n && x->m[i].lo < addr + len; i++) orig_apply(orig_extra_table(x, &x->m[i]), addr, buf, len);
}
static int orig_extra_covers(orig_extras *x, uint64_t addr, size_t len) {
    if (!x->n || addr >= x->m[x->n - 1].hi || addr + len <= x->m[0].lo) return 0;
    for (int i = orig_extra_first(x, addr); i < x->n && x->m[i].lo < addr + len; i++) if (orig_covers(orig_extra_table(x, &x->m[i]), addr, len)) return 1;
    return 0;
}
