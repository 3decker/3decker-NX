// 3DECKER-NX: the last of its own files the game asked for and did not get (for the crash report and a player's report), and how many Unreal containers it opened (for the lines
// before its own abort). Mortal Kombat 1 1.29.0 (reports #3126, #2166, #2177) stopped at the start with "I/O Error ' (Not Found)'": Unreal gives no name there, and a miss is
// otherwise logged under DM_FS alone (games probe for files all the time). The caller says which names go in: hle_fs.c, by the mount the open came through. Written by any thread,
// read without a lock: fs_missing_text runs in the crash handler. No POSIX: the unit test (tests/t_fs_missing.c) runs on any host.
#pragma once
#include <pthread.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#define FS_MISS 5
#define FS_MISS_LEN 96   // bytes of one name with its end: a longer one keeps its last part, which names the file
#define FS_MISS_HEAD "game files not found, the newest first: "   // Feedback.java reads it back (GAME_FILES)
#define FS_MISS_TEXT (FS_MISS * (FS_MISS_LEN + 3))
#define FS_CONT 6
typedef struct { _Atomic uint32_t seq; _Atomic uint64_t at, w[FS_MISS_LEN / 8]; } fs_miss;   // seq: 0 empty, odd while it is written; at: when it was asked for last
typedef struct { fs_miss f[FS_MISS]; _Atomic uint64_t n; char c[FS_CONT][64]; unsigned nc; pthread_mutex_t mu; } fs_missing;
#define FS_MISSING_INIT { .mu = PTHREAD_MUTEX_INITIALIZER }
// root: "romfs:/" or "dlc:/", what the mount is (the name the game gave it stays out); rest: the path after the mount's name
static inline void fs_missing_note(fs_missing *m, const char *root, const char *rest) {
    char b[FS_MISS_LEN] = {0}; uint64_t w[FS_MISS_LEN / 8]; size_t k = strlen(root), room = sizeof b - 1 - k, l;
    while (*rest == '/' || *rest == '\\') rest++;
    if (!(l = strlen(rest))) return;
    memcpy(b, root, k);
    if (l > room) { memcpy(b + k, "...", 3); k += 3; rest += l - (room - 3); }
    for (; *rest; rest++) { unsigned char c = (unsigned char)*rest; b[k++] = c == '\\' ? '/' : c < 0x20 || c > 0x7e || strchr("|<>\"`", c) ? '?' : (char)c; }
    memcpy(w, b, sizeof w);
    pthread_mutex_lock(&m->mu);
    uint64_t at = atomic_load_explicit(&m->n, memory_order_relaxed) + 1; fs_miss *to = &m->f[0];
    for (int i = 0; i < FS_MISS; i++) {
        fs_miss *f = &m->f[i]; int same = atomic_load_explicit(&f->seq, memory_order_relaxed) != 0;
        for (size_t j = 0; same && j < FS_MISS_LEN / 8; j++) same = atomic_load_explicit(&f->w[j], memory_order_relaxed) == w[j];
        if (same) { to = f; goto have; }
        if (atomic_load_explicit(&f->at, memory_order_relaxed) < atomic_load_explicit(&to->at, memory_order_relaxed)) to = f;
    }
    uint32_t s = atomic_load_explicit(&to->seq, memory_order_relaxed);
    atomic_store_explicit(&to->seq, s + 1, memory_order_relaxed); atomic_thread_fence(memory_order_release);
    for (size_t j = 0; j < FS_MISS_LEN / 8; j++) atomic_store_explicit(&to->w[j], w[j], memory_order_relaxed);
    atomic_store_explicit(&to->seq, s + 2 ? s + 2 : 2, memory_order_release);
have:
    atomic_store_explicit(&to->at, at, memory_order_relaxed); atomic_store_explicit(&m->n, at, memory_order_relaxed);
    pthread_mutex_unlock(&m->mu);
}
// The names, the newest first, " | " between them, into out (FS_MISS_TEXT bytes hold them all): its length, 0 when there is none. No lock, no allocation, no stdio; a name that is
// being written at that moment is left out
static inline size_t fs_missing_text(fs_missing *m, char *out, size_t n) {
    char name[FS_MISS][FS_MISS_LEN]; uint64_t at[FS_MISS]; int have = 0; size_t k = 0;
    if (!n) return 0;
    for (int i = 0; i < FS_MISS; i++) {
        fs_miss *f = &m->f[i]; uint64_t w[FS_MISS_LEN / 8]; uint32_t s = atomic_load_explicit(&f->seq, memory_order_acquire);
        if (!s || (s & 1)) continue;
        for (size_t j = 0; j < FS_MISS_LEN / 8; j++) w[j] = atomic_load_explicit(&f->w[j], memory_order_relaxed);
        uint64_t a = atomic_load_explicit(&f->at, memory_order_relaxed);
        atomic_thread_fence(memory_order_acquire);
        if (atomic_load_explicit(&f->seq, memory_order_relaxed) != s) continue;
        int p = have++;
        for (; p && at[p - 1] < a; p--) { at[p] = at[p - 1]; memcpy(name[p], name[p - 1], FS_MISS_LEN); }
        at[p] = a; memcpy(name[p], w, FS_MISS_LEN); name[p][FS_MISS_LEN - 1] = 0;
    }
    for (int i = 0; i < have; i++) {
        size_t l = strlen(name[i]), sep = i ? 3 : 0;
        if (k + sep + l >= n) break;   // whole names only
        memcpy(out + k, " | ", sep); memcpy(out + k + sep, name[i], l); k += sep + l;
    }
    out[k] = 0; return k;
}
static inline void fs_container_note(fs_missing *m, const char *path) {
    size_t l = path ? strlen(path) : 0; if (l < 6 || strcmp(path + l - 5, ".utoc")) return;
    const char *s = strrchr(path, '/'); s = s ? s + 1 : path;
    pthread_mutex_lock(&m->mu); snprintf(m->c[m->nc++ % FS_CONT], sizeof m->c[0], "%s", s); pthread_mutex_unlock(&m->mu);
}
static inline int fs_container_text(fs_missing *m, char *out, size_t n) {   // 0: nothing to say. The newest first
    size_t k = 0; if (!n) return 0;
    out[0] = 0; pthread_mutex_lock(&m->mu);
#define FS_CONT_PUT(...) do { if (k < n) { int w_ = snprintf(out + k, n - k, __VA_ARGS__); k = w_ < 0 ? n : k + (size_t)w_; } } while (0)
    if (m->nc) { FS_CONT_PUT("Unreal containers opened: %u, the last:", m->nc);
        for (unsigned i = 0; i < m->nc && i < FS_CONT; i++) FS_CONT_PUT(" [%s]", m->c[(m->nc - 1 - i) % FS_CONT]); }
#undef FS_CONT_PUT
    int any = m->nc != 0; pthread_mutex_unlock(&m->mu); return any;
}
