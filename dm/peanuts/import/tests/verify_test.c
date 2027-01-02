// verify_test: the importer checks a plain NCA against its own hash layers (nx_verify.c; GitHub issue #561) with no game data. The fixture's dumps
// (nsp_fixture.h: made-up keys, a base with a plain or an LZ4-compressed RomFS and the IVFC and PFS0 hash layers a console's NCAs have, its BKTR update,
// an add-on) import as before, and every block of the update's patched RomFS is checked on the way. Then damaged copies, each refused with the file and its
// role named, no .nup written: a file cut short, a container entry shorter than its NCA, a byte flipped in the base's RomFS (read through the update, and
// read for the base's own package), in the update's RomFS (its header and a file it carries), in its ExeFS, in a hash level, in an fs header, and in an LZ4
// section's stored bytes. A byte the update no longer reads from the base does not stop the import. An LZ4 base whose hash levels are sized for more than
// its stored data (the unused hashes zeros, as Echoes of Wisdom's) imports, and a byte of its data or its used hashes is still refused. So does a plain base whose unused hashes fill whole
// blocks two levels up (Hollow Knight: Silksong's), and a byte of its used hashes is still refused.
#define _GNU_SOURCE
#include "nximport.h"
#include "nsp_fixture.h"
#include <dirent.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>

static int fails, checks;
#define CHECK(c, ...) do { checks++; if (!(c)) { fails++; printf("  FAIL "); } else printf("  ok   "); printf(__VA_ARGS__); printf("\n"); fflush(stdout); } while (0)

static const uint64_t TID = 0x0100CCCC0000C000ull, TID_LZ4 = 0x0100CCCC0000D000ull, TID_SLACK = 0x0100CCCC0000E000ull, TID_STUB = 0x0100CCCC0000F000ull, TID_DEEP = 0x0100CCCC00010000ull, TID_MANY = 0x0100CCCC00011000ull;   // PEANUTS: TID_STUB, TID_DEEP
static char dir[500];

static uint8_t *slurp(const char *p, size_t *n) {
    FILE *f = fopen(p, "rb"); if (!f) return NULL;
    fseek(f, 0, SEEK_END); long l = ftell(f); fseek(f, 0, SEEK_SET);
    uint8_t *b = malloc((size_t)l + 1); if (!b || fread(b, 1, (size_t)l, f) != (size_t)l) { free(b); fclose(f); return NULL; }
    fclose(f); *n = (size_t)l; return b;
}
static int exists(const char *p) { struct stat st; return !stat(p, &st); }
static void copy_file(const char *from, const char *to) { size_t n; uint8_t *b = slurp(from, &n); if (!b) abort(); fx_write(to, b, n); free(b); }
static void flip(const char *p, uint64_t at) {   // one byte of a file inverted (under AES-CTR the same byte of the plain text)
    size_t n; uint8_t *b = slurp(p, &n); if (!b || at >= n) abort(); b[at] ^= 0xFF; fx_write(p, b, n); free(b);
}
static void cut(const char *p, size_t drop) { size_t n; uint8_t *b = slurp(p, &n); if (!b || drop >= n) abort(); fx_write(p, b, n - drop); free(b); }
// PEANUTS (#1408): a PFS0's entry named *suffix: its table row (offset @0, size @8) → the row's place in the file; *at, where its bytes start
static size_t pfs0_row(const uint8_t *f, size_t n, const char *suffix, uint64_t *at) {
    uint32_t ne, ss; memcpy(&ne, f + 4, 4); memcpy(&ss, f + 8, 4);
    size_t names = 0x10 + 0x18 * (size_t)ne, data = names + ss;
    for (uint32_t i = 0; i < ne && data <= n; i++) {
        size_t row = 0x10 + 0x18 * (size_t)i; uint32_t no; uint64_t off; memcpy(&no, f + row + 0x10, 4); memcpy(&off, f + row, 8);
        const char *nm = (const char *)f + names + no; size_t l = strlen(nm), sl = strlen(suffix);
        if (l >= sl && !strcmp(nm + l - sl, suffix)) { *at = data + off; return row; }
    }
    abort();
}
static int rm_tree(const char *p) {
    DIR *d = opendir(p); if (!d) return unlink(p);
    struct dirent *e; char q[1200];
    while ((e = readdir(d))) { if (!strcmp(e->d_name, ".") || !strcmp(e->d_name, "..")) continue; snprintf(q, sizeof q, "%s/%s", p, e->d_name); rm_tree(q); }
    closedir(d); return rmdir(p);
}

static int run(const char *out, const char **in, int n, uint64_t tid) {
    char t[20]; snprintf(t, sizeof t, "%016llx", (unsigned long long)tid);
    nximport_cancel(0); unlink(out);
    return nximport_write_nup(out, in, n, t, NULL, NULL);
}
static void good(const char *what, const char **in, int n, uint64_t tid) {
    char out[700]; snprintf(out, sizeof out, "%s/good.nup", dir);
    int rc = run(out, in, n, tid);
    CHECK(!rc && exists(out), "%s imports%s%s", what, rc ? ": " : "", rc ? nximport_last_error() : "");
}
// refused with every one of the texts in expect (NULL-terminated) in the message, and no .nup left
static void refused(const char *what, const char **in, int n, uint64_t tid, const char *const *expect) {
    char out[700]; snprintf(out, sizeof out, "%s/bad.nup", dir);
    int rc = run(out, in, n, tid), all = rc != 0;
    for (const char *const *e = expect; all && *e; e++) all = strstr(nximport_last_error(), *e) != NULL;
    CHECK(all && !exists(out), "%s: refused, no .nup (%s)", what, rc ? nximport_last_error() : "it imported");
}

// 3DECKER-NX (issue #157): refused at the first hash layer, then what the whole NCA says (nximport_check_whole): 1 as it was made, 2 altered, 0 nothing to compare
static int ticks; static long long tick_done, tick_total; static char tick_step[300];
static void tick(void *u, const char *step, long long done, long long total) { ticks++; tick_done = done; tick_total = total; snprintf(tick_step, sizeof tick_step, "%s", step); if (u) nximport_cancel(1); }
static void whole(const char *what, const char **in, int n, uint64_t tid, const char *reason, int want) {
    const char *e[] = { "is damaged: ", reason, NULL }; char why[600];
    refused(what, in, n, tid, e); snprintf(why, sizeof why, "%s", nximport_last_error());
    ticks = 0; int got = nximport_check_whole(tick, NULL);
    CHECK(got == want && !strcmp(why, nximport_last_error()), "  the whole part: %d (wanted %d), the import's own reason kept", got, want);
    CHECK(want > 0 ? ticks && tick_done == tick_total && !strncmp(tick_step, "check/", 6) : !ticks, "  %s", want > 0 ? "its progress reaches the end" : "nothing was read for it");
    CHECK(!nximport_check_whole(tick, NULL), "  asked once more: nothing");
}

// ---- where a title's content NCA lies in its dump
typedef struct Loc { NxContainer c; NxNca n; const NxEntry *e; } Loc;
static void locate(const char *path, Loc *l) {
    NxTitle *ts = NULL; int nt = 0; char nm[48];
    memset(l, 0, sizeof *l);
    if (nx_container_open(&l->c, path) || nx_container_titles(&l->c, &ts, &nt) || !nt) { printf("cannot open %s: %s\n", path, nximport_last_error()); abort(); }
    snprintf(nm, sizeof nm, "%s.nca", ts[0].program[0] ? ts[0].program : ts[0].data);
    if (!(l->e = nx_container_find(&l->c, nm)) || nx_nca_open(&l->n, &l->c, l->e)) abort();
    free(ts);
}
static void unlocate(Loc *l) { nx_nca_close(&l->n); nx_container_close(&l->c); }
static uint64_t at_sec(const Loc *l, int s, uint64_t off) { return l->e->off + l->n.sec[s].off + off; }   // a section's byte in the dump file
// a byte of the update's patched RomFS that the patch itself carries: its place in the patch section (the relocation table, after nx_nca_set_base)
static uint64_t carried(const Loc *u, uint64_t virt) {
    const NxBktr *b = u->n.sec[1].bktr;
    for (uint32_t i = 0; i < b->nr; i++) if (b->r[i].patch && virt >= b->r[i].virt && virt < b->r[i].end) return b->r[i].phys + (virt - b->r[i].virt);
    abort();
}

// every file of a tree read (as the writer reads them, one call each)
static int read_all(NxNode *d) {
    for (int i = 0; i < d->nkids; i++) {
        NxNode *k = d->kids[i];
        if (k->is_dir) { if (read_all(k)) return -1; continue; }
        if (!k->size) continue;
        uint8_t *b = malloc((size_t)k->size); if (!b) abort();
        int rc = nx_node_read(k, 0, b, (size_t)k->size); free(b);
        if (rc) return -1;
    }
    return 0;
}

// 3DECKER-NX: small add-ons of the layouts a good dump can have, for the reports of one Xenoverse 2 add-on refused at hash level 1: is it the reader?
// nf files of size bytes; sec: the section the RomFS is in; big: the levels as a console's packer lays them out (16 KB blocks, each level at a multiple of them)
static void big_layers(FxSec *S, const FxBuf *img) {
    const size_t B = 0x4000; size_t sz[6], off[6]; uint8_t *info = S->hinfo;
    sz[5] = img->n; for (int i = 4; i >= 0; i--) sz[i] = 32 * ((sz[i + 1] + B - 1) / B);
    for (int i = 0; i < 6; i++) off[i] = B * (size_t)i;
    for (int i = 0; i < 5; i++) if (sz[i] > B) abort();
    fx_put(&S->body, NULL, 5 * B); fx_put(&S->body, img->p, img->n); S->data_off = 5 * B;
    memset(info, 0, 0xF8); memcpy(info, "IVFC", 4); fx_w32(info + 4, 0x20000); fx_w32(info + 8, 0x20); fx_w32(info + 0xC, 7);
    for (int i = 4; i >= 0; i--) fx_hashes(S->body.p + off[i + 1], sz[i + 1], B, 1, S->body.p + off[i]);
    for (int i = 0; i < 6; i++) { uint8_t *r = info + 0x10 + 0x18 * i; fx_w64(r, off[i]); fx_w64(r + 8, sz[i]); fx_w32(r + 16, 14); }
    fx_block_hash(S->body.p, sz[0], B, info + 0xC0); S->hinfo_set = 1;
}
static void small_addon(const FxKeys *k, const char *path, int index, int nf, size_t size, int ticket, int crypt, int sec, int big, int lz4) {
    FxNca n; FxFile f[2]; FxBuf img = {0}; memset(&n, 0, sizeof n); memset(f, 0, sizeof f);
    for (int i = 0; i < nf; i++) { snprintf(f[i].path, sizeof f[i].path, "data/f%d.bin", i); f[i].size = size; f[i].data = fx_bytes(size); f[i].base = -1; }
    fx_romfs(f, nf, &img);
    FxSec *S = &n.sec[sec]; n.content_type = 5; S->present = 1; S->fs_type = NX_FS_ROMFS; S->crypt = crypt;
    if (big) big_layers(S, &img);
    else {
        S->data_off = FX_HASH; fx_put(&S->body, NULL, FX_HASH);
        if (lz4) { FxSeg ps[1]; int np; fx_compress(&img, NULL, 0, &S->body, ps, &np, &S->toff, &S->tsize, &S->tcnt); }
        else fx_put(&S->body, img.p, img.n);
        fx_hash_sec(S);
    }
    fx_title(k, path, TID + 0x1000 + (uint64_t)index, TID, 2, 0, &n, ticket, 0, 0);
    free(img.p); free(S->body.p); for (int i = 0; i < nf; i++) free((void *)f[i].data);
}

// 3DECKER-NX (report #8308): hash levels as a console's packer lays them out, of any length: 16 KB blocks, each level at a multiple of them. slack: the levels are
// sized for so many times the data, the rest zeros. pad: every level's size is counted up to its whole block. gap: one more block of random bytes before each level
static void long_layers(FxSec *S, const FxBuf *img, int slack, int pad, int gap) {
    const size_t B = 0x4000; size_t sz[6], off[6], used[6], at = 0; uint8_t *info = S->hinfo;
    sz[5] = img->n; used[5] = (img->n + B - 1) / B; size_t room = used[5] * (size_t)slack;
    for (int i = 4; i >= 0; i--) { used[i] = (32 * used[i + 1] + B - 1) / B; sz[i] = 32 * room; if (pad) sz[i] = (sz[i] + B - 1) / B * B; room = (sz[i] + B - 1) / B; }
    if (sz[0] > B) abort();
    for (int i = 0; i < 6; i++) { if (gap) { uint8_t *r = fx_bytes(B); fx_put(&S->body, r, B); free(r); at += B; } off[i] = at; size_t n = i < 5 ? (sz[i] + B - 1) / B * B : 0; fx_put(&S->body, NULL, n); at += n; }
    fx_put(&S->body, img->p, img->n); S->data_off = off[5];
    memset(info, 0, 0xF8); memcpy(info, "IVFC", 4); fx_w32(info + 4, 0x20000); fx_w32(info + 8, 0x20); fx_w32(info + 0xC, 7);
    for (int i = 4; i >= 0; i--) { size_t n = used[i + 1] * B < sz[i + 1] ? used[i + 1] * B : sz[i + 1]; fx_hashes(S->body.p + off[i + 1], n, B, 1, S->body.p + off[i]); }
    for (int i = 0; i < 6; i++) { uint8_t *r = info + 0x10 + 0x18 * i; fx_w64(r, off[i]); fx_w64(r + 8, sz[i]); fx_w32(r + 16, 14); }
    fx_fill(info + 0xA0, 0x20);   // the seed of a save's hash salt: a read-only RomFS's hashes do not use it
    fx_block_hash(S->body.p + off[0], sz[0], B, info + 0xC0); S->hinfo_set = 1;
}
static void long_addon(const FxKeys *k, const char *path, int index, size_t size, int slack, int pad, int gap, uint32_t ver, int xci) {
    FxNca n; FxFile f[2]; FxBuf img = {0}; memset(&n, 0, sizeof n); memset(f, 0, sizeof f);
    for (int i = 0; i < 2; i++) { snprintf(f[i].path, sizeof f[i].path, "data/f%d.bin", i); f[i].size = size / 2 + (size_t)i; f[i].data = fx_bytes(f[i].size); f[i].base = -1; }
    fx_romfs(f, 2, &img);
    FxSec *S = &n.sec[0]; n.content_type = 5; S->present = 1; S->fs_type = NX_FS_ROMFS; S->crypt = 3; long_layers(S, &img, slack, pad, gap);
    fx_title(k, path, TID + 0x1000 + (uint64_t)index, TID, 2, ver, &n, FX_TIK_COMMON, 0, xci);
    free(img.p); free(S->body.p); for (int i = 0; i < 2; i++) free((void *)f[i].data);
}
// The files of the n NSPs in one NSP, as a file with many add-ons has them
static void join_nsp(const char *out, char in[][700], int n) {
    FxEnt e[64] = {0}; uint8_t *b[16]; int ne = 0; FxBuf f = {0}; if (n < 1 || n > 16) abort();
    for (int i = 0; i < n; i++) {
        size_t len; if (!(b[i] = slurp(in[i], &len))) abort();
        uint32_t cnt, ss; memcpy(&cnt, b[i] + 4, 4); memcpy(&ss, b[i] + 8, 4); size_t names = 0x10 + 0x18 * (size_t)cnt, data = names + ss;
        for (uint32_t q = 0; q < cnt; q++) { const uint8_t *r = b[i] + 0x10 + 0x18 * q; uint64_t o, z; uint32_t no; memcpy(&o, r, 8); memcpy(&z, r + 8, 8); memcpy(&no, r + 16, 4);
            if (ne == 64) abort(); snprintf(e[ne].name, sizeof e[ne].name, "%s", (char *)b[i] + names + no); e[ne].p = b[i] + data + o; e[ne++].n = (size_t)z; }
    }
    fx_fs0(e, ne, 0, &f); fx_write(out, f.p, f.n); free(f.p); for (int i = 0; i < n; i++) free(b[i]);
}

int main(void) {
    const char *td = getenv("TMPDIR"); char keys[600], p[700]; FxKeys k; FxGame g, gl, gs, gd, gm; FxAddon a;
    snprintf(dir, sizeof dir, "%s/verify_test-XXXXXX", td && *td ? td : "/tmp");
    if (!mkdtemp(dir)) { perror(dir); return 2; }
    snprintf(keys, sizeof keys, "%s/prod.keys", dir); fx_keys_make(&k, keys);
    if (nximport_keys(keys)) { printf("the fixture's keys do not load: %s\n", nximport_last_error()); return 2; }
    fx_game(&k, dir, "plain", TID, 0, 0, &g); fx_game(&k, dir, "lz4", TID_LZ4, 1, 0, &gl); fx_addon(&k, dir, "dlc", TID, 1, 0, 3, &a);
    fx_ivfc_slack = 3; fx_game(&k, dir, "slack", TID_SLACK, 1, 0, &gs); fx_ivfc_slack = 0;   // hash levels sized for the decompressed data (Echoes of Wisdom)
    fx_ivfc_slack = 3; fx_ivfc_order = 6; fx_game(&k, dir, "deep", TID_DEEP, 0, 0, &gd); fx_ivfc_slack = fx_ivfc_order = 0;   // the slack two levels deep (Hollow Knight: Silksong's base RomFS)

    fx_many = 2046 * 682; fx_game(&k, dir, "many", TID_MANY, 1, 0, &gm); fx_many = 0;   // more entry sets than the compression table's root can name (The Witcher 3, Hong Kong)

    // ---- good dumps
    { const char *in[] = { g.base, g.upd, a.path }; good("a plain base, its update and an add-on", in, 3, TID); }
    { const char *in[] = { gl.base, gl.upd }; good("an LZ4-compressed base and its update", in, 2, TID_LZ4); }
    // an LZ4 base whose last hash level has whole blocks past the hashes its stored data uses (zeros, with zeros for their hashes one level up): those
    // blocks are never read, so they are not checked (the console does not either). Before this the import called a good Echoes of Wisdom damaged
    { Loc l; locate(gs.base, &l); const uint8_t *r = l.n.hdr + 0x400 + 0x200 * 1 + 8 + 0x10; uint64_t s4, s5; uint32_t o5;
      memcpy(&s4, r + 0x18 * 4 + 8, 8); memcpy(&s5, r + 0x18 * 5 + 8, 8); memcpy(&o5, r + 0x18 * 5 + 16, 4);
      uint64_t used = ((s5 + (1ull << o5) - 1) >> o5) * 32; unlocate(&l);
      CHECK(s4 >= used + 2 * 512, "the slack fixture's level 5 has whole unused blocks (%llu bytes, %llu used)", (unsigned long long)s4, (unsigned long long)used); }
    { const char *in[] = { gs.base, gs.upd }; good("an LZ4 base and update with hash levels longer than their data needs", in, 2, TID_SLACK); }
    // compression tables with an L2 node, the base's and the update's. Before this the import stopped with "compression entries (not supported)"
    { Loc l; uint32_t n; locate(gm.base, &l); memcpy(&n, l.n.hdr + 0x400 + 0x200 * 1 + 0x178 + 0x18, 4);
      CHECK(n > 2046 * 682, "the many fixture's base has more entries than a root names sets for (%u)", n);
      uint8_t *b = malloc(gm.bimg.n); if (!b) abort();
      int rc = nx_sec_read(&l.n, 1, l.n.sec[1].data_off, b, gm.bimg.n);
      CHECK(!rc && !memcmp(b, gm.bimg.p, gm.bimg.n), "its RomFS reads as it was written (%zu bytes)%s%s", gm.bimg.n, rc ? ": " : "", rc ? nximport_last_error() : ""); free(b); unlocate(&l); }
    { const char *in[] = { gm.base, gm.upd }; good("an LZ4 base and update whose compression tables have L2 nodes", in, 2, TID_MANY); }
    // a plain base whose level 5 has so many unused blocks that a whole block of level 4 holds only their (zero) hashes, with a zero hash for it in level 3:
    // what each level must hold is worked out from the data up. Before this the import called a good Hollow Knight: Silksong base damaged at level 4
    { Loc l; locate(gd.base, &l); const uint8_t *r = l.n.hdr + 0x400 + 0x200 * 1 + 8 + 0x10; uint64_t s3, s5; uint32_t o3, o4, o5;
      memcpy(&s3, r + 0x18 * 3 + 8, 8); memcpy(&o3, r + 0x18 * 3 + 16, 4); memcpy(&o4, r + 0x18 * 4 + 16, 4); memcpy(&s5, r + 0x18 * 5 + 8, 8); memcpy(&o5, r + 0x18 * 5 + 16, 4);
      uint64_t used5 = ((s5 + (1ull << o5) - 1) >> o5) * 32, used4 = ((used5 + (1ull << o4) - 1) >> o4) * 32; unlocate(&l);
      CHECK(s3 >= used4 + (1ull << o3), "the deep fixture's level 4 has a whole unused block (%llu bytes, %llu used)", (unsigned long long)s3, (unsigned long long)used4); }
    { const char *in[] = { gd.base, gd.upd }; good("a plain base and update with hash levels unused two levels deep", in, 2, TID_DEEP); }
    nximport_set_keep_base(1);
    { const char *in[] = { g.base, g.upd }; good("the same with the base's own package kept", in, 2, TID); }
    { const char *in[] = { gl.base, gl.upd }; good("the LZ4 one with the base kept", in, 2, TID_LZ4); }
    { const char *in[] = { gs.base, gs.upd }; good("the long-levels one with the base kept", in, 2, TID_SLACK); }
    nximport_set_keep_base(0);
    // every block of the update's patched RomFS and ExeFS is checked as its files are read
    { Loc b, u; locate(g.base, &b); locate(g.upd, &u);
      int sb = nx_nca_find_section(&b.n, NX_FS_ROMFS), su = nx_nca_find_section(&u.n, NX_FS_ROMFS), xu = nx_nca_find_section(&u.n, NX_FS_PFS0);
      int ok = !nx_sec_verify(&b.n, sb, "base") && !nx_nca_set_base(&u.n, su, &b.n, sb) && !nx_sec_verify(&u.n, su, "update") && !nx_sec_verify(&u.n, xu, "update");
      NxNode *r = ok ? nx_romfs_tree(&u.n, su) : NULL, *x = ok ? nx_pfs0_tree(&u.n, xu) : NULL;
      ok = ok && r && x && !read_all(r) && !read_all(x);
      uint64_t done = 0, all = 0, xd = 0, xa = 0; nx_sec_check_count(&u.n, su, &done, &all); nx_sec_check_count(&u.n, xu, &xd, &xa);
      CHECK(ok && all > 8 && done == all && xa > 1 && xd == xa, "reading every file checks every block: RomFS %llu of %llu, ExeFS %llu of %llu%s%s",
            (unsigned long long)done, (unsigned long long)all, (unsigned long long)xd, (unsigned long long)xa, ok ? "" : ": ", ok ? "" : nximport_last_error());
      uint64_t bd = 0, ba = 0; nx_sec_check_count(&b.n, sb, &bd, &ba);
      CHECK(ba > 0 && bd > 0 && bd < ba, "  the base's blocks the update maps are checked against the base's own levels (%llu of %llu)", (unsigned long long)bd, (unsigned long long)ba);
      nx_node_free(r); nx_node_free(x); unlocate(&u); unlocate(&b); }

    // ---- damaged copies
    char what_base[300], what_upd[300];
    snprintf(what_base, sizeof what_base, "%s: the base game is damaged: ", "base.nsp");
    snprintf(what_upd, sizeof what_upd, "%s: the update v131072 is damaged: ", "update.nsp");
    char bp[700], up[700]; snprintf(bp, sizeof bp, "%s/base.nsp", dir); snprintf(up, sizeof up, "%s/update.nsp", dir);
    Loc b, u; locate(g.base, &b); locate(g.upd, &u);
    if (nx_nca_set_base(&u.n, 1, &b.n, 1)) abort();
    const char *in[] = { bp, up };
    // a copy that stopped early
    copy_file(g.base, bp); copy_file(g.upd, up); cut(up, 0x3000);
    { const char *e[] = { "update.nsp: ", " lies outside its file (", "the file is cut off", NULL }; refused("an update cut short", in, 2, TID, e); }   // nx_nca.c's words (#697)
    // the container's entry shorter than the NCA its CNMT records (entry 0, the program NCA: its size @0x18 of the PFS0)
    copy_file(g.upd, up);
    { size_t n; uint8_t *f = slurp(up, &n); uint64_t s; memcpy(&s, f + 0x18, 8); s -= 0x200; memcpy(f + 0x18, &s, 8); fx_write(up, f, n); free(f); }
    { const char *e[] = { what_upd, "its title's metadata says", NULL }; refused("an update whose container entry is shorter than its NCA", in, 2, TID, e); }
    // PEANUTS (#1408): the meta NCA's entry longer than the NCA, past the file's end (a US DLC's, 10816 bytes past it): the NCA's own header gives its size,
    // and its bytes hash to its name, so the import goes through. With a byte of it changed it cannot be shown whole, and is a cut-off file as before
    copy_file(g.upd, up);
    { size_t n; uint8_t *f = slurp(up, &n); uint64_t at, s; size_t row = pfs0_row(f, n, ".cnmt.nca", &at); s = n - at + 0x2A40; memcpy(f + row + 8, &s, 8); fx_write(up, f, n); free(f); }
    good("an update whose meta NCA's container entry runs past the file's end, the NCA whole", in, 2, TID);
    { size_t n; uint8_t *f = slurp(up, &n); uint64_t at, hs; pfs0_row(f, n, ".cnmt.nca", &at); free(f);
      NxContainer mc; NxTitle *mt = NULL; int k = 0; NxNca m; NxEntry me; memset(&me, 0, sizeof me);
      if (nx_container_open(&mc, up) || nx_container_titles(&mc, &mt, &k) || !k) abort();
      me = *mt[0].meta; if (nx_nca_open(&m, &mc, &me)) abort(); hs = m.size; nx_nca_close(&m); free(mt); nx_container_close(&mc);
      CHECK(hs < me.size && at + hs <= n, "  its NCA is taken at its own size (%llu bytes, the entry says %llu)", (unsigned long long)hs, (unsigned long long)me.size);
      flip(up, at + hs - 1); }
    { const char *e[] = { "update.nsp: ", " lies outside its file (", "the file is cut off", NULL }; refused("  the same with a byte of its meta NCA changed", in, 2, TID, e); }
    // a byte of a base file the update keeps as it was: read through the update's patch, and named as the base's
    int kept = -1; for (int i = 11; i < g.nbf; i++) if (i % 4 >= 2 && g.bf[i].size > 4096) { kept = i; break; }
    if (kept < 0) abort();
    copy_file(g.base, bp); copy_file(g.upd, up); flip(bp, at_sec(&b, 1, FX_HASH + g.bf[kept].at + g.bf[kept].size / 2));
    { const char *e[] = { what_base, "of its RomFS do not match their checksum", NULL }; refused("a base byte the update reads from the base", in, 2, TID, e);
      nximport_set_keep_base(1); refused("  the same with the base's own package kept", in, 2, TID, e); nximport_set_keep_base(0); }
    // a byte of a base file the update replaced: the import never reads it, and goes through
    int gone = -1; for (int i = 11; i < g.nbf; i++) if (i % 4 == 1 && g.bf[i].size > 4096) { gone = i; break; }
    if (gone < 0) abort();
    copy_file(g.base, bp); flip(bp, at_sec(&b, 1, FX_HASH + g.bf[gone].at + g.bf[gone].size / 2));
    good("a damaged byte in a base file the update replaced (never read)", in, 2, TID);
    // the update's own bytes: its RomFS header, a file it carries, its ExeFS
    copy_file(g.base, bp); copy_file(g.upd, up); flip(up, at_sec(&u, 1, carried(&u, FX_HASH + 0x20)));
    { const char *e[] = { what_upd, "of its RomFS do not match their checksum", NULL }; refused("a byte of the update's RomFS header", in, 2, TID, e); }
    int own = -1; for (int i = 0; i < g.nuf; i++) if (g.uf[i].base < 0 && g.uf[i].size > 4096) { own = i; break; }
    if (own < 0) abort();
    copy_file(g.upd, up); flip(up, at_sec(&u, 1, carried(&u, FX_HASH + g.uf[own].at + g.uf[own].size - 1)));
    { const char *e[] = { what_upd, "of its RomFS do not match their checksum", NULL }; refused("the last byte of a file the update carries", in, 2, TID, e); }
    copy_file(g.upd, up); flip(up, at_sec(&u, 0, u.n.sec[0].data_off + 0x60 + 0x50));
    { const char *e[] = { what_upd, "of its ExeFS do not match their checksum", NULL }; refused("a byte of the update's main", in, 2, TID, e); }
    // the hash layers themselves: the first IVFC level of the base, the base's RomFS fs header (in the NCA header, AES-XTS: a block of it garbled)
    copy_file(g.upd, up); copy_file(g.base, bp); flip(bp, at_sec(&b, 1, 0));
    { const char *e[] = { what_base, "hash level 1 of its RomFS does not match its checksum", NULL }; refused("a byte of the base's first hash level", in, 2, TID, e); }
    copy_file(g.base, bp); flip(bp, b.e->off + 0x400 + 0x200 + 0x18);
    { const char *e[] = { what_base, "the header of its RomFS does not match its checksum", NULL }; refused("a byte of the base's RomFS fs header", in, 2, TID, e); }
    // 3DECKER-NX: the same damaged bytes in a direct game: the extract never reads the RomFS's data, so it goes through, and only nximport_romfs_check says so
    { char spec[1500], dout[700], t[20]; snprintf(spec, sizeof spec, "nsp:%s|%s", bp, up); snprintf(dout, sizeof dout, "%s/direct", dir); snprintf(t, sizeof t, "%016llx", (unsigned long long)TID);
      long long before; nximport_romfs_check_stop(0);
      copy_file(g.base, bp); copy_file(g.upd, up);
      CHECK(!nximport_extract_exefs(dout, in, 2, t, NULL, NULL), "direct: whole files extract (%s)", nximport_last_error());
      ticks = 0; int rc = nximport_romfs_check(spec, tick, NULL); before = tick_total;
      CHECK(rc == 0 && ticks && tick_done == tick_total, "direct: whole files match, the progress reaches the end (%d, %s)", rc, rc ? nximport_last_error() : "");
      flip(bp, at_sec(&b, 1, FX_HASH + g.bf[kept].at + g.bf[kept].size / 2));
      CHECK(!nximport_extract_exefs(dout, in, 2, t, NULL, NULL), "direct: a changed base byte the game reads extracts without a word");
      rc = nximport_romfs_check(spec, NULL, NULL);
      CHECK(rc == 1 && strstr(nximport_last_error(), "base.nsp is damaged: ") && strstr(nximport_last_error(), "of its RomFS do not match their checksum"), "  the check finds it, in the base (%d: %s)", rc, nximport_last_error());
      copy_file(g.base, bp); flip(up, at_sec(&u, 1, carried(&u, FX_HASH + g.uf[own].at + g.uf[own].size - 1)));
      CHECK(!nximport_extract_exefs(dout, in, 2, t, NULL, NULL), "direct: a changed byte of the update's own file extracts without a word");
      rc = nximport_romfs_check(spec, NULL, NULL);
      CHECK(rc == 1 && strstr(nximport_last_error(), "update.nsp is damaged: "), "  the check finds it and names the file (%d: %s)", rc, nximport_last_error());
      copy_file(g.upd, up); nximport_romfs_check_stop(1); rc = nximport_romfs_check(spec, NULL, NULL); nximport_romfs_check_stop(0);
      CHECK(rc == 3, "direct: Stop ends the check (%d)", rc);
      nximport_cancel(1); rc = nximport_romfs_check(spec, NULL, NULL); nximport_cancel(0);
      CHECK(rc == 0, "  an import's Stop does not (%d)", rc);
      snprintf(spec, sizeof spec, "nsp:%s", bp); rc = nximport_romfs_check(spec, tick, NULL);
      CHECK(rc == 0 && before > 0, "direct: the base alone matches (%d)", rc);
      snprintf(spec, sizeof spec, "nsp:%s|aoc/1", a.path); rc = nximport_romfs_check(spec, NULL, NULL);
      CHECK(rc == 0, "direct: an add-on matches (%d, %s)", rc, rc ? nximport_last_error() : "");
      snprintf(spec, sizeof spec, "nsp:%s/none.nsp", dir); rc = nximport_romfs_check(spec, NULL, NULL);
      CHECK(rc == -1, "direct: a file that is not there is not called damaged (%d: %s)", rc, nximport_last_error()); }
    unlocate(&u); unlocate(&b);
    // an LZ4-compressed base: a byte of its stored (compressed) data, with the base's package kept so that all of it is read
    { Loc l; locate(gl.base, &l); uint64_t mid = FX_HASH + (l.n.sec[1].size - FX_HASH) / 3;
      copy_file(gl.base, bp); copy_file(gl.upd, up); flip(bp, at_sec(&l, 1, mid)); unlocate(&l);
      const char *e[] = { what_base, "of its RomFS do not match their checksum", NULL };
      nximport_set_keep_base(1); refused("a byte of an LZ4 base's stored data", in, 2, TID_LZ4, e); nximport_set_keep_base(0); }
    // the long-levels base: a byte of its stored data, and a byte of a level 5 block that holds hashes, are still refused
    { Loc l; locate(gs.base, &l); uint64_t mid = FX_HASH + (l.n.sec[1].size - FX_HASH) / 3, l5 = 0; memcpy(&l5, l.n.hdr + 0x400 + 0x200 + 8 + 0x10 + 0x18 * 4, 8);
      const char *sin[] = { bp, up }; copy_file(gs.base, bp); copy_file(gs.upd, up); flip(bp, at_sec(&l, 1, mid));
      const char *e[] = { what_base, "of its RomFS do not match their checksum", NULL };
      nximport_set_keep_base(1); refused("a byte of the long-levels base's stored data", sin, 2, TID_SLACK, e);
      copy_file(gs.base, bp); flip(bp, at_sec(&l, 1, l5 + 7)); unlocate(&l);
      const char *e5[] = { what_base, "hash level 5 of its RomFS does not match its checksum", NULL };
      refused("a byte of the long-levels base's level 5", sin, 2, TID_SLACK, e5); nximport_set_keep_base(0); }
    // the deep base: a byte of a level 4 block that holds hashes is still refused (only its block of zero hashes is left unchecked)
    { Loc l; locate(gd.base, &l); uint64_t l4 = 0; memcpy(&l4, l.n.hdr + 0x400 + 0x200 + 8 + 0x10 + 0x18 * 3, 8);
      const char *sin[] = { bp, up }; copy_file(gd.base, bp); copy_file(gd.upd, up); flip(bp, at_sec(&l, 1, l4 + 7)); unlocate(&l);
      const char *e4[] = { what_base, "hash level 4 of its RomFS does not match its checksum", NULL };
      nximport_set_keep_base(1); refused("a byte of the deep base's level 4", sin, 2, TID_DEEP, e4); nximport_set_keep_base(0); }
    // PEANUTS: a base with no RomFS section (a 7 MB stub base: ExeFS only) and an update whose patch carries the whole RomFS: the patch gets no base, every
    // block of its RomFS is checked against the update's own levels, and a byte of a file it carries is named as the update's
    { FxGame gn; fx_base_no_romfs = 1; fx_game(&k, dir, "stub", TID_STUB, 0, 0, &gn); fx_base_no_romfs = 0;
      { const char *sin[] = { gn.base, gn.upd }; good("a base with no RomFS and an update that carries the whole RomFS", sin, 2, TID_STUB); }
      Loc l; locate(gn.upd, &l); int su = nx_nca_find_section(&l.n, NX_FS_ROMFS);
      int ok = su >= 0 && !nx_nca_set_base(&l.n, su, NULL, -1) && !nx_sec_verify(&l.n, su, "update");
      NxNode *r = ok ? nx_romfs_tree(&l.n, su) : NULL; ok = ok && r && !read_all(r);
      uint64_t done = 0, all = 0; nx_sec_check_count(&l.n, su, &done, &all);
      CHECK(ok && all > 8 && done == all, "  with no base, reading every file checks every block of its RomFS: %llu of %llu%s%s", (unsigned long long)done,
            (unsigned long long)all, ok ? "" : ": ", ok ? "" : nximport_last_error());
      nx_node_free(r);
      int own = -1; for (int i = 0; i < gn.nuf; i++) if (gn.uf[i].size > 4096) { own = i; break; }
      if (own < 0) abort();
      copy_file(gn.base, bp); copy_file(gn.upd, up); flip(up, at_sec(&l, 1, carried(&l, FX_HASH + gn.uf[own].at + gn.uf[own].size / 2))); unlocate(&l);
      const char *sin[] = { bp, up }; const char *e[] = { what_upd, "of its RomFS do not match their checksum", NULL };
      refused("  a byte of a file it carries, over the base with no RomFS", sin, 2, TID_STUB, e); }
    // the add-on's own data
    { Loc l; locate(a.path, &l); snprintf(p, sizeof p, "%s/dlcbad.nsp", dir); copy_file(a.path, p);
      flip(p, at_sec(&l, 0, FX_HASH + 0x60)); unlocate(&l);
      char want[300]; snprintf(want, sizeof want, "dlcbad.nsp: the DLC %016llx is damaged: ", (unsigned long long)(TID + 0x1000 + 1));
      const char *din[] = { g.base, g.upd, p }; const char *e[] = { want, NULL }; refused("a byte of the add-on's RomFS", din, 3, TID, e); }

    // 3DECKER-NX (issue #157): the first hash layer does not match: a byte of it changed (the file was altered), a ticket with another title key (the file is as
    // it was made, the same message), a CNMT with no SHA-256 (nothing to compare). Then a Stop, a later layer, a good import, and the other kind of first layer
    { const char *l1 = "hash level 1 of its RomFS does not match its checksum"; FxAddon t; const char *in[] = { g.base, g.upd, p }; size_t n; uint64_t at;
      snprintf(p, sizeof p, "%s/l1.nsp", dir); fx_addon(&k, dir, "l1dlc", TID, 7, FX_TIK_COMMON, 3, &t);
      Loc l; locate(t.path, &l); uint64_t first = at_sec(&l, 0, 0), mid = at_sec(&l, 0, FX_HASH + 0x60); unlocate(&l);
      copy_file(t.path, p); flip(p, first); whole("a byte of an add-on's first hash level", in, 3, TID, l1, 2);
      { char out[700]; snprintf(out, sizeof out, "%s/bad.nup", dir); int rc = run(out, in, 3, TID); int stopped = nximport_check_whole(tick, &n);
        CHECK(rc && stopped == -1 && strstr(nximport_last_error(), l1), "  a Stop while it is read ends it (%d)", stopped); nximport_cancel(0); }
      copy_file(t.path, p); { uint8_t *b = slurp(p, &n); if (!b) abort(); pfs0_row(b, n, ".tik", &at); free(b); } flip(p, at + 0x140 + 0x40);
      whole("an add-on whose ticket has another title key", in, 3, TID, l1, 1);
      copy_file(t.path, p); flip(p, mid); whole("a byte of its data: another check's", in, 3, TID, "do not match their checksum", 0);
      fx_cnmt_no_sha = 1; fx_addon(&k, dir, "nosha", TID, 8, FX_TIK_COMMON, 3, &t); fx_cnmt_no_sha = 0;
      locate(t.path, &l); first = at_sec(&l, 0, 0); unlocate(&l); copy_file(t.path, p);
      good("an add-on whose metadata records no SHA-256", in, 3, TID); ticks = 0; CHECK(!nximport_check_whole(tick, NULL) && !ticks, "  a good import: nothing to compare, nothing read");
      flip(p, first); whole("  the same with a byte of its first hash level changed", in, 3, TID, l1, 0);
      fx_nca_pad = 3; fx_addon(&k, dir, "l1pad", TID, 9, FX_TIK_COMMON, 3, &t); fx_nca_pad = 0; copy_file(t.path, p);   // the padding the file lacks counts in the recorded SHA-256
      { uint8_t *b = slurp(p, &n); if (!b) abort(); free(b); } locate(p, &l); at = 0; for (int i = 0; i < l.c.n; i++) if (strstr(l.c.e[i].name, ".tik")) at = l.c.e[i].off; unlocate(&l); if (!at) abort();
      flip(p, at + 0x140 + 0x40); whole("another title key, over an NCA without the padding its table counts", in, 3, TID, l1, 1);
      const char *bin[] = { bp, g.upd }; locate(g.base, &l); copy_file(g.base, bp); flip(bp, at_sec(&l, 0, 0)); unlocate(&l);
      whole("a byte of the base's ExeFS hash table", bin, 2, TID, "the hash table of its ExeFS does not match its checksum", 2); }

    // 3DECKER-NX (report #3070): an add-on padded at its end to a 16 KB block imports; with a changed byte, or any other size, it is refused
    { FxAddon t; fx_nca_pad = 1; fx_addon(&k, dir, "paddlc", TID, 3, 0, 3, &t); fx_nca_pad = 0;
      const char *in[] = { g.base, g.upd, t.path }; good("an add-on padded to a 16 KB block", in, 3, TID);
      Loc l; locate(t.path, &l); uint64_t hs; memcpy(&hs, l.n.hdr + 0x208, 8); CHECK(l.e->size > hs, "  it is longer than its header says (%llu, %llu)", (unsigned long long)l.e->size, (unsigned long long)hs);
      flip(t.path, at_sec(&l, 0, FX_HASH + 0x60)); unlocate(&l);
      const char *e[] = { "is damaged: ", "do not match their checksum", NULL }; refused("  the same with a byte changed", in, 3, TID, e);
      fx_nca_pad = 2; fx_addon(&k, dir, "oddlc", TID, 4, 0, 3, &t); fx_nca_pad = 0;
      const char *o[] = { "is damaged: ", "its header says", NULL }; refused("an add-on longer by another size", in, 3, TID, o); }
    // 3DECKER-NX (report #3179): the table counts that padding and the file does not hold it, so all that follows the NCA lies before its place: whole, and it imports, with a ticket
    // after it too. A changed byte is refused by its hashes; one byte less, or a meta NCA that does not hash to its name, is a cut-off file as before
    for (int tk = 0; tk < 2; tk++) {
        FxAddon t; fx_nca_pad = 3; fx_addon(&k, dir, tk ? "nopadtik" : "nopaddlc", TID, 5 + tk, tk ? FX_TIK_COMMON : 0, 3, &t); fx_nca_pad = 0;
        const char *in[] = { g.base, g.upd, p }; const char *whole[] = { g.base, g.upd, t.path }; good(tk ? "  the same with a ticket" : "an add-on whose table counts padding the file lacks", whole, 3, TID);
        Loc l; locate(t.path, &l); uint64_t at = at_sec(&l, 0, FX_HASH + 0x60), me = 0, pad = l.e->pad;
        for (int i = 0; i < l.c.n; i++) if (strstr(l.c.e[i].name, ".cnmt.nca")) me = l.c.e[i].off + 0xC10;
        unlocate(&l); CHECK(pad && pad < 0x4000, "  its NCA is taken without the padding (%llu bytes)", (unsigned long long)pad);
        snprintf(p, sizeof p, "%s/nopadbad.nsp", dir);
        copy_file(t.path, p); flip(p, at); { const char *e[] = { "is damaged: ", "do not match their checksum", NULL }; refused("  with a byte changed", in, 3, TID, e); }
        copy_file(t.path, p); cut(p, 1); { const char *e[] = { "the file is cut off", NULL }; refused("  one byte shorter", in, 3, TID, e); }
        copy_file(t.path, p); flip(p, me); { const char *e[] = { "the file is cut off", NULL }; refused("  with a byte of its meta NCA changed", in, 3, TID, e); }
    }

    // 3DECKER-NX (reports #470, #526, #527): what stops an import that is no damaged byte names the file it is in, for the app's card: a title key with no ticket
    // in the file (and none in title.keys), an NCA its title lists that the file lacks, and one whose header does not read
    { FxAddon t; fx_addon(&k, dir, "tikdlc", TID, 2, FX_TIK_COMMON, 3, &t); const char *in[] = { g.base, g.upd, p };
      { const char *okin[] = { g.base, g.upd, t.path }; good("an add-on with its ticket", okin, 3, TID); }
      size_t n; uint8_t *b = slurp(t.path, &n); uint64_t at; if (!b) abort();
      size_t row = pfs0_row(b, n, ".tik", &at), names = 0x10 + 0x18 * (size_t)*(uint32_t *)(b + 4); uint32_t no; memcpy(&no, b + row + 0x10, 4);
      b[names + no + strlen((char *)b + names + no) - 1] = 'x'; snprintf(p, sizeof p, "%s/notik.nsp", dir); fx_write(p, b, n); free(b);
      const char *e1[] = { "notik.nsp: ", "no ticket for its rights id (", "; tickets in the file: 0", NULL }; refused("an add-on whose ticket is not in the file", in, 3, TID, e1);
      Loc l; locate(a.path, &l); uint64_t hd = l.e->off; char nca[64]; snprintf(nca, sizeof nca, "%s", l.e->name); unlocate(&l);
      snprintf(p, sizeof p, "%s/nohead.nsp", dir); copy_file(a.path, p); flip(p, hd + 0x200);
      const char *e2[] = { "nohead.nsp: ", "not an NCA (wrong header key?)", NULL }; refused("an NCA whose header does not read", in, 3, TID, e2);
      b = slurp(a.path, &n); if (!b) abort(); row = pfs0_row(b, n, nca, &at); names = 0x10 + 0x18 * (size_t)*(uint32_t *)(b + 4); memcpy(&no, b + row + 0x10, 4);
      b[names + no] ^= 1; snprintf(p, sizeof p, "%s/nopart.nsp", dir); fx_write(p, b, n); free(b);   // the entry has another name now
      const char *e3[] = { "nopart.nsp: ", "is not in the file, which lists it", NULL }; refused("an NCA the file does not have", in, 3, TID, e3); }

    // 3DECKER-NX: add-ons no bigger than the one of the reports (121 KB), good in every layout: each imports, and with a byte of its first hash level changed stops
    // at that level. So a stop there is not the size, the layout, the encryption or the key's place, but bytes or a key that are not the ones it was made with
    { static const struct { const char *name; int nf; size_t size; int ticket, crypt, sec, big, lz4, old, new_, area; } L[] = {
          { "no files at all", 0, 0, 0, 3, 0, 0, 0, 0, 0, 0 }, { "one empty file", 1, 0, FX_TIK_COMMON, 3, 0, 0, 0, 0, 0, 0 }, { "one byte", 1, 1, FX_TIK_COMMON, 3, 0, 0, 0, 0, 0, 0 },
          { "a console packer's 16 KB levels", 2, 9000, FX_TIK_COMMON, 3, 0, 1, 0, 0, 0, 0 }, { "those levels, one byte", 1, 1, FX_TIK_COMMON, 3, 0, 1, 0, 0, 0, 0 },
          { "no encryption", 2, 9000, 0, 1, 0, 1, 0, 0, 0, 0 }, { "no encryption and a ticket", 2, 9000, FX_TIK_COMMON, 1, 0, 1, 0, 0, 0, 0 },
          { "a compressed RomFS", 2, 9000, FX_TIK_COMMON, 3, 0, 0, 1, 0, 0, 0 }, { "its RomFS in section 1", 2, 9000, FX_TIK_COMMON, 3, 1, 1, 0, 0, 0, 0 },
          { "key generation 2 in the old byte", 2, 9000, 0, 3, 0, 1, 0, 2, 0, 0 }, { "key generation 5 in the new byte", 2, 9000, 0, 3, 0, 1, 0, 2, 5, 0 },
          { "a ticket of key generation 5", 2, 9000, FX_TIK_COMMON, 3, 0, 1, 0, 2, 5, 0 }, { "the ocean key area", 2, 9000, 0, 3, 0, 1, 0, 2, 5, 1 }, { "the system key area", 2, 9000, 0, 3, 0, 1, 0, 2, 5, 2 } };
      enum { NL = sizeof L / sizeof *L }; uint8_t area[3][6][16], tkek[6][16]; static const char *an[3] = { "application", "ocean", "system" }; char x[65], kp[700], msg[200];
      snprintf(kp, sizeof kp, "%s/more.keys", dir); FILE *kf = fopen(kp, "w"); if (!kf) abort(); fx_hex(x, k.header, 32); fprintf(kf, "header_key = %s\n", x);
      fx_fill(area[0][0], sizeof area); fx_fill(tkek[0], sizeof tkek); memcpy(area[0][0], k.kaek, 16); memcpy(tkek[0], k.titlekek, 16);   // every name its own key: a wrong pick cannot pass
      for (int g = 0; g < 6; g++) { for (int q = 0; q < 3; q++) { fx_hex(x, area[q][g], 16); fprintf(kf, "key_area_key_%s_%02x = %s\n", an[q], g, x); } fx_hex(x, tkek[g], 16); fprintf(kf, "titlekek_%02x = %s\n", g, x); }
      fclose(kf); if (nximport_keys(kp)) { printf("the second keys do not load: %s\n", nximport_last_error()); return 2; }
      for (int i = 0; i < NL; i++) {
          FxKeys kk = k; int kg = L[i].new_ > L[i].old ? L[i].new_ : L[i].old; if (kg) kg--;
          memcpy(kk.kaek, area[L[i].area][kg], 16); memcpy(kk.titlekek, tkek[kg], 16);
          fx_gen_old = L[i].old; fx_gen_new = L[i].new_; fx_area = L[i].area; snprintf(p, sizeof p, "%s/small%d.nsp", dir, i);
          small_addon(&kk, p, 0x20 + i, L[i].nf, L[i].size, L[i].ticket, L[i].crypt, L[i].sec, L[i].big, L[i].lz4); fx_gen_old = fx_gen_new = fx_area = 0;
          const char *in[] = { g.base, g.upd, p }; snprintf(msg, sizeof msg, "a small add-on, %s,", L[i].name); good(msg, in, 3, TID);
          Loc l; locate(p, &l); uint64_t first = at_sec(&l, L[i].sec, 0); unlocate(&l); flip(p, first);
          const char *e[] = { "is damaged: ", "hash level 1 of its RomFS does not match its checksum", NULL }; refused("  a byte of its first hash level changed", in, 3, TID, e);
      } }

    // 3DECKER-NX (report #8308, a second Xenoverse 2 add-on): the layouts above have one block per level. Longer levels, levels sized for more than the data, sizes counted up
    // to the block, levels that do not follow one another, a later version of an add-on, and one read through an open file's /proc/self/fd path
    { static const struct { const char *name; size_t size; int slack, pad, gap; uint32_t ver; int xci, fd; } L[] = {
          { "a last hash level of two blocks", 9 << 20, 1, 0, 0, 0, 0, 0 }, { "levels sized for 200 times its data", 90000, 200, 0, 0, 0, 0, 0 }, { "level sizes counted to the block", 90000, 1, 1, 0, 0, 0, 0 },
          { "other bytes between its levels", 90000, 1, 0, 1, 0, 0, 0 }, { "a later version", 90000, 1, 0, 0, 0x20000, 0, 0 }, { "in an XCI", 90000, 1, 0, 0, 0, 1, 0 }, { "through an open file", 90000, 1, 0, 0, 0, 0, 1 } };
      enum { NL = sizeof L / sizeof *L }; char msg[200], q[700];
      if (nximport_keys(keys)) { printf("the first keys do not load again: %s\n", nximport_last_error()); return 2; }
      for (int i = 0; i < NL; i++) {
          snprintf(p, sizeof p, "%s/long%d.%s", dir, i, L[i].xci ? "xci" : "nsp"); long_addon(&k, p, 0x40 + i, L[i].size, L[i].slack, L[i].pad, L[i].gap, L[i].ver, L[i].xci);
          FILE *o = L[i].fd ? fopen(p, "rb") : NULL; if (o) snprintf(q, sizeof q, "/proc/self/fd/%d", fileno(o)); else snprintf(q, sizeof q, "%s", p);
          const char *in[] = { g.base, g.upd, q }; snprintf(msg, sizeof msg, "an add-on, %s,", L[i].name); good(msg, in, 3, TID);
          Loc l; locate(p, &l); uint64_t lv; memcpy(&lv, l.n.hdr + 0x400 + 8 + 0x10, 8); uint64_t first = at_sec(&l, 0, lv); unlocate(&l); flip(p, first);
          const char *e[] = { "is damaged: ", "hash level 1 of its RomFS does not match its checksum", NULL }; refused("  a byte of its first hash level changed", in, 3, TID, e);
          if (o) fclose(o);
      }
      // many add-ons in one file, each with its own ticket: all import; the wrong title key of one stops at that one and names it
      char many[12][700]; for (int i = 0; i < 12; i++) { snprintf(many[i], sizeof many[i], "%s/part%d.nsp", dir, i); long_addon(&k, many[i], 0x60 + i, 30000 + 7000 * (size_t)i, 1, 0, 0, 0, 0); }
      snprintf(p, sizeof p, "%s/all.nsp", dir); join_nsp(p, many, 12);
      const char *in[] = { g.base, g.upd, p }; good("twelve add-ons in one file", in, 3, TID);
      uint8_t *b; size_t n, row; uint64_t at; if (!(b = slurp(many[7], &n))) abort(); row = pfs0_row(b, n, ".tik", &at); (void)row; flip(many[7], at + 0x140 + 0x40); free(b); join_nsp(p, many, 12);
      char id[40]; snprintf(id, sizeof id, "the DLC %016llx", (unsigned long long)(TID + 0x1000 + 0x67));
      const char *e[] = { id, "hash level 1 of its RomFS does not match its checksum", NULL }; refused("  the title key of one of them is another", in, 3, TID, e);
      // an add-on whose hash levels are not encrypted (encryption type 5, firmware 14): not read here, and said as that, not as a hash that does not match
      small_addon(&k, p, 0x70, 2, 9000, FX_TIK_COMMON, 5, 0, 1, 0);
      const char *e5[] = { "uses encryption type 5 (not supported)", NULL }; refused("an add-on whose hash levels are not encrypted", in, 3, TID, e5);
      CHECK(strstr(nximport_last_error(), "all.nsp: the DLC ") == nximport_last_error() && !strstr(nximport_last_error(), "damaged"), "  it names the DLC and does not call it damaged"); }

    if (getenv("VERIFY_TEST_KEEP")) printf("kept: %s\n", dir); else rm_tree(dir);
    printf("%s: %d checks, %d failed\n", fails ? "FAIL" : "PASS", checks, fails);
    return fails != 0;
}
