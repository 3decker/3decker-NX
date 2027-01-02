// The first and last pages of a tracked texture's storage, which it shares with whatever lies beside it: a hash of its bytes in them tells a write beside it from one to it.
// Taken from vka_tex.c for the host test (t_android_mali_edges). Included by it once vka_img, the write tracking (nvn_dirty_*) and dm_guest_unmapped are declared
// 3DECKER-NX: in four lanes of 8 bytes, which do not wait for each other (one chain before: the processor sat waiting on each multiplication). Each lane's step is one to one, so a change
// in one lane always gives another hash. It is only ever compared with itself, inside this run. DM_VK_EDGE_HASH=0 (live): the one chain, as before. A hash kept from before the change
// of the option does not match then, and its texture is uploaded once more
static uint64_t ft_hash(uintptr_t lo, uintptr_t hi) {
    const uint8_t *p = (const uint8_t *)lo; size_t n = hi - lo, i = 0; uint64_t h = 0x9e3779b97f4a7c15ull ^ n, w;
#define FT_STEP(h, w) (h ^= (w) * 0x87c37b91114253d5ull, h = ((h << 31) | (h >> 33)) * 0x4cf5ad432745937full)
    if (n >= 64 && VKA_ENV("DM_VK_EDGE_HASH", 1)) {
        uint64_t l[4] = {h, h ^ 0x6a09e667f3bcc909ull, h ^ 0xbb67ae8584caa73bull, h ^ 0x3c6ef372fe94f82bull}, v[4];
        for (; i + 32 <= n; i += 32) { memcpy(v, p + i, 32); FT_STEP(l[0], v[0]); FT_STEP(l[1], v[1]); FT_STEP(l[2], v[2]); FT_STEP(l[3], v[3]); }
        for (int k = 0; k < 4; k++) FT_STEP(h, l[k]);
    }
    for (; i + 8 <= n; i += 8) { memcpy(&w, p + i, 8); FT_STEP(h, w); }
#undef FT_STEP
    for (; i < n; i++) h = (h ^ p[i]) * 0x100000001b3ull;
    return h ^ (h >> 29);
}
static uint64_t g_edge_asked, g_edge_bytes;   // 3DECKER-NX: textures asked img_edges_clean_, bytes it hashed (the texprof line)
static void img_edges_take(vka_img *im) {
    if (!im) return;
    im->edged = 0;
    if (im->vpool || !im->span || !im->mem) return;
    if (dm_guest_unmapped((uintptr_t)im->mem, im->L.size)) return;   // the edges are read in place: a page the guest has not mapped would fault
    uintptr_t pg = nvn_dirty_block_bytes(); if (!pg) pg = (uintptr_t)getpagesize();
    uintptr_t r[2][2], ia, ie;
    uintptr_t a = (uintptr_t)im->mem, e = a + im->L.size;
    ia = (a + pg - 1) & ~(pg - 1); ie = e & ~(pg - 1);
    if (ie <= ia) { r[0][0] = a; r[0][1] = e; r[1][0] = r[1][1] = 0; }
    else { r[0][0] = a; r[0][1] = ia; r[1][0] = ie; r[1][1] = e; }
    for (int i = 0; i < 2; i++) im->edge_h[i] = r[i][1] > r[i][0] ? ft_hash(r[i][0], r[i][1]) : 0;
    im->edged = !nvn_dirty_since_span(im->span, im->mem, im->L.size, im->stamp);
}
// quick (DM_VK_MALI_DIRTY_OPT, live, default 1; 0: every step, as before): the same answer with less work, from MaliPeanutGPT a6f06380 (its P4-A.1; MIT, Copyright (c) 2026 seedds and
// Swap2-Native contributors). Pages of the texture's own written since its upload answer 0 with no hash, and with no mprotect either: the upload that follows protects them itself.
// Not so a texture that follows others (im->tf), whose upload can be left out (tf_skip_locked): its pages are protected here. And edges just found equal are not hashed again
static int img_edges_clean_(vka_img *im, int quick) {
    if (!im || !im->edged || im->vpool || !im->span || !im->mem) return 0;
    if (dm_guest_unmapped((uintptr_t)im->mem, im->L.size)) return 0;
    uintptr_t pg = nvn_dirty_block_bytes(); if (!pg) pg = (uintptr_t)getpagesize();
    uintptr_t r[2][2], ia, ie;
    uintptr_t a = (uintptr_t)im->mem, e = a + im->L.size;
    ia = (a + pg - 1) & ~(pg - 1); ie = e & ~(pg - 1);
    if (ie <= ia) { r[0][0] = a; r[0][1] = e; r[1][0] = r[1][1] = 0; ia = ie = 0; }
    else { r[0][0] = a; r[0][1] = ia; r[1][0] = ie; r[1][1] = e; }
    if (quick && !im->tf && ie > ia && nvn_dirty_since_span(im->span, (const void *)ia, ie - ia, im->stamp)) return 0;
    uint64_t st = nvn_dirty_now();
    nvn_dirty_protect(im->mem, im->L.size);
    int in_dirty = (ie > ia && nvn_dirty_since_span(im->span, (const void *)ia, ie - ia, im->stamp));
    if (quick && in_dirty) return 0;
    // 3DECKER-NX: quick hashes only an edge written since the stamp. im->edged says each hash was taken of the bytes the stamp stands for, and every page has been protected since, so an
    // edge with no page written holds them still. Asked after the protection above, as the hash is read after it. With the tracker in blocks of 1 or 4 MiB (vka_mapbudget.h
    // vkmb_block) an edge is up to a whole block, and a write at one end of a large texture hashed the other end too, at every submission (World War Z: #8320, #7783)
    g_edge_asked++;
    for (int i = 0; i < 2; i++) {
        size_t n = r[i][1] - r[i][0];
        if (!n || (quick && !nvn_dirty_since_span(im->span, (const void *)r[i][0], n, im->stamp))) continue;
        g_edge_bytes += n;
        if (ft_hash(r[i][0], r[i][1]) != im->edge_h[i]) return 0;
    }
    if (in_dirty) return 0;
    im->stamp = st;
    if (quick) im->edged = !nvn_dirty_since_span(im->span, im->mem, im->L.size, st); else img_edges_take(im);
    static uint64_t g_edge_skips; (void)g_edge_skips;
    if (++g_edge_skips <= 8) VLOG("texture serial %llu %ux%u format %#x: only shared pages written beside it, re-upload skipped (%llu so far)",
                                  (unsigned long long)im->serial, im->w, im->h, im->d.format, (unsigned long long)g_edge_skips);
    return 1;
}
