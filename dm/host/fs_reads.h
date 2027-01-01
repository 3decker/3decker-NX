// 3DECKER-NX: the last reads the game made of its own files, kept for the crash report. Link's Awakening (player report #585) crashed on a pointer computed from file data that
// looked random, and its log could not tell a file damaged on the phone from memory written over after the read. On a crash the report names the files the registers point into, checks
// their bytes on the phone against the SHA-256 the .nup keeps of each file, and says whether the start of the read is still in memory as it was read.
// No allocation and no lock: fs_reads_dump runs in the crash handler. No POSIX: the unit test (tests/t_fs_reads.c) runs on any host.
#pragma once
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

typedef struct { uint64_t h, off, buf, len, head[2]; } fs_read_rec;   // h: the image handle (IMG_HANDLE); head: the first 16 bytes as read
#define FS_READS 32
#define FS_READ_MIN 0x1000u   // smaller reads are headers and tables: they would push the files out
static fs_read_rec g_fsreads[FS_READS];
static _Atomic uint32_t g_fsreads_n;
// After a read of len bytes at off of file h into buf (buf holds them)
static inline void fs_read_note(uint64_t h, uint64_t off, const void *buf, size_t len) {
    if (len < FS_READ_MIN) return;
    fs_read_rec *r = &g_fsreads[atomic_fetch_add_explicit(&g_fsreads_n, 1, memory_order_relaxed) % FS_READS];
    r->h = 0; r->off = off; r->buf = (uint64_t)(uintptr_t)buf; r->len = len; memcpy(r->head, buf, sizeof r->head); r->h = h;
}

// What a file on the phone is, by its SHA-256
enum { FS_FILE_OK = 1, FS_FILE_DAMAGED = 2, FS_FILE_UNREADABLE = 3, FS_FILE_UNCHECKED = 0 };
typedef int (*fs_pread_fn)(int fd, void *buf, size_t size, uint64_t off);   // 1: all of it read
typedef struct { void (*init)(void *); void (*update)(void *, const void *, size_t); void (*final)(void *, uint8_t out[32]); void *ctx; } fs_sha_fn;
// The raw file [off, off + size) of a .nup (fd) against the SHA-256 in its file records (nf of 0x50 bytes at recs: size +8, extent +0x10, codec +0x40, SHA-256 +0x20;
// peanuts-docs/development/android/NUP.md). tmp: a buffer of tn bytes (a multiple of 0x50)
static int fs_file_check(int fd, fs_pread_fn rd, const fs_sha_fn *sha, uint64_t recs, uint64_t nf, uint64_t off, uint64_t size, uint8_t *tmp, size_t tn) {
    uint8_t want[32] = {0}, got[32]; int found = 0;
    for (uint64_t i = 0; i < nf && !found;) {
        uint64_t n = tn / 0x50; if (n > nf - i) n = nf - i;
        if (!rd(fd, tmp, (size_t)n * 0x50, recs + i * 0x50)) return FS_FILE_UNREADABLE;
        for (uint64_t k = 0; k < n && !found; k++) {
            const uint8_t *r = tmp + k * 0x50; uint64_t s, x; memcpy(&s, r + 8, 8); memcpy(&x, r + 0x10, 8);
            if (s == size && x == off && !r[0x40]) { memcpy(want, r + 0x20, 32); found = 1; }
        }
        i += n;
    }
    int hashed = 0; for (int k = 0; k < 32; k++) hashed |= want[k];
    if (!hashed) return FS_FILE_UNCHECKED;   // no record of it, or one a packer left without a hash
    sha->init(sha->ctx);
    for (uint64_t at = 0; at < size;) {
        size_t n = size - at < tn ? (size_t)(size - at) : tn;
        if (!rd(fd, tmp, n, off + at)) return FS_FILE_UNREADABLE;
        sha->update(sha->ctx, tmp, n); at += n;
    }
    sha->final(sha->ctx, got);
    return memcmp(want, got, 32) ? FS_FILE_DAMAGED : FS_FILE_OK;
}

// The file of a read: its name and size, and its state (FS_FILE_*, checked now), or 0 with why: the reason it was not checked
typedef struct { const char *name; int nlen; uint64_t size; int state; const char *why; } fs_file_info;
typedef int (*fs_info_fn)(uint64_t h, int64_t *budget, fs_file_info *out);   // 0: the file is not mounted any more. budget: the bytes it may still read
typedef int (*fs_peek_fn)(uint64_t a, void *b, size_t n);                    // 0: read (plat_mem_read)
// The newest reads by name and place, in one line: two players' crashes in the same function are the same one when this is, and a file of many (Unreal's .pak) is told by the offset.
// The name without its folders, its extension apart: a report's cleaner takes a path or a file name out of a line (Feedback.java). Names and sizes alone: nothing is read from the file
static void fs_reads_last(fs_info_fn info, FILE *out) {
    uint32_t total = atomic_load(&g_fsreads_n), have = total < FS_READS ? total : FS_READS; int told = 0;
    for (uint32_t i = 0; i < have && told < 6; i++) {
        fs_read_rec r = g_fsreads[(total - 1 - i) % FS_READS]; fs_file_info f = {0}; int64_t none = -1;
        if (!r.h || !info(r.h, &none, &f)) continue;
        int at = f.nlen; while (at && f.name[at - 1] != '/') at--;
        int dot = at; while (dot < f.nlen && f.name[dot] != '.') dot++;
        fprintf(out, "%s%.*s", told++ ? ", " : "[dm] last reads of game files, the newest first: ", dot - at > 48 ? 48 : dot - at, f.name + at);
        if (dot < f.nlen) fprintf(out, " (%.*s)", f.nlen - dot - 1 > 12 ? 12 : f.nlen - dot - 1, f.name + dot + 1);
        fprintf(out, " +%#llx %#llx", (unsigned long long)r.off, (unsigned long long)r.len);
    }
    if (told) fprintf(out, "\n");
}
// The report's lines. x: n register values. The files the registers point into are checked first: the budget is for them, then for the newest others
static void fs_reads_dump(const uint64_t *x, int n, fs_info_fn info, fs_peek_fn peek, FILE *out) {
    static const char *const word[] = {"", "whole on the phone (its SHA-256 matches)", "DAMAGED", "NOT READABLE"};
    uint32_t total = atomic_load(&g_fsreads_n), have = total < FS_READS ? total : FS_READS; int64_t budget = 48 << 20;
    int files = 0, bad = 0, un = 0, told = 0; uint64_t seen[FS_READS]; fs_file_info fi[FS_READS];
    for (int pass = 0; pass < 2; pass++) for (uint32_t i = 0; i < have; i++) {   // newest first
        fs_read_rec r = g_fsreads[(total - 1 - i) % FS_READS]; if (!r.h) continue;
        int reg = -1; for (int k = 0; k < n && reg < 0; k++) if (x[k] >= r.buf && x[k] - r.buf < r.len) reg = k;
        if (pass != (reg < 0)) continue;
        int at = -1; for (int k = 0; k < files && at < 0; k++) if (seen[k] == r.h) at = k;
        if (at >= 0 && reg < 0) continue;
        if (at < 0) {
            fs_file_info f = {0}; if (!info(r.h, &budget, &f)) continue;
            seen[at = files++] = r.h; fi[at] = f; if (!f.state) un++;
            if (f.state >= FS_FILE_DAMAGED) { bad++;
                fprintf(out, "[dm] [RED] fs: the game file %.*s is damaged on this phone: its %llu bytes %s\n", f.nlen, f.name, (unsigned long long)f.size,
                        f.state == FS_FILE_DAMAGED ? "do not match the SHA-256 stored with them" : "cannot be read"); }
        }
        if (reg >= 0 && told < 6) { uint64_t w[2]; told++; const fs_file_info *f = &fi[at];
            int e = peek(r.buf, w, sizeof w);
            fprintf(out, "[dm] file read: x%d is in %.*s, %#llx bytes at +%#llx read into %#llx; the file: %s%s; its first bytes %#llx %#llx, in memory: %s\n", reg, f->nlen, f->name, (unsigned long long)r.len,
                    (unsigned long long)r.off, (unsigned long long)r.buf, f->state ? word[f->state & 3] : "not checked: ", f->state ? "" : f->why ? f->why : "?", (unsigned long long)r.head[0],
                    (unsigned long long)r.head[1], e ? "not readable" : memcmp(w, r.head, sizeof w) ? "CHANGED since the read" : "as read"); }
    }
    fprintf(out, "[dm] file reads: the last %d game files read: %d damaged, %d not checked\n", files, bad, un);
    fs_reads_last(info, out);
}
