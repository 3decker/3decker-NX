// The pipeline cache's session segments (vka_pcdelta.inc), the part without Vulkan (dm/host/tests/t_android_pcdelta.c checks it).
// A cache of hundreds of MB is not written again for every few pipelines a game makes: the new ones alone go to small files beside it,
//   <cache file>.d001, .d002, ...
// and the next start reads the cache file and then the segments. A full save holds everything and removes them. One segment:
//   64 bytes: magic, size of the driver's data, size of the stamp (the rest zero)
//   the driver's data (vkGetPipelineCacheData of the pipelines made since the segment before)
//   the stamp, the text of <cache file>.lib (vka_pckeep.h): the shader library and the shaders the run had made
// Both sizes must add up to the file's: a cut file is not read
#ifndef VKA_PCDELTA_H
#define VKA_PCDELTA_H
#include <stdint.h>
#include <stdio.h>
#include <string.h>

enum {
    VKA_PCD_HEAD = 64,
    VKA_PCD_SEAL = 4 << 20,       // a segment this big gets no more pipelines: the next save starts another. The one still growing is written whole each time, so this bounds a save
    VKA_PCD_MERGE_N = 24,         // so many segments, or this many bytes: the next save off screen (suspend, Stop, the boot hold) is a full one
    VKA_PCD_MERGE_BYTES = 64 << 20,
    VKA_PCD_MAX = 96,             // no more than this many files, whatever happens (a game never once left with Home or Stop)
};
static const char VKA_PCD_MAGIC[8] = {'3', 'D', 'N', 'X', 'P', 'C', 'D', '1'};

static inline int vka_pcd_name(char *out, size_t n, const char *cache, unsigned seq) {
    int k = snprintf(out, n, "%s.d%03u", cache, seq);
    return k > 0 && (size_t)k < n && seq > 0 && seq < 1000;
}
// A directory entry's number when it is a segment of the cache file named base (no folder), else 0. Its .tmp (a save the process did not finish) is none
static inline unsigned vka_pcd_seq(const char *base, const char *name) {
    size_t l = strlen(base);
    if (strncmp(name, base, l) || name[l] != '.' || name[l + 1] != 'd') return 0;
    const char *p = name + l + 2; unsigned v = 0;
    for (int i = 0; i < 3; i++) { if (p[i] < '0' || p[i] > '9') return 0; v = v * 10 + (unsigned)(p[i] - '0'); }
    return p[3] ? 0 : v;
}
static inline size_t vka_pcd_size(size_t data, size_t stamp) { return VKA_PCD_HEAD + data + stamp; }
// The header of a segment whose data is at file + VKA_PCD_HEAD and whose stamp follows it
static inline void vka_pcd_head(void *file, uint64_t data, uint64_t stamp) {
    memset(file, 0, VKA_PCD_HEAD);
    memcpy(file, VKA_PCD_MAGIC, 8); memcpy((char *)file + 8, &data, 8); memcpy((char *)file + 16, &stamp, 8);
}
static inline int vka_pcd_parse(const void *file, size_t size, const void **data, size_t *nd, const char **stamp, size_t *ns) {
    uint64_t d, s;
    if (size < VKA_PCD_HEAD || memcmp(file, VKA_PCD_MAGIC, 8)) return 0;
    memcpy(&d, (const char *)file + 8, 8); memcpy(&s, (const char *)file + 16, 8);
    uint64_t room = size - VKA_PCD_HEAD;
    if (!d || !s || d > room || s != room - d) return 0;
    *data = (const char *)file + VKA_PCD_HEAD; *nd = (size_t)d;
    *stamp = (const char *)file + VKA_PCD_HEAD + d; *ns = (size_t)s;
    return 1;
}
static inline int vka_pcd_merge_due(unsigned files, uint64_t bytes) { return files >= VKA_PCD_MERGE_N || bytes >= VKA_PCD_MERGE_BYTES; }
#endif
