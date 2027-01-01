// 3DECKER-NX: Android 17's memory limit for each app (vka_appmem.h; vka_tex.c vka_app_mem_cap): what is left of it, read from a made-up cgroup tree
#include <sys/stat.h>
#include "../../gfx/vk_android/vka_appmem.h"
#define M (UINT64_C(1) << 20)
static int fails;
#define CHECK(c, ...) do { if (!(c)) { fails++; printf("FAIL %d: ", __LINE__); printf(__VA_ARGS__); puts(""); } } while (0)
static char root[64], self[96];
static void put(const char *name, const char *text) {
    char p[200]; snprintf(p, sizeof p, "%s/%s", root, name);
    if (!text) { unlink(p); return; }
    FILE *f = fopen(p, "w"); if (!f) abort(); fputs(text, f); fclose(f);
}
static void putn(const char *name, uint64_t v) { char b[32]; snprintf(b, sizeof b, "%llu\n", (unsigned long long)v); put(name, b); }
#define APP "apps/uid_10234/"
#define OWN APP "pid_77/"
int main(void) {
    strcpy(root, "/tmp/appmemXXXXXX"); if (!mkdtemp(root)) return 2;
    char p[200]; const char *d[] = {"apps", "apps/uid_10234", "apps/uid_10234/pid_77"};
    for (int i = 0; i < 3; i++) { snprintf(p, sizeof p, "%s/%s", root, d[i]); mkdir(p, 0700); }
    snprintf(self, sizeof self, "%s/self", root); put("self", "1:cpuset:/top-app\n0::/apps/uid_10234/pid_77\n");
    vkam m = vkam_read(root, self, 10234);
    CHECK(!m.limit && vkam_cap(3000 * M, &m) == 3000 * M, "no files (older Android): nothing changes");
    put(APP "memory.max", "max\n"); put(APP "memory.high", "max\n"); putn(APP "memory.current", 4000 * M);
    m = vkam_read(root, self, 10234); CHECK(!m.limit && vkam_cap(3000 * M, &m) == 3000 * M, "\"max\": no limit");

    putn(APP "memory.max", 5120 * M);
    m = vkam_read(root, self, 10234); CHECK(m.limit == 5120 * M && m.room == 1120 * M, "the hard limit alone: %llu", (unsigned long long)(m.room / M));
    putn(APP "memory.high", 4608 * M);
    m = vkam_read(root, self, 10234); CHECK(m.limit == 4608 * M && m.room == 608 * M, "pages are taken from memory.high on: %llu", (unsigned long long)(m.room / M));
    CHECK(vkam_cap(3000 * M, &m) == 608 * M, "the phone has 3000 MiB free, the app 608");
    CHECK(vkam_cap(500 * M, &m) == 500 * M, "the phone has less than the limit leaves");
    CHECK(vkam_cap(0, &m) == 0, "MemAvailable not known stays so");

    char st[300]; snprintf(st, sizeof st, "anon 1\nfile 2\nworkingset_inactive_file 99999999999\ninactive_file %llu\nactive_file %llu\nfile_dirty %llu\nfile_writeback 0\n",
                           (unsigned long long)(900 * M), (unsigned long long)(200 * M), (unsigned long long)(100 * M));
    put(APP "memory.stat", st); m = vkam_read(root, self, 10234);
    CHECK(m.used == 3256 * M && m.room == 1352 * M, "clean file pages can go, all but 256 MiB: %llu", (unsigned long long)(m.room / M));
    put(APP "memory.stat", NULL);

    putn(APP "memory.current", 5000 * M); m = vkam_read(root, self, 10234);
    CHECK(m.room == VKAM_LEAST && vkam_cap(3000 * M, &m) >> 20 == 1, "past the limit: 1 MiB, not 0 = not known");
    putn(APP "memory.current", 1000 * M); putn(OWN "memory.high", 1200 * M); putn(OWN "memory.current", 900 * M);
    m = vkam_read(root, self, 10234); CHECK(m.limit == 1200 * M && m.room == 300 * M, "the process's own folder leaves less");
    put(OWN "memory.high", "max\n"); m = vkam_read(root, self, 10234); CHECK(m.limit == 4608 * M && m.room == 3608 * M, "only the app's has a limit");

    put("self", "0::/\n"); m = vkam_read(root, self, 10234); CHECK(m.room == 3608 * M, "the process's folder is not told: the app's is found by its number");
    m = vkam_read(root, self, 10999); CHECK(!m.limit, "another app's folder is not read as this one's");
    put("self", "0::/apps/uid_10234/../pid_77\n"); m = vkam_read(root, self, 10234); CHECK(m.room == 3608 * M, "a path that goes up is not followed");
    snprintf(p, sizeof p, "rm -rf %s", root); if (system(p)) return 2;
    puts(fails ? "t_android_appmem: FAILED" : "t_android_appmem: ok"); return fails != 0;
}
