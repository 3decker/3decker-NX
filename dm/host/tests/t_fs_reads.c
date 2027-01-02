// fs_reads.h: the crash report's lines about the game files read last. A .nup's blob and file records are made here (raw files, one compressed); one file is damaged after its hash was
// taken. No POSIX and no guest: runs on any host (cc -I.. t_fs_reads.c ../../peanuts/import/nx_crypto.c)
#include "../fs_reads.h"
#include "../../peanuts/import/nx_crypto.h"
#include <stdlib.h>
static int checks, fails;
#define CHECK(c, s) do { checks++; int ok = !!(c); fails += !ok; printf("%s %s\n", ok ? "ok  " : "FAIL", s); } while (0)
static uint8_t file[0x90000]; static int cut;
static int rd(int fd, void *b, size_t n, uint64_t off) { (void)fd; if (off + n > sizeof file || (cut && off + n > 0x41000 && off < 0x80000)) return 0; memcpy(b, file + off, n); return 1; }
static void si(void *c) { nx_sha256_init(c); }
static void su(void *c, const void *p, size_t n) { nx_sha256_update(c, p, n); }
static void sf(void *c, uint8_t o[32]) { nx_sha256_final(c, o); }
static NxSha256 st; static const fs_sha_fn sha = {si, su, sf, &st};
#define RECS 0x80000ull
static const struct { const char *name; uint64_t off, size; uint8_t codec; } F[] = {{"good.bfres", 0x1000, 0x12345, 0}, {"bad.bfres", 0x20000, 0xF79B, 0}, {"packed.bin", 0x30000, 0x2000, 1}, {"last.bin", 0x40000, 0x3000, 0}, {"x/MK12-Switch.utoc", 0x50000, 0x100, 0}, {"x/global.utoc", 0x51000, 0x26D, 1}};
static uint8_t tmp[0x50 * 3];   // smaller than the records and the files: both are read in parts
static int during, inner; static const char *inner_why;   // during: a crash on another thread, at the second read of a check
static int rd_crash(int fd, void *b, size_t n, uint64_t off) {
    if (during && !--during) inner = fs_file_check_alone(3, rd, &sha, RECS, 4, F[3].off, F[3].size, tmp, sizeof tmp, &inner_why);
    return rd(fd, b, n, off);
}
static int info(uint64_t h, int64_t *budget, fs_file_info *f) {
    if (!h || h > 6) return 0;
    (void)budget; f->why = "compressed"; f->name = F[h - 1].name; f->nlen = (int)strlen(f->name); f->size = F[h - 1].size;
    f->state = fs_file_check(3, rd, &sha, RECS, 6, F[h - 1].off, F[h - 1].size, tmp, sizeof tmp); return 1;
}
static int peek(uint64_t a, void *b, size_t n) { if (a < 0x1000) return 1; memcpy(b, (void *)(uintptr_t)a, n); return 0; }
static char text[8192];
static void dump(const uint64_t *x, int n) {
    FILE *t = tmpfile(); if (!t) { perror("tmpfile"); exit(2); }
    fs_reads_dump(x, n, info, peek, t); rewind(t); size_t k = fread(text, 1, sizeof text - 1, t); text[k] = 0; fclose(t); printf("%s", text);
}
int main(void) {
    for (size_t i = 0; i < sizeof file; i++) file[i] = (uint8_t)(i * 2654435761u >> 13);
    for (int i = 0; i < 6; i++) { uint8_t *r = file + RECS + 0x50 * i; memset(r, 0, 0x50); memcpy(r + 8, &F[i].size, 8); memcpy(r + 0x10, &F[i].off, 8); r[0x40] = F[i].codec; nx_sha256(file + F[i].off, F[i].size, r + 0x20); }
    #define ST(i) fs_file_check(3, rd, &sha, RECS, 4, F[i].off, F[i].size, tmp, sizeof tmp)
    CHECK(ST(0) == FS_FILE_OK && ST(1) == FS_FILE_OK && ST(3) == FS_FILE_OK, "whole files match their stored SHA-256");
    CHECK(ST(2) == FS_FILE_UNCHECKED, "a compressed file is not checked");
    file[F[1].off + 0x5000] ^= 1;
    CHECK(ST(1) == FS_FILE_DAMAGED, "one bit changed on the phone: damaged");
    cut = 1; CHECK(ST(3) == FS_FILE_UNREADABLE, "a file cut short cannot be read"); cut = 0;
    { const char *why; during = 5; inner = -1;
      int r = fs_file_check_alone(3, rd_crash, &sha, RECS, 4, F[0].off, F[0].size, tmp, sizeof tmp, &why);
      CHECK(r == FS_FILE_OK && inner == FS_FILE_UNCHECKED && !inner_why, "a second check during the first: not checked, and the first one's good file stays good");
      CHECK(fs_file_check_alone(3, rd, &sha, RECS, 4, F[1].off, F[1].size, tmp, sizeof tmp, &why) == FS_FILE_DAMAGED, "after the first one ended, a check runs again"); }
    CHECK(fs_file_check(3, rd, &sha, RECS, 4, 0x1000, 5, tmp, sizeof tmp) == FS_FILE_UNCHECKED, "no record of that extent and size: not checked");

    { uint8_t keep[32], *h = file + RECS + 0x20; memcpy(keep, h, 32); memset(h, 0, 32); CHECK(ST(0) == FS_FILE_UNCHECKED, "a record without a hash: not checked, no false alarm"); memcpy(h, keep, 32); }

    uint8_t *a = malloc(0x12345), *b = malloc(0xF79B), *c = malloc(0x2000); if (!a || !b || !c) return 2;
    memcpy(a, file + F[0].off, 0x12345); memcpy(b, file + F[1].off, 0xF79B); memcpy(c, file + F[2].off, 0x2000);
    fs_read_note(1, 0, a, 0xFFF); CHECK(!g_fsreads_n, "a small read is not kept");
    fs_read_note(1, 0, a, 0x12345); fs_read_note(2, 0, b, 0xF79B); fs_read_note(3, 0, c, 0x2000);
    uint64_t x[3] = {0, (uint64_t)(uintptr_t)b + 0x40, 7};
    dump(x, 3);
    CHECK(strstr(text, "[dm] [RED] fs: the game file bad.bfres is damaged on this phone: its 63387 bytes do not match the SHA-256 stored with them\n"), "the damaged file is named");
    CHECK(strstr(text, "x1 is in bad.bfres") && strstr(text, "the file: DAMAGED; its first bytes 0x") && strstr(text, ", in memory: as read"), "a register into its buffer is told");
    CHECK(!strstr(text, "is in good.bfres") && strstr(text, "last reads of game files, the newest first: packed.bin +0 0x2000, bad.bfres +0 0xf79b, good.bfres +0 0x12345\n"), "a whole file no register points into is not named");
    CHECK(strstr(text, "the last 3 game files read: 1 damaged, 1 not checked"), "the count");
    CHECK(strstr(text, "is damaged on this phone") && !strstr(strstr(text, "is damaged on this phone") + 1, "is damaged on this phone"), "a damaged file is named once");
    x[1] = (uint64_t)(uintptr_t)c; dump(x, 3); CHECK(strstr(text, "x1 is in packed.bin") && strstr(text, "not checked: compressed"), "why a file was not checked");
    memset(a, 0xEE, 64); x[1] = (uint64_t)(uintptr_t)a; dump(x, 3);
    CHECK(strstr(text, "x1 is in good.bfres") && strstr(text, "whole on the phone (its SHA-256 matches); its first bytes 0x") && strstr(text, ", in memory: CHANGED since the read"), "a whole file whose memory was written over is told apart");
    for (int i = 0; i < 40; i++) fs_read_note(4, 0x1000 * (uint64_t)(i % 3), c, 0x1000);
    x[1] = 0; dump(x, 3);
    CHECK(strstr(text, "the last 1 game files read: 0 damaged, 0 not checked") && !strstr(text, "[RED]"), "the ring keeps the newest reads; a file read many times is checked once");
    fs_read_note(1, 0x40, a, 0x1000); dump(x, 3);
    CHECK(strstr(text, "[dm] last reads of game files, the newest first: good.bfres +0x40 0x1000, last.bin +") && strstr(text, " +0 0x1000, last.bin +"), "the newest reads by name and place");
    // the game stops itself: the file it names, else one it read zeros from
    for (int i = 0; i < FS_OPENS; i++) g_fsopens[i] = 0;
    for (int i = 0; i < FS_ZEROS; i++) g_fszeros[i] = 0;
    #define STOP(said) do { FILE *t = tmpfile(); if (!t) return 2; found = fs_stop_check(said, 1 << 20, info, t); rewind(t); size_t k = fread(text, 1, sizeof text - 1, t); text[k] = 0; fclose(t); printf("%s", text); } while (0)
    int found; static const char mk11[] = "Error. Please recook: (../Asset/BAD.Bfres)\nUnable to run as the team fourCC code does not match. TeamFourCC 0";
    STOP(mk11); CHECK(!found && !text[0], "a name of no open file: nothing to say");
    fs_open_note(2); fs_open_note(1); fs_open_note(4);
    STOP(mk11); CHECK(found && !strcmp(text, "[dm] [RED] fs: the game file bad.bfres is damaged on this phone: its 63387 bytes do not match the SHA-256 stored with them\n"), "the file it names, whatever the case, and no other");
    STOP("cannot load good.bfres"); CHECK(!found && strstr(text, "the file it names: as it was imported (its SHA-256 matches)") && !strstr(text, "good"), "a whole file is no damage, and its name stays out");
    STOP("out of memory"); CHECK(!found && !text[0], "no file named and no zeros read: nothing is checked");
    uint8_t z[0x1000] = {0}; fs_read_note(1, 0x40, z, sizeof z); fs_read_note(1, 0, a, 0x1000); fs_read_note(1, 0, z, 2); STOP("x"); CHECK(!text[0], "zeros inside a file, or two bytes of them, are no sign");
    fs_read_note(2, 0, z, 64); STOP("x"); CHECK(found && strstr(text, "the game file bad.bfres is damaged"), "a file that began with zeros is checked");
    fs_read_note(1, 0, z, 64); fs_read_note(1, 0, z, 64); STOP("x"); CHECK(found && strstr(text, "a file whose first bytes it read as zeros: as it was imported") && strstr(text, "bad.bfres is damaged"), "the same file twice is checked once; a whole one with zeros is told apart");
    STOP("cannot load good.bfres"); CHECK(!found && !strstr(text, "bad.bfres"), "the named file alone when there is one");
    // Unreal's "I/O Error": the tables of the containers it opened, by their SHA-256 and by how they begin
    for (int i = 0; i < FS_OPENS; i++) g_fsopens[i] = 0;
    for (int i = 0; i < FS_ZEROS; i++) g_fszeros[i] = 0;
    static const char io[] = "LowLevelFatalError [File:Unknown] [Line: 64] I/O Error ' (Not Found)'"; uint8_t u[0x90] = "-==--==--==--==-\3";
    fs_open_note(5); fs_open_note(6); fs_read_note(5, 0, u, sizeof u); fs_read_note(6, 0, u, sizeof u);
    STOP(io); CHECK(!found && strstr(text, "a container's table: as it was imported") && strstr(text, "a container's table: not checked: compressed"), "two tables that begin as they should: no damage");
    STOP("out of memory"); CHECK(!found && !text[0], "another error: the tables are not looked at");
    u[0] = 7; fs_read_note(6, 0, u, sizeof u); STOP(io);
    CHECK(found && !strcmp(text, "[dm] [RED] fs: the game file x/global.utoc is damaged on this phone: its first bytes are not those of an Unreal container\n[dm] fs: the game stopped; a container's table: as it was imported (its SHA-256 matches)\n"), "a table without a stored hash that begins with other bytes is damaged, and it alone");
    u[0] = '-'; fs_read_note(6, 0, u, sizeof u); u[0] = 7; fs_read_note(5, 0, u, sizeof u); STOP(io);
    CHECK(!found && !strstr(text, "damaged") && strstr(text, "a container's table: as it was imported (its SHA-256 matches), but the game got other first bytes than a container's\n"), "a table that matches its SHA-256 and was read with other bytes: no damage, and the log says so");
    u[0] = '-'; fs_read_note(5, 0, u, sizeof u); u[0] = 7; fs_read_note(6, 0, u, sizeof u);
    fs_open_note(4); fs_read_note(4, 0, u, sizeof u); STOP(io); CHECK(!strstr(text, "last.bin"), "a file that is no container's table is not looked at");
    file[F[4].off + 9] ^= 1; u[0] = '-'; fs_read_note(6, 0, u, sizeof u); STOP(io);
    CHECK(found && strstr(text, "MK12-Switch.utoc is damaged on this phone: its 256 bytes do not match") && !strstr(text, "global.utoc is"), "a table that begins well and does not match its SHA-256 is damaged");
    printf("%d checks, %d failures\n", checks, fails);
    return fails != 0;
}
