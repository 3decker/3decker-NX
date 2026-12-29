// html_test: a title's HtmlDocument content (its offline web pages, nn::web::ShowOfflineHtmlPage; Super Mario 3D All-Stars' pause menus) goes into its
// package as the folder "html" beside exefs and romfs (nximport.c add_html; peanuts-docs/development/android/NUP.md "Offline web pages"). No game data: the
// fixture's dumps (tests/nsp_fixture.h) with an HtmlDocument NCA of made-up pages.
//   - base and update both have one: each package has its own html/, byte for byte the pages; the RomFS and ExeFS are as without it
//   - the base package left out (the default): the update keeps its own html/
//   - an update without one: it takes the base's html/ when the base package is left out
//   - a CNMT record naming an HtmlDocument the file does not hold: the import succeeds without html/ and says so on stderr
//   - no HtmlDocument at all: no html/ anywhere, the same .nup as before this change
#define _GNU_SOURCE
#include "nximport.h"
#include "nsp_fixture.h"
#include <fcntl.h>
#include <unistd.h>

static int fails, checks;
#define CHECK(c, ...) do { checks++; if (!(c)) { fails++; printf("FAIL line %d: ", __LINE__); printf(__VA_ARGS__); printf("\n"); } } while (0)
static const uint64_t TID = 0x0100FACE00D0D000ull;

enum { NH = 4 };
static FxFile pages[NH];
static void make_pages(void) {
    static const char *names[NH] = { "html-document/launcher_pause_menu.htdocs/html/USen/index.html", "html-document/launcher_pause_menu.htdocs/css/menu.css",
                                     "html-document/launcher_pause_menu.htdocs/js/menu.js", "html-document/launcher_pause_menu.htdocs/img/empty.png" };
    static const char *text[NH - 1] = { "<html><body><a href=\"http://localhost/return_to_launcher\">menu</a></body></html>", "body{color:#fff}", "nx.sendMessage('ready');" };
    for (int i = 0; i < NH; i++) {
        memset(&pages[i], 0, sizeof pages[i]); snprintf(pages[i].path, sizeof pages[i].path, "%s", names[i]); pages[i].base = -1;
        if (i < NH - 1) { pages[i].data = (const uint8_t *)text[i]; pages[i].size = strlen(text[i]); }
        else { pages[i].data = (const uint8_t *)""; pages[i].size = 0; }   // an empty file
    }
}

// what a .nup lists: one path a line, "<path> <size>"
typedef struct { char *s; size_t n, cap; } List;
static int list_cb(void *u, const char *path, unsigned long long size, unsigned long long off, int codec) {
    (void)off; (void)codec; List *l = u; char line[2200]; int k = snprintf(line, sizeof line, "%s %llu\n", path, size);
    if (l->n + (size_t)k + 1 > l->cap) { l->cap = (l->n + (size_t)k + 1) * 2; l->s = realloc(l->s, l->cap); if (!l->s) abort(); }
    memcpy(l->s + l->n, line, (size_t)k + 1); l->n += (size_t)k; return 0;
}
static char *listing(const char *nup) { List l = {0}; if (nximport_verify_nup(nup, list_cb, &l)) { free(l.s); return NULL; } if (!l.s) l.s = calloc(1, 1); return l.s; }
// the listing without the lines under one package's html/ (what the .nup held before this change)
static char *without_html(const char *s) {
    char *o = calloc(1, strlen(s) + 1); const char *p = s; size_t n = 0;
    while (*p) { const char *e = strchr(p, '\n'); size_t L = e ? (size_t)(e - p + 1) : strlen(p); if (!memmem(p, L, "/html/", 6)) { memcpy(o + n, p, L); n += L; } p += L; }
    return o;
}
// the files under the packages' html/ folders: one a line, for a page's own path may have an html/ folder too (index.html's)
static int count_html(const char *s) { int c = 0; for (const char *p = s; p && (p = strstr(p, "/html/")); p = strchr(p, '\n')) c++; return c; }

static uint8_t *slurp(const char *p, size_t *n) {
    FILE *f = fopen(p, "rb"); if (!f) return NULL;
    fseek(f, 0, SEEK_END); long l = ftell(f); fseek(f, 0, SEEK_SET);
    uint8_t *b = malloc((size_t)l + 1); if (!b || fread(b, 1, (size_t)l, f) != (size_t)l) { free(b); fclose(f); return NULL; }
    fclose(f); *n = (size_t)l; return b;
}
// every page under <pkg>/html/ as the fixture wrote it
static int pages_in(const char *nup, const char *pkg, const char *dir) {
    for (int i = 0; i < NH; i++) {
        char path[400], out[500]; snprintf(path, sizeof path, "%s/html/%s", pkg, pages[i].path); snprintf(out, sizeof out, "%s/page.out", dir);
        if (nximport_nup_extract(nup, path, out)) { printf("  %s: %s\n", path, nximport_last_error()); return 0; }
        size_t n = 0; uint8_t *b = slurp(out, &n); unlink(out);
        int same = b && n == pages[i].size && !memcmp(b, pages[i].data, n); free(b);
        if (!same) { printf("  %s: not the page's bytes\n", path); return 0; }
    }
    return 1;
}
static int import_noted(const char *nup, const char **in, int n, const char *tid, const char *dir, char *err, size_t errn) {
    char f[500]; snprintf(f, sizeof f, "%s/stderr.txt", dir);
    int fd = open(f, O_RDWR | O_CREAT | O_TRUNC, 0600), keep = dup(2); if (fd < 0 || keep < 0) abort();
    fflush(stderr); dup2(fd, 2);
    int rc = nximport_write_nup(nup, in, n, tid, NULL, NULL);
    fflush(stderr); dup2(keep, 2); close(keep);
    ssize_t got = pread(fd, err, errn - 1, 0); err[got > 0 ? got : 0] = 0; close(fd); unlink(f);
    return rc;
}

int main(void) {
    const char *td = getenv("TMPDIR"); char dir[400], keys[500], nup[500], ref[500], tid[17], err[4096]; FxKeys k; FxGame g, plain, half, bad;
    snprintf(dir, sizeof dir, "%s/html_test-XXXXXX", td && *td ? td : "/tmp");
    if (!mkdtemp(dir)) { perror(dir); return 2; }
    snprintf(keys, sizeof keys, "%s/prod.keys", dir); fx_keys_make(&k, keys);
    if (nximport_keys(keys)) { printf("the fixture's keys do not load: %s\n", nximport_last_error()); return 2; }
    snprintf(nup, sizeof nup, "%s/out.nup", dir); snprintf(ref, sizeof ref, "%s/ref.nup", dir); snprintf(tid, sizeof tid, "%016llx", (unsigned long long)TID);
    make_pages();
    uint64_t st = fx_state;
    fx_game(&k, dir, "plain", TID, 0, 0, &plain);                                                    // no HtmlDocument
    fx_state = st; fx_html = pages; fx_nhtml = NH; fx_game(&k, dir, "html", TID, 0, 0, &g);          // both have one
    fx_state = st; fx_html_kinds = 1; fx_game(&k, dir, "half", TID, 0, 0, &half); fx_html_kinds = 3; // the base only
    fx_state = st; fx_html_bad = 1; fx_game(&k, dir, "bad", TID, 0, 0, &bad); fx_html_bad = 0;       // records naming NCAs the files do not hold
    fx_html = NULL; fx_nhtml = 0;

    // base and update kept: each its own html/
    nximport_set_keep_base(1);
    { const char *in[] = { plain.base, plain.upd }; CHECK(!nximport_write_nup(ref, in, 2, tid, NULL, NULL), "without pages (%s)", nximport_last_error()); }
    { const char *in[] = { g.base, g.upd }; CHECK(!nximport_write_nup(nup, in, 2, tid, NULL, NULL), "with pages (%s)", nximport_last_error()); }
    { char *a = listing(ref), *b = listing(nup), *c = b ? without_html(b) : NULL;
      CHECK(a && b && count_html(a) == 0 && count_html(b) == 2 * NH, "html/ in both packages (%d paths, want %d)", b ? count_html(b) : -1, 2 * NH);
      CHECK(a && c && !strcmp(a, c), "the rest of the .nup is the same as without pages");
      CHECK(strstr(b ? b : "", "base/html/html-document/launcher_pause_menu.htdocs/html/USen/index.html "), "the page under base/html/ (listing:\n%s)", b ? b : "");
      free(a); free(b); free(c); }
    CHECK(pages_in(nup, "base", dir), "base/html/ holds the pages");
    CHECK(pages_in(nup, "update/131072", dir), "update/131072/html/ holds the pages");

    // the base package left out: the update keeps its own
    nximport_set_keep_base(0);
    { const char *in[] = { g.base, g.upd }; CHECK(!nximport_write_nup(nup, in, 2, tid, NULL, NULL), "with pages, no base package (%s)", nximport_last_error()); }
    { char *b = listing(nup); CHECK(b && count_html(b) == NH && !strstr(b, "base/"), "only the update's html/ (%d)", b ? count_html(b) : -1); free(b); }
    CHECK(pages_in(nup, "update/131072", dir), "update/131072/html/ holds the pages");

    // an update without pages takes the base's when the base package goes
    { const char *in[] = { half.base, half.upd }; CHECK(!nximport_write_nup(nup, in, 2, tid, NULL, NULL), "pages in the base only (%s)", nximport_last_error()); }
    { char *b = listing(nup); CHECK(b && count_html(b) == NH, "the base's pages moved to the update (%d)", b ? count_html(b) : -1); free(b); }
    CHECK(pages_in(nup, "update/131072", dir), "update/131072/html/ holds the base's pages");
    nximport_set_keep_base(1);
    { const char *in[] = { half.base, half.upd }; CHECK(!nximport_write_nup(nup, in, 2, tid, NULL, NULL), "pages in the base only, base kept (%s)", nximport_last_error()); }
    { char *b = listing(nup); CHECK(b && count_html(b) == NH && pages_in(nup, "base", dir), "base kept: the pages stay in base/html/ (%d)", b ? count_html(b) : -1); free(b); }

    // an HtmlDocument record whose NCA is missing: imported without it, a line on stderr
    nximport_set_keep_base(1);
    { const char *in[] = { bad.base, bad.upd }; int rc = import_noted(nup, in, 2, tid, dir, err, sizeof err);
      CHECK(!rc, "a missing HtmlDocument does not stop the import (%s)", rc ? nximport_last_error() : "");
      CHECK(strstr(err, "nximport: base: its offline web pages (HtmlDocument ") && strstr(err, "are left out"), "stderr says so (\"%s\")", err);
      char *a = listing(ref), *b = listing(nup); CHECK(a && b && !strcmp(a, b), "the .nup is the one without pages"); free(a); free(b); }

    char cmd[600]; snprintf(cmd, sizeof cmd, "rm -rf '%s'", dir); if (system(cmd)) {}
    printf("html_test: %d checks, %d failed\n", checks, fails);
    return fails != 0;
}
