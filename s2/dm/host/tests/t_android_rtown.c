// 3DECKER-NX: a queue's render targets outlive the command memory they were set from (vka_rtown.h; vka_exec.c: DM_VK_RT_OWN). Queue states are played by qs: a submission sets
// targets from a record, commits, the game writes over the record, and a later submission reads the targets; queue states are copied whole when another queue's turn comes.
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "nvn_obj.h"
#include "../../gfx/vk_android/vka_rtown.h"
static int fails;
#define CHECK(c, ...) do { if (!(c)) { fails++; printf("FAIL %d: ", __LINE__); printf(__VA_ARGS__); printf("\n"); } } while (0)
typedef struct { p_set_rt rt; vka_rtown rto; } qs;
typedef struct { p_set_rt r; tex_t t[9]; } rec;   // a SET_RT record with its snapshots after it
static void set(rec *c, int n, uint64_t serial, int depth) {
    memset(c, 0, sizeof *c); c->r.n = n;
    for (int i = 0; i < n; i++) { c->t[i].serial = serial + (uint64_t)i; c->r.color[i] = &c->t[i]; }
    if (depth) { c->t[8].serial = serial + 100; c->r.depth = &c->t[8]; }
}
static int is(const p_set_rt *r, int n, uint64_t serial, int depth) {
    for (int i = 0; i < n; i++) if (!r->color[i] || r->color[i]->serial != serial + (uint64_t)i) return 0;
    return r->n == n && (depth ? r->depth && r->depth->serial == serial + 100 : !r->depth);
}
static int veq(const view_t *a, const view_t *b) { return !memcmp(a, b, sizeof *a); }
static void keys(void) {   // DM_VK_RT_SERIAL: the same targets in another record
    rec *c = calloc(1, sizeof *c), *d = calloc(1, sizeof *d); set(c, 2, 10, 1); set(d, 2, 10, 1);
    vka_rtkey k = vka_rtkey_of(&c->r, 1), m = vka_rtkey_of(&d->r, 1), none = vka_rtkey_of(&c->r, 0);
    CHECK(vka_rtkey_same(&k, &m, veq), "two records of the same textures");
    memset(c, 0xA5, sizeof *c); CHECK(vka_rtkey_same(&k, &m, veq), "the key does not read the record again");
    CHECK(!vka_rtkey_same(&none, &m, veq) && !vka_rtkey_same(&m, &none, veq) && !vka_rtkey_same(&none, &none, veq), "no targets: never the same");
    d->t[1].serial = 99; m = vka_rtkey_of(&d->r, 1); CHECK(!vka_rtkey_same(&k, &m, veq), "another texture");
    set(d, 2, 10, 0); m = vka_rtkey_of(&d->r, 1); CHECK(!vka_rtkey_same(&k, &m, veq), "no depth target");
    set(d, 1, 10, 1); m = vka_rtkey_of(&d->r, 1); CHECK(!vka_rtkey_same(&k, &m, veq), "one colour target less");
    set(d, 2, 10, 1); d->r.has_cview[0] = 1; d->r.cview[0].set_levels = 1; d->r.cview[0].base_level = 1; m = vka_rtkey_of(&d->r, 1); CHECK(!vka_rtkey_same(&k, &m, veq), "another view");
    k = m; CHECK(vka_rtkey_same(&k, &m, veq), "the same view");
    free(c); free(d);
}
int main(void) {
    keys();
    static qs S, other; rec *c = malloc(sizeof *c), *d = malloc(sizeof *d);
    set(c, 3, 10, 1); S.rt = c->r;
    CHECK(S.rt.color[0] == &c->t[0], "within the submission: the record's own pointers");
    vka_rtown_keep(&S.rt, &S.rto);
    memset(c, 0xA5, sizeof *c);
    CHECK(is(&S.rt, 3, 10, 1), "the targets of a submission before, their record written over");
    vka_rtown_keep(&S.rt, &S.rto); vka_rtown_keep(&S.rt, &S.rto);   // submissions that set nothing
    CHECK(is(&S.rt, 3, 10, 1), "kept again");
    other = S; vka_rtown_moved(&other.rt, &other.rto, &S.rto);   // another queue's turn
    set(d, 1, 50, 0); S.rt = d->r; vka_rtown_keep(&S.rt, &S.rto); memset(d, 0x5A, sizeof *d);
    CHECK(is(&S.rt, 1, 50, 0), "the second queue's targets");
    CHECK(is(&other.rt, 3, 10, 1), "the first queue's, set aside");
    S = other; vka_rtown_moved(&S.rt, &S.rto, &other.rto); memset(&other, 0xEE, sizeof other);
    CHECK(is(&S.rt, 3, 10, 1), "and back");
    set(c, 8, 200, 1); c->r.color[2] = NULL; S.rt = c->r; vka_rtown_keep(&S.rt, &S.rto); memset(c, 0, sizeof *c);
    CHECK(!S.rt.color[2] && S.rt.color[7]->serial == 207 && S.rt.depth->serial == 300, "eight colours, one empty");
    set(c, 1, 9, 0); c->r.color[5] = (const tex_t *)(uintptr_t)0x10; S.rt = c->r; vka_rtown_keep(&S.rt, &S.rto);
    CHECK(is(&S.rt, 1, 9, 0), "an entry past the count is not read");
    free(c); free(d);
    printf("t_android_rtown: %s\n", fails ? "FAILED" : "ok"); return fails != 0;
}
