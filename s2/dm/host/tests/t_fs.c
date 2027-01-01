// Save write and save transaction unit test (takes seconds): includes hle_fs.c directly and calls its static implementation; pwrite is replaced by a scriptable fake.
// All expected values are hand-written from the semantics, not computed by calling the implementation under test:
//   (1) pwrite returns 0 (can happen when the disk is full) -> WriteFile returns failure after one call (it used to loop forever here);
//   (2) pwrite writes in pieces (3 bytes first, then the rest) -> success and the file content is complete;
//   (3) transaction: the failure in (1) causes this transaction's Commit to be rejected and the working directory to return to the committed version; the next transaction writes in the working directory, the committed directory is still the old version before Commit and the new version after Commit;
//   (4) DM_TEST_FS_FAIL=write:N:errno makes only the Nth save write fail, with writes before and after proceeding normally; that transaction's Commit is rejected, the committed version is unchanged, and the front end receives one notification;
//      the next transaction commits normally, and the final save = the content of the next transaction;
//   (5) remounting discards uncommitted content;
//   (8) a save folder that cannot clone (ENOTSUP: HFS+, exFAT) mounts read-only and tells the front end; recursive deletes unlink symlinks and never empty their targets.
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/types.h>
#include <sys/wait.h>
#include <signal.h>
#include <grp.h>
#include "../dm.h"                // plat_clone_tree declared before the define, so only hle_fs.c's calls go to the fake
static ssize_t fake_pwrite(int fd, const void *buf, size_t n, off_t off);
static int fake_clone_tree(const char *src, const char *dst);
#define pwrite fake_pwrite
#define plat_clone_tree fake_clone_tree
#include "../hle_fs.c"
#undef pwrite
#undef plat_clone_tree
ssize_t pwrite(int, const void *, size_t, off_t);
static int g_clone_enotsup;                   // 1: the clone fails as on HFS+ and exFAT (ENOTSUP), checked on disk images of both
static int fake_clone_tree(const char *src, const char *dst) {
    if (g_clone_enotsup) { errno = ENOTSUP; return -1; }
    return plat_clone_tree(src, dst);
}

struct dm_flags g_flag; uint64_t g_t0_ns; uint64_t now_ns(void) { return 0; }   // stubs for log timestamps and the read path (not used by the write path)
void dm_guest_write_prepare(void *a, size_t n) { (void)a; (void)n; }
extern int g_nfail, g_lasterr;                                        // front-end notification count (the strong implementation in t_fs_stub.c replaces the weak one in hle_fs.c)
static int g_mode, g_calls;                   // 0 write normally; 1 always return 0; 2 write only 3 bytes the first time
static ssize_t fake_pwrite(int fd, const void *buf, size_t n, off_t off) {
    g_calls++;
    if (g_mode == 1) { if (g_calls > 1000) { printf("  ✗ pwrite retried over 1000 times after returning 0 (endless loop)\n"); exit(1); } return 0; }
    if (g_mode == 2 && g_calls == 1 && n > 3) n = 3;
    return pwrite(fd, buf, n, off);
}
static int fails, checks;
#define CHECK(c, ...) do { checks++; if (!(c)) { fails++; printf("  ✗ "); } else printf("  ✓ "); printf(__VA_ARGS__); printf("\n"); } while (0)
static void put(const char *p, const char *s) { FILE *f = fopen(p, "w"); fputs(s, f); fclose(f); }
static int same(const char *p, const char *s) {
    char b[64] = {0}; FILE *f = fopen(p, "r"); if (!f) return 0; size_t k = fread(b, 1, sizeof b - 1, f); fclose(f);
    return k == strlen(s) && !memcmp(b, s, k);
}
static Result write_save(const char *path, const char *s) {           // open -> set size -> write -> close
    uint64_t h; Result r = h_fs_OpenFile(&h, path, MODE_WRITE); if (r) return r;
    h_fs_SetFileSize(h, (int64_t)strlen(s));
    r = h_fs_WriteFile(h, 0, s, strlen(s), NULL); h_fs_CloseFile(h); return r;
}
static int mnt_find(const char *name) { for (int i = 0; i < g_nmnt; i++) if (!strcmp(g_mnt[i].name, name)) return 1; return 0; }
static int read_fs(const char *path, char *out, size_t n) { uint64_t h; size_t got = 0; if (h_fs_OpenFile(&h, path, MODE_READ)) return 0; Result r = h_fs_ReadFile(&got, h, 0, out, n - 1); h_fs_CloseFile(h); out[got] = 0; return !r; }

// ---------- NUP container (nup_image.h, android/NUP.md) ----------
// A .nup written here from SPEC.md's layout, independently of dm/tools/nup_pack.py: four packages (base, two updates, an add-on), raw, empty and
// zstd files, and one extent shared by two files (dedup)
#include "nup_fixture_zst.h"
static void nup_fixture_text(char *out) { for (int i = 0; i < 3000; i++) out += sprintf(out, "line %05d of the compressed file\n", i); }
enum { NUP_ND = 12, NUP_NF = 11 };
static size_t nup_fixture(uint8_t *o) {   // returns the file's size; o has room for 8 KiB
    static const struct { const char *name; int kids[3], nk; } D[NUP_ND] = {
        {"", {10, 1}, 2}, {"romfs", {2, NUP_ND}, 2}, {"data", {NUP_ND + 1, NUP_ND + 2, NUP_ND + 3}, 3},
        {"", {11, 4}, 2}, {"romfs", {5}, 1}, {"data", {NUP_ND + 4, NUP_ND + 5}, 2},
        {"", {7}, 1}, {"romfs", {NUP_ND + 6}, 1},
        {"", {9}, 1}, {"romfs", {NUP_ND + 7}, 1},
        {"exefs", {NUP_ND + 8, NUP_ND + 9}, 2}, {"exefs", {NUP_ND + 8, NUP_ND + 10}, 2}};
    static const struct { const char *name, *data; int zstd, share; } F[NUP_NF] = {
        {"top.txt", "base-top"}, {"a", "hello"}, {"e", ""}, {"z", NULL, 1}, {"a", "HELLO"}, {"z", NULL, 1, 3}, {"v2.txt", "two"}, {"d.txt", "dlc"},
        {"main", "code"}, {"main.npdm", ""}, {"main.npdm", ""}};
    static const struct { uint64_t tid; uint32_t root, romfs, ver; uint8_t kind; } P[4] = {
        {0x040074A01BF12000ull, 0, 1, 0, 0}, {0x040074A01BF12000ull, 3, 4, 65536, 1}, {0x040074A01BF12000ull, 6, 7, 131072, 1}, {0x040074a01bf13001ull, 8, 9, 0, 2}};
    uint8_t toc[4096] = {0}; char pool[256]; size_t pl = 0, no[NUP_ND + NUP_NF];
    for (int i = 0; i < NUP_ND + NUP_NF; i++) { const char *n = i < NUP_ND ? D[i].name : F[i - NUP_ND].name; no[i] = pl; memcpy(pool + pl, n, strlen(n)); pl += strlen(n); }
    size_t o_pk = 0x30, o_dir = o_pk + 4 * 0x40, o_file = o_dir + NUP_ND * 0x18, o_kids = o_file + NUP_NF * 0x50, nkids = 0;
    for (int i = 0; i < NUP_ND; i++) nkids += D[i].nk;
    size_t o_pool = o_kids + 4 * nkids, toc_size = o_pool + pl, blob = (0x80 + toc_size + 15) & ~(size_t)15, at = blob;
    #define W32(b, off, v) do { uint32_t _v = (uint32_t)(v); memcpy((b) + (off), &_v, 4); } while (0)
    #define W64(b, off, v) do { uint64_t _v = (uint64_t)(v); memcpy((b) + (off), &_v, 8); } while (0)
    memcpy(toc, "TOC\x01", 4); W32(toc, 4, 4); W64(toc, 8, NUP_ND); W64(toc, 0x10, NUP_NF); W64(toc, 0x18, o_pool); W64(toc, 0x20, pl);
    for (int i = 0; i < 4; i++) { uint8_t *p = toc + o_pk + 0x40 * i; W64(p, 0, P[i].tid); W32(p, 8, P[i].root); W32(p, 0xC, NUP_NONE); W32(p, 0x10, P[i].romfs); W32(p, 0x14, P[i].ver); p[0x18] = P[i].kind; }
    size_t slot = 0;
    for (int i = 0; i < NUP_ND; i++) { uint8_t *d = toc + o_dir + 0x18 * i; W32(d, 0, no[i]); W32(d, 4, strlen(D[i].name)); W32(d, 8, slot); W32(d, 12, D[i].nk);
        for (int j = 0; j < D[i].nk; j++) W32(toc, o_kids + 4 * slot++, D[i].kids[j]); }
    uint64_t xo[NUP_NF] = {0};
    for (int i = 0; i < NUP_NF; i++) {
        uint8_t *r = toc + o_file + 0x50 * i; size_t size = F[i].zstd ? 102000 : strlen(F[i].data), stored = F[i].zstd ? nup_zst_len : size;
        if (i == 9 || i == 10) {   // paired fixture below, edition first
            size = stored = 0x100; xo[i] = at;
            uint8_t *m = o + at; memset(m, 0, size); memcpy(m, "META", 4);
            W32(m, 0x70, 0x80); W32(m, 0x74, 0x20); memcpy(m + 0x80, "ACI0", 4);
            W64(m, 0x90, i == 9 ? 0x040074A01BF12001ull : 0x010074A01BF12000ull);
            plat_sha256(m, size, r + 0x20); at += size;
        } else if (F[i].share) xo[i] = xo[F[i].share];
        else if (stored) { xo[i] = at; memcpy(o + at, F[i].zstd ? (const char *)nup_zst : F[i].data, stored); at = (at + stored + 15) & ~(size_t)15; }
        W32(r, 0, no[NUP_ND + i]); W32(r, 4, strlen(F[i].name)); W64(r, 8, size); W64(r, 0x10, stored ? xo[i] : 0); W64(r, 0x18, stored); r[0x40] = (uint8_t)F[i].zstd;
    }
    memcpy(toc + o_pool, pool, pl);
    size_t fsize = at;   // the last extent's padding is part of the file here (SPEC: gaps are zero padding)
    uint8_t *s = o; memset(s, 0, 0x80); memcpy(s, "NUP\x01", 4); s[4] = 0x80; s[6] = 1; W64(s, 8, 0x80); W64(s, 0x10, toc_size);
    plat_sha256(toc, toc_size, s + 0x18); W64(s, 0x38, blob); W64(s, 0x40, fsize); W32(s, 0x48, 4);
    memcpy(o + 0x80, toc, toc_size);
    #undef W32
    #undef W64
    return fsize;
}
static void nup_write(const char *p, const uint8_t *b, size_t n) { FILE *f = fopen(p, "wb"); fwrite(b, 1, n, f); fclose(f); }
static void nup_tests(const char *root) {
    printf("NUP container\n");
    static uint8_t b[8192]; static char want[102001], got[102001];
    size_t n = nup_fixture(b); nup_fixture_text(want);
    char np[1100], spec[1200]; snprintf(np, sizeof np, "%s/game.nup", root); nup_write(np, b, n);
    unsetenv("DM_ROMFS_OVERLAY"); unsetenv("DM_NUP_CACHE_MB"); g_nmnt = 0;
    setenv("DM_ROMFS", np, 1);
    CHECK(h_fs_MountRom("rom", NULL, 0) == RES_OK && g_mnt[0].img, "a .nup with no selector mounts");
    CHECK(read_fs("rom:/v2.txt", got, sizeof got) && !strcmp(got, "two"), "with no selector the RomFS is the newest update's (131072)");
    { uint64_t h; CHECK(h_fs_OpenFile(&h, "rom:/data/a", MODE_READ) == RES_PATH_NOT_FOUND, "the older update's files are not in it"); }
    g_nmnt = 0;
    snprintf(spec, sizeof spec, "%s:update/65536/romfs", np); setenv("DM_ROMFS", spec, 1);
    CHECK(h_fs_MountRom("rom", NULL, 0) == RES_OK && read_fs("rom:/data/a", got, sizeof got) && !strcmp(got, "HELLO"), "update/65536/romfs selects that update");
    {   uint64_t h; int64_t sz = 0; size_t r1 = 0, r2 = 0, r3 = 0;
        CHECK(h_fs_OpenFile(&h, "rom:/data/z", MODE_READ) == RES_OK && h_fs_GetFileSize(&sz, h) == RES_OK && sz == 102000, "a zstd file opens with its uncompressed size (%lld)", (long long)sz);
        CHECK(h_fs_ReadFile(&r1, h, 0, got, 40000) == RES_OK && h_fs_ReadFile(&r2, h, 40000, got + 40000, 70000) == RES_OK && r1 == 40000 && r2 == 62000 && !memcmp(got, want, 102000),
              "a zstd file reads in pieces, the last one cut at its end (%zu + %zu)", r1, r2);
        CHECK(h_fs_ReadFile(&r3, h, 102000, got, 10) == RES_OK && r3 == 0, "a read at the end gives 0 bytes");
        nup_aux *a = g_mnt[0].img->aux;
        CHECK(a->nz == 1 && a->z[0].refs == 1 && a->held == 102000, "the open holds the decompressed bytes (refs %u, held %llu)", a->z[0].refs, (unsigned long long)a->held);
        h_fs_CloseFile(h);
        CHECK(a->z[0].refs == 0 && a->z[0].buf, "closed, the bytes stay cached within the budget");
    }
    // Forgejo #291, #342: a copy of the .nup with zeros where a file's extent is (a cut or sparse copy) is read as it is: the zstd file does not decode and the
    // red line says its extent is all zeros (the decoder's own error strings are stripped); a raw file reads as zeros
    {   nup_aux *a = g_mnt[0].img->aux; uint64_t zo = a->z[0].off, zs = a->z[0].stored; static uint8_t zb[8192]; char zp[1100];
        memcpy(zb, b, n); CHECK(zo + zs <= n, "the zstd extent is inside the fixture"); memset(zb + zo, 0, (size_t)zs);
        snprintf(zp, sizeof zp, "%s/zeroed.nup", root); nup_write(zp, zb, n);
        g_nmnt = 0; snprintf(spec, sizeof spec, "%s:update/65536/romfs", zp); setenv("DM_ROMFS", spec, 1);
        CHECK(h_fs_MountRom("rom", NULL, 0) == RES_OK && g_mnt[0].img, "a .nup whose zstd extent is zeros still mounts (the TOC is intact)");
        char why[400] = ""; const uint8_t *r = nup_z_get(g_mnt[0].img, 0, why, sizeof why);
        CHECK(!r && strstr(why, "all zeros") && strstr(why, "begins 00 00 00 00") && !strstr(why, "stripped"), "a zeroed zstd extent fails and says it is all zeros: %s", why);
        uint64_t h; CHECK(h_fs_OpenFile(&h, "rom:/data/z", MODE_READ) != RES_OK, "the game's open of it fails");
    }
    g_nmnt = 0; setenv("DM_NUP_CACHE_MB", "0", 1);
    snprintf(spec, sizeof spec, "%s:base", np); setenv("DM_ROMFS", spec, 1);
    CHECK(h_fs_MountRom("rom", NULL, 0) == RES_OK && read_fs("rom:/top.txt", got, sizeof got) && !strcmp(got, "base-top"), ":base selects the base");
    CHECK(read_fs("rom:/data/e", got, sizeof got) && !got[0], "an empty file reads as empty");
    CHECK(read_fs("rom:/data/z", got, sizeof got) && !memcmp(got, want, 102000), "the file sharing the zstd extent reads the same bytes");
    { nup_aux *a = g_mnt[0].img->aux; CHECK(!a->z[0].buf && !a->held, "with DM_NUP_CACHE_MB=0 nothing stays cached after close"); }
    { int t = -1; CHECK(h_fs_GetEntryType(&t, "rom:/data") == RES_OK && t == ENT_DIR, "a directory is a directory"); }
    unsetenv("DM_NUP_CACHE_MB");
    // a large compressed file (here: DM_NUP_DISK_MB of 0.05 MiB, the 102,000-byte file is "large") is decompressed into a temporary file and mapped: the same bytes,
    // not in the cache's budget, kept after close
    g_nmnt = 0; setenv("DM_NUP_DISK_MB", "0.05", 1); setenv("TMPDIR", root, 1);
    snprintf(spec, sizeof spec, "%s:update/65536/romfs", np); setenv("DM_ROMFS", spec, 1);
    {   uint64_t h; size_t r1 = 0, r2 = 0; memset(got, 0, sizeof got);
        CHECK(h_fs_MountRom("rom", NULL, 0) == RES_OK && h_fs_OpenFile(&h, "rom:/data/z", MODE_READ) == RES_OK, "a large zstd file opens");
        CHECK(h_fs_ReadFile(&r1, h, 0, got, 50000) == RES_OK && h_fs_ReadFile(&r2, h, 50000, got + 50000, 60000) == RES_OK && r1 == 50000 && r2 == 52000 && !memcmp(got, want, 102000),
              "a large zstd file reads its bytes from the temporary file (%zu + %zu)", r1, r2);
        nup_aux *a = g_mnt[0].img->aux;
        CHECK(a->z[0].mapped && a->held == 0, "it is mapped from a temporary file, outside the cache's budget (mapped %d, held %llu)", a->z[0].mapped, (unsigned long long)a->held);
        h_fs_CloseFile(h);
        CHECK(a->z[0].buf && a->ndec == 1, "closed, the map stays: no second decompression at the next open");
        char tl[1200]; snprintf(tl, sizeof tl, "%s/nup-", root); DIR *d = opendir(root); int left = 0; struct dirent *de;
        while (d && (de = readdir(d))) if (!strncmp(de->d_name, "nup-", 4)) left++;
        if (d) closedir(d);
        CHECK(!left, "the temporary file is unlinked (%d left in %s)", left, root); (void)tl;
    }
    g_nmnt = 0; unsetenv("DM_NUP_DISK_MB"); unsetenv("TMPDIR");
    {   char aocd[1100], ln[1200]; size_t cache = 0; snprintf(aocd, sizeof aocd, "%s/aocnup", root); mkdir(aocd, 0755);
        snprintf(ln, sizeof ln, "%s/1.nup", aocd); unlink(ln); CHECK(!symlink(np, ln), "link 1.nup to the .nup"); setenv("DM_AOC_DIR", aocd, 1);
        CHECK(h_fs_QueryAocCache(&cache, 1) == RES_OK && cache > 0x30, "the add-on reports a table size (%zu)", cache);
        CHECK(h_fs_MountAoc("aocn", 1, NULL, 0) == RES_OK && read_fs("aocn:/d.txt", got, sizeof got) && !strcmp(got, "dlc"), "add-on 1 mounts from the addon package whose title ID ends in 001");
        CHECK(h_fs_MountAoc("aocm", 2, NULL, 0) == RES_TARGET_NOT_FOUND, "an index with no link is not found");
        // Forgejo #30: a link to a .nup that has no add-on of that index (the launcher linked the game's own .nup for a pack's aoc row), a link to nothing and a cut-off
        // image are not usable (aoc_load leaves them out with a [RED] line), and mounting one anyway answers "target not found" instead of a FATAL
        CHECK(dm_aoc_usable(1), "add-on 1 in the .nup is usable");
        snprintf(ln, sizeof ln, "%s/2.nup", aocd); unlink(ln); CHECK(!symlink(np, ln), "link 2.nup to the .nup, which has no add-on 2");
        CHECK(!dm_aoc_usable(2), "a .nup without that add-on is not usable");
        CHECK(h_fs_MountAoc("aocx", 2, NULL, 0) == RES_TARGET_NOT_FOUND && !mnt_find("aocx"), "mounting it answers target not found, no FATAL, no mount");
        snprintf(ln, sizeof ln, "%s/3.nup", aocd); unlink(ln); CHECK(!symlink("/nonexistent/Game.nup", ln), "link 3.nup to nothing");
        CHECK(!dm_aoc_usable(3) && h_fs_MountAoc("aocy", 3, NULL, 0) == RES_TARGET_NOT_FOUND, "a link to nothing is not usable, and not found");
        snprintf(ln, sizeof ln, "%s/4.img", aocd); { FILE *f = fopen(ln, "wb"); fwrite("DMROMFS1", 1, 8, f); fclose(f); }
        CHECK(!dm_aoc_usable(4) && h_fs_MountAoc("aocz", 4, NULL, 0) == RES_TARGET_NOT_FOUND, "a cut-off image is not usable, and its mount is not found");
        CHECK(h_fs_MountAoc("aocn", 1, NULL, 0) == RES_OK && read_fs("aocn:/d.txt", got, sizeof got) && !strcmp(got, "dlc"), "the readable add-on still reads");
        for (int i = 2; i <= 4; i++) { snprintf(ln, sizeof ln, "%s/%d.%s", aocd, i, i == 4 ? "img" : "nup"); unlink(ln); }
        unsetenv("DM_AOC_DIR");
    }
    // fd:<n>/<name> in place of the path (a .nup picked with Android's file picker: the launcher's descriptor, nup_image.h nup_fd_spec)
    {   int fd = open(np, O_RDONLY); CHECK(fd >= 0, "open the .nup for its descriptor");
        snprintf(spec, sizeof spec, "fd:%d/Game Name.nup:update/65536/romfs", fd); setenv("DM_ROMFS", spec, 1); g_nmnt = 0;
        CHECK(h_fs_MountRom("rom", NULL, 0) == RES_OK && read_fs("rom:/data/a", got, sizeof got) && !strcmp(got, "HELLO"), "fd:<n>/<name>.nup:update/65536/romfs mounts that update");
        CHECK(read_fs("rom:/data/z", got, sizeof got) && !memcmp(got, want, 102000), "a zstd file reads through the descriptor");
        uint64_t opens = atomic_load(&g_fst_open_n), reads = atomic_load(&g_fst_read_n);
        FILE *saved_log = g_fslog;
        g_fslog = tmpfile();
        CHECK(h_fs_MountRom("other", NULL, 0) == RES_OK && g_nmnt == 2 && g_mnt[1].img == g_mnt[0].img &&
              read_fs("other:/data/z", got, sizeof got) && !memcmp(got, want, 102000) &&
              ((nup_aux *)g_mnt[0].img->aux)->ndec == 1, "two names of the same descriptor and version share the index and decoded bytes");
        CHECK(atomic_load(&g_fst_open_n) == opens + 1 && atomic_load(&g_fst_read_n) == reads + 1,
              "the archive open and compressed read are each metered once");
        char row[256];
        if (g_fslog) rewind(g_fslog);
        CHECK(g_fslog && fgets(row, sizeof row, g_fslog) && strstr(row, "\tother:/data/z\t0\t102000\t") &&
              !fgets(row, sizeof row, g_fslog), "one trace row names the alias used for a compressed read");
        if (g_fslog) fclose(g_fslog);
        g_fslog = saved_log;
        snprintf(spec, sizeof spec, "fd:%d/Game Name.nup:base", fd); setenv("DM_ROMFS_PROGRAM_1", spec, 1);
        CHECK(h_fs_MountRomIdx("base", 1, NULL, 0) == RES_OK && g_mnt[2].img != g_mnt[0].img &&
              read_fs("base:/data/a", got, sizeof got) && !strcmp(got, "hello"), "another selector on the same descriptor has its own index");
        unsetenv("DM_ROMFS_PROGRAM_1");
        CHECK(lseek(fd, 0, SEEK_CUR) == 0, "the descriptor's own position is not moved (pread of a duplicate)");
        char copy[1100]; snprintf(copy, sizeof copy, "%s/copy.nup", root); nup_write(copy, b, n);
        int replacement = open(copy, O_RDONLY);
        CHECK(replacement >= 0 && dup2(replacement, fd) == fd && h_fs_MountRom("new", NULL, 0) == RES_OK &&
              g_mnt[3].img != g_mnt[0].img && read_fs("new:/data/a", got, sizeof got) && !strcmp(got, "HELLO"),
              "a descriptor number reused for another file opens a separate image");
        if (replacement >= 0) close(replacement);
        g_nmnt = 0;
        {   char aocd[1100], ln[1200], tgt[64]; snprintf(aocd, sizeof aocd, "%s/aocfd", root); mkdir(aocd, 0755);
            snprintf(ln, sizeof ln, "%s/1.nup", aocd); unlink(ln); snprintf(tgt, sizeof tgt, "fd:%d/Game Name.nup", fd);
            CHECK(!symlink(tgt, ln), "link 1.nup to fd:<n>/<name>"); setenv("DM_AOC_DIR", aocd, 1);
            CHECK(h_fs_MountAoc("aocf", 1, NULL, 0) == RES_OK && read_fs("aocf:/d.txt", got, sizeof got) && !strcmp(got, "dlc"), "add-on 1 mounts through a link to the descriptor");
            unsetenv("DM_AOC_DIR");
        }
        close(fd);
        snprintf(spec, sizeof spec, "fd:%d/Game Name.nup:base", fd); CHECK(!img_open(spec), "a descriptor that is not open is refused");
        g_nmnt = 0;
    }
    snprintf(spec, sizeof spec, "%s:addon/040074a01bf13001", np); { romfs_img *m = img_open(spec); CHECK(m && m->n == 2, "addon/<title ID> selects the add-on"); romfs_image_close(m); }
    snprintf(spec, sizeof spec, "%s:update/1", np); CHECK(!img_open(spec), "an update that is not there is refused");
    snprintf(spec, sizeof spec, "%s:patch", np); CHECK(!img_open(spec), "an unknown selector is refused");
    {   // Issue 4394: a .nup whose writer listed children in another order (folders first), its TOC's SHA-256 right: read in name order, every file found. A repeated name is refused
        uint8_t c[8192]; memcpy(c, b, n);
        uint8_t *toc = c + 0x80, *dirs = toc + 0x30 + 4 * 0x40, *files = dirs + NUP_ND * 0x18, *kids = files + NUP_NF * 0x50, *slot;
        for (int d = 0; d < NUP_ND; d++) {   // every directory's children the other way round
            uint32_t first = nup_u32(dirs + 0x18 * d + 8), cnt = nup_u32(dirs + 0x18 * d + 12);
            for (uint32_t j = 0; j < cnt / 2; j++) { uint8_t t[4], *x = kids + 4 * (first + j), *y = kids + 4 * (first + cnt - 1 - j); memcpy(t, x, 4); memcpy(x, y, 4); memcpy(y, t, 4); }
        }
        slot = kids + 4 * nup_u32(dirs + 0x18 * 2 + 8); CHECK(nup_u32(slot) == NUP_ND + 3 && nup_u32(slot + 8) == NUP_ND + 1, "the fixture's data/ lists z, e, a");
        plat_sha256(toc, nup_u64(c + 0x10), c + 0x18);
        char up[1100]; snprintf(up, sizeof up, "%s/unsorted.nup", root); nup_write(up, c, n);
        snprintf(spec, sizeof spec, "%s:base", up); setenv("DM_ROMFS", spec, 1); g_nmnt = 0;
        CHECK(h_fs_MountRom("rom", NULL, 0) == RES_OK && read_fs("rom:/top.txt", got, sizeof got) && !strcmp(got, "base-top"), "children in another order: a file beside a folder is found");
        CHECK(read_fs("rom:/data/a", got, sizeof got) && !strcmp(got, "hello") && read_fs("rom:/data/e", got, sizeof got) && !got[0] && read_fs("rom:/data/z", got, sizeof got) && !memcmp(got, want, 102000), "and every file of a folder");
        g_nmnt = 0;
        memcpy(files + 0x50 * 2, files + 0x50 * 1, 4);   // data/e named as data/a
        plat_sha256(toc, nup_u64(c + 0x10), c + 0x18); nup_write(up, c, n); CHECK(!img_open(spec), "a folder that names two children alike is refused");
    }
    // Both records name the application. The edition has the first record's lowercase data and the original the second's uppercase.
    {   uint8_t pair[8192]; memcpy(pair, b, n);
        uint8_t *toc = pair + 0x80, *edition = toc + 0x30, *app = edition + 0x40;
        uint64_t tid = 0x010074A01BF12000ull, other = 0x040074A01BF12001ull;
        memcpy(edition, &tid, 8); memcpy(app, &tid, 8); memset(app + 0x14, 0, 5); memcpy(app + 0x40, &tid, 8);
        uint32_t exe = 10; memcpy(edition + 0xc, &exe, 4); exe = 11; memcpy(app + 0xc, &exe, 4);
        plat_sha256(toc, nup_u64(pair + 0x10), pair + 0x18);
        char path[1100]; snprintf(path, sizeof path, "%s/pair.nup", root); nup_write(path, pair, n);
        snprintf(spec, sizeof spec, "%s:base/romfs", path); setenv("DM_ROMFS_PROGRAM_0", spec, 1);
        snprintf(spec, sizeof spec, "%s:program/1/romfs", path); setenv("DM_ROMFS_PROGRAM_1", spec, 1);
        CHECK(h_fs_MountRomIdx("orig", 0, NULL, 0) == RES_OK && read_fs("orig:/data/a", got, sizeof got) && !strcmp(got, "HELLO"), "Switch base by ID");
        CHECK(h_fs_MountRomIdx("edition", 1, NULL, 0) == RES_OK && read_fs("edition:/data/a", got, sizeof got) && !strcmp(got, "hello"), "Switch 2 base by ID");
        g_nmnt = 0;
        {   uint8_t alt[8192]; memcpy(alt, pair, n); uint8_t *dirs = alt + 0x80 + 0x30 + 4 * 0x40, *kids = dirs + NUP_ND * 0x18 + NUP_NF * 0x50;   // exefs/ listing main.npdm before main
            for (int d = 10; d < 12; d++) { uint8_t *x = kids + 4 * nup_u32(dirs + 0x18 * d + 8), t[4]; memcpy(t, x, 4); memcpy(x, x + 4, 4); memcpy(x + 4, t, 4); }
            plat_sha256(alt + 0x80, nup_u64(alt + 0x10), alt + 0x18); nup_write(path, alt, n);
            CHECK(h_fs_MountRomIdx("edition", 1, NULL, 0) == RES_OK && read_fs("edition:/data/a", got, sizeof got) && !strcmp(got, "hello"), "a pair whose exefs lists its files in another order is told apart by its programs");
            nup_write(path, pair, n);
        }
        unsetenv("DM_ROMFS_PROGRAM_0"); unsetenv("DM_ROMFS_PROGRAM_1"); g_nmnt = 0;
        { romfs_img *m = img_open(path); CHECK(m && m->n == 2, "a pair defaults to the original's update"); romfs_image_close(m); }
        memcpy(edition, &other, 8); memset(app + 0x40 + 0x10, 0xff, 4);
        plat_sha256(toc, nup_u64(pair + 0x10), pair + 0x18); nup_write(path, pair, n);
        { romfs_img *m = img_open(path); CHECK(m && m->n == 4, "distinct IDs without updated data select the original"); romfs_image_close(m); }
        pair[n - 1] ^= 1; nup_write(path, pair, n);   // last byte of the original's NPDM, outside the ACI0
        CHECK(!img_open(spec), "even a correctly labelled pair needs two intact program records");
        pair[n - 1] ^= 1;
        memcpy(app + 0x40, &other, 8);
        plat_sha256(toc, nup_u64(pair + 0x10), pair + 0x18); nup_write(path, pair, n);
        CHECK(!img_open(spec), "a trailing update for another program is refused even without RomFS");
        memcpy(app + 0x40, &tid, 8);   // restore the valid update before checking duplicate code
        memcpy(edition + 0xc, app + 0xc, 4); plat_sha256(toc, nup_u64(pair + 0x10), pair + 0x18);
        nup_write(path, pair, n);
        CHECK(!img_open(path), "a duplicate base does not identify two programs");
    }
    {   char bp[1100]; snprintf(bp, sizeof bp, "%s/bad.nup", root);
        uint8_t c[8192]; memcpy(c, b, n); c[0x80 + 0x40] ^= 1; nup_write(bp, c, n); CHECK(!img_open(bp), "a changed TOC byte fails its SHA-256");
        nup_write(bp, b, n - 16); CHECK(!img_open(bp), "a cut-off .nup is refused (file size)");
        memcpy(c, b, n); c[0x4C] = 1; nup_write(bp, c, n); CHECK(!img_open(bp), "unknown superblock flags are refused");
    }
    g_nmnt = 0; unsetenv("DM_ROMFS");
}
// A stand-in for the SDK's own mount table: one RAM disk, and what the host asks of it (Unmount of an SDK-owned mount, GitHub issue #1012)
extern void *(*t_guest_sym)(const char *);
static int g_sdk_cache_mounted, g_sdk_asked, g_sdk_unmounts, g_sdk_no_is_mounted;
static int sdk_is_mounted(const char *name) { g_sdk_asked++; return g_sdk_cache_mounted && !strcmp(name, "cache"); }
static void sdk_unmount(const char *name) { g_sdk_unmounts++; if (!g_sdk_cache_mounted || strcmp(name, "cache")) abort(); g_sdk_cache_mounted = 0; }   // as the SDK's: not mounted aborts
static void *sdk_sym(const char *name) {
    if (!strcmp(name, "_ZN2nn2fs9IsMountedEPKc")) return g_sdk_no_is_mounted ? NULL : (void *)sdk_is_mounted;
    if (!strcmp(name, "_ZN2nn2fs7UnmountEPKc")) return (void *)sdk_unmount;
    return NULL;
}

// What a Commit leaves beside the save: where two folders can be exchanged, .new holds the version it took out, whole (a = its text), for the next Commit, with DM_SAVE_DELTA=1; without it, nothing
// A test folder that cannot exchange two folders, or with less than SPARE_ROOM free, keeps none either: said in a [!] line (main), and .new must then be gone as without DM_SAVE_DELTA
static int no_spare_here;
static int spare_on(void) { const char *e = getenv("DM_SAVE_DELTA"); return !no_spare_here && e && atoi(e); }
static int spare_is(const char *save, const char *text) {
    char n[1200], a[1300]; snprintf(n, sizeof n, "%s.new", save); snprintf(a, sizeof a, "%s/a", n);
    return spare_on() ? g_mnt[0].spare > 0 && same(a, text) : g_mnt[0].spare <= 0 && access(n, F_OK) != 0;
}
// 3DECKER-NX: the host's own reads of the game's files (hle.h dm_fs_read_own): under whatever name the game mounts them, and a file packed with a dictionary of Pack/ZsDic.pack.zs
#include "zdict_fixture.h"
static void dict_tests(const char *root) {
    printf("The game's zstd dictionaries\n");
    char dir[1100], p[1200]; snprintf(dir, sizeof dir, "%s/dict", root); mkdir(dir, 0755); snprintf(p, sizeof p, "%s/Pack", dir); mkdir(p, 0755);
    enum { HEAD = 12, SARC = 0x40 + sizeof zdict_bytes };   // a zstd frame of one raw block, as its name says: magic, a 4-byte content size, the block's head
    static uint8_t f[HEAD + SARC]; uint8_t *a = f + HEAD; const uint32_t size = SARC, block = size << 3 | 1; memset(f, 0, sizeof f); memcpy(f, zdict_frame, 4); f[4] = 0xa0; memcpy(f + 5, &size, 4); memcpy(f + 9, &block, 3);
    memcpy(a, "SARC", 4); a[4] = 0x14; a[0xc] = 0x40; memcpy(a + 0x14, "SFAT", 4); a[0x14 + 6] = 1;
    const uint32_t end = sizeof zdict_bytes; memcpy(a + 0x20 + 12, &end, 4); memcpy(a + 0x40, zdict_bytes, sizeof zdict_bytes);
    char z[1200]; snprintf(z, sizeof z, "%s/Pack/ZsDic.pack.zs", dir); nup_write(z, f, sizeof f); snprintf(p, sizeof p, "%s/line.zs", dir); nup_write(p, zdict_frame, sizeof zdict_frame);
    snprintf(p, sizeof p, "%s/plain.txt", dir); nup_write(p, (const uint8_t *)"plain", 5);
    unsetenv("DM_ROMFS_OVERLAY"); g_nmnt = 0; size_t n = 1; CHECK(!dm_fs_read_own("plain.txt", &n) && !n, "nothing is mounted: no file");
    setenv("DM_ROMFS", dir, 1); CHECK(h_fs_MountRom("anyname", NULL, 0) == RES_OK, "a folder mounts under a name of the game's own");
    uint8_t *d = dm_fs_read_own("plain.txt", &n); CHECK(d && n == 5 && !memcmp(d, "plain", 5), "a file is read by its path alone"); free(d);
    d = dm_fs_read_own("line.zs", &n); CHECK(d && n == strlen(zdict_line) && !memcmp(d, zdict_line, n), "a file packed with a dictionary is unpacked with it"); free(d);
    CHECK(!dm_fs_read_own("none.zs", &n) && !n, "a file that is not there");
    a[0x44] ^= 1; nup_write(z, f, sizeof f); CHECK(!dm_fs_read_own("line.zs", &n) && !n, "its dictionary is not in the archive: no file, not a wrong one");
    unlink(z); CHECK(!dm_fs_read_own("line.zs", &n) && !n, "no archive: no file");
    g_nmnt = 0; unsetenv("DM_ROMFS");
}
int main(void) {
    // Root deletes from a read-only folder anyway, and the cases of a leftover that cannot be cleared need one that stays: as an ordinary user, before any file is made
    if (!geteuid() && (setgroups(0, NULL) || setgid(65534) || setuid(65534))) { perror("t_fs: as an ordinary user"); return 1; }
    char root[1024], save[1100], work[1200], p[1200];
    const char *sp = getenv("TMPDIR"); snprintf(root, sizeof root, "%s/t_fs.XXXXXX", sp ? sp : "/tmp");
    if (!mkdtemp(root)) { perror("mkdtemp"); return 1; }
    {   char x[1100]; snprintf(x, sizeof x, "%s/x.new", root); const int can = plat_can_exchange(root, x); const unsigned long long mb = plat_room(root) >> 20;
        no_spare_here = !can || mb < SPARE_ROOM >> 20;
        if (no_spare_here) printf("[!] %s %s (%llu MB free, %d needed): the version a Commit takes out is not kept here, so its checks are NOT made. Set TMPDIR to another folder\n", root,
                                  can ? "has too little room" : "cannot exchange two folders", mb, SPARE_ROOM >> 20); }
    char rom[1100], overlay[1100], rdata[1200], odata[1200], fn[1300], got[64];
    snprintf(rom, sizeof rom, "%s/rom", root); snprintf(overlay, sizeof overlay, "%s/overlay", root); snprintf(rdata, sizeof rdata, "%s/data", rom); snprintf(odata, sizeof odata, "%s/data", overlay);
    mkdir(rom, 0755); mkdir(overlay, 0755); mkdir(rdata, 0755); mkdir(odata, 0755);
    snprintf(fn, sizeof fn, "%s/same", rdata); put(fn, "base"); snprintf(fn, sizeof fn, "%s/same", odata); put(fn, "overlay"); snprintf(fn, sizeof fn, "%s/base", rdata); put(fn, "only-base"); snprintf(fn, sizeof fn, "%s/over", odata); put(fn, "only-overlay");
    {   // *.zs game files for the zstd head check below (written before the mount, which lists the folders once)
        FILE *f; snprintf(fn, sizeof fn, "%s/good.zs", rdata); f = fopen(fn, "wb"); fwrite("\x28\xb5\x2f\xfd" "rest", 1, 8, f); fclose(f);
        snprintf(fn, sizeof fn, "%s/skip.zs", rdata); f = fopen(fn, "wb"); fwrite("\x53\x2a\x4d\x18" "rest", 1, 8, f); fclose(f);
        snprintf(fn, sizeof fn, "%s/zero.zs", rdata); f = fopen(fn, "wb"); fwrite("\0\0\0\0\0\0\0\0", 1, 8, f); fclose(f);
        snprintf(fn, sizeof fn, "%s/sub.zs", rdata); f = fopen(fn, "wb"); fwrite("\0\0\0\0\0\0\0\0", 1, 8, f); fclose(f);
        snprintf(fn, sizeof fn, "%s/tiny.zs", rdata); put(fn, "ab");
    }
    setenv("DM_ROMFS", rom, 1); setenv("DM_ROMFS_OVERLAY", overlay, 1); CHECK(h_fs_MountRom("rom", NULL, 0) == RES_OK, "mount RomFS with two layers (base + overlay)");
    CHECK(read_fs("rom:/data/same", got, sizeof got) && !strcmp(got, "overlay"), "the overlay file wins"); CHECK(read_fs("rom:/data/base", got, sizeof got) && !strcmp(got, "only-base"), "falls back to the base when the overlay lacks the file");
    uint64_t rh; CHECK(h_fs_OpenFile(&rh, "rom:/data/same", MODE_WRITE) == RES_FAIL, "the two-layer mount refuses writes");
    CHECK(read_fs("rom:\\data\\over", got, sizeof got) && !strcmp(got, "only-overlay") && read_fs("rom:\\data\\base", got, sizeof got) && !strcmp(got, "only-base"), "backslashes separate as slashes do, in both layers");
    CHECK(h_fs_OpenFile(&rh, "rom:/data/base", MODE_READ) == RES_OK && rh && !(rh & 15), "a folder file's handle is 16-byte aligned, as a Horizon FileAccessor pointer is (%#llx)", (unsigned long long)rh); h_fs_CloseFile(rh);
    {   // a damaged *.zs in a RomFS folder (its first bytes zeros: a copy that stopped or was cut) is answered as a damaged image entry is: "not found", or the substitute
        // romfs_substitute names; a good one (zstd magic 28 b5 2f fd, or a skippable frame) and a short one open as they are
        CHECK(read_fs("rom:/data/good.zs", got, sizeof got) && !memcmp(got, "\x28\xb5\x2f\xfd" "rest", 8), "a zstd file in a folder opens as it is");
        CHECK(read_fs("rom:/data/skip.zs", got, sizeof got) && !memcmp(got + 4, "rest", 4), "so does one that begins with a skippable frame");
        CHECK(read_fs("rom:/data/tiny.zs", got, sizeof got) && !strcmp(got, "ab"), "a file shorter than a magic is not judged");
        CHECK(h_fs_OpenFile(&rh, "rom:/data/zero.zs", MODE_READ) == RES_PATH_NOT_FOUND, "a *.zs in a folder that begins with zeros is answered \"not found\"");
        setenv("DM_ROMFS_SUBST", "data/sub.zs=data/good.zs", 1);
        CHECK(read_fs("rom:/data/sub.zs", got, sizeof got) && !memcmp(got, "\x28\xb5\x2f\xfd" "rest", 8), "and served as its substitute when romfs_substitute names one");
        CHECK(h_fs_OpenFile(&rh, "rom:/data/zero.zs", MODE_READ) == RES_PATH_NOT_FOUND, "a damaged file with no substitute named stays \"not found\"");
        unsetenv("DM_ROMFS_SUBST");
    }
    g_nmnt = 0;
    unsetenv("DM_ROMFS_OVERLAY");
    {   // game files that are neither a folder nor a file (a stale path, a fifo) stop the rom mount with a FATAL line, in a child so the abort does not end this test
        char gone[1200], fifo[1200], out[1200]; snprintf(gone, sizeof gone, "%s/RomFS", root); snprintf(fifo, sizeof fifo, "%s/fifo", root); snprintf(out, sizeof out, "%s/fatal.txt", root);
        mkfifo(fifo, 0644);
        const char *paths[2] = {gone, fifo};
        for (int i = 0; i < 2; i++) {
            fflush(NULL); pid_t pid = fork();
            if (!pid) { freopen(out, "w", stderr); setvbuf(stderr, NULL, _IONBF, 0) /* as Bionic's stays: glibc buffers a reopened one */; setenv("DM_ROMFS", paths[i], 1); h_fs_MountRom("rom", NULL, 0); _exit(0); }
            int st = 0; waitpid(pid, &st, 0);
            char line[512] = {0}; FILE *f = fopen(out, "r"); if (f) { fread(line, 1, sizeof line - 1, f); fclose(f); }
            CHECK(WIFSIGNALED(st) && WTERMSIG(st) == SIGABRT && strstr(line, "FATAL the game files") && strstr(line, paths[i]), "%s game files stop the rom mount", i ? "a fifo as the" : "missing");
        }
    }

    printf("RomFS image\n");   // written by hand in romfs_image.py's layout: /data/a = "hello", /data/b empty directory, /data/c = "xy"
    {   uint8_t img[32 + 7 + 5 * 24 + 7] = {0}; uint64_t hd[3] = {39, 5 * 24 + 7, 5};
        img_ent e[5] = {{1, 1, 0, 0, 0, 0}, {2, 3, 0, 4, 0, 0}, {32, 5, 4, 1, 1, 0}, {5, 0, 5, 1, 0, 0}, {37, 2, 6, 1, 1, 0}};
        memcpy(img, "DMROMFS1", 8); memcpy(img + 8, hd, sizeof hd); memcpy(img + 32, "helloxy", 7); memcpy(img + 39, e, sizeof e); memcpy(img + 39 + sizeof e, "dataabc", 7);
        char ip[1100]; snprintf(ip, sizeof ip, "%s/rom.img", root); FILE *f = fopen(ip, "wb"); fwrite(img, 1, sizeof img, f); fclose(f);
        setenv("DM_ROMFS", ip, 1); unsetenv("DM_ROMFS_OVERLAY"); CHECK(h_fs_MountRom("rom", NULL, 0) == RES_OK, "mount the image");
        CHECK(read_fs("rom:/data/a", got, sizeof got) && !strcmp(got, "hello"), "reads a file"); CHECK(read_fs("rom:/data/../data/c", got, sizeof got) && !strcmp(got, "xy"), "reads the next file, through ..");
        uint64_t h; size_t n = 0; int64_t sz = 0; char b[16] = {0};
        CHECK(h_fs_OpenFile(&h, "rom:/data/a", MODE_READ) == RES_OK && h_fs_ReadFile(&n, h, 3, b, 10) == RES_OK && n == 2 && !memcmp(b, "lo", 2), "a read stops at the end of the file (got %zu)", n);
        CHECK(h_fs_GetFileSize(&sz, h) == RES_OK && sz == 5 && h_fs_GetFileOpenMode(h) == MODE_READ, "size 5, open for reading");
        // the overloads without a bytes-read output must read in full: a short read is a failure, with or without read options
        { const uint32_t opt = 0; memset(b, 0, sizeof b);
          CHECK(h_fs_ReadFileExact(h, 1, b, 4) == RES_OK && !memcmp(b, "ello", 4) && h_fs_ReadFileExactOpt(h, 0, b, 5, &opt) == RES_OK && !memcmp(b, "hello", 5), "full reads without a byte count succeed");
          CHECK(h_fs_ReadFileExact(h, 3, b, 10) != RES_OK && h_fs_ReadFileExactOpt(h, 3, b, 10, &opt) != RES_OK, "short reads without a byte count fail"); }
        h_fs_CloseFile(h);
        CHECK(h_fs_GetFileSize(&sz, 0) == RES_FAIL, "a null handle fails (the log names it)");
        // entry 4: its index has low bits set, which Metroid Prime 4's file device masks off (handle & ~7) as it may of a Horizon pointer
        CHECK(h_fs_OpenFile(&h, "rom:/data/c", MODE_READ) == RES_OK && !(h & 15) && h_fs_ReadFile(&n, h & ~7ull, 0, b, 10) == RES_OK && n == 2 && !memcmp(b, "xy", 2), "entry 4 still reads after its handle's low bits are masked off (%#llx)", (unsigned long long)h);
        CHECK(h_fs_GetFileSize(&sz, h & ~7ull) == RES_OK && sz == 2, "and is 2 bytes"); h_fs_CloseFile(h & ~7ull);
        CHECK(read_fs("rom:\\data\\c", got, sizeof got) && !strcmp(got, "xy") && read_fs("rom:\\data\\..\\data\\a", got, sizeof got) && !strcmp(got, "hello"), "backslash paths, also through ..");
        CHECK(h_fs_OpenFile(&h, "rom:/data/x", MODE_READ) == RES_PATH_NOT_FOUND, "a missing file is not found");
        CHECK(h_fs_OpenFile(&h, "rom:/data/A", MODE_READ) == RES_PATH_NOT_FOUND, "names are case-sensitive");
        CHECK(h_fs_OpenFile(&h, "rom:/data/b", MODE_READ) == RES_PATH_NOT_FOUND, "a directory does not open as a file");
        CHECK(h_fs_OpenFile(&h, "rom:/data/a", MODE_WRITE) == RES_FAIL && h_fs_CreateFile("rom:/data/a", 1) == RES_PATH_EXISTS, "refuses writes; create answers \"exists\"");
        int32_t t = -1; CHECK(h_fs_GetEntryType(&t, "rom:/data/b") == RES_OK && t == ENT_DIR && h_fs_GetEntryType(&t, "rom:/data/c") == RES_OK && t == ENT_FILE, "entry types");
        DirectoryEntry de[4]; int64_t cnt = 0;
        CHECK(h_fs_OpenDirectory(&h, "rom:/data", DIRMODE_DIR | DIRMODE_FILE) == RES_OK && h_fs_DirCount(&cnt, h) == RES_OK && cnt == 3, "a directory of 3 entries (%lld)", (long long)cnt);
        CHECK(h_fs_ReadDirectory(&cnt, de, h, 4) == RES_OK && cnt == 3 && !strcmp(de[0].name, "a") && de[0].size == 5 && de[1].type == ENT_DIR && !strcmp(de[2].name, "c"), "lists a, b, c"); h_fs_CloseDirectory(h);
        CHECK(h_fs_OpenDirectory(&h, "rom:/", DIRMODE_FILE) == RES_OK && h_fs_ReadDirectory(&cnt, de, h, 4) == RES_OK && cnt == 0, "the file filter hides directories"); h_fs_CloseDirectory(h);
        CHECK(h_fs_OpenDirectory(&h, "rom:/data/b", DIRMODE_DIR | DIRMODE_FILE) == RES_OK && h_fs_DirCount(&cnt, h) == RES_OK && cnt == 0, "an empty directory"); h_fs_CloseDirectory(h);
        g_nmnt = 0;
        char ov[1100], ovd[1200]; snprintf(ov, sizeof ov, "%s/imgov", root); snprintf(ovd, sizeof ovd, "%s/data", ov); mkdir(ov, 0755); mkdir(ovd, 0755);
        snprintf(fn, sizeof fn, "%s/a", ovd); put(fn, "mod"); snprintf(fn, sizeof fn, "%s/new", ovd); put(fn, "added");
        setenv("DM_ROMFS_OVERLAY", ov, 1); CHECK(h_fs_MountRom("rom", NULL, 0) == RES_OK, "mount the image with an overlay folder");
        CHECK(read_fs("rom:/data/a", got, sizeof got) && !strcmp(got, "mod"), "the overlay file wins over the image");
        CHECK(read_fs("rom:/data/c", got, sizeof got) && !strcmp(got, "xy") && read_fs("rom:/data/new", got, sizeof got) && !strcmp(got, "added"), "image files and overlay-only files both read");
        CHECK(h_fs_OpenDirectory(&h, "rom:/data", DIRMODE_DIR | DIRMODE_FILE) == RES_OK && h_fs_ReadDirectory(&cnt, de, h, 4) == RES_OK && cnt == 4, "the listing merges both, once each (%lld)", (long long)cnt);
        int seen = 0; for (int i = 0; i < cnt; i++) { if (!strcmp(de[i].name, "a")) seen += de[i].size == 3; if (!strcmp(de[i].name, "b")) seen += de[i].type == ENT_DIR; if (!strcmp(de[i].name, "c")) seen += de[i].size == 2; if (!strcmp(de[i].name, "new")) seen += de[i].size == 5; }
        CHECK(seen == 4, "with the right types and sizes"); h_fs_CloseDirectory(h);
        CHECK(read_fs("rom:\\data\\a", got, sizeof got) && !strcmp(got, "mod") && read_fs("rom:\\data\\c", got, sizeof got) && !strcmp(got, "xy"), "backslash paths reach the overlay folder and the image");
        h = 0; cnt = -1; CHECK(h_fs_OpenDirectory(&h, "rom:\\data", DIRMODE_DIR | DIRMODE_FILE) == RES_OK && h_fs_DirCount(&cnt, h) == RES_OK && cnt == 4, "and list the merged directory (%lld)", (long long)cnt); h_fs_CloseDirectory(h);
        unsetenv("DM_ROMFS_OVERLAY"); g_nmnt = 0;
        snprintf(fn, sizeof fn, "%s/2.img", root); CHECK(!link(ip, fn), "stage a DLC image"); setenv("DM_AOC_DIR", root, 1);
        size_t cache = 0;
        CHECK(h_fs_QueryAocCache(&cache, 2) == RES_OK && cache == 176, "DLC image reports Horizon table size (176, got %zu)", cache);
        CHECK(h_fs_MountAoc("aoc", 2, NULL, 0) == RES_OK && read_fs("aoc:/data/a", got, sizeof got) && !strcmp(got, "hello"), "DLC mounts and reads directly from its image");
        {   // one mount name for each add-on in turn, unmounted in between (Pokémon Friends' AocVersionCheker: "AVCtitle")
            memcpy(img + 32, "HELLO", 5); snprintf(fn, sizeof fn, "%s/3.img", root); f = fopen(fn, "wb"); fwrite(img, 1, sizeof img, f); fclose(f); memcpy(img + 32, "hello", 5);
            int before = g_nmnt;
            CHECK(h_fs_MountAoc("AVC", 2, NULL, 0) == RES_OK && read_fs("AVC:/data/a", got, sizeof got) && !strcmp(got, "hello"), "the first add-on under a name");
            h_fs_Unmount("AVC"); CHECK(!h_fs_IsMounted("AVC"), "Unmount releases an add-on's name");
            CHECK(!h_fs_IsMounted("") && !read_fs(":/data/a", got, sizeof got), "a released entry answers to no name, the empty one included");
            CHECK(h_fs_MountAoc("AVC", 3, NULL, 0) == RES_OK && read_fs("AVC:/data/a", got, sizeof got) && !strcmp(got, "HELLO"), "the next add-on under that name shows its own files (got %s)", got);
            h_fs_Unmount("AVC");
            CHECK(h_fs_MountAoc("AVC", 2, NULL, 0) == RES_OK && read_fs("AVC:/data/a", got, sizeof got) && !strcmp(got, "hello") && g_nmnt == before + 2,
                  "the first add-on again takes its entry back (%d entries for two add-ons)", g_nmnt - before);
            CHECK(h_fs_MountAoc("AVC", 3, NULL, 0) == RES_OK && read_fs("AVC:/data/a", got, sizeof got) && !strcmp(got, "hello"), "a name still in use keeps its target, as before");
            CHECK(h_fs_MountRom("rom", NULL, 0) == RES_OK, "mount the RomFS"); h_fs_Unmount("rom");
            CHECK(h_fs_IsMounted("rom") && read_fs("rom:/data/c", got, sizeof got) && !strcmp(got, "xy"), "Unmount leaves the RomFS mounted, as every mount but an add-on's");
        }
        unsetenv("DM_AOC_DIR"); g_nmnt = 0;
        {   // a file the image marks damaged (IMG_ENT_DAMAGED) still reads, and the mount counts it and the first open names it once
            romfs_img *clean = img_open(ip); CHECK(clean && !clean->damaged, "a clean image has no damaged files"); romfs_image_close(clean);
            e[2].flags = IMG_ENT_DAMAGED; memcpy(img + 39, e, sizeof e);
            f = fopen(ip, "wb"); fwrite(img, 1, sizeof img, f); fclose(f);
            CHECK(h_fs_MountRom("rom", NULL, 0) == RES_OK && g_mnt[0].img && g_mnt[0].img->damaged == 1, "a damaged file mounts, and is counted");
            CHECK(g_mnt[0].img->e[2].flags == IMG_ENT_DAMAGED, "not named before its first open");
            CHECK(read_fs("rom:/data/c", got, sizeof got) && !strcmp(got, "xy") && g_mnt[0].img->e[4].flags == 0, "opening a clean file names nothing");
            CHECK(read_fs("rom:/data/a", got, sizeof got) && !strcmp(got, "hello") && g_mnt[0].img->e[2].flags == (IMG_ENT_DAMAGED | IMG_ENT_REPORTED), "the damaged file reads as written, and is named");
            CHECK(read_fs("rom:/data/a", got, sizeof got) && !strcmp(got, "hello"), "and reads again");
            uint64_t ih = 0; size_t in = 0; char ib[4];
            CHECK(!h_fs_OpenFile(&ih, "rom:/data/c", MODE_READ) && !truncate(ip, 38), "the mounted image loses the last byte of a two-byte file");
            CHECK(h_fs_ReadFile(&in, ih, 0, ib, 2) == RES_FAIL && h_fs_ReadFile(&in, ih, 1, ib, 1) == RES_FAIL, "bytes the storage no longer has are an error, not a short read");
            CHECK(!h_fs_ReadFile(&in, ih, 2, ib, 1) && !in, "the file's own end still gives zero bytes");
            h_fs_CloseFile(ih);
            g_nmnt = 0;
            e[2].flags = 2; memcpy(img + 39, e, sizeof e); f = fopen(ip, "wb"); fwrite(img, 1, sizeof img, f); fclose(f);
            CHECK(!img_open(ip), "an unknown flag on a file is refused");
            e[2].flags = 0; e[1].flags = IMG_ENT_DAMAGED; memcpy(img + 39, e, sizeof e); f = fopen(ip, "wb"); fwrite(img, 1, sizeof img, f); fclose(f);
            CHECK(!img_open(ip), "a damaged flag on a directory is refused");
            e[1].flags = 0; memcpy(img + 39, e, sizeof e);
        }
        f = fopen(ip, "wb"); fwrite(img, 1, 39 + 50, f); fclose(f);   // cut off inside the index, as a copy stopped partway
        CHECK(!img_open(ip), "a cut-off image is refused");
    }
    nup_tests(root);
    dict_tests(root);
    snprintf(save, sizeof save, "%s/save", root); snprintf(work, sizeof work, "%s.work", save);
    mkdir(save, 0755); snprintf(p, sizeof p, "%s/a", save); put(p, "old");
    setenv("DM_SAVE", save, 1); setenv("DM_TEST_FS_FAIL", "write:5:28", 1);   // the 5th save write fails, errno 28 = ENOSPC
    CHECK(h_fs_MountSave("save", NULL) == RES_OK, "mount the save");

    // Save write count: (1)=1st (2)=2nd (3)=3rd (4)=4th/5th/6th/7th (5)=8th
    printf("① pwrite returns 0\n");
    g_mode = 1; g_calls = 0;
    CHECK(write_save("save:/a", "xyz") == RES_FAIL, "WriteFile returns failure 0x2A2");
    CHECK(g_calls == 1, "pwrite called only once (actually %d times; it used to retry forever)", g_calls);

    printf("② pwrite writes in pieces\n");
    g_mode = 2; g_calls = 0;
    CHECK(write_save("save:/a", "abcdefg") == RES_OK, "WriteFile succeeds");
    CHECK(g_calls == 2, "pwrite called twice (3 bytes + 4 bytes; actually %d)", g_calls);
    snprintf(p, sizeof p, "%s/a", work); CHECK(same(p, "abcdefg"), "the work directory holds the complete abcdefg");
    g_mode = 0;

    printf("③ transaction\n");
    CHECK(h_fs_Commit("save") == RES_FAIL && g_nfail == 1 && g_lasterr == ENOSPC, "the Commit of the transaction holding ①② is refused, front end notified once errno=ENOSPC (actually %d times errno=%d)", g_nfail, g_lasterr);
    snprintf(p, sizeof p, "%s/a", work); CHECK(same(p, "old"), "work directory discarded, back to the committed version old");
    CHECK(write_save("save:/a", "new") == RES_OK, "next transaction: write new");
    snprintf(p, sizeof p, "%s/a", save); CHECK(same(p, "old"), "before Commit the committed directory is still old");
    CHECK(h_fs_Commit("save") == RES_OK, "Commit");
    CHECK(same(p, "new"), "after Commit the committed directory is new");
    CHECK(spare_is(save, "old"), "no .new left (DM_SAVE_DELTA=1: it keeps the swapped-out old version whole for the next Commit)");

    printf("④ DM_TEST_FS_FAIL=write:5:28\n");
    CHECK(write_save("save:/b", "4") == RES_PATH_NOT_FOUND, "(b does not exist: open fails, not counted as a write)");
    h_fs_CreateFile("save:/b", 0);
    CHECK(write_save("save:/b", "4") == RES_OK, "4th write succeeds");
    errno = 0; CHECK(write_save("save:/b", "5") == RES_FAIL && errno == 28, "5th write fails errno=28 (actually errno=%d)", errno);
    CHECK(write_save("save:/b", "6") == RES_OK, "6th write succeeds");
    CHECK(h_fs_Commit("save") == RES_FAIL && g_nfail == 2 && g_lasterr == 28, "that transaction's Commit is refused, front end notified errno=28 (%d times in total)", g_nfail);
    snprintf(p, sizeof p, "%s/b", save); CHECK(access(p, F_OK) != 0, "committed directory unchanged (no b)");
    snprintf(p, sizeof p, "%s/b", work); CHECK(access(p, F_OK) != 0, "work directory discarded (no b)");
    snprintf(p, sizeof p, "%s/a", save); CHECK(same(p, "new"), "committed directory a is still new");
    h_fs_CreateFile("save:/b", 0);
    CHECK(write_save("save:/b", "7") == RES_OK && h_fs_Commit("save") == RES_OK, "next transaction: write b=7, Commit succeeds");
    snprintf(p, sizeof p, "%s/b", save); CHECK(same(p, "7"), "final committed b = 7 (the next transaction's content)");
    CHECK(g_nfail == 2, "a successful transaction sends no notification (still %d times in total)", g_nfail);

    printf("⑤ remounting discards uncommitted content\n");
    CHECK(write_save("save:/a", "v9") == RES_OK, "write a=v9 without committing");
    g_nmnt = 0;                                                        // simulate a process restart: clear the mount table
    CHECK(h_fs_MountSave("save", NULL) == RES_OK, "remount");
    snprintf(p, sizeof p, "%s/a", work); CHECK(same(p, "new"), "work directory a is back to the committed version new");
    snprintf(p, sizeof p, "%s/b", work); CHECK(same(p, "7"), "work directory b = the committed 7");

    printf("⑥ failed writes are handled without exiting (DM_TEST_FS_FAILAT)\n");
    unsetenv("DM_TEST_FS_FAIL");
    // 6a Recloning after a refused commit fails: do not exit, the work directory is untouched and the committed version unchanged; the next commit is refused again and the reclone succeeds; the transaction after that commits normally
    setenv("DM_TEST_FS_FAILAT", "reclone:1", 1);
    CHECK(write_save("save:/a", "bad") == RES_OK, "write a=bad");
    save_poison(ENOSPC); int nf0 = g_nfail;   // a save write of this transaction failed
    CHECK(h_fs_Commit("save") == RES_FAIL && g_nfail == nf0 + 1, "this transaction is refused (injected reclone failure), the process is still alive, front end notified once");
    snprintf(p, sizeof p, "%s/a", save); CHECK(same(p, "new"), "committed directory a is still new");
    snprintf(p, sizeof p, "%s/a", work); CHECK(same(p, "bad"), "work directory not deleted (a is still bad)");
    CHECK(h_fs_Commit("save") == RES_FAIL && g_nfail == nf0 + 2, "still tainted: the next commit is refused too");
    snprintf(p, sizeof p, "%s/a", work); CHECK(same(p, "new"), "this time the reclone works: work directory a is back to new");
    snprintf(p, sizeof p, "%s.re", work); CHECK(access(p, F_OK) != 0, "no .re left");
    CHECK(write_save("save:/a", "good") == RES_OK && h_fs_Commit("save") == RES_OK, "next transaction writes a=good, commit succeeds");
    snprintf(p, sizeof p, "%s/a", save); CHECK(same(p, "good"), "committed a = good");
    // 6b Writing the guest name after a rename fails and the rollback fails too: do not exit; the file is in a transactional save, so this transaction's commit is refused and the committed version is unchanged; after recloning everything works
    setenv("DM_TEST_FS_FAILAT", "guestname:1,renameback:1", 1);
    h_fs_CreateFile("save:/c", 0); CHECK(write_save("save:/c", "c") == RES_OK, "write c");
    CHECK(h_fs_RenameFile("save:/c", "save:/d") != RES_OK, "rename c → d returns failure (both steps injected to fail), the process is still alive");
    nf0 = g_nfail; CHECK(h_fs_Commit("save") == RES_FAIL && g_nfail == nf0 + 1, "this transaction's commit is refused");
    snprintf(p, sizeof p, "%s/c", save); CHECK(access(p, F_OK) != 0, "committed directory has no c");
    snprintf(p, sizeof p, "%s/d", save); CHECK(access(p, F_OK) != 0, "committed directory has no d");
    snprintf(p, sizeof p, "%s/a", save); CHECK(same(p, "good"), "committed a is still good");
    CHECK(write_save("save:/a", "ok2") == RES_OK && h_fs_Commit("save") == RES_OK, "the next transaction commits as usual");
    // 6c Cloning the work directory at mount fails: do not exit; mount the committed directory read-only instead. Reads work, writes fail, commits are no-ops, the committed version is unchanged, and the front end is notified once; the next normal mount works as before
    setenv("DM_TEST_FS_FAILAT", "mountclone:1", 1); g_nmnt = 0; nf0 = g_nfail;
    snprintf(p, sizeof p, "rm -rf '%s'", work); system(p);
    CHECK(h_fs_MountSave("save", NULL) == RES_OK && g_nfail == nf0 + 1, "mount returns success, front end notified once (actually %d times)", g_nfail - nf0);
    CHECK(read_fs("save:/a", got, sizeof got) && !strcmp(got, "ok2"), "the read-only mount reads the committed a=ok2 (read %s)", got);
    CHECK(write_save("save:/a", "zzz") != RES_OK, "writes fail");
    CHECK(h_fs_Commit("save") == RES_OK, "commit is a no-op");
    snprintf(p, sizeof p, "%s/a", save); CHECK(same(p, "ok2"), "committed a is still ok2");
    unsetenv("DM_TEST_FS_FAILAT"); g_nmnt = 0;
    CHECK(h_fs_MountSave("save", NULL) == RES_OK && write_save("save:/a", "ok3") == RES_OK && h_fs_Commit("save") == RES_OK, "remount without injection: transactional as usual, writing a=ok3 and committing succeed");
    snprintf(p, sizeof p, "%s/a", save); CHECK(same(p, "ok3"), "committed a = ok3");

    printf("⑦ backslash paths on a save\n");
    {   uint64_t h; DirectoryEntry de[4]; int64_t cnt = 0; int32_t t = -1;
        CHECK(h_fs_CreateDirectory("save:\\dir") == RES_OK && h_fs_CreateFile("save:\\dir\\f", 0) == RES_OK && write_save("save:\\dir\\f", "bs") == RES_OK, "create and write save:\\dir\\f");
        CHECK(read_fs("save:/dir/f", got, sizeof got) && !strcmp(got, "bs"), "it is save:/dir/f");
        CHECK(h_fs_RenameFile("save:\\dir\\f", "save:\\dir\\g") == RES_OK && h_fs_GetEntryType(&t, "save:/dir/g") == RES_OK && t == ENT_FILE, "rename by backslash path");
        h = 0; CHECK(h_fs_OpenDirectory(&h, "save:\\dir", DIRMODE_FILE) == RES_OK && h_fs_ReadDirectory(&cnt, de, h, 4) == RES_OK && cnt == 1 && !strcmp(de[0].name, "g"), "the directory lists g, not a name with backslashes (%s)", cnt ? de[0].name : "-"); h_fs_CloseDirectory(h);
    }

    printf("⑧ a save folder that cannot clone, and symlinks in recursive deletes\n");
    {   g_nmnt = 0; g_clone_enotsup = 1; int nf1 = g_nfail;
        rm_tree(work);   // a mount brings a .work left from last time up to date and clones only when there is none
        CHECK(h_fs_MountSave("save", NULL) == RES_OK && g_mnt[0].ro && g_nfail == nf1 + 1, "clonefile ENOTSUP: the committed save mounts read-only and the front end is told once");
        CHECK(read_fs("save:/a", got, sizeof got) && !strcmp(got, "ok3"), "the committed save still reads (a = %s)", got);
        CHECK(write_save("save:/a", "lost") != RES_OK, "a write is refused");
        snprintf(p, sizeof p, "%s/a", save); CHECK(same(p, "ok3"), "committed a is still ok3");
        g_clone_enotsup = 0; g_nmnt = 0;
        CHECK(h_fs_MountSave("save", NULL) == RES_OK && !g_mnt[0].ro, "with cloning back, the save mounts writable");
        char victim[1100], vf[1200], lnk[1200];
        snprintf(victim, sizeof victim, "%s/victim", root); mkdir(victim, 0755); snprintf(vf, sizeof vf, "%s/keep", victim); put(vf, "keep");
        CHECK(h_fs_CreateDirectory("save:/d") == RES_OK, "create save:/d");
        snprintf(lnk, sizeof lnk, "%s/d/lnk", work); CHECK(symlink(victim, lnk) == 0, "a symlink to a directory outside the save inside save:/d");
        CHECK(h_fs_DeleteDirRec("save:/d") == RES_OK && access(lnk, F_OK) && same(vf, "keep"), "DeleteDirectoryRecursively removes the symlink, not its target's files");
        CHECK(h_fs_CreateDirectory("save:/d") == RES_OK && symlink(victim, lnk) == 0, "the same again in a new save:/d");
        CHECK(h_fs_CleanDirRec("save:/d") == RES_OK && access(lnk, F_OK) && same(vf, "keep"), "CleanDirectoryRecursively removes the symlink, not its target's files");
        snprintf(lnk, sizeof lnk, "%s/lnk2", root); symlink(victim, lnk); errno = 0;
        CHECK(rm_tree(lnk) == -1 && errno == ENOTDIR && same(vf, "keep"), "rm_tree of a symlink to a directory refuses it (ENOTDIR) and leaves the target alone");
        CHECK(h_fs_CreateDirectory("save:/full") == RES_OK && h_fs_CreateFile("save:/full/f", 1) == RES_OK, "create save:/full with a file in it");
        CHECK(h_fs_DeleteDir("save:/full") == RES_DIR_NOT_EMPTY && h_fs_DeleteDirRec("save:/full") == RES_OK, "DeleteDirectory of a folder that holds a file → DirectoryNotEmpty (after Lichii 37d0ad6018); the recursive delete removes it");
    }

    printf("⑨ Unmount: a no-op with one user; with more, a save's entry is freed and the next save mount takes it\n");
    {   extern int g_test_users; g_nmnt = 0;
        CHECK(h_fs_MountSave("save", NULL) == RES_OK && write_save("save:/a", "keep") == RES_OK, "one user: mount, write a=keep without committing");
        h_fs_Unmount("save");
        CHECK(g_nmnt == 1 && !strcmp(g_mnt[0].name, "save") && read_fs("save:/a", got, sizeof got) && !strcmp(got, "keep"), "one user: Unmount leaves the mount and its uncommitted write (a = %s)", got);
        CHECK(h_fs_Commit("save") == RES_OK, "commit a=keep");
        g_test_users = 2; int i = 0;
        for (; i < MAX_MOUNT + 8; i++) { h_fs_Unmount("save"); if (h_fs_MountSave("save", NULL) != RES_OK) break; }
        CHECK(i == MAX_MOUNT + 8 && g_nmnt == 1 && g_mnt[0].txn_root == 0, "two users: %d Unmount + mount cycles keep one entry (table holds %d)", MAX_MOUNT + 8, g_nmnt);
        CHECK(write_save("save:/a", "drop") == RES_OK, "write a=drop without committing"); h_fs_Unmount("save");
        CHECK(!g_mnt[0].name[0], "Unmount frees the save's name");
        CHECK(h_fs_MountSave("save", NULL) == RES_OK && g_nmnt == 1 && read_fs("save:/a", got, sizeof got) && !strcmp(got, "keep"), "the mount after Unmount starts from the committed save, in the same entry (a = %s)", got);
        // an entry whose transaction another mounted name still shares is not taken: that name's pending writes live in it
        CHECK(h_fs_MountSave("alias", NULL) == RES_OK && g_nmnt == 2 && g_mnt[1].txn_root == 0, "an alias shares entry 0's transaction");
        CHECK(write_save("alias:/a", "pending") == RES_OK, "write a=pending through the alias"); h_fs_Unmount("save");
        CHECK(h_fs_MountSave("save", NULL) == RES_OK && g_nmnt == 3 && g_mnt[2].txn_root == 0, "a new mount of the save appends (entry 0 is the alias's transaction) and shares it (table holds %d)", g_nmnt);
        CHECK(read_fs("save:/a", got, sizeof got) && !strcmp(got, "pending") && h_fs_Commit("alias") == RES_OK, "and sees the alias's pending write (a = %s), which commits", got);
        snprintf(p, sizeof p, "%s/a", save); CHECK(same(p, "pending"), "committed a = pending");
        g_test_users = 1;
    }
    {   // Unmount follows who holds the mount: the host's table is permanent, the SDK's entry is released in the SDK, so the name can be mounted again
        CHECK(h_fs_IsMounted("save"), "the host holds save");
        h_fs_Unmount("cache"); CHECK(1, "Unmount with no SDK in the process is a no-op");
        t_guest_sym = sdk_sym; g_sdk_cache_mounted = 1;
        h_fs_Unmount("save");
        CHECK(!g_sdk_asked && !g_sdk_unmounts && h_fs_IsMounted("save"), "a host mount stays and the SDK is not asked");
        h_fs_Unmount("nowhere");
        CHECK(g_sdk_asked == 1 && !g_sdk_unmounts, "a name in neither table is a no-op (the SDK's Unmount would abort on it)");
        h_fs_Unmount(NULL);
        CHECK(g_sdk_asked == 1 && !g_sdk_unmounts, "a null name reaches no SDK call");
        h_fs_Unmount("cache");
        CHECK(g_sdk_unmounts == 1 && !g_sdk_cache_mounted, "an SDK-owned mount is released in the SDK");
        h_fs_Unmount("cache");
        CHECK(g_sdk_unmounts == 1, "unmounting it again does not reach the SDK's Unmount");
        g_sdk_cache_mounted = 1; g_sdk_no_is_mounted = 1; h_fs_Unmount("cache");
        CHECK(g_sdk_unmounts == 1 && g_sdk_cache_mounted, "an SDK without an IsMounted symbol: no blind Unmount");
        t_guest_sym = NULL;
    }

    printf("⑩ a leftover .new this process cannot delete (its folders belong to another user: a save copied in over adb)\n");
    if (geteuid()) {   // (root deletes it anyway: nothing to check)
        char neu[1100], sub[1200], f[1300], cmd2[2600]; int nf2 = g_nfail;
        snprintf(neu, sizeof neu, "%s.new", save); snprintf(sub, sizeof sub, "%s/sub", neu); snprintf(f, sizeof f, "%s/f", sub);
        snprintf(p, sizeof p, "%s/a", save);
        // at mount: the session before could not clear the version its commit swapped out
        g_nmnt = 0; mkdir(neu, 0755); mkdir(sub, 0755); put(f, "foreign"); chmod(sub, 0555);
        CHECK(h_fs_MountSave("save", NULL) == RES_OK && !g_mnt[0].ro && g_nfail == nf2, "the save still mounts writable, with no failure notice");
        CHECK(access(neu, F_OK) != 0, "the leftover no longer holds the .new name");
        CHECK(write_save("save:/a", "after") == RES_OK && h_fs_Commit("save") == RES_OK && same(p, "after"), "a write commits (a = after)");
        // at a commit: the same leftover appears while the save is mounted
        mkdir(neu, 0755); mkdir(sub, 0755); put(f, "foreign"); chmod(sub, 0555);
        CHECK(write_save("save:/a", "again") == RES_OK && h_fs_Commit("save") == RES_OK && same(p, "again"), "a commit that finds one goes through (a = again)");
        CHECK(spare_is(save, "after") && access(sub, F_OK) != 0, "and no .new left (DM_SAVE_DELTA=1: it holds the version before it and nothing of the leftover)");
        snprintf(cmd2, sizeof cmd2, "chmod -R u+w '%s'.new.stale-* 2>/dev/null; ls -d '%s'.new.stale-* >/dev/null 2>&1", save, save);
        CHECK(system(cmd2) == 0, "the leftovers are kept beside the save as .new.stale-<n>");
    }

    printf("⑪ repeated save commit failures are deduplicated per path with a count\n");
    // (this fork renames a leftover it cannot delete to <save>.new.stale-<n>, ⑩: the failure needs one it can neither delete nor rename, so the 100 names are taken)
    {   char neu[1100], neuc[1200], out[1100], aside[1200], cmd3[2600];
        for (int n = 0; n < 100; n++) { snprintf(aside, sizeof aside, "%s.new.stale-%d", save, n); mkdir(aside, 0755); }
        snprintf(neu, sizeof neu, "%s.new", save);
        snprintf(neuc, sizeof neuc, "%s/stuck", neu);
        snprintf(out, sizeof out, "%s/commit_dedup.txt", root);
        // found by the first commit after a mount: no version of ours is in .new (spare 0), so it has to go before anything is copied
        rm_tree(neu); g_nmnt = 0; CHECK(h_fs_MountSave("save", NULL) == RES_OK && !g_mnt[0].ro && g_mnt[0].spare == 0, "mounted, with no version kept in .new");
        mkdir(neu, 0755); put(neuc, "x"); chmod(neu, 0555);
        fflush(NULL); pid_t pid = fork();
        if (!pid) {
            freopen(out, "w", stderr);
            for (int k = 0; k < 25; k++) {
                if (h_fs_Commit("save") != RES_FAIL) _exit(2);
            }
            chmod(neu, 0755);
            if (h_fs_Commit("save") != RES_OK) _exit(3);
            if (h_fs_Commit("save") != RES_OK) _exit(4);
            fflush(stderr);
            _exit(0);
        }
        int st = 0; waitpid(pid, &st, 0);
        chmod(neu, 0755); rm_tree(neu);
        // the same while .new is the version the last commit took out: a commit with nothing to write needs no .new and passes, one with a change is refused until .new can go
        {   char q[1100], out2[1100]; snprintf(q, sizeof q, "%s/a", save); snprintf(out2, sizeof out2, "%s/commit_dedup2.txt", root);
            CHECK(write_save("save:/a", "kept") == RES_OK && h_fs_Commit("save") == RES_OK && same(q, "kept"), "a commit (a = kept)");
            const int kept = spare_on(); if (!kept) mkdir(neu, 0755);
            put(neuc, "x"); chmod(neu, 0555); fflush(NULL); pid_t pid2 = fork();
            if (!pid2) {
                freopen(out2, "w", stderr);
                for (int k = 0; kept && k < 25; k++) if (h_fs_Commit("save") != RES_OK || !same(q, "kept") || !same(neuc, "x")) _exit(2);
                if (write_save("save:/a", "changed") != RES_OK) _exit(3);
                for (int k = 0; k < 25; k++) if (h_fs_Commit("save") != RES_FAIL || !same(q, "kept")) _exit(4);
                chmod(neu, 0755);
                if (h_fs_Commit("save") != RES_OK || !same(q, "changed")) _exit(5);
                char n2[1200]; snprintf(n2, sizeof n2, "%s/stuck", save); if (!access(n2, F_OK) || !access(neuc, F_OK)) _exit(6);
                fflush(stderr); _exit(0);
            }
            int st2 = 0; waitpid(pid2, &st2, 0); chmod(neu, 0755); rm_tree(neu); g_mnt[0].spare = 0;
            CHECK(WIFEXITED(st2) && WEXITSTATUS(st2) == 0, "a .new that cannot be changed: 25 commits with nothing to write pass, 25 with a change are refused with the save as it was, then it is saved (step %d)", WEXITSTATUS(st2));
            char b2[8192] = {0}; FILE *f2 = fopen(out2, "r"); if (f2) { fread(b2, 1, sizeof b2 - 1, f2); fclose(f2); }
            int a1 = 0, a2 = 0, a3 = 0, a4 = 0; const char *cl = kept ? "cleared after 24 failed attempts" : "cleared after 25 failed attempts";
            for (const char *x = b2; (x = strstr(x, "save commit: clonefile")); x++) a1++;
            for (const char *x = b2; (x = strstr(x, "cannot clear the")); x++) a2++;
            for (const char *x = b2; (x = strstr(x, "still failing")); x++) a3++;
            for (const char *x = b2; (x = strstr(x, cl)); x++) a4++;
            CHECK(a1 == kept && a2 == 1 && a3 == 1 && a4 == 1, "its log: clone=%d cannot_clear=%d still_failing=%d cleared=%d (expected %d, 1, 1, 1)", a1, a2, a3, a4, kept);
            write_save("save:/a", "again"); CHECK(h_fs_Commit("save") == RES_OK, "a = again once more");
        }
        snprintf(cmd3, sizeof cmd3, "chmod -R u+w '%s'.new.stale-* 2>/dev/null; rm -rf '%s'.new.stale-*", save, save); system(cmd3);
        char buf[8192] = {0}; FILE *f = fopen(out, "r");
        if (f) { fread(buf, 1, sizeof buf - 1, f); fclose(f); }
        int n_cannot = 0, n_still = 0, n_cleared = 0;
        for (const char *q = buf; (q = strstr(q, "cannot clear the")); q++) n_cannot++;
        for (const char *q = buf; (q = strstr(q, "still failing")); q++) n_still++;
        for (const char *q = buf; (q = strstr(q, "cleared after 25 failed attempts")); q++) n_cleared++;
        CHECK(WIFEXITED(st) && WEXITSTATUS(st) == 0, "25 failed commits then recovery after chmod");
        CHECK(n_cannot == 1 && n_still == 1 && n_cleared == 1,
              "deduped log: cannot_clear=%d still_failing=%d cleared=%d (expected 1, 1, 1)", n_cannot, n_still, n_cleared);
    }

    printf("⑫ commit durability, and a save swap journal left part way\n");
    {   char neu[1200], m1[1200], nf[1300], cmd2[1300]; g_nmnt = 0;
        snprintf(neu, sizeof neu, "%s.new", save); snprintf(m1, sizeof m1, "%s.pend1", save); snprintf(nf, sizeof nf, "%s/a", neu); snprintf(p, sizeof p, "%s/a", save);
        CHECK(h_fs_MountSave("save", NULL) == RES_OK && !g_mnt[0].ro, "mount the save");
        setenv("DM_TEST_FS_FAILAT", "commitsync:1", 1);
        CHECK(write_save("save:/a", "synced") == RES_OK && h_fs_Commit("save") == RES_FAIL, "a commit whose new version cannot be synced to the storage is refused");
        CHECK(same(p, geteuid() ? "again" : "pending") && access(neu, F_OK) != 0, "the committed a is unchanged and the unsynced .new is gone");
        unsetenv("DM_TEST_FS_FAILAT");
        CHECK(h_fs_Commit("save") == RES_OK && same(p, "synced"), "the next commit (the work directory still holds a=synced) goes through");
        // a journal (the Android fallback swap's marker) beside the save that recovery cannot finish (it names a folder that is none of the save's): its .new is the only whole copy of the new version
        char other[1200]; snprintf(other, sizeof other, "%s.other", save); mkdir(neu, 0755); put(nf, "journal"); put(m1, other);
        CHECK(write_save("save:/a", "blocked") == RES_OK && h_fs_Commit("save") == RES_FAIL, "a commit with a journal left beside the save is refused");
        CHECK(same(nf, "journal") && !access(m1, F_OK) && same(p, "synced"), "the journal's .new, its marker and the save are kept as they are");
        g_nmnt = 0;
        CHECK(h_fs_MountSave("save", NULL) == RES_OK && g_mnt[0].ro, "a mount with the journal left mounts the save read-only");
        CHECK(same(nf, "journal") && !access(m1, F_OK), "and keeps the .new and the marker (they were cleared before)");
        CHECK(read_fs("save:/a", got, sizeof got) && !strcmp(got, "synced"), "the save still reads (a = %s)", got);
        unlink(m1); snprintf(cmd2, sizeof cmd2, "rm -rf '%s'", neu); system(cmd2); g_nmnt = 0;
        CHECK(h_fs_MountSave("save", NULL) == RES_OK && !g_mnt[0].ro && write_save("save:/a", "after") == RES_OK && h_fs_Commit("save") == RES_OK && same(p, "after"), "with the journal gone the save is writable and commits again");
#if PLAT_ANDROID
        // a journal that names the save's own .new is a swap a kill interrupted: the next mount, or the next commit of the same run, finishes it (plat_swap_recover)
        mkdir(neu, 0755); put(nf, "finished"); put(m1, neu); g_nmnt = 0;
        CHECK(h_fs_MountSave("save", NULL) == RES_OK && !g_mnt[0].ro && same(p, "finished") && access(m1, F_OK) && access(neu, F_OK), "a mount finishes the interrupted swap: the new version is the save, journal and .new gone");
        mkdir(neu, 0755); put(nf, "half"); put(m1, neu);
        CHECK(write_save("save:/a", "last") == RES_OK && h_fs_Commit("save") == RES_OK && same(p, "last") && access(m1, F_OK) && spare_is(save, "half"), "a commit finishes the swap left part way first, then goes through");
#endif
    }

    char cmd[1200]; snprintf(cmd, sizeof cmd, "rm -rf '%s'", root); system(cmd);
    printf("== %d checks, %d failed ==\n", checks, fails);
    return fails != 0;
}
