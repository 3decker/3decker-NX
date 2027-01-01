// 3DECKER-NX: Android 17's memory limit for each app (source.android.com/docs/core/perf/memory-limiter), for what the engine decides by free memory. The system keeps an app under
// memory.max of its cgroup folder (uid_N) and pages it out from memory.high on, 90 % of it, while MemAvailable still counts the whole phone's memory as free. The app may read both, and
// the folder of its process may have a limit of its own. What is left is the limit less memory.current, where clean file pages do not count: the kernel drops those first.
// Free of Vulkan: dm/host/tests/t_android_appmem.c. The same file in the three engines (vka_tex.c vka_app_mem_cap)
#ifndef VKA_APPMEM_H
#define VKA_APPMEM_H
#include <fcntl.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
enum { VKAM_SDK = 37 };                          // Android 17: before it no file is opened
#define VKAM_LEAST (UINT64_C(1) << 20)           // room is never 0, which means "not known" to those who read it
#define VKAM_FILE_KEEP (UINT64_C(256) << 20)     // file pages the app works with: as for MemAvailable half of them stay, at most this
typedef struct { uint64_t limit, used, room; } vkam;   // bytes; limit 0 = none, or not readable

static int vkam_text(const char *dir, const char *name, char *b, size_t n) {   // 1 = read
    char p[512]; if ((size_t)snprintf(p, sizeof p, "%s%s%s", dir, *name ? "/" : "", name) >= sizeof p) return 0;
    int fd = open(p, O_RDONLY | O_CLOEXEC); if (fd < 0) return 0;
    ssize_t r = read(fd, b, n - 1); close(fd); if (r <= 0) return 0;
    b[r] = 0; return 1;
}
static uint64_t vkam_figure(const char *dir, const char *name) {   // a file's bytes; 0 for "max" and for one that cannot be read
    char b[64]; return vkam_text(dir, name, b, sizeof b) && *b >= '0' && *b <= '9' ? strtoull(b, NULL, 10) : 0;
}
static uint64_t vkam_stat(const char *stat, const char *key) {   // a line of memory.stat
    size_t k = strlen(key);
    for (const char *l = stat; l; l = strchr(l, '\n'), l = l ? l + 1 : NULL) if (!strncmp(l, key, k) && l[k] == ' ') return strtoull(l + k, NULL, 10);
    return 0;
}
static void vkam_folder(const char *dir, vkam *m) {   // keeps the folder with the least room
    uint64_t max = vkam_figure(dir, "memory.max"), high = vkam_figure(dir, "memory.high"), lim = max && high ? (max < high ? max : high) : max ? max : high;
    uint64_t cur = lim ? vkam_figure(dir, "memory.current") : 0;
    if (!lim || !cur) return;
    char b[8192]; uint64_t file = 0, busy = 0;
    if (vkam_text(dir, "memory.stat", b, sizeof b)) { file = vkam_stat(b, "inactive_file") + vkam_stat(b, "active_file"); busy = vkam_stat(b, "file_dirty") + vkam_stat(b, "file_writeback"); }
    file = file > busy ? file - busy : 0; file -= file / 2 < VKAM_FILE_KEEP ? file / 2 : VKAM_FILE_KEEP;
    uint64_t used = cur > file ? cur - file : 0, room = lim > used + VKAM_LEAST ? lim - used : VKAM_LEAST;
    if (!m->limit || room < m->room) *m = (vkam){lim, used, room};
}
// root: /sys/fs/cgroup; self: /proc/self/cgroup, whose line "0::/apps/uid_N/pid_M" names the process's folder
static vkam vkam_read(const char *root, const char *self, unsigned uid) {
    vkam m = {0}; char b[1024], dir[400] = "", id[32]; snprintf(id, sizeof id, "/uid_%u/", uid);
    if (vkam_text(self, "", b, sizeof b)) for (char *l = b; l && *l; ) {
        char *e = strchr(l, '\n'); if (e) *e = 0;
        if (!strncmp(l, "0::/", 4) && strstr(l, id) && !strstr(l, "..") && (size_t)snprintf(dir, sizeof dir, "%s%s", root, l + 3) >= sizeof dir) *dir = 0;
        l = e ? e + 1 : NULL;
    }
    if (*dir) { vkam_folder(dir, &m); *strrchr(dir, '/') = 0; }
    else snprintf(dir, sizeof dir, "%s/apps/uid_%u", root, uid);
    vkam_folder(dir, &m);
    return m;
}
static uint64_t vkam_cap(uint64_t avail, const vkam *m) { return avail && m->limit && m->room < avail ? m->room : avail; }   // bytes; avail 0 = not known, and stays so
#endif
