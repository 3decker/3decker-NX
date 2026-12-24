// Session segments of the pipeline cache (included by vka_pso.c; the files: vka_pcdelta.h). A cache over 32 MiB is not saved while the game plays (vka_save_wait_s: the
// copy of all of it cost frames), only at suspend, at Stop and in the boot hold. A game ended any other way (Android closing it, a crash, the app swiped away) lost every
// pipeline of the session, and "Skip" on the preparation screen leaves the next start no time to make them again: PRAGMATA compiled 20-58 long pipelines at every start
// for days (runs 24-37, 2026-12). With DM_VK_PCACHE_DELTA the new pipelines go to a second, small VkPipelineCache, and a save in play writes only that one.
//   A pipeline is asked of the big cache first, for a hit only (FAIL_ON_PIPELINE_COMPILE_REQUIRED: Turnip answers after the hash lookup, before any compile). A miss is
//   compiled into the small one. The big cache's lock (g_pc_access) is then never held through a compile either.
//   pd_save, on the saver thread: the small cache to its segment. Once that is over VKA_PCD_SEAL its pipelines are merged into the big cache and a new small one starts.
//   A compile still running in the old one keeps it (g_pd_old) until it ends.
//   save_now merges what is there (pd_fold) before it copies the big cache, and removes the segments once file and stamp are on disk (pd_saved).
// Turnip only: no other driver has shown that the hit-only question costs nothing, and those keep the saves they had
typedef struct pd { VkPipelineCache c; int refs; unsigned seq; size_t empty, written; uint64_t file; } pd;   // empty: the driver's size of a cache with nothing in it; written: its size when last kept; file: its segment's bytes (0: none on disk)
static pthread_mutex_t g_pd_mu = PTHREAD_MUTEX_INITIALIZER;   // refs, and which one is current
static pd *g_pd, *g_pd_old;                                   // written under g_save_mu + g_pd_mu
static _Atomic int g_pd_on;
static _Atomic unsigned g_pd_files; static _Atomic uint64_t g_pd_bytes;   // segments on disk
static _Atomic uint64_t g_pd_made;                            // g_made at the last segment save that kept everything
static struct { const void *p; size_t n; } g_pd_map[VKA_PCD_MAX]; static unsigned g_pd_nmap;   // segments the driver refers to: mapped for the process
static void pd_map_release(void) { for (unsigned i = 0; i < g_pd_nmap; i++) madvise((void *)g_pd_map[i].p, g_pd_map[i].n, MADV_PAGEOUT); }
static void pd_map_prefetch(void) { for (unsigned i = 0; i < g_pd_nmap; i++) pc_prefetch(g_pd_map[i].p, g_pd_map[i].n); }
static _Thread_local int t_compiled;                          // the last pipelines of this thread were compiled (pw_main counts those the cache had)
static PFN_vkMergePipelineCaches g_pd_merge;

static int pd_routes(VkPipelineCache cache, VkPipelineCreateFlags flags) {
    return cache && cache == g_pc && !(flags & VK_PIPELINE_CREATE_FAIL_ON_PIPELINE_COMPILE_REQUIRED_BIT) && atomic_load_explicit(&g_pd_on, memory_order_acquire);
}
static pd *pd_take(void) { pthread_mutex_lock(&g_pd_mu); pd *d = g_pd; d->refs++; pthread_mutex_unlock(&g_pd_mu); return d; }
static void pd_give(pd *d) { pthread_mutex_lock(&g_pd_mu); d->refs--; pthread_mutex_unlock(&g_pd_mu); }
static VkResult pd_graphics(const VkGraphicsPipelineCreateInfo *ci, VkPipeline *p) {
    VkGraphicsPipelineCreateInfo ask = *ci;
    ask.flags |= VK_PIPELINE_CREATE_FAIL_ON_PIPELINE_COMPILE_REQUIRED_BIT;
    VkResult r = pc_graphics(g_pc, &ask, p);
    if (r != VK_PIPELINE_COMPILE_REQUIRED) return r;
    *p = VK_NULL_HANDLE; t_compiled = 1;
    pd *d = pd_take();
    r = vk.vkCreateGraphicsPipelines(V.dev, d->c, 1, ci, NULL, p);
    pd_give(d);
    return r;
}
static pd *pd_new(unsigned seq) {
    pd *d = calloc(1, sizeof *d); if (!d) return NULL;
    VkPipelineCacheCreateInfo ci = {VK_STRUCTURE_TYPE_PIPELINE_CACHE_CREATE_INFO};
    if (vk.vkCreatePipelineCache(V.dev, &ci, NULL, &d->c)) { free(d); return NULL; }
    if (vk.vkGetPipelineCacheData(V.dev, d->c, &d->empty, NULL)) d->empty = 0;
    d->seq = seq;
    return d;
}
// src's pipelines into the big cache (by reference: nothing is copied but the table). 1 = done
static int pd_into(VkPipelineCache src) {
    int sync = pc_host_sync();
    if (sync) pthread_rwlock_wrlock(&g_pc_access);
    VkResult r = g_pd_merge(V.dev, g_pc, 1, &src);
    if (sync) pthread_rwlock_unlock(&g_pc_access);
    return r == VK_SUCCESS;
}
// All below under g_save_mu. d to its segment: 1 written, or nothing new; 0 = not kept (tried again at the next save)
static int pd_write(pd *d, size_t *wrote) {
    size_t q = 0;
    if (vk.vkGetPipelineCacheData(V.dev, d->c, &q, NULL) != VK_SUCCESS || !q || vka_hung()) return 0;
    if (q <= d->empty || q == d->written) return 1;   // (a cache only gains objects: the same size is the same pipelines, vka_cache_same_size)
    if (!d->file && atomic_load(&g_pd_files) >= VKA_PCD_MAX) { static int said; if (!said++) VLOG("pipeline cache: %d session segments, no more are written until the game is left with Home or Stop", VKA_PCD_MAX); return 0; }
    size_t nr = 0, tl = 0; vka_pck_ent *run = vka_shader_made(&nr);
    char *txt = vka_pck_format(g_pc_lib, 0, NULL, 0, run, nr, &tl); free(run);
    size_t n = q + q / 4;   // (pipelines finished meanwhile)
    char *b = txt ? malloc(vka_pcd_size(n, tl)) : NULL, path[1100];
    int ok = b && vka_pcd_name(path, sizeof path, g_pc_path, d->seq) && vk.vkGetPipelineCacheData(V.dev, d->c, &n, b + VKA_PCD_HEAD) == VK_SUCCESS && !vka_hung() &&
             vka_cache_header_matches(b + VKA_PCD_HEAD, n, VK_PIPELINE_CACHE_HEADER_VERSION_ONE, V.props.vendorID, V.props.deviceID, V.props.pipelineCacheUUID);
    if (ok) {
        vka_pcd_head(b, n, tl); memcpy(b + VKA_PCD_HEAD + n, txt, tl);
        size_t size = vka_pcd_size(n, tl);
        ok = vka_cache_publish(path, b, size, 0, vka_hung) != 0;
        if (ok) {
            vka_cache_drop_file(path);
            if (!d->file) atomic_fetch_add(&g_pd_files, 1);
            atomic_fetch_add(&g_pd_bytes, size - d->file);
            d->written = n; d->file = size; *wrote += size;
        } else { static int k; if (k++ < 2) VRED("pipeline cache segment not written to %s", path); }
    }
    free(b); free(txt);
    return ok;
}
// The one set aside, once no compile runs in it any more: its last pipelines, then it goes
static int pd_retire(int write, size_t *wrote) {
    pd *d = g_pd_old; if (!d) return 1;
    pthread_mutex_lock(&g_pd_mu); int busy = d->refs; pthread_mutex_unlock(&g_pd_mu);   // (it is not the current one: none is taken anew)
    if (write && !pd_write(d, wrote)) return 0;
    if (busy || !pd_into(d->c)) return !busy;
    vk.vkDestroyPipelineCache(V.dev, d->c, NULL); free(d); g_pd_old = NULL;
    return 1;
}
// The current one's pipelines into the big cache, and an empty one in its place unless an old one still compiles (then it stays current). 1 = the big cache has them all
static int pd_turn(void) {
    if (!pd_into(g_pd->c)) return 0;
    pd *n = g_pd_old || g_pd->seq >= 999 ? NULL : pd_new(g_pd->seq + 1);
    if (!n) return 1;
    pthread_mutex_lock(&g_pd_mu); g_pd_old = g_pd; g_pd = n; pthread_mutex_unlock(&g_pd_mu);
    return 1;
}
static int pd_save(void) {
    if (!atomic_load(&g_pd_on) || vka_hung()) return 0;
    uint64_t t = now_ns(), made = atomic_load(&g_made); size_t wrote = 0;
    // g_made counts a pipeline after its creation returned: one that ends while this runs is seen by the next save
    int ok = pd_retire(1, &wrote);
    ok = pd_write(g_pd, &wrote) && ok;
    unsigned seq = g_pd->seq;
    if (ok && g_pd->written >= VKA_PCD_SEAL) pd_turn();
    if (ok) atomic_store(&g_pd_made, made);
    uint64_t dt = now_ns() - t; atomic_fetch_add(&g_save_ns_total, dt);
    static int said;
    if (wrote && said++ < 200) VLOG("pipeline cache: this session's new pipelines saved, %.1f MB in %.0f ms (segment %u; %u of them on disk, %.1f MB)", wrote / 1048576.0, dt / 1e6, seq,
                                    atomic_load(&g_pd_files), atomic_load(&g_pd_bytes) / 1048576.0);
    return ok;
}
// Before a full save's copy: everything into the big cache. 1 = it is all there (pipelines still being compiled aside: they go to a later segment)
static int pd_fold(void) {
    if (!atomic_load(&g_pd_on)) return 0;
    size_t q = 0; int ok = 1;
    if (g_pd_old) { ok = pd_into(g_pd_old->c); pd_retire(0, &q); }   // (kept while a compile runs in it: merged as far as it is)
    if (vk.vkGetPipelineCacheData(V.dev, g_pd->c, &q, NULL) != VK_SUCCESS || q > g_pd->empty) { ok = pd_turn() && ok; pd_retire(0, &q); }   // (the one just replaced: gone too, unless a compile runs in it)
    return ok;
}
static void pd_files(int (*each)(const char *path, unsigned seq)) {
    char dir[1024]; snprintf(dir, sizeof dir, "%s", g_pc_path);
    char *s = strrchr(dir, '/'); const char *base = g_pc_path;
    if (s) { base = g_pc_path + (s - dir) + 1; *s = 0; }
    DIR *d = opendir(s ? dir[0] ? dir : "/" : "."); if (!d) return;
    static unsigned char have[1000]; memset(have, 0, sizeof have);
    for (struct dirent *e; (e = readdir(d));) have[vka_pcd_seq(base, e->d_name)] = 1;
    closedir(d);
    for (unsigned i = 1; i < 1000; i++) { char p[1100]; if (have[i] && vka_pcd_name(p, sizeof p, g_pc_path, i)) each(p, i); }
}
static int pd_unlink(const char *path, unsigned seq) { (void)seq; return unlink(path); }
// The cache file and its stamp are on disk with everything pd_fold brought in: every segment written so far is part of it
static void pd_saved(void) {
    pd_files(pd_unlink);
    if (g_pd) g_pd->file = 0;   // (written stays: a segment of theirs is made again only when they gain more)
    if (g_pd_old) g_pd_old->file = 0;
    atomic_store(&g_pd_files, 0); atomic_store(&g_pd_bytes, 0);
}
static unsigned g_pd_last; static uint64_t g_pd_dead;   // at the start only
static int pd_read(const char *path, unsigned seq) {
    size_t size, nd, ns; const void *data; const char *stamp;
    const void *map = vka_cache_map(path, &size);
    g_pd_last = seq;
    int ok = map && vka_pcd_parse(map, size, &data, &nd, &stamp, &ns) &&
             vka_cache_header_matches(data, nd, VK_PIPELINE_CACHE_HEADER_VERSION_ONE, V.props.vendorID, V.props.deviceID, V.props.pipelineCacheUUID);
    vka_pck_stamp old = {0}, keep = {0};
    if (ok) {   // the same rule as the cache file's own stamp
        size_t live, changed; uint64_t dead;
        vka_pck_parse(stamp, ns, &old);
        ok = vka_pck_reads(vka_pck_decide(&old, g_pc_lib, VKA_ENV("DM_VK_PCACHE_KEEP", 50), pck_hash_of, NULL, &keep, &live, &changed, &dead));
        if (ok && dead > g_pd_dead) g_pd_dead = dead;   // (the segments of a run list the same shaders: the most, not the sum)
    }
    int refers = 0, usable = ok;
    if (ok) {
        vka_pc_ref ref = {VKA_PC_REF_STYPE, NULL, 1, 0};
        VkPipelineCacheCreateInfo ci = {VK_STRUCTURE_TYPE_PIPELINE_CACHE_CREATE_INFO, .pNext = g_pd_nmap < VKA_PCD_MAX ? &ref : NULL, .initialDataSize = nd, .pInitialData = data};
        VkPipelineCache src;
        ok = !vk.vkCreatePipelineCache(V.dev, &ci, NULL, &src);
        if (ok) { refers = ref.honoured != 0; ok = pd_into(src); vk.vkDestroyPipelineCache(V.dev, src, NULL); }
    }
    if (ok) {
        vka_pck_ent *all = realloc(g_pck.ent, (g_pck.n + keep.n + 1) * sizeof *all);
        if (all) { if (keep.n) memcpy(all + g_pck.n, keep.ent, keep.n * sizeof *all); g_pck.ent = all; g_pck.n += keep.n; }   // (vka_pck_format drops the duplicates)
        atomic_fetch_add(&g_pd_files, 1); atomic_fetch_add(&g_pd_bytes, size);
    } else if (!usable) unlink(path);   // (another driver's or library's, or cut: never of use again)
    if (refers) { g_pd_map[g_pd_nmap].p = map; g_pd_map[g_pd_nmap++].n = size; madvise((void *)map, size, MADV_PAGEOUT); }   // (even a refused merge may refer to it)
    else if (map) munmap((void *)map, size);
    vka_cache_drop_file(path);
    vka_pck_free(&old); vka_pck_free(&keep);
    return ok;
}
// At the start, after the cache file was read and before any other thread uses the cache. n: the bytes read from that file
static void pd_open(size_t n) {
    if (!g_pc || !g_pc_path[0]) return;
    int want = VKA_ENV("DM_VK_PCACHE_DELTA", 1) && g_pc_lib && V.cache_ctl && V.driver_id == VK_DRIVER_ID_MESA_TURNIP;
    if (want) g_pd_merge = (PFN_vkMergePipelineCaches)vk.vkGetDeviceProcAddr(V.dev, "vkMergePipelineCaches");
    if (want && g_pd_merge) {
        pd_files(pd_read);
        g_pck.dead += g_pd_dead;
        if (g_pd_last >= 900 && !atomic_load(&g_pd_files)) g_pd_last = 0;
        g_pd = pd_new(g_pd_last + 1);
        atomic_store_explicit(&g_pd_on, g_pd != NULL, memory_order_release);
    }
    VLOG("pipeline cache: %.1f MB read from its file, %.1f MB from %u session segments; new pipelines %s", n / 1048576.0, atomic_load(&g_pd_bytes) / 1048576.0, atomic_load(&g_pd_files),
         atomic_load(&g_pd_on) ? "are saved apart while the game plays" : "wait for a full save");
}
// What a save writes now. calm: nothing is being drawn (suspend, Stop, the boot hold): the time for a full one when it is due
static enum vka_save_work pd_work(int calm) {
    if (!atomic_load(&g_pd_on) || g_pc_size <= (32u << 20)) return VKA_SAVE_ALL;   // (a small cache is written whole, as ever)
    if (calm && (!__atomic_load_n(&g_pc_persisted, __ATOMIC_RELAXED) || vka_pcd_merge_due(atomic_load(&g_pd_files), atomic_load(&g_pd_bytes)))) return VKA_SAVE_ALL;
    return VKA_SAVE_DELTA;
}
static int pd_due(void) { return atomic_load(&g_pd_on) && vka_pcd_merge_due(atomic_load(&g_pd_files), atomic_load(&g_pd_bytes)); }
