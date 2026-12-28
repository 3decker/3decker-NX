// 3DECKER-NX: the last files the game asked for and did not get, and how many Unreal containers it opened, for the lines before a game's own abort. Mortal Kombat 1 1.29.0
// (reports #3126, #2166, #2177) stopped at the start with "I/O Error ' (Not Found)'": Unreal gives no name there, and a miss is otherwise logged under DM_FS alone (games
// probe for files all the time). No POSIX: the unit test (tests/t_fs_missing.c) runs on any host.
#pragma once
#include <pthread.h>
#include <stdio.h>
#include <string.h>
#define FS_MISS 8
#define FS_CONT 6
typedef struct { char p[FS_MISS][160]; unsigned n; char c[FS_CONT][64]; unsigned nc; pthread_mutex_t mu; } fs_missing;
#define FS_MISSING_INIT { .mu = PTHREAD_MUTEX_INITIALIZER }
// The guest's own path ("rom:/..."): a host's (it starts with /) is no news to a reader and could name a folder of the player's
static inline void fs_missing_note(fs_missing *m, const char *path) {
    if (!path || !*path || *path == '/' || !strchr(path, ':')) return;
    size_t l = strlen(path); if (l >= sizeof m->p[0]) path += l - (sizeof m->p[0] - 1);   // its end names the file
    pthread_mutex_lock(&m->mu);
    unsigned have = m->n < FS_MISS ? m->n : FS_MISS, i = 0;
    while (i < have && strcmp(m->p[i], path)) i++;
    if (i == have) snprintf(m->p[m->n++ % FS_MISS], sizeof m->p[0], "%s", path);
    pthread_mutex_unlock(&m->mu);
}
static inline void fs_container_note(fs_missing *m, const char *path) {
    size_t l = path ? strlen(path) : 0; if (l < 6 || strcmp(path + l - 5, ".utoc")) return;
    const char *s = strrchr(path, '/'); s = s ? s + 1 : path;
    pthread_mutex_lock(&m->mu); snprintf(m->c[m->nc++ % FS_CONT], sizeof m->c[0], "%s", s); pthread_mutex_unlock(&m->mu);
}
static inline int fs_missing_text(fs_missing *m, char *out, size_t n) {   // 0: nothing to say. The newest first
    size_t k = 0; if (!n) return 0;
    out[0] = 0; pthread_mutex_lock(&m->mu);
#define FS_MISS_PUT(...) do { if (k < n) { int w_ = snprintf(out + k, n - k, __VA_ARGS__); k = w_ < 0 ? n : k + (size_t)w_; } } while (0)
    if (m->n) { FS_MISS_PUT("files it asked for that are not there, the newest first (many are only probes; %u different):", m->n);
        for (unsigned i = 0; i < m->n && i < FS_MISS; i++) FS_MISS_PUT(" [%s]", m->p[(m->n - 1 - i) % FS_MISS]); }
    if (m->nc) { FS_MISS_PUT("%sUnreal containers opened: %u, the last:", m->n ? "; " : "", m->nc);
        for (unsigned i = 0; i < m->nc && i < FS_CONT; i++) FS_MISS_PUT(" [%s]", m->c[(m->nc - 1 - i) % FS_CONT]); }
#undef FS_MISS_PUT
    int any = m->n || m->nc; pthread_mutex_unlock(&m->mu); return any;
}
