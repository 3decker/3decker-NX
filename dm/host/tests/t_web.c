// Offline web pages (PEANUTS; dm/host/web_pages.h, nup_image.h "<file>.nup:<selector>/html", hle_web_session.c): a .nup written here whose packages hold
// the folder html/ beside romfs, as the importer writes a title's HtmlDocument (nximport.c add_html). Checks the html/ spec of a RomFS spec, the paths
// that may be served, the html/ folder opened as an image and its files read, and that a package's RomFS opens as before.
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define LOG(...) do { fprintf(stderr, __VA_ARGS__); fputc('\n', stderr); } while (0)
#define LOGQ(g, ...) LOG(__VA_ARGS__)
#include "../nup_image.h"
#include "../web_pages.h"
void nx_sha256(const void *p, size_t n, uint8_t out[32]);   // dm/peanuts/import/nx_crypto.c
void plat_sha256(const void *p, size_t n, uint8_t out[32]) { nx_sha256(p, n, out); }

static int bad, checks;
static void ck(const char *what, int ok) { checks++; if (!ok) { bad++; printf("FAIL: %s\n", what); } }

// base (root 0): html/html-document/menu.htdocs/{css/a.css, index.html} and romfs/r.txt; update 65536 (root 6): html/html-document/menu.htdocs/index.html only
enum { ND = 10, NF = 4 };
static size_t fixture(uint8_t *o) {
    static const struct { const char *name; int kids[3], nk; } D[ND] = {
        {"", {1, 2}, 2}, {"html", {3}, 1}, {"romfs", {ND + 2}, 1}, {"html-document", {4}, 1}, {"menu.htdocs", {5, ND + 0}, 2}, {"css", {ND + 1}, 1},
        {"", {7}, 1}, {"html", {8}, 1}, {"html-document", {9}, 1}, {"menu.htdocs", {ND + 3}, 1}};
    static const struct { const char *name, *data; } F[NF] = { {"index.html", "<p>base</p>"}, {"a.css", "b{}"}, {"r.txt", "rom"}, {"index.html", "<p>v2</p>"} };
    static const struct { uint64_t tid; uint32_t root, romfs, ver; uint8_t kind; } P[2] = { {0x0100FACE00D0D000ull, 0, 2, 0, 0}, {0x0100FACE00D0D800ull, 6, NUP_NONE, 65536, 1} };
    uint8_t toc[4096] = {0}; char pool[256]; size_t pl = 0, no[ND + NF];
    for (int i = 0; i < ND + NF; i++) { const char *n = i < ND ? D[i].name : F[i - ND].name; no[i] = pl; memcpy(pool + pl, n, strlen(n)); pl += strlen(n); }
    size_t o_pk = 0x30, o_dir = o_pk + 2 * 0x40, o_file = o_dir + ND * 0x18, o_kids = o_file + NF * 0x50, nkids = 0;
    for (int i = 0; i < ND; i++) nkids += (size_t)D[i].nk;
    size_t o_pool = o_kids + 4 * nkids, toc_size = o_pool + pl, blob = (0x80 + toc_size + 15) & ~(size_t)15, at = blob;
    #define W32(b, off, v) do { uint32_t _v = (uint32_t)(v); memcpy((b) + (off), &_v, 4); } while (0)
    #define W64(b, off, v) do { uint64_t _v = (uint64_t)(v); memcpy((b) + (off), &_v, 8); } while (0)
    memcpy(toc, "TOC\x01", 4); W32(toc, 4, 2); W64(toc, 8, ND); W64(toc, 0x10, NF); W64(toc, 0x18, o_pool); W64(toc, 0x20, pl);
    for (int i = 0; i < 2; i++) { uint8_t *p = toc + o_pk + 0x40 * i; W64(p, 0, P[i].tid); W32(p, 8, P[i].root); W32(p, 0xC, NUP_NONE); W32(p, 0x10, P[i].romfs); W32(p, 0x14, P[i].ver); p[0x18] = P[i].kind; }
    size_t slot = 0;
    for (int i = 0; i < ND; i++) { uint8_t *d = toc + o_dir + 0x18 * i; W32(d, 0, no[i]); W32(d, 4, strlen(D[i].name)); W32(d, 8, slot); W32(d, 12, D[i].nk);
        for (int j = 0; j < D[i].nk; j++) W32(toc, o_kids + 4 * slot++, D[i].kids[j]); }
    for (int i = 0; i < NF; i++) {
        uint8_t *r = toc + o_file + 0x50 * i; size_t size = strlen(F[i].data);
        memcpy(o + at, F[i].data, size);
        W32(r, 0, no[ND + i]); W32(r, 4, strlen(F[i].name)); W64(r, 8, size); W64(r, 0x10, at); W64(r, 0x18, size);
        at = (at + size + 15) & ~(size_t)15;
    }
    memcpy(toc + o_pool, pool, pl);
    uint8_t *s = o; memset(s, 0, 0x80); memcpy(s, "NUP\x01", 4); s[4] = 0x80; s[6] = 1; W64(s, 8, 0x80); W64(s, 0x10, toc_size);
    plat_sha256(toc, toc_size, s + 0x18); W64(s, 0x38, blob); W64(s, 0x40, at); W32(s, 0x48, 2);
    memcpy(o + 0x80, toc, toc_size);
    #undef W32
    #undef W64
    return at;
}

// The file at path in the image spec opens as, compared with want (NULL: the path must not be a file there)
static int file_is(const char *spec, const char *path, const char *want) {
    char why[256] = ""; romfs_img *m = nup_image_open(spec, why, sizeof why);
    if (!m) { printf("  %s: %s\n", spec, why); return 0; }
    size_t n = 0; uint8_t *b = web_img_read(m, web_img_lookup(m, path), &n);
    int ok = want ? b && n == strlen(want) && !memcmp(b, want, n) : !b;
    free(b); romfs_image_close(m); return ok;
}
static int spec_is(const char *romfs, const char *want) {
    char out[1200] = ""; int r = web_html_spec(romfs, out, sizeof out);
    return want ? r && !strcmp(out, want) : !r;
}

int main(void) {
    const char *td = getenv("TMPDIR"); char np[600], spec[700]; static uint8_t b[8192];
    snprintf(np, sizeof np, "%s/t_web-%d.nup", td && *td ? td : "/tmp", (int)getpid());
    size_t n = fixture(b); FILE *f = fopen(np, "wb"); if (!f || fwrite(b, 1, n, f) != n) { perror(np); return 2; } fclose(f);

    ck("spec: no selector → the newest package's html/", spec_is("/g/game.nup", "/g/game.nup:html"));
    ck("spec: an update's RomFS → its html/", spec_is("/g/game.nup:update/65536/romfs", "/g/game.nup:update/65536/html"));
    ck("spec: a selector without /romfs", spec_is("/g/game.nup:base", "/g/game.nup:base/html"));
    ck("spec: program 2's update (a multi-program application)", spec_is("/g/game.nup:program/2/update/393216/romfs", "/g/game.nup:program/2/update/393216/html"));
    ck("spec: a launcher's descriptor", spec_is("fd:7/game.nup:base/romfs", "fd:7/game.nup:base/html"));
    ck("spec: a folder has no pages", spec_is("/g/romfs", NULL));
    ck("spec: dumps read in place have no pages", spec_is("nsp:/g/a.nsp", NULL));

    ck("path: a page", web_path_ok("html-document/menu.htdocs/html/USen/index.html"));
    ck("path: .. refused", !web_path_ok("html-document/../romfs/r.txt"));
    ck("path: . refused", !web_path_ok("html-document/./a"));
    ck("path: absolute refused", !web_path_ok("/html-document/a"));
    ck("path: empty component refused", !web_path_ok("html-document//a"));
    ck("path: trailing slash refused", !web_path_ok("html-document/a/"));
    ck("path: backslash refused", !web_path_ok("html-document\\a"));
    ck("path: empty refused", !web_path_ok(""));

    snprintf(spec, sizeof spec, "%s:base/html", np);
    ck("base/html: the page", file_is(spec, "html-document/menu.htdocs/index.html", "<p>base</p>"));
    ck("base/html: a file in a folder", file_is(spec, "html-document/menu.htdocs/css/a.css", "b{}"));
    ck("base/html: a folder is no file", file_is(spec, "html-document/menu.htdocs/css", NULL));
    ck("base/html: the RomFS is not in it", file_is(spec, "romfs/r.txt", NULL) && file_is(spec, "r.txt", NULL));
    ck("base/html: a missing page", file_is(spec, "html-document/menu.htdocs/nope.html", NULL));
    ck("base/html: a path through a file", file_is(spec, "html-document/menu.htdocs/index.html/x", NULL));
    snprintf(spec, sizeof spec, "%s:html", np);
    ck("html (no selector): the newest package with pages, the update's", file_is(spec, "html-document/menu.htdocs/index.html", "<p>v2</p>"));
    snprintf(spec, sizeof spec, "%s:update/65536/html", np);
    ck("update/65536/html", file_is(spec, "html-document/menu.htdocs/index.html", "<p>v2</p>"));
    snprintf(spec, sizeof spec, "%s:base", np);
    ck("base: its RomFS as before", file_is(spec, "r.txt", "rom"));
    snprintf(spec, sizeof spec, "%s", np);
    ck("no selector: the newest package with a RomFS (the base: the update has none)", file_is(spec, "r.txt", "rom"));
    { char why[256] = ""; snprintf(spec, sizeof spec, "%s:update/65536", np);
      romfs_img *m = nup_image_open(spec, why, sizeof why); ck("update/65536 has no RomFS: refused as before", !m && strstr(why, "with a RomFS")); if (m) romfs_image_close(m); }
    { char why[256] = ""; snprintf(spec, sizeof spec, "%s:addon/0100face00d0e001/html", np);
      romfs_img *m = nup_image_open(spec, why, sizeof why); ck("no such package: refused, saying pages", !m && strstr(why, "offline web pages")); if (m) romfs_image_close(m); }

    unlink(np);
    printf("t_web: %d checks, %d failed\n", checks, bad);
    return bad != 0;
}
