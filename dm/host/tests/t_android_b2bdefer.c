// 3DECKER-NX: small buffer copies kept in the open render pass, and the shadows of vertex and index buffers (dm/gfx/vk_android/vka_b2b.h; vka_draw.c vka_rp_b2b_defer,
// draw_shadow; DM_VK_B2B_DEFER, DM_VK_UB_VB_SHADOW). The tables alone, then a model: random submissions of copies, inline updates, fills, raw stores, transform feedback
// captures and draws, recorded ahead of a GPU that runs up to two submissions late, against the same operations done one after another. Every draw has to read, and memory has
// to end as, what the one-after-another run has.
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include "../../gfx/vk_android/vka_b2b.h"

static void t_unknown(void) {
    vka_unk u = {0};
    assert(!vka_unk_hit(&u, 0, UINT64_MAX, 0));
    vka_unk_note(&u, 0x100000, 0x100, 5, 0);
    assert(vka_unk_hit(&u, 0x1000ff, 1, 4) && !vka_unk_hit(&u, 0x100100, 1, 4) && !vka_unk_hit(&u, 0xfffff, 1, 4));
    assert(!vka_unk_hit(&u, 0x100000, 0x100, 5));                       // done
    for (int i = 0; i < 1000; i++) vka_unk_note(&u, 0x200000 + 32 * (uint64_t)i, 16, 6, 4);   // counter records side by side: one range
    assert(u.n == 2 && vka_unk_hit(&u, 0x200000 + 32 * 999, 1, 5));
    vka_unk_note(&u, 0x200000, 16, 9, 4);                               // written again by a later submission: until that one is done
    assert(u.n == 2 && vka_unk_hit(&u, 0x200000, 1, 8) && !vka_unk_hit(&u, 0x200000, 1, 9));
    vka_unk_note(&u, 0, UINT64_MAX, 10, 9);                             // a raw store: anywhere; the done ones went
    assert(u.n == 1 && vka_unk_hit(&u, 0x7fffffffffff, 1, 9) && !vka_unk_hit(&u, 0x7fffffffffff, 1, 10));
    memset(&u, 0, sizeof u);
    for (int i = 0; i < VKA_UNK_N + 1; i++) vka_unk_note(&u, (uint64_t)(i + 1) << 24, 16, 100 - (uint64_t)i, 0);   // one more than fit: everything, until the newest is done
    assert(u.n == 1 && vka_unk_hit(&u, 12345, 1, 99) && !vka_unk_hit(&u, 12345, 1, 100));
    vka_unk_note(&u, 1, 0, 200, 0); assert(u.n == 1 && !vka_unk_hit(&u, 1, 1, 100));   // nothing written
}

static void t_shadows(void) {
    static vka_ub_q q; vka_vsh v = {0}; uint8_t d[16] = {1}; int ch;
    assert(vka_vsh_find(&v, &q, 0, 0, 0) < 0);                          // empty
    vka_ub_defer(&q, 1000, 16, d, &ch);
    int k = vka_vsh_put(&v, &q, 990, 64, 7);
    assert(vka_vsh_find(&v, &q, 990, 64, 7) == k && vka_vsh_find(&v, &q, 990, 60, 7) < 0 && vka_vsh_find(&v, &q, 991, 64, 7) < 0);
    assert(vka_vsh_find(&v, &q, 990, 64, 8) < 0);                       // another write was recorded
    vka_ub_defer(&q, 2000, 16, d, &ch); assert(vka_vsh_find(&v, &q, 990, 64, 7) == k);   // an update elsewhere
    d[0] = 2; vka_ub_defer(&q, 1000, 1, d, &ch); assert(vka_vsh_find(&v, &q, 990, 64, 7) < 0);
    k = vka_vsh_put(&v, &q, 990, 64, 7); assert(vka_vsh_find(&v, &q, 990, 64, 7) == k);
    vka_ub_reset(&q); assert(vka_vsh_find(&v, &q, 990, 64, 7) < 0);     // flushed: the pass is over, and the scratch memory may be another submission's
    vka_ub_free(&q);
}

enum { MEM = 4096, CPU0 = 3072, NSUB = 40, MAXOP = 256, MAXD = 128 };   // [CPU0, MEM): the game's upload ring, a third of it a submission
static uint8_t gpu[MEM], ref[MEM];      // memory as the GPU has made it so far; as the operations one after another make it
enum { X_WRITE, X_COPY, X_READ };
typedef struct { int k; uint32_t dst, src, n; uint8_t d[MAXD]; } xop;
static struct { int n; xop x[MAXOP]; } sub[NSUB];
typedef struct { uint32_t lo, hi; uint64_t fence; int known; uint8_t d[MAXD]; } gwe;
static gwe gw[NSUB * MAXOP]; static int ngw;
static uint64_t cur, done_, other; static int pass;
static vka_ub_q Q; static vka_vsh vsh; static uint8_t vshd[VKA_VSH_N][MAXD]; static vka_unk unk;
static struct { uint32_t dst, n; uint8_t d[MAXD]; } tf[16]; static int ntf;
static long kept, ended, shadows, reused;
static xop *emit(int k, uint32_t dst, uint32_t src, uint32_t n) { xop *x = &sub[cur - 1].x[sub[cur - 1].n++]; assert(sub[cur - 1].n < MAXOP); x->k = k; x->dst = dst; x->src = src; x->n = n; return x; }
static void gpu_step(void) {   // the oldest submission runs and is done
    for (int i = 0; i < sub[done_].n; i++) { xop *x = &sub[done_].x[i];
        if (x->k == X_WRITE) memcpy(gpu + x->dst, x->d, x->n);
        else if (x->k == X_COPY) memcpy(gpu + x->dst, gpu + x->src, x->n);
        else assert(!memcmp(gpu + x->src, x->d, x->n) && "a draw read other bytes from memory"); }
    done_++;
}
static void gw_put(uint32_t lo, uint32_t n, int known, const uint8_t *d) { gwe *g = &gw[ngw++]; g->lo = lo; g->hi = lo + n; g->fence = cur; g->known = known; if (known) memcpy(g->d, d, n); }
static int gw_since(uint32_t a, uint32_t n) { for (int i = 0; i < ngw; i++) if (gw[i].fence > done_ && gw[i].lo < a + n && a < gw[i].hi) return 1; return 0; }
static int gw_read(uint32_t a, uint32_t n, uint8_t *o) {   // vka_tex_gw_read
    memcpy(o, gpu + a, n); int ok = 1;
    for (int i = 0; i < ngw; i++) if (gw[i].fence > done_) for (uint32_t b = gw[i].lo; b < gw[i].hi; b++) if (b >= a && b < a + n) { if (gw[i].known) o[b - a] = gw[i].d[b - gw[i].lo]; else ok = 0; }
    return ok;   // (stricter than the engine's: a newer known write over an unknown one does not clear it)
}
static void pass_end(void) {   // vka_rp_end: the updates, then the captures
    for (int i = 0; i < Q.n; i++) for (uint64_t o = 0; o < Q.e[i].n;) { uint32_t k = Q.e[i].n - o < MAXD ? (uint32_t)(Q.e[i].n - o) : MAXD; memcpy(emit(X_WRITE, (uint32_t)(Q.e[i].dst + o), 0, k)->d, Q.e[i].data + o, k); o += k; }
    if (Q.n) vka_ub_reset(&Q);
    for (int i = 0; i < ntf; i++) memcpy(emit(X_WRITE, tf[i].dst, 0, tf[i].n)->d, tf[i].d, tf[i].n);
    ntf = 0; pass = 0;
}
static int ub_defer(uint32_t dst, uint32_t n, const uint8_t *d) { int ch; if (!vka_ub_defer(&Q, dst, n, d, &ch)) return 0; if (ch) gw_put(dst, n, 1, d); return 1; }
static int b2b(uint32_t src, uint32_t dst, uint32_t n) {   // vka_rp_b2b_defer
    if (!pass || gw_since(src, n) || vka_unk_hit(&unk, src, n, done_) || vka_unk_hit(&unk, dst, n, done_)) return 0;
    uint8_t b[MAXD]; memcpy(b, gpu + src, n); return ub_defer(dst, n, b);
}
static int shadow(uint32_t a, uint32_t n, const uint8_t **o) {   // draw_shadow
    if (vka_unk_hit(&unk, a, n, done_)) return 0;
    int k = vka_vsh_find(&vsh, &Q, a, n, other); if (k >= 0) { reused++; *o = vshd[k]; return 1; }
    uint8_t t[MAXD]; if (!gw_read(a, n, t)) return 0;
    k = vka_vsh_put(&vsh, &Q, a, n, other); memcpy(vshd[k], t, n); shadows++; *o = vshd[k]; return 1;
}
static void tf_over(uint32_t a, uint32_t n) {   // the game ends a capture before anything but a copy uses its bytes (vka_tf_state ends the pass)
    for (int i = 0; i < ntf; i++) if (tf[i].dst < a + n && a < tf[i].dst + tf[i].n) { pass_end(); return; }
}
static uint32_t rnd(uint32_t n) { return (uint32_t)rand() % n; }
static void model(unsigned seed) {
    srand(seed); memset(sub, 0, sizeof sub); ngw = ntf = pass = 0; done_ = 0; other = 0; vka_ub_free(&Q); memset(&vsh, 0, sizeof vsh); memset(&unk, 0, sizeof unk);
    for (int i = 0; i < MEM; i++) gpu[i] = ref[i] = (uint8_t)rand();
    for (cur = 1; cur <= NSUB; cur++) {
        while (cur - 1 - done_ > 2 || (cur - 1 > done_ && !rnd(3))) gpu_step();   // (its third of the ring is free: written three submissions ago)
        uint32_t ring = CPU0 + (uint32_t)(cur % 3) * 340;
        for (uint32_t i = 0; i < 340; i++) gpu[ring + i] = ref[ring + i] = (uint8_t)rand();
        uint32_t last = 0, lastn = 64;
        for (int o = 0; o < 40; o++) {
            uint32_t n = 1 + rnd(MAXD - 1), a = rnd(6) * 64 + rnd(3) * 1024, s = rnd(4) ? ring + rnd(340 - n) : rnd(6) * 64 + rnd(3) * 1024; uint8_t d[MAXD]; for (uint32_t i = 0; i < n; i++) d[i] = (uint8_t)rand();
            if (cur - 1 > done_ && !rnd(20)) gpu_step();   // a submission is done while this one is recorded
            switch (rnd(12)) {
            case 0: case 1: tf_over(a, n); ub_defer(a, n, d) ? (void)0 : assert(0); memcpy(ref + a, d, n); break;
            case 2: case 3: case 4: case 5:
                if (s < a + n && a < s + n) break;   // (Vulkan leaves an overlapping copy undefined)
                if (b2b(s, a, n)) kept++;
                else { if (pass) ended++; pass_end(); emit(X_COPY, a, s, n); gw_put(a, n, 0, NULL); other++; }
                memcpy(ref + a, ref + s, n); break;
            case 6: pass_end(); memcpy(emit(X_WRITE, a, 0, n)->d, d, n); gw_put(a, n, 1, d); other++; memcpy(ref + a, d, n); break;   // a fill
            case 7: if (seed % 4 || rnd(4)) break; tf_over(a, n); if (Q.n) pass_end(); pass = 1; vka_unk_note(&unk, 0, UINT64_MAX, cur, done_); memcpy(emit(X_WRITE, a, 0, n)->d, d, n); other++; memcpy(ref + a, d, n); break;   // a raw store (one run in four: from then on nearly nothing is kept)
            case 8: if (ntf == 16 || rnd(3)) break; tf_over(a, n); pass = 1; vka_unk_note(&unk, a, n, cur, done_); tf[ntf].dst = a; tf[ntf].n = n; memcpy(tf[ntf++].d, d, n); memcpy(ref + a, d, n); break;   // a capture
            case 9: a = last; n = lastn;   // the last draw's range again
                // fall through
            default: { last = a; lastn = n;   // a draw that reads [a, a + n)
                tf_over(a, n);
                pass = 1; const uint8_t *sh;
                if (vka_ub_overlaps(&Q, a, n)) { if (shadow(a, n, &sh)) { assert(!memcmp(sh, ref + a, n) && "a draw read other bytes from a shadow"); break; } pass_end(); pass = 1; }
                memcpy(emit(X_READ, 0, a, n)->d, ref + a, n); }
            }
        }
        pass_end();
    }
    while (done_ < NSUB) gpu_step();
    assert(!memcmp(gpu, ref, MEM));
}
int main(void) {
    t_unknown(); t_shadows();
    for (unsigned s = 1; s <= 3000; s++) model(s);
    vka_ub_free(&Q);
    printf("t_android_b2bdefer: %ld copies kept in the pass, %ld ended it, %ld shadows, %ld used again\n", kept, ended, shadows, reused);
    assert(kept > 10000 && ended > 10000 && shadows > 1000 && reused > 100);
    printf("t_android_b2bdefer: ok\n");
    return 0;
}
