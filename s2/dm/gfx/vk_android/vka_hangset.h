// The safe set of Turnip on an Adreno 8xx: no tiles of large textures (DM_VK_SPARSE_RES), no single block of zeros behind a large image (DM_VK_ZSHARE_BIND_MB) and no
// draws hidden by the GPU itself (DM_VK_RC_GPU). It costs sharpness, memory and speed, so a game starts with the normal set, and takes this one only after a run of that game
// with that driver ended because the GPU stopped. The record is <the game's temporary folder>/vk_gpu_stop.txt: one line per driver, an id made of what the driver says of
// itself, so another driver (or another version of it) starts with the normal set. The kinds of work are those of asterwake e877566d and 5823522e (Link-248, GPL-3.0),
// which leaves them out on every 8xx. Header only, no Vulkan headers: dm/gfx/tests/test_vk_hangset.py tests it. vka_dev.c reads the record at device creation and writes it
// in hang_declare
#ifndef VKA_HANGSET_H
#define VKA_HANGSET_H
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

enum { VKHS_MAX = 8 };   // drivers kept, the newest last

// A driver: its installed name (NULL: the system's), its description (Mesa's names the commit), its version and the chip
static inline uint64_t vkhs_driver(const char *tag, const char *info, uint32_t version, uint32_t device_id) {
    uint64_t h = 0xcbf29ce484222325ull;
    const char *s[2] = {tag ? tag : "", info ? info : ""};
    for (int i = 0; i < 2; i++) for (const unsigned char *p = (const unsigned char *)s[i];; p++) { h = (h ^ *p) * 0x100000001b3ull; if (!*p) break; }
    for (int i = 0; i < 4; i++) h = (h ^ (version >> 8 * i & 255)) * 0x100000001b3ull;
    for (int i = 0; i < 4; i++) h = (h ^ (device_id >> 8 * i & 255)) * 0x100000001b3ull;
    return h;
}
// The record's file in the game's temporary folder. A build of the game with other code has a folder of its own in it (temp/<title ID>/<build>): the record is the game's,
// so it goes beside those. "" = no record
static inline void vkhs_path(char *b, size_t n, const char *temp) {
    b[0] = 0; if (!temp || !*temp) return;
    size_t e = strlen(temp); while (e > 1 && temp[e - 1] == '/') e--;
    size_t c = e; while (c && temp[c - 1] != '/') c--;   // the last name starts at c
    if (c > 17 && temp[c - 18] == '/' && strspn(temp + c - 17, "0123456789abcdefABCDEF") == 16) e = c - 1;   // its folder is a title ID
    if (snprintf(b, n, "%.*s/vk_gpu_stop.txt", (int)e, temp) >= (int)n) b[0] = 0;
}
static inline int vkhs_read(const char *path, uint64_t id[VKHS_MAX]) {   // damaged lines are skipped
    FILE *f = path && *path ? fopen(path, "r") : NULL; int n = 0; if (!f) return 0;
    char l[64];
    while (n < VKHS_MAX && fgets(l, sizeof l, f)) if (strspn(l, "0123456789abcdef") == 16 && l[16] == '\n') id[n++] = strtoull(l, NULL, 16);
    fclose(f); return n;
}
static inline int vkhs_has(const char *path, uint64_t driver) {
    uint64_t id[VKHS_MAX]; int n = vkhs_read(path, id);
    for (int i = 0; i < n; i++) if (id[i] == driver) return 1;
    return 0;
}
// 1 = the record has the driver now. A new file takes the old one's place, so a process killed here leaves one of the two whole
static inline int vkhs_add(const char *path, uint64_t driver) {
    if (!path || !*path) return 0;
    uint64_t id[VKHS_MAX]; int n = vkhs_read(path, id);
    for (int i = 0; i < n; i++) if (id[i] == driver) return 1;
    char t[1100]; if (snprintf(t, sizeof t, "%s.new", path) >= (int)sizeof t) return 0;
    FILE *f = fopen(t, "w"); if (!f) return 0;
    for (int i = n == VKHS_MAX; i < n; i++) fprintf(f, "%016llx\n", (unsigned long long)id[i]);
    fprintf(f, "%016llx\n", (unsigned long long)driver);
    int bad = ferror(f); bad |= fclose(f);
    if (bad || rename(t, path)) { remove(t); return 0; }
    return 1;
}
// Whether the end hang_declare tells of is the GPU's: the device is lost, or the GPU stopped getting on with its work and was not waiting for the CPU (a pending gate).
// It also runs for failed submissions and recordings, which say nothing about the GPU
static inline int vkhs_counts(int device_lost, const char *what, int waits_for_cpu) { return device_lost || (!strcmp(what, "no progress") && !waits_for_cpu); }
#endif
