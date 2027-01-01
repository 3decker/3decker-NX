// When the `[mem] rss:` line is written between its timer's (dm/gfx/vk_android/vka_rsslog.h; vka_mem.c rss_main): RSS that grew, and MemAvailable that fell
#include "../../gfx/vk_android/vka_rsslog.h"

static int fails;
#define CHECK(c, ...) do { if (!(c)) { fails++; printf("FAIL %s:%d: ", __FILE__, __LINE__); printf(__VA_ARGS__); printf("\n"); } } while (0)
#define MIB 1024ull
#define MS 1000000ull

int main(void) {
    const char *mi = "MemTotal:        7363584 kB\nMemFree:          301234 kB\nMemAvailable:    2560000 kB\nBuffers:            1234 kB\n";
    CHECK(vkrs_kb(mi, "MemAvailable") == 2560000, "MemAvailable of /proc/meminfo");
    CHECK(!vkrs_growth(1139 * MIB, 2000 * MIB, 9000 * MS) && vkrs_growth(1139 * MIB, 2168 * MIB, 9000 * MS) && !vkrs_growth(1139 * MIB, 2200 * MIB, 2000 * MS), "RSS growth");
    // Report #8219: 2,500 MiB available at its last line, the process's RSS the same from there on
    CHECK(!vkrs_avail_fell(2500 * MIB, 2400 * MIB, 1000 * MS, 0, 0), "a normal loss");
    CHECK(vkrs_avail_fell(2500 * MIB, 1476 * MIB, 500 * MS, 0, 0) && !vkrs_avail_fell(2500 * MIB, 1477 * MIB, 500 * MS, 0, 0), "1 GiB since the last line");
    CHECK(!vkrs_avail_fell(2500 * MIB, 300 * MIB, 250 * MS, 0, 0), "not while the last line is under half a second old");
    CHECK(vkrs_avail_fell(1200 * MIB, 1000 * MIB, 1000 * MS, 0, 1) && !vkrs_avail_fell(1200 * MIB, 1000 * MIB, 1000 * MS, 1, 1), "under 1 GiB: said once");
    CHECK(!vkrs_avail_fell(2000 * MIB, 3500 * MIB, 1000 * MS, 0, 0), "more available than before");
    CHECK(!vkrs_avail_fell(2500 * MIB, 0, 1000 * MS, 0, 0), "not known");
    CHECK(!vkrs_avail_fell(0, 3000 * MIB, 1000 * MS, 0, 0), "no line yet");
    CHECK(!vkrs_avail_fell(4000 * MIB, 500 * MIB, 1000 * MS, 0, VKRS_AVAIL_MAX), "the most lines of a run");
    printf("t_android_rsslog: %s\n", fails ? "FAILED" : "all passed");
    return fails != 0;
}
