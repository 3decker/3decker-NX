// 3DECKER-NX: the shaders the library lacks, saved while the game runs (DM_NVN_SHDUMP=<folder>: <key>.ctl, the control section, and <key>.code, the code area; the app offers to add them to the
// game afterwards, dev.peanuts.build.PlayedShaders). That every game may do it, not only a developer's run, is an idea of Raitchi's (igawa6/Raitchi, shader_discovery.h; no code of it is here).
// Here: what is kept and written. A control section is only sure to be valid during nvnProgramSetShaders, so one is kept from then, but only of a key the library lacks: with nothing missing a
// program costs one search of the library's sorted keys. Files are written only for a stage whose draws are skipped, once a key. Free of Vulkan and of the game (dm/tools/tests/test_shader_save.py)
#ifndef NVN_SHSAVE_H
#define NVN_SHSAVE_H
#include <dirent.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>

#define NVN_SHS_KEPT 1024u             // control sections kept at once (2 MiB with the largest); open addressing in twice as many slots
#define NVN_SHS_SLOTS (NVN_SHS_KEPT * 2u)
#define NVN_SHS_BYTES (32ull << 20)    // a limited folder's files together

typedef struct { uint8_t key[8]; uint8_t *ctl; uint32_t n; } nvn_shs_ent;
typedef struct { nvn_shs_ent e[NVN_SHS_SLOTS]; unsigned n; } nvn_shs_tab;

static inline unsigned nvn_shs_slot(const nvn_shs_tab *t, const uint8_t key[8]) {
    uint32_t h; memcpy(&h, key, 4); h %= NVN_SHS_SLOTS;
    while (t->e[h].ctl && memcmp(t->e[h].key, key, 8)) h = (h + 1) % NVN_SHS_SLOTS;
    return h;
}
static inline int nvn_shs_has(const nvn_shs_tab *t, const uint8_t key[8]) { return t->e[nvn_shs_slot(t, key)].ctl != NULL; }
// Keeps a copy of a key's control section; a key already there and a full table change nothing
static inline int nvn_shs_keep(nvn_shs_tab *t, const uint8_t key[8], const void *ctl, uint32_t n) {
    unsigned i = nvn_shs_slot(t, key);
    if (t->e[i].ctl || t->n >= NVN_SHS_KEPT || !n) return 0;
    uint8_t *c = malloc(n); if (!c) return 0;
    memcpy(c, ctl, n); memcpy(t->e[i].key, key, 8); t->e[i].ctl = c; t->e[i].n = n; t->n++;
    return 1;
}

typedef struct { unsigned files; uint64_t bytes; } nvn_shs_use;   // shaders in the folder, and the bytes of all its files
static inline nvn_shs_use nvn_shs_usage(const char *dir) {
    nvn_shs_use u = {0, 0}; DIR *d = opendir(dir); struct dirent *e;
    while (d && (e = readdir(d))) {
        char p[1200]; struct stat st; size_t n = strlen(e->d_name);
        if (snprintf(p, sizeof p, "%s/%s", dir, e->d_name) >= (int)sizeof p || stat(p, &st) || (st.st_mode & S_IFMT) != S_IFREG) continue;
        u.bytes += (uint64_t)st.st_size; if (n > 5 && !strcmp(e->d_name + n - 5, ".code")) u.files++;
    }
    if (d) closedir(d);
    return u;
}
// max 0: no limit (a developer's run)
static inline int nvn_shs_room(const nvn_shs_use *u, unsigned max, uint64_t more) { return !max || (u->files < max && u->bytes + more <= NVN_SHS_BYTES); }

static inline int nvn_shs_file(const char *path, const void *b, size_t n) {   // whole or not at all
    char t[1100]; if (snprintf(t, sizeof t, "%s.tmp", path) >= (int)sizeof t) return 0;
    FILE *f = fopen(t, "wb"); if (!f) return 0;
    int ok = fwrite(b, 1, n, f) == n; ok = !fclose(f) && ok;
    if (ok && !rename(t, path)) return 1;
    remove(t); return 0;
}
// 1 written, 0 not (the storage refused it: neither file is left), -1 there already. The code goes last: a pair is complete when its .code is there
static inline int nvn_shs_write(const char *dir, const uint8_t key[8], const void *ctl, uint32_t nctl, const void *code, uint32_t ncode) {
    char c[1060], k[1060]; struct stat st; unsigned long long v = 0; for (int i = 0; i < 8; i++) v = v << 8 | key[i];
    if (snprintf(c, sizeof c, "%s/%016llx.ctl", dir, v) >= (int)sizeof c || snprintf(k, sizeof k, "%s/%016llx.code", dir, v) >= (int)sizeof k) return 0;
    if (!stat(c, &st) && st.st_size == (long long)nctl && !stat(k, &st) && st.st_size == (long long)ncode) return -1;
    if (!nvn_shs_file(c, ctl, nctl)) return 0;
    if (nvn_shs_file(k, code, ncode)) return 1;
    remove(c); return 0;
}
#endif
