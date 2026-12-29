// PEANUTS: new file. Resolution scale (DM_RES_SCALE=0.5 | 0.75 | 1.25 | 1.5 | 2, read at the device's start and again on a live change): the game's render targets are made larger or
// smaller than the game asked for, for every game, without the game knowing. Part of vka_tex.c (included there: it works on the texture cache's own tables under its
// lock); the arithmetic is vka_resscale.h, the hooks are in vka_draw.c (the pass, viewport, scissor, the shaders' support buffer), vka_exec.c (clears, copies) and
// vka_present.c (the crop).
//
// What it rests on: an image here is never the texture's storage (vka_tex.c: its own device memory, content copied in or drawn), so its size can differ from the
// texture's; and the translated shaders already carry Ryujinx's own resolution scale code, read from the support buffer (render_scale[0] divides gl_FragCoord.xy;
// render_scale[1 + i] scales the integer coordinates of a fetch from a plain 2D texture and unscales its size query), which the replay only had filled with 1.0.
//
// Which images: only one the GPU fills (content ST_ZERO, never uploaded from the storage), a plain 2D texture with one level, one layer and one sample, of a colour   // PEANUTS: #734
// format the device can blit (float, normalized or integer: an integer one is blitted nearest, #703) or a depth format, not a GL texture's image (GL draws its memory), with none of the linear, image (shader storage), sparse or video flags, and not a power-of-two
// square (shadow maps, cube faces, bakes: scaling those costs memory for nothing on screen; DM_RES_SCALE_POT=1 takes them too). It is scaled at its first use as a
// render target (or as the other side of a copy with a scaled image), never when it is made: a texture that is only ever sampled or uploaded stays as it is.
//
// One scale per pass: the targets of a pass are all scaled or all not (vka_draw.c vka_rp_rs). A scaled image that meets a use this slice has no scaled form of is
// made 1x again, its content kept, and its shape (size, format, flags) goes into the deny table so the next image of that shape starts and stays at 1x: nothing
// changes scale every frame. The reasons are counted (RS_WHY_*) and the first 16 of each logged; the `res scale:` line of the replay statistics has the totals.
//
// A change of scale makes the image again (as img_storage_upgrade and soft_harden do): a new VkImage of the other size, the content blitted (linear for colour,
// nearest for depth and stencil where the format has blits, else the new image starts cleared, logged once), swapped in place so every texture, view and pool slot
// follows. A holder outside the recording thread (the present, frame generation, a texel read) reads the image's size and handle together under vka_rs_mu, which the
// change only tries to take: when it cannot, the change is not made this time and its caller leaves its work out once (counted as busy / skipped).
//
// Lifetimes, checked against the three swaps the cache already had (img_own, soft_harden, img_storage_upgrade): the new vka_img from img_create is in no table (the
// serial map and the live list take an image only in vka_tex_get), so after the swap it is only the holder of the old VkImage, its memory and its views, destroyed
// once: by the callback queued for the submission after the last one reserved, or, while im is held, from im->zold when the last holder lets go (im_unhold_locked) or
// im itself goes (img_destroy). im keeps its identity: its references, holds, map entries, place in the live list and lingering are untouched. Nothing is evicted
// here (no prune: the next new image's creation makes room), so no other image is freed while a caller holds pointers from this pass.
//
// Live change (vka_rs_live, the in-game panel's Resolution scale through the control file): the factor changes at a frame boundary on the recording thread; each image
// keeps the factor it was made at (rsq) and every rectangle of it is scaled by that one, so nothing already made is wrong meanwhile. An image at another factor is made
// again at the current one (vka_tex_rs_follow: the same swap) at its next use as a target (vka_draw.c vka_rp_rs: all of a pass's targets before it opens), as either
// side of a copy, or when a shader fetches from it by pixel; to 1x when the scale is turned off or it cannot be scaled at the new factor. Such a return to 1x is no
// denial: the deny table keeps only what a use refused (none of its reasons depends on the factor, so it stays), and rs_no is asked again at the new factor.
// The holders outside the recording thread take vka_rs_mu whether the scale is on or not, since it can be turned on at any frame.
uint32_t vka_rs_q = VKRS_ONE;
int vka_rs_seen;
static uint64_t g_rs_follow_n;   // follow events logged since the last live change (the first 16)
vka_rs_stat vka_rs_st;
_Atomic uint32_t vka_rs_sh[3];
pthread_mutex_t vka_rs_mu = PTHREAD_MUTEX_INITIALIZER;
static vkrs_deny g_rs_deny;   // (under g_tmu)
static const char *const g_rs_why[RS_WHY_N] = {"its pass has a target that cannot be scaled", "a buffer is copied into it", "it is copied into a buffer", "a shader writes it as an image",
                                               "a copy with an unscaled image that a blit cannot convert", "a multisample resolve into it", "a shader fetches from it by pixel beside unscaled textures",
                                               "an upscaler stand-in reads or writes it", "its storage is uploaded into it"};
static const char *const g_rs_short[RS_WHY_N] = {"pass mix", "B2T", "T2B", "storage", "copy kind", "resolve", "fetch mix", "stand-in", "upload"};

static int rs_blit_ok(VkFormat f) { VkFormatFeatureFlags ff = feats(f); return (ff & VK_FORMAT_FEATURE_BLIT_SRC_BIT) && (ff & VK_FORMAT_FEATURE_BLIT_DST_BIT); }
// The device's start (vka_dev.c vka_init_once, once V.pd is there): the factor, and which depth formats can be blitted, said in every run so the first log of a device
// tells whether a depth target keeps its content when it changes scale
void vka_rs_init(void) {
    static const struct { VkFormat f; const char *n; } df[] = {{VK_FORMAT_D16_UNORM, "D16"}, {VK_FORMAT_X8_D24_UNORM_PACK32, "X8D24"}, {VK_FORMAT_D32_SFLOAT, "D32F"}, {VK_FORMAT_S8_UINT, "S8"},
                                                               {VK_FORMAT_D24_UNORM_S8_UINT, "D24S8"}, {VK_FORMAT_D32_SFLOAT_S8_UINT, "D32FS8"}};
    char b[256]; size_t k = 0; b[0] = 0;
    for (size_t i = 0; i < sizeof df / sizeof *df && k < sizeof b; i++) {
        VkFormatProperties p = {0}; vk.vkGetPhysicalDeviceFormatProperties(V.pd, df[i].f, &p); VkFormatFeatureFlags ff = p.optimalTilingFeatures;
        int at = (ff & VK_FORMAT_FEATURE_DEPTH_STENCIL_ATTACHMENT_BIT) != 0, s = (ff & VK_FORMAT_FEATURE_BLIT_SRC_BIT) != 0, d = (ff & VK_FORMAT_FEATURE_BLIT_DST_BIT) != 0;
        k += (size_t)snprintf(b + k, sizeof b - k, "%s%s %s", i ? ", " : "", df[i].n, !at ? "no attachment" : s && d ? "blit" : s ? "blit source only" : d ? "blit destination only" : "no blit");
    }
    VLOG("res scale: depth and stencil formats of this device: %s (a scaled depth target keeps its content across a change of scale only with a blit)", b);
    const char *e = getenv("DM_RES_SCALE"); uint32_t q = vkrs_parse(e);
    if (e && *e && q == VKRS_ONE && strtod(e, NULL) != 1.0) VRED("res scale: DM_RES_SCALE=%s is not a multiple of 0.25 from 0.25 to 3: off", e);
    if (q == VKRS_ONE) return;
    vka_rs_q = q; vka_rs_seen = 1;
    VLOG("res scale: x%.2f (DM_RES_SCALE=%s): render targets are made at %u/4 of the size the game asks for (a 1920x1080 target: %ux%u), from their first use as a target; live changes follow (vka_rs_live)",
         q / 4.0, e, q, vkrs_dim(1920, q), vkrs_dim(1080, q));
}
// A live change (vka_ctl.c vka_ctl_sub, after the queued switches were applied: the recording thread, no submission being recorded, so no pass is open): the factor
// read again; images follow it at their next use (above). One log line per change
void vka_rs_live(void) {
    char b[64]; uint32_t q = vka_env_str("DM_RES_SCALE", b, sizeof b) ? vkrs_parse(b) : VKRS_ONE;
    if (q == vka_rs_q) return;
    VLOG("res scale: live change to x%.2f (from x%.2f, frame %llu): render targets follow it at their next use", q / 4.0, vka_rs_q / 4.0, (unsigned long long)vka_frame());
    pthread_mutex_lock(&g_tmu);
    vka_rs_q = q; if (q != VKRS_ONE) vka_rs_seen = 1;
    for (int i = 0; i < g_nlive; i++) g_live[i]->rs_no = 0;   // (asked again at the new factor: memory and size limits depend on it; a denied shape is found in the table again)
    g_rs_follow_n = 0;
    pthread_mutex_unlock(&g_tmu);
}
// im may be scaled: what it is and how it is filled, and its shape is not denied. Caller holds g_tmu
// 322: why an image stays at 1x, counted and the first of each kind logged (the rules below were silent: a game could show no scaled image and no reason)
static const char *const g_rs_no_why[] = {"", "not GPU content alone (CPU-tracked, from memory, video, pool, soft or a view of another)", "not a plain 2D single-level image (or compressed / depth kind)",
    "linear, storage, sparse or video flags", "a power-of-two square", "too large at this scale", "a colour format without blits", "a shape denied earlier", "storage use"};
static _Atomic uint32_t g_rs_no_n[9];
// 3DECKER-NX: the same counts in the `res scale:` line of the statistics, which a report's end always has; the lines of rs_no_note come once, far before it (FIFA 23, #3470:
// "0 images scaled" and nothing about why). Images asked about and refused, by rule, since the start. Caller holds g_tmu
static const char *const g_rs_no_short[9] = {"", "content", "shape", "flags", "square", "size", "format", "denied", "shader image"};
static void rs_no_line(char *b, size_t n) {
    size_t k = 0; b[0] = 0;
    for (int i = 1; i < 9 && k < n; i++) { unsigned c = atomic_load(&g_rs_no_n[i]); if (c) k += (size_t)snprintf(b + k, n - k, "%s%s %u", k ? ", " : "; images kept at 1x by rule: ", g_rs_no_short[i], c); }
}
// 3DECKER-NX: rs_no holds the rule (g_rs_no_short's number) or RS_NO_OTHER, and a pass that takes its scaled targets back to 1x counts the rule of the target that made it: "pass mix"
// alone says that it happened and not why (FC 27: 10 of 17, 12 of 20 and 35 of 46 scale-downs, #2351 #3030 #3306), and vka_rp_rs's own lines are among those a report leaves out
enum { RS_NO_DENIED = 7, RS_NO_OTHER = 9 };   // other: no memory, no image, or a turn that another thread's hold refused
static uint32_t g_rs_mix_n[RS_NO_OTHER + 1];   // (written by the recording thread, under g_tmu)
void vka_rs_mix_by(const vka_img *no) {
    pthread_mutex_lock(&g_tmu); g_rs_mix_n[no && no->rs_no < RS_NO_OTHER ? no->rs_no : RS_NO_OTHER]++; pthread_mutex_unlock(&g_tmu);
}
static void rs_mix_line(char *b, size_t n) {
    size_t k = 0; b[0] = 0;
    for (int i = 1; i <= RS_NO_OTHER && k < n; i++) if (g_rs_mix_n[i]) k += (size_t)snprintf(b + k, n - k, "%s%s %u", k ? ", " : "; passes undone by a target of rule: ", i < RS_NO_OTHER ? g_rs_no_short[i] : "other", g_rs_mix_n[i]);
}
static void rs_no_note(const vka_img *im, int why) {
    if (why < 1 || why > 8) return;
    uint32_t n = atomic_fetch_add(&g_rs_no_n[why], 1);
    if (n < 4 || n == 100 || n == 1000) VLOG("res scale: texture serial %llu %ux%u NVN format %#x stays at 1x: %s (%u of this kind so far)", (unsigned long long)im->serial, im->d.width, im->d.height, im->d.format, g_rs_no_why[why], n + 1);
}
// 3DECKER-NX: DM_RES_SCALE_IMAGE=1 (read once): the player's Try the scale in this game
int vka_rs_turns(void) { static int on = -1; if (on < 0) { const char *e = getenv("DM_RES_SCALE_IMAGE"); on = e && atoi(e) != 0; } return on; }
enum { RS_TURN = -2, RS_MIX = -3, RS_MIX_MAX = 32 };   // rs_set_locked's why: 1x for a compute shader's write, not denied
static vkrs_turns g_rs_turns;   // (under g_tmu)
static int rs_can_locked(vka_img *im) {
    if (im->rs_no || !im->inited) return 0;
    // An image that turns every frame and that another thread holds (the window's, held by the present) could find that thread reading it, and its pass's draws would be left
    // out for a frame: it stays at 1x
    if (im->rs_turn && im->holds) { im->rs_no = RS_NO_OTHER; vka_rs_st.turn_full++; return 0; }
    const nvn_texdesc *d = &im->d; int no = 0;
    static int pot = -1; if (pot < 0) { const char *e = getenv("DM_RES_SCALE_POT"); pot = e && atoi(e) != 0; }
    uint32_t lim = V.props.limits.maxImageDimension2D;
    if (im->mode != ST_ZERO || im->from_mem || im->track || im->vtrack || im->wt || im->is_video || im->rs || im->vpool || im->soft || im->base) no = 1;   // not GPU content alone
    else if (im->gl_ahb) no = 1;   // a GL texture's image: GL keeps drawing into its memory (as vk_android/vka_resscale.inc)
    else if (d->target != NVN_TEXTURE_TARGET_2D || im->layers != 1 || im->levels != 1 || im->samples != 1 || im->depth != 1 || compressed(&im->f)) no = 2;   // PEANUTS: #734
    else if (d->flags & (NVN_TEXTURE_FLAGS_LINEAR | NVN_TEXTURE_FLAGS_LINEAR_RENDER_TARGET | NVN_TEXTURE_FLAGS_SPARSE | NVN_TEXTURE_FLAGS_VIDEO_DECODE)) no = 3;   // 323: image intent alone no longer refuses (as Eden): a real shader write makes it 1x first (vka_tex.c RS_WHY_STORAGE)
    else if (!pot && d->height <= 288 && im->f.kind == 0) no = 4;   // 323: a small colour target (Eden's height threshold) instead of every power-of-two square                      // a power-of-two square
    else if (vkrs_dim((uint32_t)d->width, vka_rs_q) > lim || vkrs_dim((uint32_t)d->height, vka_rs_q) > lim) no = 5;
    else if (im->f.kind <= 2 && !rs_blit_ok(im->f.vk)) no = 6;                                           // a colour format without blits: no scaled copy into or out of it (an integer one blits nearest, #703)   // PEANUTS: #734
    else if (vkrs_deny_find(&g_rs_deny, (uint32_t)d->width, (uint32_t)d->height, (uint32_t)im->f.vk, (uint32_t)d->flags) >= 0) no = 7;
    if (0 && !no && (im->usage & VK_IMAGE_USAGE_STORAGE_BIT)) no = 8;   // 323: storage use alone no longer refuses (see no = 3)   // (remade with storage use since: a shader writes it in the texture's pixels; every swap keeps the use, so it is not asked again either)
    if (no) { rs_no_note(im, no); im->rs_no = (uint8_t)no; return 0; }   // (none of these changes for an image; a shape denied later is found at the next question)
    return 1;
}
static void rs_event(const vka_img *im, int up, int why, uint32_t ow, uint32_t oh, const char *content) {
    if (why == RS_TURN) { if (vka_rs_st.turn++ < 16) VLOG("res scale: turn (a compute shader writes it as an image): texture serial %llu %ux%u NVN format %#x (VkFormat %d) flags %#x: image %ux%u -> %ux%u, %s; scaled again at its next pass (frame %llu)",
                                                          (unsigned long long)im->serial, im->d.width, im->d.height, im->d.format, im->f.vk, im->d.flags, ow, oh, im->w, im->h, content, (unsigned long long)vka_frame());
                          return; }
    if (why == RS_MIX) { if (im->rs_mix <= 2) VLOG("res scale: 1x for one pass beside a target of another size: texture serial %llu %ux%u NVN format %#x: image %ux%u -> %ux%u, %s (frame %llu)",
                                                  (unsigned long long)im->serial, im->d.width, im->d.height, im->d.format, ow, oh, im->w, im->h, content, (unsigned long long)vka_frame());
                         return; }
    if (why < 0) { if (g_rs_follow_n++ < 16) VLOG("res scale: follow (live change): texture serial %llu %ux%u NVN format %#x: image %ux%u -> %ux%u (x%.2f), %s (frame %llu)", (unsigned long long)im->serial,
                                                    im->d.width, im->d.height, im->d.format, ow, oh, im->w, im->h, (im->rsc ? im->rsq : VKRS_ONE) / 4.0, content, (unsigned long long)vka_frame());
                   return; }
    uint64_t *n = up ? &vka_rs_st.up : &vka_rs_st.down[why];
    if ((*n)++ >= 16) return;
    char key[40] = ""; if (!up && why == RS_WHY_FETCH_MIX && vka_rs_st.ctx_key) snprintf(key, sizeof key, ", shader %016llx", (unsigned long long)vka_rs_st.ctx_key);
    if (up) VLOG("res scale: up: texture serial %llu %ux%u NVN format %#x (VkFormat %d) flags %#x: image %ux%u -> %ux%u, %.1f MiB, %s (frame %llu)", (unsigned long long)im->serial, im->d.width, im->d.height,
                 im->d.format, im->f.vk, im->d.flags, ow, oh, im->w, im->h, im->bytes / 1048576.0, content, (unsigned long long)vka_frame());
    else VLOG("res scale: down (%s): texture serial %llu %ux%u NVN format %#x (VkFormat %d) flags %#x: %s%s; image %ux%u -> %ux%u, %s; its shape stays at 1x from now on (frame %llu)", g_rs_short[why],
              (unsigned long long)im->serial, im->d.width, im->d.height, im->d.format, im->f.vk, im->d.flags, g_rs_why[why], key, ow, oh, im->w, im->h, content, (unsigned long long)vka_frame());
}
// The image made again at the other scale (up: at the current factor; else 1x, why = RS_WHY_*, or < 0: a live change's return to 1x, not denied), its content kept,
// swapped in place. self: the holds the caller itself has on im (id_view's). Caller holds g_tmu; no render pass may be open in cb. 1 = done (or it is at that scale
// already), 0 = not, and not later either (up: it cannot be scaled; down: no image could be made), -1 = not this time (a holder is reading it)
static int rs_set_locked(vka_img *im, VkCommandBuffer cb, int up, int why, int self) {
    uint32_t q = up ? vka_rs_q : VKRS_ONE, cur = im->rsc ? im->rsq : VKRS_ONE;   // (up with the scale turned off live: to 1x)
    if (q == cur) return 1;
    if (!cb) return 0;
    up = q != VKRS_ONE;
    if (up && !rs_can_locked(im)) return 0;
    uint64_t now = im->m.z ? im->m.size : im->bytes; if (cur != VKRS_ONE) now = now * 16 / (cur * cur);   // (its bytes at 1x)
    if (up && g_img_lim && vkrs_bytes(now, q) > g_img_lim / 4) {   // one image of a quarter of all the cache may hold: not worth what it would push out
        if (vka_rs_st.up_no_mem++ < 16) VLOG("res scale: texture serial %llu %ux%u format %#x stays at 1x: scaled it would take %.0f MiB of the image cache's %llu MiB", (unsigned long long)im->serial,
                                             im->d.width, im->d.height, im->d.format, vkrs_bytes(now, q) / 1048576.0, (unsigned long long)(g_img_lim >> 20));
        im->rs_no = RS_NO_OTHER; return 0;
    }
    int locked = 0;
    if (im->holds > self) { if (pthread_mutex_trylock(&vka_rs_mu)) { vka_rs_st.busy++; return -1; } locked = 1; }
    tex_t t = {0}; t.serial = im->serial; t.mem = (uint8_t *)im->mem; t.d = im->d; t.L = im->L;
    if (im->usage & VK_IMAGE_USAGE_STORAGE_BIT) t.d.flags |= NVN_TEXTURE_FLAGS_IMAGE;   // (down only: made with storage use, or upgraded to it)
    if (why == RS_TURN) t.d.flags |= NVN_TEXTURE_FLAGS_IMAGE;   // 3DECKER-NX: the dispatch that asks binds it as a shader image: storage use at once, not a third image
    g_rswant = up ? (int)q : 0; vka_img *n = img_create(&t, &im->f, 0); g_rswant = 0;
    if (!n) { if (locked) pthread_mutex_unlock(&vka_rs_mu);
              static _Atomic int k; if (atomic_fetch_add(&k, 1) < 8) VRED("res scale: texture serial %llu %ux%u format %#x: no image at %s could be made: it stays as it is", (unsigned long long)im->serial, im->d.width, im->d.height, im->d.format, up ? "the scaled size" : "1x");
              if (up) im->rs_no = RS_NO_OTHER;
              return 0; }
    vka_img_barrier(cb, n->img, n->aspect, VK_IMAGE_LAYOUT_UNDEFINED, VK_IMAGE_LAYOUT_GENERAL);
    if (why == RS_TURN || why == RS_MIX || im->rs_turn || im->rs_mix) vka_barrier(cb);   // 3DECKER-NX: the pass's or the dispatch's writes of im, before the blit reads them
    const char *content = "cleared (nothing drawn into it yet)";
    int color = im->f.kind == 0, blit = im->gpu_owned && rs_blit_ok(im->f.vk);
    if (blit) {   // what the GPU drew, at the new size
        VkImageSubresourceLayers sr = {im->aspect, 0, 0, 1};
        VkImageBlit b = {sr, {{0, 0, 0}, {(int32_t)im->w, (int32_t)im->h, 1}}, sr, {{0, 0, 0}, {(int32_t)n->w, (int32_t)n->h, 1}}};
        int lin = color && (feats(im->f.vk) & VK_FORMAT_FEATURE_SAMPLED_IMAGE_FILTER_LINEAR_BIT);
        vk.vkCmdBlitImage(cb, im->img, VK_IMAGE_LAYOUT_GENERAL, n->img, VK_IMAGE_LAYOUT_GENERAL, 1, &b, lin ? VK_FILTER_LINEAR : VK_FILTER_NEAREST);
        content = lin ? "content blitted (linear)" : "content blitted (nearest)";
    } else {
        VkImageSubresourceRange rg = {n->aspect, 0, VK_REMAINING_MIP_LEVELS, 0, VK_REMAINING_ARRAY_LAYERS};
        if (n->f.kind >= 3) { VkClearDepthStencilValue z = {0, 0}; vk.vkCmdClearDepthStencilImage(cb, n->img, VK_IMAGE_LAYOUT_GENERAL, &z, 1, &rg); }
        else { VkClearColorValue z = {{0}}; vk.vkCmdClearColorImage(cb, n->img, VK_IMAGE_LAYOUT_GENERAL, &z, 1, &rg); }
        if (im->gpu_owned) { content = "CONTENT DROPPED (the format has no blit): cleared";
            VRED_ONCE("res scale: texture serial %llu %ux%u VkFormat %d changes scale without its content: the device has no blit for the format, the image starts cleared (first case; the game draws it again or a frame shows the gap)",
                      (unsigned long long)im->serial, im->d.width, im->d.height, im->f.vk); }
    }
    vka_barrier(cb);
    n->inited = 1;
    // From here n is no image of the cache but the old VkImage's holder until the GPU is done with it: in no table, reached only through im->zold or the callback
    // below. Its count is set where no stray release can bring it to zero and destroy it a second time (the first device run aborted in a second img_destroy; the
    // one way found by reading: a region write's reference to an evicted image, whose memory this holder had taken; vka_tex.c rw_pend)
    n->refs = INT32_MAX / 2;
    VkImage oi = im->img; vka_imem om = im->m; void *ov = im->views; uint64_t ob = im->bytes; uint32_t ow = im->w, oh = im->h;
    im->img = n->img; im->m = n->m; im->views = NULL; im->usage = n->usage; im->cflags = n->cflags; im->nvf = n->nvf; memcpy(im->vf, n->vf, sizeof im->vf); im->bytes = n->bytes; im->fl = n->fl;
    im->w = n->w; im->h = n->h; im->pool_fit = n->pool_fit; im->rsc = (uint8_t)(up != 0); im->rsq = (uint8_t)q;
    n->img = oi; n->m = om; n->views = ov; n->bytes = 0; n->w = ow; n->h = oh; g_img_bytes -= ob;
    if (om.z) vka_imem_zowned();   // (it left the zeroed memory it shared: the new image has its own)
    if (im->holds) { n->zold = im->zold; im->zold = n; }   // (a holder may have recorded commands that read the old image, or read im->img unlocked on the recording thread: it stays until they let go)
    else vka_after(vka_fence_last() + 1, img_destroy, n);   // (after the submission being recorded, which holds the blit that reads it)
    if (locked) pthread_mutex_unlock(&vka_rs_mu);
    atomic_fetch_add_explicit(&g_tgen, 1, memory_order_release);   // views of the old image are gone with it: the recording memo and the pool slots that name the image are made again
    redirty_ids(im); pool_slots_let(im);
    if (!up && why >= 0) { int r = vkrs_deny_add(&g_rs_deny, (uint32_t)im->d.width, (uint32_t)im->d.height, (uint32_t)im->f.vk, (uint32_t)im->d.flags, (uint8_t)why); im->rs_no = RS_NO_DENIED;
               if (r < 0 && !vka_rs_st.deny_full++) VRED("res scale: the table of shapes kept at 1x is full (%d): further shapes may change scale again and again", VKRS_DENY_MAX); }
    rs_event(im, up, why, ow, oh, content);
    return 1;
}
int vka_tex_rs_can(vka_img *im) { if (!im || im->rs_no) return 0;   // (rs_no is set on the recording thread only, which is the one asking, as rsc in vka_tex_rs_up: a target that cannot be scaled costs a pass no lock)
    pthread_mutex_lock(&g_tmu); int r = rs_can_locked(im); pthread_mutex_unlock(&g_tmu); return r; }
// 3DECKER-NX: the texture pool's slots of an image that turned name its new VkImage now, not from the next submission: with a turn every frame a shader that reads it through
// the pool would always see the one before
static void rs_slots_now(vka_img *im) {
    pthread_mutex_lock(&g_tmu); im->holds++; pthread_mutex_unlock(&g_tmu);
    rewrite_pool_slots_now(im);
    pthread_mutex_lock(&g_tmu); im_unhold_locked(im); pthread_mutex_unlock(&g_tmu);
}
int vka_tex_rs_up(vka_img *im, VkCommandBuffer cb) {
    if (!im || vka_rs_q == VKRS_ONE) return 0;
    if (im->rsc && im->rsq == vka_rs_q) return 1;   // (changes on the recording thread only, which is the one asking)
    pthread_mutex_lock(&g_tmu); int r = rs_set_locked(im, cb, 1, 0, 0); pthread_mutex_unlock(&g_tmu);
    if (r > 0 && (im->rs_turn || im->rs_mix)) rs_slots_now(im);   // 3DECKER-NX
    return r;
}
int vka_tex_rs_follow(vka_img *im, VkCommandBuffer cb) {
    if (!im || (im->rsc ? im->rsq : VKRS_ONE) == vka_rs_q) return 1;
    pthread_mutex_lock(&g_tmu);
    int r = rs_set_locked(im, cb, 1, -1, 0);
    if (!r && im->rsc) r = rs_set_locked(im, cb, 0, -1, 0);   // (it cannot be scaled at the new factor: back to 1x, not denied)
    pthread_mutex_unlock(&g_tmu); return r;
}
int vka_tex_rs_down(vka_img *im, VkCommandBuffer cb, int why) {
    if (!im || !im->rsc) return 1;
    pthread_mutex_lock(&g_tmu); int r = rs_set_locked(im, cb, 0, why, 0); pthread_mutex_unlock(&g_tmu); return r > 0;
}
// 3DECKER-NX: im at 1x for the pass about to open, whose other target has another size and stays at 1x: the screen's depth left bound while the game draws a texture of its own
// (FIFA 23: 1024x1024 colour over the 1280x720 depth, once before a match). Not denied, so the screen's own passes scale it again; past RS_MIX_MAX times, past the frame's A holder keeps the image it has (rs_set_locked zold)
// room for turns it stays at 1x (0: the caller's vka_tex_rs_down)
int vka_tex_rs_mix(vka_img *im, VkCommandBuffer cb) {
    if (!im || !im->rsc || !vka_rs_turns() || im->rs_mix >= RS_MIX_MAX) return 0;
    pthread_mutex_lock(&g_tmu);
    int r = 0;
    if (vkrs_turn_take(&g_rs_turns, vka_frame(), im->serial, im->bytes * 16 / ((uint64_t)im->rsq * im->rsq))) { im->rs_mix++; r = rs_set_locked(im, cb, 0, RS_MIX, 0); }
    pthread_mutex_unlock(&g_tmu);
    if (r > 0) rs_slots_now(im);
    return r > 0;
}
// 3DECKER-NX: texture ID id's image, bound as a shader image by the dispatch being recorded, which addresses it in the texture's pixels (its size, its groups and its coordinates are the game's own
// numbers, so it cannot run on a scaled image). At 1x with its content for the dispatch, and scaled again at its next pass (vka_rp_rs) when vka_rs_turns is on: a target that a
// compute pass writes each frame no longer keeps its shape, and through their shared pass its depth target's, at 1x for the run. Only float and normalized colour: a number
// packed in an integer texel does not survive the way there and back. Not one another thread holds, nor past the frame's room: those stay at 1x, as without turns
void vka_tex_rs_turn(int id, VkCommandBuffer cb) {
    pthread_mutex_lock(&g_tmu);
    const treg_ent *te = treg_lookup(id); smap_ent *e = id > 0 && te->t.serial ? map_get(te->t.serial) : NULL; vka_img *im = e ? e->im : NULL;
    if (!im || !im->rsc) { pthread_mutex_unlock(&g_tmu); return; }
    int ok = vka_rs_turns() && im->f.kind == 0 && !im->holds && vkrs_turn_take(&g_rs_turns, vka_frame(), im->serial, im->bytes * 16 / ((uint64_t)im->rsq * im->rsq));
    if (!ok) vka_rs_st.turn_full++;
    int r = rs_set_locked(im, cb, 0, ok ? RS_TURN : RS_WHY_STORAGE, 0);
    if (r > 0 && ok) im->rs_turn = 1;
    pthread_mutex_unlock(&g_tmu);
    if (r > 0) rs_slots_now(im);
}
// The `res scale:` line of the replay statistics (vka_exec.c mtl_set_frame, every 300 frames): empty while the scale is off
void vka_rs_stats(char *b, size_t n, double frames) {
    if (n) b[0] = 0;
    if (!vka_rs_on() || frames <= 0) return;
    static vka_rs_stat p;   // the counts at the last line (the per-frame rates)
    const vka_rs_stat *s = &vka_rs_st;
    int ni = 0; uint64_t by = 0, by1 = 0;
    pthread_mutex_lock(&g_tmu);
    for (int i = 0; i < g_nlive; i++) if (g_live[i]->rsc) { ni++; by += g_live[i]->bytes; by1 += g_live[i]->bytes * 16 / ((uint64_t)g_live[i]->rsq * g_live[i]->rsq); }
    uint32_t nd = g_rs_deny.n; char rule[200], mix[200]; rs_no_line(rule, sizeof rule); rs_mix_line(mix, sizeof mix);
    pthread_mutex_unlock(&g_tmu);
    uint64_t downs = 0; for (int i = 0; i < RS_WHY_N; i++) downs += s->down[i];
    size_t k = (size_t)snprintf(b, n, "res scale: x%.2f, %d images scaled %.1f MiB (%.1f MiB at 1x); passes per frame %.1f scaled / %.1f at 1x / %.1f forced to 1x by a mix; scale-ups %llu (refused: memory %llu, busy %llu%s%s); scale-downs %llu [",
                                vka_rs_q / 4.0, ni, by / 1048576.0, by1 / 1048576.0, (s->pass_s - p.pass_s) / frames, (s->pass_1 - p.pass_1) / frames, (s->pass_forced - p.pass_forced) / frames,
                                (unsigned long long)s->up, (unsigned long long)s->up_no_mem, (unsigned long long)s->busy, rule, mix, (unsigned long long)downs);
    for (int i = 0; i < RS_WHY_N && k < n; i++) k += (size_t)snprintf(b + k, n - k, "%s%s %llu", i ? ", " : "", g_rs_short[i], (unsigned long long)s->down[i]);
    if (k < n) snprintf(b + k, n - k, "]; work left out %llu; shapes kept at 1x %u; converting copies per frame %.1f; draws and dispatches that fetch by pixel, per frame: all scaled %.1f / none %.1f / mixed %.1f; "
                        "shaders made %u: %u with the fetch helper, %u with a fetch or size query and no helper; turns for a compute shader's write per frame %.1f (%llu refused)",
                        (unsigned long long)s->skip, nd, (s->conv - p.conv) / frames, (s->fd_all - p.fd_all) / frames, (s->fd_none - p.fd_none) / frames, (s->fd_mixed - p.fd_mixed) / frames,
                        (unsigned)atomic_load(&vka_rs_sh[0]), (unsigned)atomic_load(&vka_rs_sh[1]), (unsigned)atomic_load(&vka_rs_sh[2]),
                        (s->turn - p.turn) / frames, (unsigned long long)s->turn_full);
    int top_why = -1; uint64_t top_cnt = 0;
    for (int i = 0; i < RS_WHY_N; i++) if (s->down[i] > top_cnt) { top_cnt = s->down[i]; top_why = i; }
    const char *reason = (ni == 0 && top_why >= 0) ? g_rs_short[top_why] : (ni == 0 && nd > 0 ? "shape_denied" : (ni > 0 ? "none" : "no_eligible_rt"));
    double sp = (s->pass_s - p.pass_s) / frames, up = (s->pass_1 - p.pass_1) / frames, fp = (s->pass_forced - p.pass_forced) / frames;
    double eff_scale = sp > 0 ? (vka_rs_q / 4.0) : (ni > 0 ? (vka_rs_q / 4.0) : 1.0);
    double area_pct = (sp + up) > 0 ? ((sp * (vka_rs_q * vka_rs_q / 16.0) + up) / (sp + up)) * 100.0 : 100.0;
    VLOG("res-diag: requested_scale=%.2f effective_scale=%.2f main_extent=1280x720 scaled_extent=%ux%u scaled_passes=%.1f unscaled_passes=%.1f forced_1x_passes=%.1f scaled_rt=%d deny_entries=%u pixel_area_pct=%.1f%% reason_for_scale_override=%s",
         vka_rs_q / 4.0, eff_scale, vkrs_dim(1280, vka_rs_q), vkrs_dim(720, vka_rs_q), sp, up, fp, ni, nd, area_pct, reason);
    p = *s;
}
// A 1x scratch image for a texel read of a scaled image (rt_gpu): transfer use only, kept and grown; under g_rtmu, whose holder waits for its copy before returning
static struct { VkImage img; VkDeviceMemory dm; VkFormat f; uint32_t w, h; } g_rs_rt;
static VkImage rs_rt_scratch(VkFormat f, uint32_t w, uint32_t h) {
    if (g_rs_rt.img && g_rs_rt.f == f && g_rs_rt.w >= w && g_rs_rt.h >= h) return g_rs_rt.img;
    if (g_rs_rt.img) { vk.vkDestroyImage(V.dev, g_rs_rt.img, NULL); vk.vkFreeMemory(V.dev, g_rs_rt.dm, NULL); g_rs_rt.img = VK_NULL_HANDLE; g_rs_rt.dm = VK_NULL_HANDLE; }
    VkImageCreateInfo ci = {VK_STRUCTURE_TYPE_IMAGE_CREATE_INFO, .imageType = VK_IMAGE_TYPE_2D, .format = f, .extent = {w, h, 1}, .mipLevels = 1, .arrayLayers = 1,
        .samples = VK_SAMPLE_COUNT_1_BIT, .tiling = VK_IMAGE_TILING_OPTIMAL, .usage = VK_IMAGE_USAGE_TRANSFER_SRC_BIT | VK_IMAGE_USAGE_TRANSFER_DST_BIT, .initialLayout = VK_IMAGE_LAYOUT_UNDEFINED};
    VkImage img = VK_NULL_HANDLE; VkDeviceMemory dm = VK_NULL_HANDLE;
    VkResult r = vk.vkCreateImage(V.dev, &ci, NULL, &img);
    VkMemoryRequirements mr = {0}; if (!r) vk.vkGetImageMemoryRequirements(V.dev, img, &mr);
    VkMemoryAllocateInfo ai = {VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO, .allocationSize = mr.size, .memoryTypeIndex = vka_mem_type(mr.memoryTypeBits, VK_MEMORY_PROPERTY_DEVICE_LOCAL_BIT, 0)};
    if (!r && ai.memoryTypeIndex == UINT32_MAX) r = VK_ERROR_OUT_OF_DEVICE_MEMORY;
    if (!r) r = vk.vkAllocateMemory(V.dev, &ai, NULL, &dm);
    if (!r) r = vk.vkBindImageMemory(V.dev, img, dm, 0);
    if (r) { VRED_ONCE("res scale: no 1x scratch image %ux%u of VkFormat %d for a texel read (%d): the read falls back to the texture's storage", w, h, f, r);
             if (img) vk.vkDestroyImage(V.dev, img, NULL); if (dm) vk.vkFreeMemory(V.dev, dm, NULL); return VK_NULL_HANDLE; }
    g_rs_rt.img = img; g_rs_rt.dm = dm; g_rs_rt.f = f; g_rs_rt.w = w; g_rs_rt.h = h;
    return img;
}
