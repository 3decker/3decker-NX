// PEANUTS: an offline web page's files (hle_web_session.c): the title's HtmlDocument as the importer keeps it, the package's html/ folder of a .nup
// (nximport.c add_html; nup_image.h "<file>.nup:<selector>/html"), with html-document/<name>.htdocs/... in it. Plain helpers, shared with tests/t_web.c.
// Include after nup_image.h, with LOG defined.
#pragma once
#include <stdlib.h>
#include <string.h>
#include "nup_image.h"

// The html/ spec of a RomFS spec: "<file>.nup[:<selector>][/romfs]" → "<file>.nup:<selector>/html", or "<file>.nup:html" with no selector (the newest package's).
// 0 for a spec that is no .nup (a folder, dumps read in place: no pages there), else 1
static int web_html_spec(const char *romfs, char *out, size_t n) {
    char file[1100], sel[128];
    if (!romfs || !*romfs || !nup_split(romfs, file, sizeof file, sel, sizeof sel)) return 0;
    int k = sel[0] ? snprintf(out, n, "%s:%s/html", file, sel) : snprintf(out, n, "%s:html", file);
    return k > 0 && (size_t)k < n;
}
// A path inside the pages that may be served: relative, no empty, "." or ".." component, no backslash, at most 0x300 bytes a name
static int web_path_ok(const char *rel) {
    if (!rel || !*rel || *rel == '/' || strchr(rel, '\\')) return 0;
    for (const char *p = rel; *p; ) {
        const char *e = strchr(p, '/'); size_t L = e ? (size_t)(e - p) : strlen(p);
        if (!L || L > 0x300 || (L == 1 && p[0] == '.') || (L == 2 && p[0] == '.' && p[1] == '.')) return 0;
        p += L; if (*p == '/') p++;
        if (e && !*p) return 0;   // a trailing slash: a folder
    }
    return 1;
}
// The entry of a path in an image ("a/b/c", from its root), -1 when there is none
static int64_t web_img_lookup(const romfs_img *m, const char *path) {
    if (!m || !path) return -1;
    uint64_t k = 0;
    for (const char *p = path; *p; ) {
        const char *e = strchr(p, '/'); size_t L = e ? (size_t)(e - p) : strlen(p);
        const img_ent *d = &m->e[k]; if (d->type) return -1;   // a file in the middle of the path
        int64_t hit = -1;
        for (uint64_t j = 0; j < d->b; j++) { const img_ent *x = &m->e[d->a + j]; if (x->nlen == L && !memcmp(m->names + x->name, p, L)) { hit = (int64_t)(d->a + j); break; } }
        if (hit < 0) return -1;
        k = (uint64_t)hit; p += L; if (*p == '/') p++;
    }
    return (int64_t)k;
}
// A file of the image whole (malloc'd, a NUL after it), NULL when it is a folder, missing or cannot be read
static uint8_t *web_img_read(romfs_img *m, int64_t k, size_t *len) {
    if (!m || k < 0 || (uint64_t)k >= m->n || !m->e[k].type) return NULL;
    img_ent *x = &m->e[k]; uint8_t *out = NULL; size_t n;
    if (x->flags & IMG_ENT_ZSTD) {
        char why[200]; nup_aux *a = m->aux; if (!a || x->a >= a->nz) return NULL;
        n = (size_t)a->z[x->a].size;
        const uint8_t *z = nup_z_get(m, x->a, why, sizeof why);
        if (!z) { LOG("[RED] web: a page file cannot be decompressed: %s", why); return NULL; }
        if ((out = malloc(n + 1))) memcpy(out, z, n);
        nup_z_put(m, x->a);
    } else {
        n = (size_t)x->b;
        if ((out = malloc(n + 1)) && n && !romfs_image_read(m->fd, out, n, (off_t)x->a)) { free(out); out = NULL; }
    }
    if (out) { out[n] = 0; if (len) *len = n; }
    return out;
}
