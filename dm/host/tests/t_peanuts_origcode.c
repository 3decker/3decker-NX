// A companion's reads of the game's code (dm/peanuts/orig_code.h): main's table and the extra modules' own, over made-up files. No game files.
//   cc -std=gnu11 -O1 -Wall -fsanitize=address,undefined -pthread dm/host/tests/t_peanuts_origcode.c -o t && ./t
#include "../../peanuts/orig_code.h"
#include <sys/stat.h>

static int bad;
#define CHECK(c, what) do { int ok = (c); printf("%s: %s\n", ok ? "ok" : "FAIL", what); bad += !ok; } while (0)
static char dir[] = "/tmp/origcodeXXXXXX";
static void put(const char *name, const void *b, size_t n) { char p[300]; snprintf(p, sizeof p, "%s/%s", dir, name); FILE *f = fopen(p, "wb"); if (!f) { perror(p); exit(2); } fwrite(b, 1, n, f); fclose(f); }
static void text(const char *name, const char *s) { put(name, s, strlen(s)); }
static int said_n, said_why[16]; static char said_name[16][16];
static void said(const char *name, int why, int runs, uint32_t size) { (void)runs; (void)size; if (said_n < 16) { said_why[said_n] = why; snprintf(said_name[said_n], 16, "%s", name); } said_n++; }

enum { SZ = 0x3000 };
static uint8_t mem[4][SZ];   // the modules' code as it runs: every byte 0xEE
static void *reader(void *u) { uint8_t b[16]; memset(b, 0xEE, 16); orig_extra_apply(u, (uint64_t)(uintptr_t)mem[3] + 0x10, b, 16); return (void *)(uintptr_t)b[0]; }
static int is(const uint8_t *b, int from, int to, int v) { for (int i = from; i < to; i++) if (b[i] != v) return 0; return 1; }

int main(void) {
    if (!mkdtemp(dir)) { perror(dir); return 2; }
    uint8_t o[64];
    memset(o, 0x11, 8); memset(o + 8, 0x12, 4); put("main.orig.bin", o, 12); text("main.changed.tsv", "# BUILD_ID x\n100\t8\n200\t4\to\n");
    memset(o, 0x21, 8); memset(o + 8, 0x22, 16); put("nro0.orig.bin", o, 24); text("nro0.changed.tsv", "10\t8\n1000\t10\n");
    memset(o, 0x31, 4); put("nro1.orig.bin", o, 4); text("nro1.changed.tsv", "0\t4\n");
    text("nro2.changed.tsv", "10\t8\n");                                      // no bytes
    put("nro3.orig.bin", o, 4); text("nro3.changed.tsv", "10\t10\n");          // too few bytes
    put("nro5.orig.bin", o, 8); text("nro5.changed.tsv", "10\t4\n");           // too many

    orig_table m = {0}; int runs; uint32_t size;
    CHECK(orig_load(&m, dir, "main", 0x1000, &runs, &size) == ORIG_OK && runs == 2 && size == 12 && m.lo == 0x1100 && m.hi == 0x1204 && m.r[1].ordered && !m.r[0].ordered, "main's table loads, with its ordered run");
    uint8_t b[0x400]; memset(b, 0xEE, sizeof b); orig_apply(&m, 0x1000, b, sizeof b);
    CHECK(is(b, 0, 0x100, 0xEE) && is(b, 0x100, 0x108, 0x11) && is(b, 0x108, 0x200, 0xEE) && is(b, 0x200, 0x204, 0x12) && is(b, 0x204, 0x400, 0xEE), "a read across both runs gets the file's bytes there and nowhere else");
    memset(b, 0xEE, 8); orig_apply(&m, 0x1104, b, 8);
    CHECK(is(b, 0, 4, 0x11) && is(b, 4, 8, 0xEE), "a read that starts inside a run");
    CHECK(orig_covers(&m, 0x1100, 4) && orig_covers(&m, 0x1000, 4) && !orig_covers(&m, 0x1204, 4), "no direct pointer from the first run's page to the last run");

    // Added out of order: the modules are sorted by address. nro4 has no table at all: nothing of it was rewritten
    orig_extras x = {.dir = dir, .said = said, .mu = PTHREAD_MUTEX_INITIALIZER};
    uint64_t at[6] = {0x50000, 0x10000, 0x90000, 0xa0000, 0xb0000, 0xc0000};
    const char *names[6] = {"nro0", "nro1", "nro2", "nro3", "nro4", "nro5"};
    memset(b, 0xEE, sizeof b); orig_extra_apply(&x, 0x10000, b, 16);
    CHECK(is(b, 0, 16, 0xEE) && !orig_extra_covers(&x, 0x10000, 4), "a game without extra modules: nothing to do");
    for (int i = 0; i < 6; i++) orig_extra_add(&x, names[i], at[i], at[i] + 0x2000);
    CHECK(!orig_extra_add(&x, "empty", 0xd0000, 0xd0000), "a module without code is left out");
    orig_extra_ready(&x);
    memset(b, 0xEE, 64); orig_extra_apply(&x, 0x4fff0, b, 16); orig_extra_apply(&x, 0x52000, b, 64); orig_extra_apply(&x, 0x1, b, 16); orig_extra_apply(&x, 0xffff0000, b, 16);
    CHECK(is(b, 0, 64, 0xEE) && said_n == 0, "a read beside the modules changes nothing and opens no file");
    memset(b, 0xEE, 64); orig_extra_apply(&x, 0x50000, b, 64);
    CHECK(is(b, 0, 16, 0xEE) && is(b, 16, 24, 0x21) && is(b, 24, 64, 0xEE) && said_n == 1 && said_why[0] == ORIG_OK && !strcmp(said_name[0], "nro0"), "a read in one module gets that module's bytes, and only its files are read");
    memset(b, 0xEE, 64); orig_extra_apply(&x, 0x50ff8, b, 16);
    CHECK(is(b, 0, 8, 0xEE) && is(b, 8, 16, 0x22), "a read that runs into a run");
    memset(b, 0xEE, 16); orig_extra_apply(&x, 0xfff8, b, 16);
    CHECK(is(b, 0, 8, 0xEE) && is(b, 8, 12, 0x31) && is(b, 12, 16, 0xEE), "a read that starts before the module");
    { uint8_t *big = malloc(0x42000); memset(big, 0xEE, 0x42000); orig_extra_apply(&x, 0x10000, big, 0x42000);
      CHECK(is(big, 0, 4, 0x31) && is(big, 4, 0x40010, 0xEE) && is(big, 0x40010, 0x40018, 0x21) && is(big, 0x41000, 0x41010, 0x22), "a read over two modules gets both"); free(big); }
    CHECK(orig_extra_covers(&x, 0x50010, 4) && !orig_extra_covers(&x, 0x51010, 4) && !orig_extra_covers(&x, 0x70000, 4), "a direct pointer is refused only over a rewritten part");

    said_n = 0;
    for (int k = 0; k < 3; k++) for (int i = 2; i < 6; i++) { memset(b, 0xEE, 64); orig_extra_apply(&x, at[i], b, 64); CHECK(is(b, 0, 64, 0xEE) && !orig_extra_covers(&x, at[i] + 0x10, 4), "a module without good files reads as it runs"); }
    CHECK(said_n == 4 && said_why[0] == ORIG_NO_BYTES && said_why[1] == ORIG_WRONG_SIZE && said_why[2] == ORIG_NO_TABLE && said_why[3] == ORIG_WRONG_SIZE, "each is said once, with its reason");

    // Several threads meet one module first: one load
    said_n = 0; orig_extras y = {.dir = dir, .said = said, .mu = PTHREAD_MUTEX_INITIALIZER};
    orig_extra_add(&y, "nro0", (uint64_t)(uintptr_t)mem[3], (uint64_t)(uintptr_t)mem[3] + SZ); orig_extra_ready(&y);
    pthread_t t[8]; int good = 0; for (int i = 0; i < 8; i++) pthread_create(&t[i], NULL, reader, &y);
    for (int i = 0; i < 8; i++) { void *r; pthread_join(t[i], &r); good += (uintptr_t)r == 0x21; }
    CHECK(good == 8 && said_n == 1, "eight threads at once: one load, all get the file's bytes");

    for (int i = 0; i < x.n; i++) { free(x.m[i].t.r); free(x.m[i].t.bytes); }
    for (int i = 0; i < y.n; i++) { free(y.m[i].t.r); free(y.m[i].t.bytes); }
    free(x.m); free(y.m); free(m.r); free(m.bytes);
    const char *files[] = {"main.orig.bin", "main.changed.tsv", "nro0.orig.bin", "nro0.changed.tsv", "nro1.orig.bin", "nro1.changed.tsv", "nro2.changed.tsv", "nro3.orig.bin", "nro3.changed.tsv", "nro5.orig.bin", "nro5.changed.tsv"};
    for (size_t i = 0; i < sizeof files / sizeof *files; i++) { char p[300]; snprintf(p, sizeof p, "%s/%s", dir, files[i]); unlink(p); }
    rmdir(dir);
    printf("t_peanuts_origcode: %d failure(s)\n", bad);
    return bad ? 1 : 0;
}
