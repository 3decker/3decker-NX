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
// The files the game opened last, and the last ones whose first bytes it read as zeros: what fs_stop_check looks at when the game stops itself
#define FS_OPENS 64
#define FS_ZEROS 4
static _Atomic uint64_t g_fsopens[FS_OPENS], g_fszeros[FS_ZEROS];
static _Atomic uint32_t g_fsopens_n, g_fszeros_n;
static inline void fs_open_note(uint64_t h) { atomic_store_explicit(&g_fsopens[atomic_fetch_add_explicit(&g_fsopens_n, 1, memory_order_relaxed) % FS_OPENS], h, memory_order_relaxed); }
static inline void fs_zero_note(uint64_t h, const void *buf, size_t len) {   // the start of a file, 4 to 16 bytes of it
    uint8_t b[16] = {0}; memcpy(b, buf, len < 16 ? len : 16); uint64_t w[2]; memcpy(w, b, 16); if (w[0] | w[1]) return;
    atomic_store_explicit(&g_fszeros[atomic_fetch_add_explicit(&g_fszeros_n, 1, memory_order_relaxed) % FS_ZEROS], h, memory_order_relaxed);
}
// The first 16 bytes of the files read from their start, as the game got them
#define FS_STARTS 64
static struct { _Atomic uint64_t h, w[2]; } g_fsstarts[FS_STARTS];
static _Atomic uint32_t g_fsstarts_n;
static inline void fs_start_note(uint64_t h, const void *buf) {
    uint64_t w[2]; memcpy(w, buf, 16); uint32_t i = atomic_fetch_add_explicit(&g_fsstarts_n, 1, memory_order_relaxed) % FS_STARTS;
    atomic_store(&g_fsstarts[i].h, 0); atomic_store(&g_fsstarts[i].w[0], w[0]); atomic_store(&g_fsstarts[i].w[1], w[1]); atomic_store(&g_fsstarts[i].h, h);
}
// After a read of len bytes at off of file h into buf (buf holds them)
static inline void fs_read_note(uint64_t h, uint64_t off, const void *buf, size_t len) {
    if (!off && len >= 4) fs_zero_note(h, buf, len);
    if (!off && len >= 16) fs_start_note(h, buf);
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
// fs_file_check, one at a time: the check made as the game stops itself and the crash report's share tmp and the hash's state, and another thread can crash during the first. The one that comes second
// does not wait (it may be a signal handler) and says nothing of the file: two at once would call a good file damaged. why NULL ("?" in the lines): a new word there would go in reports with the older line
static _Atomic int g_fs_checking;
static int fs_file_check_alone(int fd, fs_pread_fn rd, const fs_sha_fn *sha, uint64_t recs, uint64_t nf, uint64_t off, uint64_t size, uint8_t *tmp, size_t tn, const char **why) {
    *why = "no stored hash";
    if (atomic_exchange(&g_fs_checking, 1)) { *why = NULL; return FS_FILE_UNCHECKED; }
    int r = fs_file_check(fd, rd, sha, recs, nf, off, size, tmp, tn);
    atomic_store(&g_fs_checking, 0);
    return r;
}

// The file of a read: its name and size, and its state (FS_FILE_*, checked now), or 0 with why: the reason it was not checked
typedef struct { const char *name; int nlen; uint64_t size; int state; const char *why; } fs_file_info;
typedef int (*fs_info_fn)(uint64_t h, int64_t *budget, fs_file_info *out);   // 0: the file is not mounted any more. budget: the bytes it may still read
typedef int (*fs_peek_fn)(uint64_t a, void *b, size_t n);                    // 0: read (plat_mem_read)
// The newest reads by name and place, in one line: two players' crashes in the same function are the same one when this is, and a file of many (Unreal's .pak) is told by the offset.
// The name without its folders, as it is: whatever takes file names out of a log still does. The line stays on the phone (Feedback.java, kind reads). Names and sizes alone: nothing is read from the file
static void fs_reads_last(fs_info_fn info, FILE *out) {
    uint32_t total = atomic_load(&g_fsreads_n), have = total < FS_READS ? total : FS_READS; int told = 0;
    for (uint32_t i = 0; i < have && told < 6; i++) {
        fs_read_rec r = g_fsreads[(total - 1 - i) % FS_READS]; fs_file_info f = {0}; int64_t none = -1;
        if (!r.h || !info(r.h, &none, &f)) continue;
        int at = f.nlen; while (at && f.name[at - 1] != '/') at--;
        fprintf(out, "%s%.*s", told++ ? ", " : "[dm] last reads of game files, the newest first: ", f.nlen - at > 60 ? 60 : f.nlen - at, f.name + at);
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
// Whether said, the game's last words, has the file's name without its folders, whatever its case
static int fs_named(const char *said, const fs_file_info *f) {
    int at = f->nlen; while (at && f->name[at - 1] != '/') at--;
    int n = f->nlen - at; const char *b = f->name + at;
    if (n < 5 || !memchr(b, '.', (size_t)n)) return 0;   // a short name or one without an extension can be any word
    for (const char *s = said; *s; s++) {
        int k = 0; while (k < n && s[k]) { int x = (unsigned char)s[k], y = (unsigned char)b[k]; if (x >= 'A' && x <= 'Z') x += 32; if (y >= 'A' && y <= 'Z') y += 32; if (x != y) break; k++; }
        if (k == n) return 1;
    }
    return 0;
}
// Whether the name ends in .utoc: the table of an Unreal container
static int fs_is_utoc(const fs_file_info *f) { return f->nlen > 5 && !memcmp(f->name + f->nlen - 5, ".utoc", 5); }
// Whether a table began with other bytes than every version's when the game read it last: 0 also when its start is not kept
static int fs_utoc_bad(uint64_t h) {
    uint32_t total = atomic_load(&g_fsstarts_n), have = total < FS_STARTS ? total : FS_STARTS;
    for (uint32_t i = 0; i < have; i++) {
        uint32_t k = (total - 1 - i) % FS_STARTS; if (atomic_load(&g_fsstarts[k].h) != h) continue;
        uint64_t w[2] = {atomic_load(&g_fsstarts[k].w[0]), atomic_load(&g_fsstarts[k].w[1])};
        return atomic_load(&g_fsstarts[k].h) == h && memcmp(w, "-==--==--==--==-", 16) != 0;
    }
    return 0;
}
// The game stopped itself: the file it names in its last words, else the last ones it read zeros from (two at most), against the SHA-256 kept with each. Never the whole game: budget is
// the bytes it may read, and a larger file stays unchecked. Mortal Kombat 11 (player reports #8143, #3048): "Please recook: (../Asset/X.xxx)", TeamFourCC 0: the copy had zeros there.
// Unreal's "I/O Error ' (Not Found)'" names none: a part is in no container it could open, and it says nothing when it leaves one out. Mortal Kombat 1 1.29.0 (#3126, #3716): the first part
// it looks for, the name table, is in global.utoc. Then the tables it opened are looked at (four at most), by their SHA-256 and by how they begin: a game read from its dump has no SHA-256.
// A table that matches and still began with other bytes is not damage here: our read went wrong, or the original was bad already, and importing again would change nothing.
// A damaged file gets the line of fs_reads_dump, which the launcher reads (LogDigest). 1: one was found
static int fs_stop_check(const char *said, int64_t budget, fs_info_fn info, FILE *out) {
    static const char *const word[] = {"not checked: ", "as it was imported (its SHA-256 matches)", "damaged", "not readable"};
    uint64_t pick[6]; int n = 0, named = 0, tables = 0; uint32_t total = atomic_load(&g_fsopens_n), have = total < FS_OPENS ? total : FS_OPENS;
    for (uint32_t i = 0; said && i < have && !n; i++) {
        uint64_t h = atomic_load(&g_fsopens[(total - 1 - i) % FS_OPENS]); fs_file_info f = {0}; int64_t none = -1;
        if (h && info(h, &none, &f) && fs_named(said, &f)) { pick[n++] = h; named = 1; }
    }
    total = atomic_load(&g_fszeros_n); have = total < FS_ZEROS ? total : FS_ZEROS;
    for (uint32_t i = 0; i < have && !named && n < 2; i++) { uint64_t h = atomic_load(&g_fszeros[(total - 1 - i) % FS_ZEROS]); if (h && !(n && pick[0] == h)) pick[n++] = h; }
    const int look = said && !named && strstr(said, "I/O Error"); total = atomic_load(&g_fsopens_n); have = total < FS_OPENS ? total : FS_OPENS;
    for (uint32_t i = 0; look && i < have && tables < 4; i++) {
        uint64_t h = atomic_load(&g_fsopens[(total - 1 - i) % FS_OPENS]); fs_file_info f = {0}; int64_t none = -1; int twice = 0;
        for (int k = 0; k < n; k++) twice |= pick[k] == h;
        if (h && !twice && info(h, &none, &f) && fs_is_utoc(&f)) { pick[n++] = h; tables++; }
    }
    int bad = 0;
    for (int i = 0; i < n; i++) {
        fs_file_info f = {0}; if (!info(pick[i], &budget, &f)) continue;
        const int start = look && fs_is_utoc(&f) && fs_utoc_bad(pick[i]);
        if (start && f.state == FS_FILE_UNCHECKED) { bad = 1;
            fprintf(out, "[dm] [RED] fs: the game file %.*s is damaged on this phone: its first bytes are not those of an Unreal container\n", f.nlen, f.name); continue; }
        if (f.state >= FS_FILE_DAMAGED) { bad = 1;
            fprintf(out, "[dm] [RED] fs: the game file %.*s is damaged on this phone: its %llu bytes %s\n", f.nlen, f.name, (unsigned long long)f.size,
                    f.state == FS_FILE_DAMAGED ? "do not match the SHA-256 stored with them" : "cannot be read"); }
        else fprintf(out, "[dm] fs: the game stopped; %s: %s%s\n", named ? "the file it names" : look && fs_is_utoc(&f) ? "a container's table" : "a file whose first bytes it read as zeros", word[f.state & 3], f.state ? start ? ", but the game got other first bytes than a container's" : "" : f.why ? f.why : "?");
    }
    return bad;
}
