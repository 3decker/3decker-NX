"""Exercise texture replay using host-controlled fence and descriptor operations."""
import subprocess
import tempfile
import unittest
from pathlib import Path
import hostcc  # the POSIX calls a Windows C library lacks


DM = Path(__file__).resolve().parents[2]


def tex_source():
    """vka_tex.c, with the kinds of GPU writes and gw_t where they stood before 76e0f7eac moved them into vka_written.h"""
    vk = DM / "gfx/vk_android"
    written = (vk / "vka_written.h").read_text(encoding='utf-8')
    kinds = written[written.index("enum { GW_COPY,"):written.index("void vka_tex_gw_ranges(")]
    tex = (vk / "vka_tex.c").read_text(encoding='utf-8')
    at = tex.index("static gw_t *g_gw;")
    return tex[:at] + kinds + tex[at:]


TEX = tex_source()

def section(first, end):
    start = TEX.index(first)
    return TEX[start:TEX.index(end, start)]


SYNC_STUB = "#define nvn_sync_submitted(s, f) ((s)->fence = (f))   // nvn_syncrec.h: the state after it is for other threads\n"


def run_fixture(code, *sources, args=((),)):
    if "vka_staging_gpu(" in code:  # vka_worker.c: the rest of the replay only reports its GPU writes to it
        code = "#include <stdint.h>\n__attribute__((weak)) void vka_staging_gpu(uint64_t a, uint64_t n) { (void)a; (void)n; }\n" + code
    if "vkwr_rng" in code and '"vka_written.h"' not in code: code = "#include <stdint.h>\n#include <string.h>\ntypedef struct { uint64_t lo, hi; } vkwr_rng;\n" + code   # vka_written.h's range
    if "nvn_sync_submitted(" in code: code = SYNC_STUB + code
    with tempfile.TemporaryDirectory() as tmp:
        source = Path(tmp) / "replay.c"
        source.write_text(("#define REAL_UNMAPPED\n" if "uint64_t dm_guest_unmapped(" in code else "") + """#include "extracted_stubs.h"
#define vka_grid_enabled 0
#define grid_overlap(...) ((void)0)
#define grid_register(...) ((void)0)
#define grid_reject(...) 0
#define up_settle(im, keep) ((void)0)   // no helper uploads here
""" + code)
        exe = source.with_suffix("")
        hostcc.run(["cc", "-std=gnu11", "-Werror", "-fsanitize=address,undefined",
                        "-DVKA_GROW_RED(w,n,s)=((void)0)", "-Ddie(...)=abort()", "-include", "vka_replay/treg_map.h", "-include", "vka_treg.h", "-I", DM / "gfx/vk_android", "-I", DM / "gfx/nvn", "-I", DM / "gfx/nvn/include",
                        "-I", DM / "third_party/vulkan-headers/include", "-I", Path(__file__).resolve().parent,
                        source, *sources, "-o", exe], check=True)
        for argv in args:
            subprocess.run([exe, *argv], check=True)


class ReplayTextures(unittest.TestCase):
    def test_inline_retirement_waits_for_this_submission(self):
        vk = DM / 'gfx/vk_android'
        dev = (vk / 'vka_dev.c').read_text(encoding='utf-8')
        worker = (vk / 'vka_worker.c').read_text(encoding='utf-8')
        code = r"""
#include <stdint.h>
#include <stdatomic.h>
#include <assert.h>
#include <pthread.h>
#define VRED_ONCE(...) ((void)0)
#include <string.h>
#include <stdlib.h>
struct { int replay_hot; } V;
typedef struct { uint64_t last_frame, last_fence; int refs, holds; } vka_img;
typedef struct { vka_img *im; } smap_ent;
static vka_img img;
static smap_ent entry = {&img};
static pthread_mutex_t g_tmu = PTHREAD_MUTEX_INITIALIZER;
static smap_ent *map_get(uint64_t serial) { return serial == 1 ? &entry : NULL; }
static uint64_t vka_frame(void) { return 4; }
"""
        code += dev[dev.index("enum { POST_RING ="):dev.index("void vka_tick_post(")]
        code += dev[dev.index("void vka_after("):dev.index("// ---------- Gates")]
        code += "static uint64_t vka_done(void) { return g_done; }\n"
        code += "static void complete(uint64_t v) { pthread_mutex_lock(&g_fmu); fence_mark(g_ended, &g_done, v);\n"
        a = dev.index("after_rec *run = NULL, **pp = &g_after;", dev.index("fence_mark(g_ended, &g_done, p->fence)"))
        code += dev[a:dev.index("\n    }", a)] + "\n}\n"
        code += section("static inline void img_used(", "// An upload recorded into")
        code += section("vka_img *vka_tex_acquire(", "// References to the live")
        code += section("vka_img *vka_tex_ref(", "void vka_tex_drop_pool(")
        code += r"""
static int worker_up, g_in_sub, destroyed, queued;
static void retire_pre(void *arg) { assert(arg == &img); queued++; }
static int up(void) { return worker_up; }
static uint64_t vka_fp_host(void *unused) { return 0; }
#define vka_fp_back(f) ((void)0)
static void vka_rp_sub_begin(void) { assert(vka_fence_last() == 1); }
static uint64_t vka_rp_sub_commit(uint64_t f) { assert(!f); return vka_fence_next(); }
typedef struct { int kind, nh, origin_ll; uint64_t serial, frame, fence, place; const uint8_t **h; } job_t;
#define vka_place_seq() 0
#define vka_place_wait(n) ((void)0)
static job_t g_cur;
static int g_pend_serial, g_pend_origin;
enum { J_SUB };
#define fence_syncs(...) ((void)sq)
#define stg_mode() 0
#define stg_queue(serial) 0
static void push(job_t *j) { free(j->h); }
static void retire(void *arg) { assert(arg == &img); destroyed++; }
static void *other(void *arg) {
    vka_img local = {0};
    assert(vka_tex_ref(&local)->last_fence == 1);
    return NULL;
}
"""
        code += worker[worker.index("void mtl_sub_begin("):worker.index("void mtl_exec(")]
        code += worker[worker.index("uint64_t mtl_sub_commit("):worker.index("// nvnQueueWaitSync on")]
        code += r"""
int main(int argc, char **argv) {
    V.replay_hot = argc > 1;
    worker_up = argc > 2;
    assert(vka_fence_next() == 1);
    complete(1);
    mtl_sub_begin();
    for (int i=0; i<8; i++) {
        pthread_t thread;
        assert(!pthread_create(&thread,NULL,other,NULL));
        assert(!pthread_join(thread,NULL));
    }
    if (worker_up) assert(mtl_sub_commit() == 2);
    assert(vka_tex_acquire(1) == &img && img.refs == 1 && img.holds == 1);
    vka_after(vka_fence_use(),retire_pre,&img);
    assert(!queued);
    if (!worker_up) {
        assert(vka_fence_last() == 1);
        assert(mtl_sub_commit() == 2);
    }
    vka_after(img.last_fence,retire,&img);
    assert(!destroyed && g_after && g_after->fence == 2);
    vka_img outside = {0};
    assert(vka_tex_ref(&outside)->last_fence == 2);
    complete(2);
    assert(queued == 1 && destroyed == 1 && !g_after);
    img.last_fence = 3;  // A pending copy owns a later fence.
    assert(vka_tex_ref(&img)->last_fence == 3);
    assert(vka_tex_acquire(1)->last_fence == 3);
    return 0;
}
"""
        run_fixture(code, args=((), ("hot",), ("hot", "worker")))

    def test_partial_texture_pages(self):
        svc = (DM / "host/hle_svc.c").read_text(encoding='utf-8')
        code = r"""
#include <assert.h>
#include <string.h>
#include <stdlib.h>
#include <stdatomic.h>
#include <sys/mman.h>
#include <unistd.h>
#include <vulkan/vulkan_core.h>
static uintptr_t hole;
static size_t page, copied, allocated;
static int guest_page_mapped(uintptr_t p) { return p < hole || p-hole >= page; }
static size_t guest_copy(void *d, const void *s, size_t n) {
    copied += n; memcpy(d,s,n); return n;
}
"""
        code += svc[svc.index("uint64_t dm_guest_unmapped("):svc.index("// Copy n bytes of our own memory")]
        code += svc[svc.index("uint64_t dm_guest_read_mapped("):svc.index("// Word-at-a-time boundaries")]
        code += r"""
typedef struct { unsigned flags, stride, target; } nvn_texdesc;
typedef struct { unsigned bw,bh,bpb,kind; } vka_fmt;
typedef struct { size_t size; } layout;
typedef struct { uint8_t *mem; layout L; nvn_texdesc d; } tex_t;
typedef struct {
    unsigned levels,layers,depth,w,h,aspect,is_video,edged,vpool;
    nvn_texdesc d; vka_fmt f; layout L; uint64_t stamp; VkImage img;
    struct { int z; } m;
} vka_img;
enum { NVN_TEXTURE_FLAGS_LINEAR=1, NVN_TEXTURE_FLAGS_LINEAR_RENDER_TARGET=2, NVN_TEXTURE_TARGET_3D=3 };
typedef struct { VkBuffer buf; uint8_t *ptr; VkDeviceSize off; } vka_span;
static uint8_t *out;
static size_t requested;
static uint64_t tick;
#define now_ns() (++tick)
enum { ST_ZERO, ST_FILL, ST_TRACK, ST_SPARSE };
static VkBufferImageCopy sent;
static int vka_scratch(size_t n, int align, vka_span *span) {
    assert(n<=page*4); requested=n; *span=(vka_span){.ptr=out}; return 1;
}
#define VRED(...) ((void)0)
#define vka_atlas_on() 0
#define atlas_event(...) ((void)0)
#define vka_picture_trace(...) 0
#define VLOG(...) ((void)0)
#define img_edges_take(im) ((im)->edged = !hole)
#define nvn_dirty_protect(...) ((void)0)
#define VKA_ENV(k,v) (v)
#define vka_nan_on() 0
#define vka_done() 0
#define gw_base(c,a,n,done) (memcpy(c,(void *)(a),n), 0)
#define nvn_tex_linear_stride(d, l, fallback) ((d)->stride ? (d)->stride : (fallback))   // (nvn_tex.c; no render target here)
static void *allocate(size_t n) { allocated+=n; return malloc(n); }
#define malloc allocate
"""
        code += "static struct { void (*vkCmdCopyBufferToImage)(VkCommandBuffer,VkBuffer,VkImage,VkImageLayout,int,const VkBufferImageCopy *); } vk;\n"
        code += section("enum { GW_COPY,", "static _Atomic uint64_t g_ub_write_epoch;")
        code += section("static uint8_t *gw_content(", "// A raw store's address")
        code += section("static int unmapped_content(", "static uint64_t ft_hash(")
        code += section("static uint64_t g_st_up[", "// New images (vka_tex_get:")
        code += section("void mtl_pkg_stats(", "// The CPU wrote the texture's storage:")
        code += section("static int upload_rows_tracked(", "// A dense block-linear 2D texture")
        code += section("static int upload_bands_tracked(", "    // Only a full upload can acknowledge")
        code += r"""
    return 1; // band selection accepted
}
#undef malloc
static void record(VkCommandBuffer cmd,VkBuffer b,VkImage im,VkImageLayout l,int n,const VkBufferImageCopy *cp) {
    assert(n==1); sent=*cp;
}
int main(int argc, char **argv) {
    vk.vkCmdCopyBufferToImage=record;
    page=getpagesize();
    size_t size=1<<20;
    uint8_t *mem=mmap(NULL,size,PROT_READ | PROT_WRITE,MAP_PRIVATE | MAP_ANONYMOUS,-1,0);
    assert(mem!=MAP_FAILED && page*4<=size);
    memset(mem,0x35,size); memset(mem+2*page,0x79,page);
    hole=(uintptr_t)(mem+page);
    assert(!mprotect(mem+page,page,PROT_NONE));
    tex_t t={.mem=mem,.L={size}};
    vka_img im={.levels=1,.layers=1,.depth=1,.L=t.L,.f={1,1,1}};
    if (argc>1) {
        assert(!upload_bands_tracked(&im,&t,0,0,size,7));
        assert(!allocated && !copied);
        assert(!mprotect(mem+page,page,PROT_READ)); hole=0;
        assert(upload_bands_tracked(&im,&t,0,0,size,7));
    } else {
        out=malloc(4*page);
        t.d.flags=NVN_TEXTURE_FLAGS_LINEAR;
        t.L.size=im.L.size=3*page;
        im.h=6; t.d.stride=page/2;
        uint8_t *ref; assert(unmapped_content(&t,&ref));
        assert(ref && ref[0]==0x35 && !ref[page] && ref[2*page]==0x79);
        uint64_t total=0, first, again;
        g_reup=3;  // whole or band uploads already recorded
        for (int i=0;i<5;i++) {
            if (i==2) { assert(!mprotect(mem+page,page,PROT_READ)); hole=0; memset(ref+page,0x35,page); }
            if (i==4) hole=(uintptr_t)mem+size; // no edge hash, still fully mapped
            copied=allocated=0; im.w=t.d.stride-(i%2?16:0);
            assert(upload_rows_tracked(&im,&t,0,page/2,5*page/2,7));
            total+=4*im.w;
            mtl_pkg_stats(&first,&again);
            assert(!first && again==4+i && mtl_upload_bytes()==total);
            assert(mtl_upload_ns_take()>0 && !mtl_upload_ns_take());
            assert(im.stamp==7 && sent.imageOffset.y==1 && sent.imageExtent.height==4);
            assert(requested==4*im.w && !allocated && copied==(i<2 ? 2*im.w : 0));
            for (int y=0;y<4;y++) assert(!memcmp(out+y*im.w, ref+(y+1)*t.d.stride, im.w));
        }
        // A pending fill supplies the first pixel. The CPU edited the second.
        // A plain row copy would put the old first pixel back into the image.
        t.L.size=im.L.size=t.d.stride=32; im.f.bpb=16; im.w=2; im.h=1;
        uintptr_t a=(uintptr_t)mem;
        gw_t w={.lo=a, .hi=a+16, .kind=GW_FILL, .value=0x3f800000, .seq=1};
        g_gw=&w; g_ngw=1; g_gwseq=2;
        mem[16]=0x42;
        assert(!upload_rows_tracked(&im,&t,0,16,32,8) && im.stamp==7);
        uint64_t seen;
        uint8_t *merged=gw_content(mem,32,&seen);
        assert(merged && seen==1 && !memcmp(merged,&w.value,4) && merged[16]==0x42);
        free(merged);
        w.lo=a+32; w.hi=a+48;
        assert(upload_rows_tracked(&im,&t,0,16,32,8) && im.stamp==8);
        assert(!memcmp(out,mem,32));
        free(ref); free(out);
    }
    assert(!munmap(mem,size));
}
"""
        run_fixture(code, args=((), ("bands",)))

    def test_sparse_usage_with_view_formats(self):
        query = section("static VkResult res_query(", "// The image of texture t from level base:")
        sparse = section("    if (res) {   // the format takes sparse residency", "    // A 3D texture is drawn into")
        dense = section("    VkImageType it = is3d ? VK_IMAGE_TYPE_3D", "    im->usage = u; im->cflags")
        bind = section("    if (res) {   // no memory of its own", "        if (ok && !(im->rs")
        run_fixture(r"""
#include <vulkan/vulkan_core.h>
#include <stdatomic.h>
#include <assert.h>
#include <stdlib.h>
static struct { VkPhysicalDevice pd; VkDevice dev; int slice_views; } V;
static struct {
    PFN_vkDestroyImage vkDestroyImage;
    PFN_vkGetPhysicalDeviceImageFormatProperties vkGetPhysicalDeviceImageFormatProperties;
    PFN_vkGetPhysicalDeviceImageFormatProperties2 vkGetPhysicalDeviceImageFormatProperties2;
    PFN_vkGetPhysicalDeviceSparseImageFormatProperties vkGetPhysicalDeviceSparseImageFormatProperties;
} vk;
static int legacy_calls, listed_calls, refuse_color, destroyed, reserved;
static uint32_t width = 2048, layers = 2, levels = 4;
static VkDeviceSize actual = 65536, limit = UINT32_MAX, request;
static int vks_va_take(uint64_t size) { reserved++; return 1; }
static void destroy(VkDevice d, VkImage i, const VkAllocationCallbacks *a) { destroyed++; }
static VkResult legacy(VkPhysicalDevice pd, VkFormat fmt, VkImageType type, VkImageTiling tiling,
                       VkImageUsageFlags usage, VkImageCreateFlags flags, VkImageFormatProperties *out) {
    legacy_calls++;
    return flags & VK_IMAGE_CREATE_SPARSE_RESIDENCY_BIT || usage & VK_IMAGE_USAGE_STORAGE_BIT ?
        VK_ERROR_FORMAT_NOT_SUPPORTED : VK_SUCCESS;
}
static VkResult listed(VkPhysicalDevice pd, const VkPhysicalDeviceImageFormatInfo2 *in, VkImageFormatProperties2 *out) {
    listed_calls++;
    const VkImageFormatListCreateInfo *list = in->pNext;
    assert(in->flags & VK_IMAGE_CREATE_SPARSE_RESIDENCY_BIT);
    if (in->format == VK_FORMAT_BC6H_UFLOAT_BLOCK) assert(!list && !(in->flags & VK_IMAGE_CREATE_MUTABLE_FORMAT_BIT));
    else {
        assert((in->flags & VK_IMAGE_CREATE_MUTABLE_FORMAT_BIT) && list && list->viewFormatCount == 2 && list->pViewFormats[0] == in->format);
        if (list->pViewFormats[1] == VK_FORMAT_B8G8R8A8_UNORM || (refuse_color && (in->usage & VK_IMAGE_USAGE_COLOR_ATTACHMENT_BIT)))
            return VK_ERROR_FORMAT_NOT_SUPPORTED;
    }
    out->imageFormatProperties.maxArrayLayers = 256;
    out->imageFormatProperties.maxMipLevels = 14;
    out->imageFormatProperties.maxExtent = (VkExtent3D){16384, 16384, 1};
    out->imageFormatProperties.maxResourceSize = limit;
    return VK_SUCCESS;
}
static void properties(VkPhysicalDevice pd, VkFormat fmt, VkImageType type, VkSampleCountFlagBits samples,
                       VkImageUsageFlags usage, VkImageTiling tiling, uint32_t *n, VkSparseImageFormatProperties *out) {
    *n = 1;
}
#define VRED(...) ((void)0)
#define sparse_sampled(t, f) sampled
""" + query + r"""
typedef struct { uint32_t layers, levels, w, h; VkImageUsageFlags usage; VkImage img; } Image;
static Image *make(int res, int sampled, VkFormat alt, int *why) {
    Image *im = calloc(1, sizeof *im);
    im->layers = layers; im->levels = levels; im->w = im->h = width;
    uint64_t *need = &request;
    VkDeviceSize res_max = 0;
    int nfl = 2, ntl = 2, base = 0, is3d = 0;
    struct { VkFormat vk; uint32_t bw, bh, bpb; } fmt = {VK_FORMAT_R8G8B8A8_UNORM, 1, 1, 4}, *f = &fmt;
    if (alt == VK_FORMAT_UNDEFINED || alt == VK_FORMAT_ASTC_8x8_SRGB_BLOCK) {
        fmt.vk = alt == VK_FORMAT_ASTC_8x8_SRGB_BLOCK ? VK_FORMAT_ASTC_8x8_UNORM_BLOCK : VK_FORMAT_BC6H_UFLOAT_BLOCK;
        fmt.bpb = 16; fmt.bw = fmt.bh = fmt.vk == VK_FORMAT_BC6H_UFLOAT_BLOCK ? 4 : 8;
    }
    VkFormat fls[] = {fmt.vk, alt};
    if (alt == VK_FORMAT_UNDEFINED) nfl = 0;
    VkImageCreateFlags fl = nfl ? VK_IMAGE_CREATE_MUTABLE_FORMAT_BIT : 0;
    VkImageUsageFlags u = VK_IMAGE_USAGE_STORAGE_BIT | VK_IMAGE_USAGE_COLOR_ATTACHMENT_BIT | VK_IMAGE_USAGE_SAMPLED_BIT;
    if (fmt.bw > 1) u = VK_IMAGE_USAGE_SAMPLED_BIT;
""" + sparse + dense + r"""
    im->usage = u;
    uint32_t mt = 0;
    VkMemoryRequirements mr = {.size = actual, .alignment = 65536};
""" + bind + r"""
    }
    return im;
}
int main(void) {
    assert(res_fits(9, 9, 2, 2, 8, 8, 16, 160));
    assert(!res_fits(9, 9, 2, 2, 8, 8, 16, 159));
    vk.vkDestroyImage = destroy;
    vk.vkGetPhysicalDeviceImageFormatProperties = legacy;
    vk.vkGetPhysicalDeviceImageFormatProperties2 = listed;
    vk.vkGetPhysicalDeviceSparseImageFormatProperties = properties;
    VkFormat twin = VK_FORMAT_R8G8B8A8_SRGB;
    int why = 0;
    Image *im = make(1, 0, twin, &why);
    assert(im && im->usage == (VK_IMAGE_USAGE_STORAGE_BIT | VK_IMAGE_USAGE_COLOR_ATTACHMENT_BIT | VK_IMAGE_USAGE_SAMPLED_BIT));
    assert(!legacy_calls && listed_calls == 1);
    free(im);
    refuse_color = 1;
    assert(!make(1, 0, twin, &why) && why == 3);
    im = make(1, 1, twin, &why);
    assert(im && im->usage == VK_IMAGE_USAGE_SAMPLED_BIT && listed_calls == 4 && !legacy_calls);
    free(im);
    refuse_color = 0;
    assert(!make(1, 0, VK_FORMAT_B8G8R8A8_UNORM, &why) && why == 3);
    im = make(0, 0, twin, &why);
    assert(im && im->usage == (VK_IMAGE_USAGE_COLOR_ATTACHMENT_BIT | VK_IMAGE_USAGE_SAMPLED_BIT) && legacy_calls == 2);
    free(im);
    levels = 12; layers = 68; width = 8192; reserved = 0;
    assert(!make(1, 1, VK_FORMAT_UNDEFINED, &why) && why == 1 && request == UINT64_MAX && !reserved && !destroyed);
    im = make(1, 1, VK_FORMAT_ASTC_8x8_SRGB_BLOCK, &why);
    assert(im && reserved == 1);
    free(im);
    width /= 2; levels--;
    im = make(1, 1, VK_FORMAT_UNDEFINED, &why);
    assert(im && reserved == 2);
    free(im);
    actual = limit + 1;
    assert(!make(1, 1, VK_FORMAT_UNDEFINED, &why) && why == 1 && destroyed == 1 && reserved == 2);
    layers = 2; levels = 4; width = 2048;
    vk.vkGetPhysicalDeviceImageFormatProperties2 = NULL;
    assert(!make(1, 0, twin, &why) && why == 3 && legacy_calls == 3);
}
""")

    def test_sparse_size_limit_then_transient_failure(self):
        create = section("static vka_img *img_create(const tex_t", "\n}\n") + "\n}\n"
        run_fixture(r"""
#include <stdint.h>
#include <assert.h>
#include <stdatomic.h>
#include <stdlib.h>
typedef struct { int unused; } tex_t, vka_fmt;
typedef struct { uint32_t base, bfloor, dcap; uint64_t bneed; } vka_img;
#define VRED(...) ((void)0)
#define vks_stats(...) ((void)0)
#define sparse_sampled(t,f) 1
#define res_candidate(t,f,b) ((b) < 3)
#define dense_floor(d,l,b) 3
static int transient;
static uint32_t vka_tex_first_level;
static vka_img *img_create_(const tex_t *t, const vka_fmt *f, uint32_t b, int res, int *why, uint64_t *need) {
    if (res && !b) { *why = 1; *need = UINT64_MAX; return NULL; }
    if (res && transient) { assert(b == 1); *why = 2; return NULL; }
    vka_img *im = calloc(1, sizeof *im);
    im->base = b;
    return im;
}
""" + create + r"""
int main(void) {
    tex_t t = {0}; vka_fmt f = {0};
    transient = 1;
    vka_img *im = img_create(&t, &f, 0);
    // A dense cap after a temporary refusal must not make every finer level permanent.
    assert(im->base == 3 && !im->dcap && !im->bneed);
    free(im);
    transient = 0;
    im = img_create(&t, &f, 0);
    assert(im->base == 1 && im->bfloor == 1 && im->bneed == UINT64_MAX);
    free(im);
}
""")

    def test_sparse_remap_protects_later_runs(self):
        hle = (DM / "gfx/nvn/hle_nvn.c").read_text(encoding='utf-8')
        walk = hle[hle.index("static int vpt_walk("):hle.index("NVN(nvnCommandBufferDrawElementsIndirect,")]
        run_fixture(r"""
#include <stdint.h>
#include <stddef.h>
#include <assert.h>
#include <pthread.h>
static pthread_mutex_t g_vp_mu=PTHREAD_MUTEX_INITIALIZER;
typedef struct { const uint8_t *phys; uint64_t gen; } vpte;
static uint8_t pages[16384];
static struct vpool { uint8_t *base; uint64_t size; } vp={pages,sizeof pages};
static vpte table[]={{pages,1},{NULL,3},{pages+8192,1},{pages+12288,1}};
static int lookups, probes;
static struct vpool *vpool_at(const void *pool, uint64_t a) {
    lookups++;
    return a-(uintptr_t)vp.base<vp.size ? &vp : NULL;
}
#define vpt_get(v,at) (probes++, &table[(at)>>12])
static int calls;
static void nvn_dirty_protect(const uint8_t *p,uint64_t n) {
    if (!(calls++%2)) assert(p==pages && n==4096);
    else assert(p==pages+8192 && n==8192);
}
static int nvn_dirty_since(const uint8_t *p,uint64_t n,uint64_t stamp){return stamp==0;}
""" + walk + r"""
int main(void){
    uint64_t a=(uintptr_t)pages;
    assert(nvn_sparse_protect_since(&vp,a,sizeof pages,2) && calls==2);
    assert(!nvn_sparse_protect_since(&vp,a,sizeof pages,3) && calls==4);
    nvn_sparse_protect(&vp,a,sizeof pages); assert(calls==6);
    assert(nvn_sparse_since(&vp,a,sizeof pages,2,1));
    assert(!nvn_sparse_since(&vp,a,sizeof pages,3,1));
    assert(nvn_sparse_since(&vp,a,sizeof pages,3,0));
    assert(nvn_sparse_any(&vp,a,sizeof pages) && !nvn_sparse_any(&vp,a+4096,4096));
    assert(nvn_sparse_mapped(&vp,a,4096) && !nvn_sparse_mapped(&vp,a,sizeof pages));
    // Presence needs only the first backed page, even if a physical run continues.
    lookups=probes=0;
    assert(nvn_sparse_any(&vp,a+4095,2));
    assert(lookups==1 && probes==1);
    lookups=probes=0;
    assert(nvn_sparse_any(&vp,a+4096,12288));
    assert(lookups==1 && probes==2);
    assert(!nvn_sparse_any(&vp,a+4096,4096));
    assert(nvn_sparse_any(&vp,a+4096,4097));
    assert(nvn_sparse_any(NULL,a,sizeof pages)); // looked up by address
    assert(!nvn_sparse_any(&vp,a+sizeof pages,1));
    assert(nvn_sparse_since(&vp,a+sizeof pages,1,3,1));
    assert(nvn_sparse_protect_since(&vp,a+sizeof pages,1,3) && calls==6);
    assert(!nvn_sparse_any(&vp,a+1,0));
}
""")

    def test_sparse_upload_retry_without_guest_writes(self):
        code = r"""
#include <assert.h>
#include <stdlib.h>
#include <stdatomic.h>
#include <stdint.h>
#include <string.h>
#include <vulkan/vulkan_core.h>
#define VRED(...) ((void)0)
#include "vka_soft.h"
#define drawn_follow(...) ((void)0)
#define VRED_ONCE(...) ((void)0)
#define VLOGQ(...) ((void)0)
#define VLOG(...) ((void)0)
#define VKA_ENV(k,d) (d)
#define NVN_TEXTURE_TARGET_3D 3
#define NVN_TEXTURE_TARGET_2D_ARRAY 9
typedef struct { int target; } nvn_texdesc;
typedef struct { unsigned bw,bh,bpb; } vka_fmt;
typedef struct {
    uint64_t vgen,stamp,vfail_gen,vfail_stamp;
    unsigned w,h,depth,base,levels,layers,aspect;
    int vbind,vtrack,vretry,gpu_owned,wbf_waiting,dcap,watch,refs;
    uint32_t vmin, bfloor, usage;
    struct { uint64_t layer_size; } L;
    uint64_t va, bneed, swap_fence; void *rs; uint8_t *vmins, trimmed;
    void *mem, *vpool;
    nvn_texdesc d;
    vka_fmt f;
    VkImage img;
} vka_img;
typedef struct { VkBuffer buf; size_t off; uint8_t *ptr; } vka_span;
static vka_img im0={.vgen=1,.stamp=11,.w=1,.h=3,.depth=1,.levels=1,.layers=1,.vtrack=1,.mem=(void*)4096,.f={1,1,1}};
static uint8_t gpu[3]={1,2,3}, scratch[8], source[]={4,5,6};
static int count,fail,fail_at,copies,binds,tiles,g_reup,dead;
static uint64_t gen=1, stamp=11, other;
static uint64_t space;
static int refreshes,queries,visited,protects;
static uint64_t vks_va_free(void) { queries++; return space; }
static int hung;
#define vka_hung() hung
static void img_destroy(void *p) { space+=((vka_img*)p)->va; }
#define nvn_sparse_gen() gen_now()
#define nvn_dirty_now() stamp_now()
// what the log of DM_VK_IND_PEEK=5 names (sparse_look), off here
typedef struct { uint64_t fence, lo, hi; } gw_t;
static gw_t g_gw[1]; static int g_ngw;
static uint64_t vka_done(void) { return 0; }
static uint64_t nvn_sparse_buffer_run(uint64_t a, uint64_t n, uint64_t *phys) { *phys = a; return n; }
int vka_ind_watch(void) { return 0; }
static uint64_t gen_now(void){return gen;}
static uint64_t stamp_now(void){return stamp;}
static int remote;
#define nvn_sparse_protect_since(p,a,n,g) (protects++,!remote && gen_now()>(g))
#define nvn_deswizzle_block_rows(...) 3
#define nvn_deswizzle_bands3d(...) 1
#define nvn_deswizzle_bands(d,lv,rows,n) ((*(rows)=1),(*(n)=1),0)
static int checks,invalidations;
static uint32_t present[2];
#define mock_off(y,v) (im0.layers==2 ? (y)*16+(v)*4 : 0)
#define sub_range(d,L,v,y,o,n) ((*(o)=mock_off(y,v)),(*(n)=3))
static int layer_present(uint64_t a){
    checks++; unsigned i=a-4096;
    return present[i/16] & (1u<<((i%16)/4));
}
#define nvn_sparse_mapped(pool,a,len) layer_present(a)
#define nvn_sparse_since(p,a,n,g,s) (((g)<gen_now() || (s)<stamp_now()) && (a)!=4097)
#define nvn_sparse_any(...) 1
#define nvn_sparse_copy(p,d,a,n) (memcpy(d,source+(((a)-4096)%4),n),0)
#define res_level(...) tiles
#define rs_ntx(...) 1
static int bind_tile(void) { binds++; return fail!=11 && ((fail!=4 && fail!=10) || binds!=1); }
#define vks_tile(...) bind_tile()
#define zero_rows(...) 0
#define is_astc(...) 0
#define astc_zero_blocks(...) ((void)0)
static const uint8_t k_astc_zero[16]={0};
#define nvn_deswizzle_box(...) 1
#define nvn_deswizzle_rows(d,l,y,p,q,r,a,b) (memcpy((q)+(a),(const uint8_t*)((uintptr_t)(p)+mock_off(y,l)+(a)),(b)-(a)),fail==2 && count==fail_at)
#define copy_bound(...) ((void)0)
#define vka_up_point(cb) (fail==3 && count==fail_at ? VK_NULL_HANDLE : (cb))
#define vka_barrier(cb) ((void)0)
static int vka_scratch(size_t n,int align,vka_span *s) {
    s->ptr=scratch+4;
    count++;
    if (fail==9 && count==1) gen++;
    return fail!=1 || count!=fail_at;
}
static void copy(VkCommandBuffer cb,VkBuffer b,VkImage i,VkImageLayout l,uint32_t n,const VkBufferImageCopy *r) {
    assert(n==1 && r->imageOffset.y>=0 && r->imageOffset.y+r->imageExtent.height<=3);
    memcpy(gpu+r->imageOffset.y,scratch+4,r->imageExtent.height); copies++;
}
static struct { PFN_vkCmdCopyBufferToImage vkCmdCopyBufferToImage; } vk={copy};
static int g_nnp=1, notes;
static void null_pend_note(const uint8_t *mem) { notes++; }
"""
        code += section("static _Atomic int g_va_returned;", "static inline void im_unhold_locked(")
        code += section("// Levels and layers of a sparse texture", "static void dirty(int **list")
        code += r"""
#define dm_codec_video_writes() other
#define dm_codec_video_epoch() 0
#define vka_done() 0
#define REUP_UNUSED_MAX 1
typedef int prune_ent;
static int g_nlive=1;
static vka_img im1;
static vka_img *g_live[]={&im0,&im1};
#include "vka_wbfollow.h"
#define img_pool_dead(im) (visited++,dead)
static _Atomic int g_tgen;
static int g_scan_on; static uint64_t g_scan_part[7];
static struct { int n; uint64_t pos; } g_dl; static int g_dl_on;   // DM_VK_DIRTY_LOG stays off here (test_dirty_log.py)
#define nvn_dlog_begin(l) ((void)(l))
#define SCAN_UP(call) call
static void memo_flush(void) { g_tgen++; }
static int g_rebase;
static unsigned common=2;
#define sparse_base(p,m,d,l,v) ((*(v)=im->layers==2 ? common : im->vmin),im->layers==2 ? 0u : im->vmin)
#define dense_floor(d,l,b) (b)
static int trim;
#define sparse_start(d,l,any,vmin) (trim && (vmin)>(any) ? (vmin) : (uint32_t)(any))
#define redirty_ids(i) (invalidations++)
#define vka_rp_cb() VK_NULL_HANDLE
static uint64_t prep_fence=7;
#define vka_rp_prep_fence() prep_fence
#define vka_rp_fence() 9
#define vka_up_on() 0
#define vka_up_begin() VK_NULL_HANDLE
#define vka_up_end() ((void)0)
static int img_rebase(vka_img *im,uint32_t base,VkCommandBuffer cb) {
    assert(im->bneed && space>=im->bneed);
    refreshes++;
    if(fail==20) return 0;
    space-=im->bneed;
    im->base=im->bfloor=base; im->bneed=0;
    return 1;
}
"""
        code += section("static void sparse_redirty(vka_img *im) {", "static int img_rebase(")
        code += section("static int sparse_refresh(", "// ---------- Large images")
        code += r"""
static int redo;
static void prepare(void) {
    VkCommandBuffer cb=(VkCommandBuffer)1;
    if (redo) {
        redo=0;
        int n_up=0;
        vka_img *im=&im0;
        do {
"""
        code += section("        if (im->vtrack) { sparse_refresh(im, cb, 1);", "        if (!im->wt && !im->track &&")
        code += r"""
        } while (0);
    }
"""
        code += section("    static uint64_t seen, vseen, vw_seen", "            if (!im->is_video && im->mem && im->vep != ve)")
        code += section("            if (im->vbind && im->mem)", "            if (!im->track || !im->mem) continue;")
        code += r"""
        }
    }
}
int main(int argc,char **argv) {
    prepare();
    assert(!copies);
    fail=atoi(argv[1]); fail_at=fail==3?1:2;
    if (fail==23) {
        im0.d.target=NVN_TEXTURE_TARGET_2D_ARRAY;
        im0.L.layer_size=16; im0.layers=2; im0.levels=3; im0.vmin=2;
        present[0]=7; present[1]=4;
        upload_sparse(&im0,(VkCommandBuffer)1,1);
        assert(im0.vmins && !im0.vmins[0] && im0.vmins[1]==2 && !invalidations);
        int before=checks;
        stamp++; sparse_refresh(&im0,(VkCommandBuffer)1,1);
        assert(checks==before && !invalidations); // content alone kept the page table
        remote=1; gen++; stamp++;
        sparse_refresh(&im0,(VkCommandBuffer)1,1);
        assert(checks==before && !invalidations); // local write, another texture remapped
        remote=0;
        present[0]=4; present[1]=7;
        gen++; sparse_refresh(&im0,(VkCommandBuffer)1,1);
        assert(im0.vmins[0]==2 && !im0.vmins[1] && im0.vmin==2);
        assert(invalidations==1 && g_tgen==1);
        gen++; sparse_refresh(&im0,(VkCommandBuffer)1,1);
        assert(invalidations==1 && g_tgen==1);
        present[1]=3; // fine pages without the tail do not form a complete chain
        gen++; sparse_refresh(&im0,(VkCommandBuffer)1,1);
        assert(im0.vmins[1]==2 && invalidations==2);
        present[1]=7;
        gen++; sparse_refresh(&im0,(VkCommandBuffer)1,1);
        assert(!im0.vmins[1] && invalidations==3);
        fail=1; fail_at=count+1; stamp++;
        sparse_refresh(&im0,(VkCommandBuffer)1,1);
        assert(im0.vretry && !im0.vmins && invalidations==4 && !notes);
        fail=0; prep_fence=6; sparse_refresh(&im0,(VkCommandBuffer)1,1);
        assert(im0.swap_fence==6); // the retry fills what the failed upload left empty
        im0.swap_fence=0; prep_fence=7;
        assert(!im0.vretry && im0.vmins && !im0.vmins[1] && invalidations==5 && notes==1);
        assert(!im0.swap_fence);
        common=0; present[0]=present[1]=7; before=checks;
        gen++; sparse_refresh(&im0,(VkCommandBuffer)1,1);
        assert(im0.swap_fence==7); // finer levels: the pool slots wait for the parts before this one
        assert(!im0.vmins && checks==before && invalidations==6 && g_tgen==6);
        common=2; im0.base=im0.bfloor=2; im0.bneed=100; im0.levels=1;
        present[1]=4; gen++;
        sparse_refresh(&im0,(VkCommandBuffer)1,1);
        assert(im0.swap_fence==7); // coarser again: the wait for the finer levels still stands
        assert(sparse_need(&im0)==100 && invalidations==7);
        present[0]=6; gen++;
        sparse_refresh(&im0,(VkCommandBuffer)1,1);
        assert(sparse_need(&im0)==100 && invalidations==7); // below the same floor
        present[0]=4; gen++;
        sparse_refresh(&im0,(VkCommandBuffer)1,1);
        assert(!sparse_need(&im0) && invalidations==7);
        // DM_VK_SPARSE_TRIM: pages mapped finer in some layers only leave the image where the views start; a start that moved finer, or the switch off, makes it again
        space=1000; trim=1; gen++; sparse_refresh(&im0,(VkCommandBuffer)1,1); assert(!refreshes && im0.base==2);
        common=1; gen++; sparse_refresh(&im0,(VkCommandBuffer)1,1); assert(refreshes==1 && im0.base==1 && im0.trimmed);
        im0.bneed=100; trim=0; gen++; sparse_refresh(&im0,(VkCommandBuffer)1,1); assert(refreshes==2 && !im0.base && !im0.trimmed);
        free(im0.vmins);
        return 0;
    }
    if (fail>=13) {
        // Already populated at a reduced resolution. Only another image's fence moves.
        im0.base=im0.bfloor=2; im0.bneed=100;
        im0.dcap=fail==14; if(fail==15) im0.vmin=2;
        if(fail==16) im0.usage=VK_IMAGE_USAGE_STORAGE_BIT;
        if(fail==19) im0.bneed=0;
        if(fail==24) { im0.bneed=UINT64_MAX; assert(!sparse_need(&im0)); }
        upload_sparse(&im0,(VkCommandBuffer)1,1);
        assert(copies==1 && !im0.vretry);
        if(fail==21 || fail==22) {
            g_nlive=2; im1=im0; im1.bneed=fail==21 ? 100 : 200;
            upload_sparse(&im1,(VkCommandBuffer)1,1);
            vka_img old={.va=100};
            hung=1; img_retired(&old); assert(!space && !g_va_returned);
            hung=0; img_retired(&old);
            prepare();
            assert(!im0.base && im1.base==2 && refreshes==1 && copies==3 && protects==3);
            visited=queries=0;
            for(int i=0;i<100;i++) prepare();
            assert(!visited && !queries);
            old.va=im1.bneed;
            img_retired(&old);
            prepare();
            assert(!im1.base && refreshes==2 && copies==4);
            return 0;
        }
        if(fail==17) dead=1;
        if(fail==18) im0.gpu_owned=1;
        vka_img old={.va=99};
        img_retired(&old);
        visited=queries=0;
        for(int i=0;i<100;i++) prepare();
        assert(!visited && queries<=1 && !refreshes && copies==1);
        old.va=1;
        img_retired(&old);
        prepare();
        if(fail==13) {
            assert(refreshes==1 && copies==2 && !im0.base);
        } else if(fail==20) {
            assert(refreshes==1 && copies==1 && im0.base==2 && protects==1 && !g_reup);
        } else assert(!refreshes && copies==1);
        visited=queries=0;
        for(int i=0;i<100;i++) prepare();
        assert(!visited && !queries);
        return 0;
    }
    if (fail==4 || fail==10 || fail==11) {
        im0.vtrack=0; im0.vbind=tiles=im0.gpu_owned=1;
        if (fail==4) { gen++; prepare(); }
        else sparse_bind(&im0,(VkCommandBuffer)1,1);
        // The first clear or a GPU write follows immediately. A late bind would miss it.
        int expected=fail==4 ? 4 : 6;
        assert(binds==expected && !copies);
        fail=0;
        for(int i=0;i<100;i++) { other++; prepare(); }
        assert(binds==expected && !copies);
        gen++; prepare();
        assert(binds==expected+2 && !copies);
        return 0;
    }
    if (fail==12) {
        fail=1; fail_at=2; redo=1; gen++;
        prepare();  // WriteTexels, then the ordinary scan in the same submission
        assert(count==2 && copies==1);
        fail=0;
        prepare();
        assert(count==4 && copies==3 && gpu[0]==4 && gpu[1]==2 && gpu[2]==6);
        prepare();
        assert(count==4 && copies==3);
        return 0;
    }
    if (fail==5) {
        fail=1; fail_at=1;
        upload_sparse(&im0,(VkCommandBuffer)1,1); // first upload or a rebase, same clocks
        assert(!copies);
        fail=0;
        prepare();
        assert(copies==1 && !memcmp(gpu,source,3));
        return 0;
    }
    int original=fail;
    if (fail>=6 && fail<=8) fail=1;
    if (fail==2) stamp++; else gen++;
    prepare();
    if (original==9) {
        assert(im0.vgen==2 && gen==3 && copies==2);
        prepare();
        assert(im0.vgen==3 && copies==4);
        return 0;
    }
    assert(copies==1);
    assert(im0.vgen==1 && im0.stamp==11);
    if (original==6) {
        fail_at=count+1;
        prepare();
        int after=count;
        for(int i=0;i<100;i++) prepare();
        assert(count==after && copies==1);
        for(int i=0;i<100;i++) { other++; prepare(); }
        assert(count==after && copies==1);  // unrelated activity
        gen++;
    }
    if (original==7 || original==8) {
        dead=original==7; im0.gpu_owned=original==8;
        fail=0;
        prepare();
        assert(copies==1);
        return 0;
    }
    fail=0;
    prepare();
    assert(im0.vgen==gen && im0.stamp==stamp);
    assert(copies==3 && gpu[0]==4 && gpu[1]==2 && gpu[2]==6);
    prepare();
    assert(copies==3);
}
"""
        run_fixture(code, args=tuple((str(i),) for i in range(1, 25)))


    def test_soft_copy_restores_only_missing_levels_from_storage(self):
        code = r"""
#include <assert.h>
#include <pthread.h>
#include <stdlib.h>
#include <vulkan/vulkan_core.h>
typedef struct {
    VkImage img;
    unsigned base, levels, layers, w, h, aspect, soft, gw_seen;
} vka_img;
typedef int tex_t;
static pthread_mutex_t g_tmu = PTHREAD_MUTEX_INITIALIZER;
static unsigned base, phase, whole, fail;
#define vka_rp_cb() ((VkCommandBuffer)1)
#define vka_rp_is_open() 0
#define vka_rp_end() abort()
#define nvn_pool_use(on) ((void)0)
static void soft_harden(vka_img *im, VkCommandBuffer cb, const char *why) { whole++; }

static void vka_img_barrier(VkCommandBuffer cb, VkImage img, unsigned aspect, int src, int dst) {
    assert(!phase && img == (VkImage)2 && src == VK_IMAGE_LAYOUT_UNDEFINED && dst == VK_IMAGE_LAYOUT_GENERAL);
    phase++;
}
static int upload_fill(vka_img *n, const tex_t *t, VkCommandBuffer cb) {
    assert(phase == 1 && n->levels == base && n->gw_seen == 5);
    n->gw_seen++;
    phase++;
    return !fail;
}
static void vka_barrier(VkCommandBuffer cb) { assert(phase == 2 || phase == 4); phase++; }
static void copy(VkCommandBuffer cb, VkImage src, int a, VkImage dst, int b, unsigned count, const VkImageCopy *r) {
    assert(phase == 3 && cb == vka_rp_cb() && src == (VkImage)1 && dst == (VkImage)2);
    assert(a == VK_IMAGE_LAYOUT_GENERAL && b == a && count == 10 - base);
    for (unsigned i = 0; i < count; i++) {
        assert(r[i].srcSubresource.mipLevel == i && r[i].dstSubresource.mipLevel == i + base);
        assert(r[i].srcSubresource.layerCount == 3 && r[i].dstSubresource.layerCount == 3);
        assert(r[i].extent.width == 512u >> (i + base));
        assert(r[i].extent.height == (i + base == 9 ? 1 : 256u >> (i + base)));
        assert(r[i].extent.depth == 1);
    }
    phase++;
}
static struct { __typeof__(copy) *vkCmdCopyImage; } vk = {copy};
""" + section("static int soft_restore(", "static int soft_harden(") + section(
            "void vka_tex_soft_copy(", "// The storage of a texture about") + r"""
int main(void) {
    for (base = 1; base <= 3; base++) {
        vka_img old = {(VkImage)1, base, 10-base, 3, 512 >> base, 256 >> base, 1, 1, 5};
        vka_img full = {(VkImage)2, 0, 10, 3, 512, 256, 1};
        for (int dst = -1; dst < 5; dst++) {
            whole = 0;
            vka_tex_soft_copy(&old, dst, vka_rp_cb());
            assert(whole == (dst < (int)base));
            vka_tex_soft_copy(&full, dst, vka_rp_cb());
            assert(whole == (dst < (int)base));
        }
        phase = 0;
        fail = 1;
        assert(!soft_restore(&old, &full, NULL, vka_rp_cb()));
        assert(phase == 2 && old.gw_seen == 5 && full.levels == 10);
        phase = fail = 0;
        assert(soft_restore(&old, &full, NULL, vka_rp_cb()));
        assert(phase == 5 && old.gw_seen == 6 && full.levels == 10);
    }
}
"""
        run_fixture(code)

    def test_region_writes_after_gpu_copy(self):
        # Pause replay between prepare and queue submission. A CPU read can cross
        # either edge, and a finalizer can drop the last reference before prepare.
        code = r"""
#include <assert.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdlib.h>
#include <vulkan/vulkan_core.h>
#include "nvn_obj.h"
typedef struct { int bpb, bw, bh, kind; } vka_fmt;
typedef struct {
    nvn_texdesc d;
    vka_fmt f;
    uint64_t serial, gpu_last, last_fence;
    uint8_t *mem;
    VkImage img;
    struct { int z; } m;
    int refs, inited, gpu_owned, samples, aspect, usage, half, par, nkids, vpool, block_source, block_writer;
    int track, mode, wt, is_video, base;
    uint32_t w, h, depth, layers, levels;
} vka_img;
typedef struct { vka_img *im; } smap_ent;
typedef struct { VkBuffer buf; void *ptr; VkDeviceSize off; } vka_span;
enum { ST_TRACK=1, ST_FILL=2 };
static pthread_mutex_t g_tmu = PTHREAD_MUTEX_INITIALIZER;
static smap_ent entry;
static int barriers, copies, dead, fail, errors, redo, last_drop, g_reup;
static _Atomic uint64_t g_up_bytes;
static uint64_t queued=3, prep=5, use=7;
static unsigned char staging[256];
static VkBufferImageCopy seen[32];
#define VLOGQ(...) ((void)0)
#define VLOG(...) ((void)0)
#define VRED_ONCE(...) errors++
#define vka_picture_trace(w) 0
#define map_get(s) (&entry)
#define cpuw_take(...) abort()
#define img_pool_dead(im) dead
#define redo_add_locked(im) (redo+=!(im)->gpu_owned)
#define vka_img_slices(im,l) ((im)->d.target==NVN_TEXTURE_TARGET_3D ? (im)->depth>>(l) : (im)->layers)
static uint64_t vka_fence_queued(void) { return queued; }
#define vka_rp_prep_fence() prep
#define vka_fence_use() use
#define vka_barrier(cb) barriers++
#define block_changed(im) ((void)0)
#define vka_atlas_on() 0
#define atlas_event(...) ((void)0)
#define vka_img_replaced(t, own, level, layer, r) NULL   // no other image over the same storage
#define img_used(im) ((im)->last_fence=use)
#define unref_locked(im) do { assert((im)->refs>0); if(!--(im)->refs) last_drop=(im)->last_fence; } while(0)
static int vka_scratch(size_t n,int align,vka_span *s) {
    assert(n<=sizeof staging && align==16);
    s->off=16; s->ptr=staging; s->buf=(VkBuffer)1;
    return !fail;
}
static void copy(VkCommandBuffer c,VkBuffer src,VkImage dst,VkImageLayout lo,uint32_t n,const VkBufferImageCopy *r) {
    assert(n==1 && r->bufferOffset==16 && lo==VK_IMAGE_LAYOUT_GENERAL);
    seen[copies++]=*r;
}
static struct { __typeof__(copy) *vkCmdCopyBufferToImage; } vk={copy};
"""
        begin = TEX.index("typedef struct {", TEX.index("void mtl_tex_cpu_written("))
        code += TEX[begin:TEX.index("// ---------- Descriptor tables", begin)]
        code += "static void drain(void) { int n_up=0; VkCommandBuffer cb=NULL;\n"
        begin = TEX.index("    g_nredo = 0;", TEX.index("void vka_tex_prepare("))
        code += TEX[TEX.index("\n", begin):TEX.index("    // GPU writes whose submission is done", begin)]
        code += r"""
}
static void readback(vka_img *im, uint64_t at, int changed) {
    // The last slice and right edge intersect both snapshots. Destination rows have padding.
    NVNcopyRegion r={2,1,0,3,2,2};
    uint32_t out[22]={0};
    reg_read_end(at,im,1,4,2,&r,(uint8_t*)out,20,44);
    for(int i=0;i<22;i++){
        int j=i%11, x=j%5, y=j/5;
        int expect=changed && y<2 && x<2 ? (i>=11 && !x && !y ? 99 : 1) : 0;
        assert(out[i]==expect);
    }
}
int main(void) {
    uint8_t mem[1024];
    vka_img im={.serial=42,.inited=1,.mem=mem,.refs=1,.gpu_owned=1,.samples=1,.aspect=VK_IMAGE_ASPECT_COLOR_BIT,
                .usage=VK_IMAGE_USAGE_TRANSFER_DST_BIT,.w=16,.h=8,.layers=8,.levels=2,.f={4,1,1},
                .d={.target=NVN_TEXTURE_TARGET_2D_ARRAY,.format=NVN_FORMAT_RGBA8}};
    tex_t t={.serial=42,.d=im.d,.mem=mem};
    entry.im=&im;
    NVNcopyRegion region={1,0,1,3,3,3}, overlap={2,1,3,1,1,1}, other={2,1,4,1,1,1};
    uint32_t src[60], value=99;
    for(int i=0;i<60;i++)src[i]=1;
    #define write_one() mtl_tex_write_region(&t,1,2,&overlap,(uint8_t*)&value,4,4)
    #define reject(field,bad) do { __typeof__(im.field) old=im.field; im.field=bad; write_one(); im.field=old; assert(!g_nreg_writes); } while(0)
    t.d.flags=NVN_TEXTURE_FLAGS_LINEAR; write_one(); t.d.flags=0; assert(!g_nreg_writes);
    reject(samples,4); reject(half,1); reject(par,1); reject(nkids,1); reject(vpool,1); reject(block_writer,1);
    reject(usage,0); reject(f.bw,4); reject(f.bpb,8); reject(serial,43); reject(m.z,1); reject(levels,1); reject(layers,5);
    mtl_tex_write_region(&t,1,2,&region,(uint8_t*)src,20,80);
    write_one();
    mtl_tex_write_region(&t,1,2,&other,(uint8_t*)&value,4,4);
    memset(src,0,sizeof src);
    assert(im.refs==4 && g_nreg_writes==3);
    readback(&im,reg_read_begin(),1);
    uint64_t crossing=reg_read_begin();
    drain();
    assert(im.refs==1 && im.gpu_last==5 && copies==3 && barriers==2 && g_up_bytes==116);
    assert(seen[0].imageSubresource.layerCount==3 && seen[0].imageSubresource.baseArrayLayer==3 && seen[0].imageExtent.depth==1);
    readback(&im,reg_read_begin(),1);  // recorded, not yet visible on the queue
    queued=5;
    drain();
    assert(copies==3 && g_reg_sent==3 && g_reg_readers==1);
    readback(&im,reg_read_begin(),0);  // a newer GPU value must win
    readback(&im,crossing,1);
    assert(!g_reg_sent && !g_reg_readers && !g_nreg_writes);
    prep=0; use=8;
    im.d.target=t.d.target=NVN_TEXTURE_TARGET_3D; im.layers=1; im.depth=16;
    mtl_tex_write_region(&t,1,0,&region,(uint8_t*)src,20,80);
    drain();
    assert(copies==4 && seen[3].imageSubresource.layerCount==1 && seen[3].imageSubresource.baseArrayLayer==0);
    assert(seen[3].imageExtent.depth==3 && seen[3].imageOffset.z==1 && im.gpu_last==8);
    queued=8;
    drain();
    im.gpu_owned=0;
    mtl_tex_write_region(&t,1,0,&region,(uint8_t*)src,20,80);
    assert(redo==1 && !g_nreg_writes);  // CPU volume keeps whole-storage refresh
    im.d.target=t.d.target=NVN_TEXTURE_TARGET_2D_ARRAY; im.layers=8;
    write_one();
    im.gpu_owned=1;
    drain();  // an old storage write does not overwrite a later GPU producer
    write_one(); dead=1; drain(); dead=0;
    write_one(); fail=1; drain(); fail=0;
    assert(copies==4 && errors==1 && redo==1 && im.refs==1 && !g_nreg_writes);
    use=10;
    write_one(); im.refs--; entry.im=NULL;
    drain();
    assert(copies==5 && last_drop==10 && g_reg_sent==1);
    queued=10; drain();
    assert(!g_nreg_writes && !g_reg_sent && !g_reg_readers);
    free(g_reg_writes);
}
"""
        run_fixture(code, DM / "gfx/nvn/nvn_tex.c")

    def test_linear_texture_writes(self):
        hle = (DM / "gfx/nvn/hle_nvn.c").read_text(encoding='utf-8')
        code = r"""
#include "nvn_obj.h"
#include "../tex/nvn_deswizzle.h"
#include <assert.h>
#include <stdlib.h>
#define __ANDROID__ 1
#define NVN(name,ret,...) static ret h_##name(__VA_ARGS__)
#define CTX(t) ((const tex_t *)(t))
#define P(name) h_##name
#define EXPECT(label,want,got) assert((want) == (got))
#define LOG(...) ((void)0)
#define ONCE_LOG(...) ((void)0)
#define die(...) abort()
static uint8_t *dirty;
static size_t prepared_bytes, src_row;
static int uploads, prepares;
static void dm_guest_write_prepare(void *p, size_t n) { dirty=p; prepared_bytes=n; prepares++; }
#define mtl_tex_cpu_written(...) abort()
#define mtl_tex_write_region(t,l,b,r,s,row,img) (src_row=(row),uploads++)
"""
        code += hle[hle.index("// CPU texture write (NVN WriteTexels)"):hle.index("// GPU copies into a texture the host uploads")]
        code += r"""
// Linear writes use the pool pitch independently of the caller's row pitch. Compare the entire
// backing store so writes into row padding, neighboring texels or either guard are visible.
int main(void) {
    const struct { int flags, stride, pitch; } cases[] = {
        {NVN_TEXTURE_FLAGS_LINEAR, 96, 96}, {NVN_TEXTURE_FLAGS_LINEAR, 0, 64},
        {NVN_TEXTURE_FLAGS_LINEAR_RENDER_TARGET, 256, 256}, {NVN_TEXTURE_FLAGS_LINEAR_RENDER_TARGET, 0, 128},
    };
    uint8_t mem[2048], want[sizeof mem], src[5 * 36];
    for (size_t i = 0; i < sizeof src; i++) src[i] = (uint8_t)(i + 1);
    const NVNcopyRegion full = {0, 0, 0, 9, 5, 1}, part = {2, 1, 0, 3, 3, 1};
    const NVNcopyRegion invalid[] = {{-1, 0, 0, 1, 1, 1}, {8, 0, 0, 2, 1, 1}, {0, 4, 0, 1, 2, 1}, {0, 0, 1, 1, 1, 1}};
    for (unsigned i = 0; i < sizeof cases / sizeof cases[0]; i++) {
        pool_t pool = {.mem = mem, .size = sizeof mem, .flags = NVN_MEMORY_POOL_FLAGS_CPU_CACHED | NVN_MEMORY_POOL_FLAGS_GPU_CACHED};
        NVNtexture texture = {0};
        tex_t *t = (tex_t *)&texture;
        t->pool = &pool; t->off = 256; t->mem = mem + t->off;
        t->d = (nvn_texdesc){.target = NVN_TEXTURE_TARGET_2D, .format = NVN_FORMAT_RGBA8, .flags = cases[i].flags,
                             .width = 9, .height = 5, .depth = 1, .levels = 1, .stride = cases[i].stride};
        nvn_tex_layout(&t->d, &t->L);
        int pitch = cases[i].pitch;
        EXPECT("linear storage pitch", 5 * pitch, t->L.size);
        memset(mem, 0xcd, sizeof mem); memcpy(want, mem, sizeof mem);
        for (int y = 0; y < 5; y++) memcpy(want + t->off + y * pitch, src + y * 36, 36);
        P(nvnTextureWriteTexels)(&texture, NULL, &full, src);
        assert(dirty == t->mem && prepared_bytes == 4*pitch+36 && uploads == 1 && src_row == 36);
        EXPECT("linear full write preserves padding", 0, memcmp(mem, want, sizeof mem));

        memcpy(mem, want, sizeof mem);
        for (int y = 0; y < 3; y++) memcpy(want + t->off + (y + 1) * pitch + 8, src + y * 20, 12);
        P(nvnTextureWriteTexelsStrided)(&texture, NULL, &part, src, 20, 0);
        assert(dirty == t->mem + pitch + 8 && prepared_bytes == 2*pitch+12 && uploads == 2 && src_row == 20);
        EXPECT("linear strided subrectangle preserves neighbors", 0, memcmp(mem, want, sizeof mem));

        memset(mem, 0xcd, sizeof mem); memcpy(want, mem, sizeof mem);
        for (unsigned k = 0; k < sizeof invalid / sizeof invalid[0]; k++)
            P(nvnTextureWriteTexels)(&texture, NULL, &invalid[k], src);
        EXPECT("linear invalid regions leave storage intact", 0, memcmp(mem, want, sizeof mem));
        P(nvnTextureWriteTexelsStrided)(&texture, NULL, &part, src, 8, 0);
        P(nvnTextureWriteTexelsStrided)(&texture, NULL, &part, src, -1, 0);
        pool.size = t->off + 4*pitch+35;
        P(nvnTextureWriteTexels)(&texture, NULL, &full, src);
        pool.size = sizeof mem;
        // A virtual address may be inaccessible. Use an observable stand-in for the reserved range.
        pool.flags = NVN_MEMORY_POOL_FLAGS_VIRTUAL | NVN_MEMORY_POOL_FLAGS_CPU_NO_ACCESS | NVN_MEMORY_POOL_FLAGS_GPU_CACHED;
        P(nvnTextureWriteTexels)(&texture, NULL, &full, src);
        EXPECT("linear virtual pool gets no CPU stores", 0, memcmp(mem, want, sizeof mem));
        assert(uploads == 2 && prepares == 2);
        uploads = prepares = 0;
    }
}
"""
        run_fixture(code, DM / "gfx/nvn/nvn_tex.c", DM / "gfx/tex/nvn_deswizzle.c")

    def test_linear_read_after_writeback(self):
        code = r"""
#include "nvn_obj.h"
#include <assert.h>
#include <stdlib.h>
#include <stdatomic.h>
#include <pthread.h>
#include "vka_wbfollow.h"
typedef struct {
    nvn_texdesc d;
    uint64_t serial, wb_fence, gpu_last, pgen;
    const uint8_t *mem;
    const pool_t *pool;
    struct { int bpb; } f;
    uint32_t w, h, levels, layers, depth;
    int wb_pending, inited, gpu_owned, is_video, half, par, nkids;
} vka_img;
static uint32_t d_levels_of(const tex_t *t) { return t->d.levels ? (uint32_t)t->d.levels : 1; }
static vka_img image;
static int pool_pin, dead, enabled = 1, kind = 1, reads;
static uint64_t completed;
static pthread_mutex_t g_tmu = PTHREAD_MUTEX_INITIALIZER;
#define VKA_ENV(k,d) (strcmp(k,"DM_VK_WB_FOLLOW") ? (d) : enabled)
#define vka_done() completed
#define img_wb_kind(v) kind
#define img_pool_dead(v) dead
static void nvn_pool_use(int on) { assert(on != pool_pin); pool_pin = on; }
#define vka_ok() 1
#define vka_tex_acquire(k) (&image)
#define vka_tex_drop(p) assert(!pool_pin)
#define rt_gpu(...) (assert(!pool_pin), ++reads, 1)
#define reg_read_begin() 0
#define reg_read_end(...) ((void)0)
#define pool_sparse(p) (assert(pool_pin), 0)
#define nvn_sparse_copy(...) assert(0)
#define rt_sparse(...) 0
#define nvn_deswizzle(...) -1
#define LOG_ON(k) 0
#define VLOG(...) ((void)0)
""" + section("static int rt_pin_linear(", "// Read a sparse block-linear rectangle") + section(
            "// (hle_nvn.c read_texels:", "\n#endif") + r"""
static void check(const tex_t *t, int storage) {
    uint8_t buf[40];
    memset(buf, 0xaa, sizeof(buf));
    int before = reads;
    NVNcopyRegion r = {.xoffset=2, .yoffset=1, .width=3, .height=2, .depth=1};
    mtl_read_texels(t, 0, 0, &r, buf, 20, 40);
    assert(!pool_pin && reads == before + !storage);
    for (int i=0; i<40; ++i)
        assert(buf[i] == (storage && i%20 < 12 ? t->mem[72 + i/20*64 + i%20] : 0xaa));
}
int main(void) {
    uint8_t data[320];
    for (unsigned i=0; i<sizeof(data); i++) data[i]=(uint8_t)i;
    pool_t pool = {.size=sizeof(data)};
    tex_t t = {.d={.target=NVN_TEXTURE_TARGET_2D, .flags=NVN_TEXTURE_FLAGS_LINEAR,
                   .format=NVN_FORMAT_RGBA8, .width=9, .height=5}, .mem=data, .pool=&pool, .serial=123};
    t.L.size=t.L.layer_size=sizeof(data);
    image=(vka_img){.d=t.d, .mem=t.mem, .serial=t.serial, .pool=&pool, .inited=1, .gpu_owned=1,
                    .w=9, .h=5, .levels=1, .layers=1, .depth=1, .f={4}, .pgen=3, .gpu_last=5, .wb_fence=5};
    image.d.stride=64;
    completed=4; check(&t,0);
    completed=5; check(&t,1);
    completed=6; t.d.flags=NVN_TEXTURE_FLAGS_LINEAR_RENDER_TARGET; t.d.stride=64; check(&t,1);
#define REJECT(field, value) do { __typeof__(field) save=(field); (field)=(value); check(&t,0); (field)=save; } while(0)
    REJECT(enabled,0); REJECT(dead,1); REJECT(kind,0);
    REJECT(image.wb_pending,1); REJECT(image.gpu_last,6);
    image.gpu_last=image.wb_fence=0; check(&t,0);
    image.gpu_last=image.wb_fence=5;
    REJECT(image.serial,124); REJECT(image.mem,data+1); REJECT(image.pool,NULL); REJECT(image.pgen,0);
    REJECT(image.d.stride,40); REJECT(image.d.format,0); REJECT(image.w,10); REJECT(image.layers,2);
    REJECT(image.is_video,1); REJECT(image.half,1); REJECT(image.nkids,1); REJECT(image.par,1);
    REJECT(pool.flags,NVN_MEMORY_POOL_FLAGS_VIRTUAL); REJECT(pool.flags,NVN_MEMORY_POOL_FLAGS_CPU_NO_ACCESS);
    REJECT(pool.size,319); REJECT(t.off,-1); REJECT(t.off,321); REJECT(t.d.flags,0);
    check(&t,1);
}
"""
        run_fixture(code, DM / "gfx/nvn/nvn_tex.c")

    def test_sparse_read_texels_region(self):
        code = r"""
#include "nvn_obj.h"
#include "../tex/nvn_deswizzle.h"
#include <assert.h>
#include <stdlib.h>
#include <stdatomic.h>
#define VKA_ENV(k,d) (d)
#define LOG_ON(k) 0
#define VLOG(...) ((void)0)
typedef struct { int gpu_owned; } vka_img;
static uint32_t d_levels_of(const tex_t *t) { return t->d.levels ? (uint32_t)t->d.levels : 1; }
#define vka_ok() 0
#define vka_tex_acquire(k) NULL
#define vka_tex_drop(p) ((void)0)
#define rt_gpu(...) 0
#define rt_pin_linear(...) (assert(0), 0)
#define nvn_pool_use(x) assert(0)
#define reg_read_begin() (assert(0), 0)
#define reg_read_end(...) assert(0)
#define pool_sparse(p) 1

static uint8_t *data;
static uint64_t size, gathered, allocated;
static const uint64_t address = 0x100000000ull;
static uint64_t nvn_sparse_copy(const void *pool, void *dst, uint64_t a, uint64_t n) {
    assert(a >= address && n <= size && a-address <= size-n);
    gathered += n;
    if (data) memcpy(dst, data + (a-address), n);
    else { assert(a - address >= size/68*67); memset(dst, 0x49, n); }
    return 0;
}
static void *tracked(size_t n) { allocated += n; return n > (16<<20) ? NULL : malloc(n); }
#define malloc tracked
""" + section("// Read a sparse block-linear rectangle", "\n#endif") + r"""
#undef malloc
static void run(nvn_texdesc d, unsigned level, unsigned layer, NVNcopyRegion r) {
    tex_t t = {.d=d, .pool=(pool_t *)1, .mem=(uint8_t *)(uintptr_t)address};
    nvn_tex_layout(&d, &t.L);
    size = t.L.size;
    assert(size && size < (16<<20));
    data = malloc(size);
    for (size_t i=0; i<size; i++) data[i] = (i/4096)%3 == 1 ? 0 : (i*13 + (i>>7) + (i>>14)) & 255;
    int bw, bh, bpb=nvn_fmt_bpb(d.format,&bw,&bh), depth=d.target==NVN_TEXTURE_TARGET_3D;
    size_t w=(r.width+bw-1)/bw*bpb, h=(r.height+bh-1)/bh, row=w+9, img=row*h+13;
    size_t pitch=((d.width>>level)+bw-1)/bw*bpb, rows=((d.height>>level)+bh-1)/bh;
    uint8_t *lin=malloc(pitch*rows*(depth ? d.depth>>level : 1));
    size_t bytes=img*r.depth+32;
    uint8_t *ref=malloc(bytes), *out=malloc(bytes);
    memset(ref,0xdc,bytes); memset(out,0xdc,bytes);
    for (int z=0; z<r.depth; z++) {
        int slice=z+r.zoffset;
        const uint8_t *p;
        if (d.flags & (NVN_TEXTURE_FLAGS_LINEAR | NVN_TEXTURE_FLAGS_LINEAR_RENDER_TARGET)) {
            pitch=d.stride ? d.stride : 256; p=data+(layer+slice)*t.L.layer_size;
        } else {
            assert(!nvn_deswizzle(&d,level,depth ? 0 : layer+slice,data,lin,pitch));
            p=lin+(depth ? slice*pitch*rows : 0);
        }
        for (size_t y=0; y<h; y++)
            memcpy(ref+16+z*img+y*row,p+(y+r.yoffset/bh)*pitch+r.xoffset/bw*bpb,w);
    }
    gathered=allocated=0;
    mtl_read_texels(&t,level,layer,&r,out+16,row,img);
    assert(!memcmp(ref,out,bytes));
    assert(gathered && gathered < size && !allocated);
    free(ref); free(out); free(lin); free(data); data=NULL;
}
int main(void) {
    for (nvn_gob_switch2=0; nvn_gob_switch2<2; nvn_gob_switch2++) {
        run((nvn_texdesc){4,0x26,0x20,1,257,171,5,4},1,1,(NVNcopyRegion){13,5,1,109,76,2});
        run((nvn_texdesc){4,0x8e,0x20,1,1040,544,3,4},0,1,(NVNcopyRegion){24,40,0,1016,504,2});
        run((nvn_texdesc){2,0x26,0x20,1,113,75,13,3},1,0,(NVNcopyRegion){3,7,1,53,30,5});
        run((nvn_texdesc){1,0x19,0,1,47,57,1,1},0,0,(NVNcopyRegion){3,6,0,44,5,1});
        run((nvn_texdesc){1,0x26,NVN_TEXTURE_FLAGS_LINEAR,1,47,57,1,1,256},0,0,(NVNcopyRegion){2,4,0,23,10,1});
        run((nvn_texdesc){1,0x26,NVN_TEXTURE_FLAGS_LINEAR_RENDER_TARGET,1,47,57,1,1,0},0,0,(NVNcopyRegion){2,4,0,23,10,1});
    }
    tex_t t = {.d={4,0x50,0x20,1,8192,8192,68,12}, .pool=(pool_t *)1, .mem=(uint8_t *)(uintptr_t)address};
    nvn_tex_layout(&t.d,&t.L);
    size=t.L.size; assert(size > (1ull<<32));
    gathered=allocated=0;
    uint8_t out[16]={0};
    mtl_read_texels(&t,0,67,&(NVNcopyRegion){0,0,0,4,4,1},out,16,16);
    assert(!allocated && gathered <= 512);
    for (int i=0; i<16; i++) assert(out[i]==0x49);
    return 0;
}
"""
        run_fixture(code, DM / "gfx/nvn/nvn_tex.c", DM / "gfx/tex/nvn_deswizzle.c")

    def test_timestamp_clear_order(self):
        src = (DM / "gfx/vk_android/vka_exec.c").read_text(encoding='utf-8')
        def block(first, end):
            start = src.index(first)
            return src[start:src.index(end, start)]

        run_fixture(r"""
#include <assert.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#define vka_tbuf_wrote(a,n) ((void)0)
#define vka_late_gpu(a,n) ((void)0)
#define grid_copy(...) abort()
static struct { int ub_join, ub_shadows; } V;
static pthread_mutex_t g_tmu = PTHREAD_MUTEX_INITIALIZER;
enum { NVN_COUNTER_TYPE_TIMESTAMP = 3, NVN_COUNTER_TYPE_TIMESTAMP_TOP = 4 };
#define DM_GENERIC_HOST 1
#define DM_GAME_RENDER_COND 2
#define RCG_SAT 65535
#define vka_addr(a,n,b,c,d) 1
void vka_rc_transfer(uint64_t, uint64_t);
int vka_counter_source(uint64_t);
#define VRED_ONCE(...) abort()
#define vka_done() 0
static int raw;
#define gml_may_write(...) raw
static int locks;
static int counted_lock(pthread_mutex_t *mu) { locks++; return pthread_mutex_lock(mu); }
#define pthread_mutex_lock counted_lock
""" + section("enum { GW_COPY", "// Each draw writes its own log")
    + section("uint64_t vka_tex_counter_mark(", '#endif')
    + block("typedef struct { int kind; uint32_t mode, v, type;", "static uint64_t g_frame,")
    + block("enum { RCK_TS", "static int g_rcl")
    + block("typedef struct { uint64_t addr; unsigned mask, next;", "static void post_run(") + r"""
int main(void) {
    uint32_t mem[12], expected[12];
    uint64_t a = (uintptr_t)(mem + 2), rec[2] = {0, UINT64_C(0x1020304050607080)};
    pop ops[3]; g_post = ops; g_npost = 3; g_n_sub = 1; g_rc_rec = 1;
    // Keep page history for a future predicate even before the first timestamp.
    vka_rc_transfer(a, 4);
    assert(locks == 0 && rc_touched(a));
    ops[0] = (pop){.addr = a, .q1 = rc_reserve(a)};
    ops[1] = (pop){.addr = a + 64, .q1 = rc_reserve(a + 64)};
    locks = 0;
    vka_rc_transfer(a - 4, 4);
    vka_rc_transfer(a + 80, 4);
    assert(locks == 0);
    vka_rc_transfer(a - 4, 8);
    vka_rc_transfer(a + 76, 8);
    assert(g_rc_slots[ops[0].q1 - 1].mask == 15 && g_rc_slots[ops[1].q1 - 1].mask == 0xf000);
    rc_store(ops, NULL);
    rc_store(ops + 1, NULL);
    ops[0].q1 = rc_reserve(a);
    locks = 0;
    vka_rc_transfer(a + 64, 4);
    assert(locks == 0);
    rc_store(ops, NULL);
    for (int start = 0; start < 12; start++) for (int stop = start + 1; stop <= 12; stop++) {
        g_ngw = 0;
        memset(mem, 0xa5, sizeof mem);
        memcpy(expected, mem, sizeof mem);
        memcpy(expected + 2, rec, 16);
        vka_tex_gw_fill(a, 8, 19);   // the timestamp supersedes this fill
        ops[0] = (pop){2, 0, 0, NVN_COUNTER_TYPE_TIMESTAMP, a, 0, rc_reserve(a)};
        ops[1] = (pop){2, 0, 1, NVN_COUNTER_TYPE_TIMESTAMP_TOP, a, 0, rc_reserve(a)};
        ops[2] = (pop){1, 0, 0, 0, a};
        rc_note(a, RCK_TS, 0, 0, 0);
        uint64_t dst = (uintptr_t)(mem + start), size = 4 * (stop - start);
        for (uint32_t x = 4; x <= 5; x++) {
            vka_tex_gw_fill(dst, size, x);
            for (int k = start; k < stop; k++) expected[k] = x;
        }
        assert(ops[0].q1 != ops[1].q1 && ops[2].q1 == 0);
        for (int i = 0; i < 2; i++) {
            uint64_t v = 0;
            if (i) memcpy(&v, mem + 6, 8);
            assert(vka_tex_counter_read(a + 16 * i, i ? 0 : rcm_find(a)->since, 0, &v));
            assert(!memcmp(&v, expected + 2 + 4 * i, 8));
        }
        for (int j = 0; j < 12; j++) assert(mem[j] == 0xa5a5a5a5u);
        for (int j = start; j < stop; j++) mem[j] = 5;
        rc_store(&ops[0], rec); rc_store(&ops[1], rec);
        assert(!memcmp(mem, expected, sizeof mem));
    }
    g_ngw = 0;
    uint64_t v = 0;
    vka_tex_gw_fill(a, 8, 23);
    assert(!vka_tex_counter_read(a, 0, 0, NULL));
    vka_tex_gw_opaque(a, 4);
    assert(!vka_tex_counter_read(a, 0, 0, &v));
    vka_tex_gw_fill(a, 4, 7);
    assert(vka_tex_counter_read(a, 0, 0, &v) && v == ((uint64_t)23 << 32 | 7));
    for (int j = 0; j < g_ngw; j++) g_gw[j].fence = 10;
    assert(vka_tex_counter_read(a, 0, 10, NULL));
    v = 12;
    assert(vka_tex_counter_read(a, 0, 10, &v) && v == 12);
    raw = 1;
    assert(!vka_tex_counter_read(a, 0, 9, &v));
    // Delay completion across a copy, growth and a later report at the same address.
    pop held[129];
    for (int i = 0; i < 129; i++) {
        ops[0].q1 = rc_reserve(a);
        held[i] = ops[0];
    }
    g_n_sub++;
    vka_rc_transfer(a, 8);
    ops[0].q1 = rc_reserve(a);
    memset(mem + 2, 0x35, 8);
    for (int i = 128; i >= 0; i--) rc_store(&held[i], rec);
    assert(mem[2] == 0x35353535 && mem[3] == 0x35353535);
    rc_store(ops, rec);
    assert(!memcmp(mem + 2, rec, 16));
    assert(g_rc_used == 130);
    assert(!g_rc_live && rc_touched(a) && !rc_touched(a + 0x8000));
    ops[0].q1 = rc_reserve(a);
    rc_store(ops, NULL);
    assert(!g_rc_live);
    g_ngw = raw = 0;
    vka_tex_gw_fill(a, 8, 5);
    rc_note(a, RCK_OQ, 17, 1, 0);
    assert(rcm_find(a)->q0 == 17);
    assert(vka_tex_counter_read(a, rcm_find(a)->since, 0, NULL));
    vka_tex_gw_fill(a, 4, 7);
    assert(!vka_tex_counter_read(a, rcm_find(a)->since, 0, NULL));
    g_ngw = 0;
    uint64_t src = UINT64_C(0x1122334455667788);
    ops[0].q1 = rc_reserve(a);
    rc_note(a, RCK_TS, 0, 0, 0);
    gw_add(GW_COPY, a + 1, 3, (uintptr_t)&src, 0, NULL);
    v = 0;
    assert(vka_tex_counter_read(a, rcm_find(a)->since, 0, &v) && v == 0x66778800);
    memcpy((char *)mem + 9, &src, 3);
    rc_store(ops, rec);
    assert(mem[2] == 0x66778800 && !mem[3]);
    vka_tex_gw_opaque((uintptr_t)&src, 1);
    assert(!vka_tex_counter_read(a, 0, 0, &v));
    vka_tex_gw_update(a, 8, &src);
    assert(vka_tex_counter_read(a, 0, 0, &v) && v == src);
    free(g_gw[g_ngw - 1].data);
    free(g_rc_slots); free(g_rcm); free(g_gw);
}
""")

    def run_counter_fixture(self, main):
        obj = (DM / "gfx/nvn/nvn_obj.h").read_text(encoding='utf-8')
        src = (DM / "gfx/vk_android/vka_exec.c").read_text(encoding='utf-8')
        draw = (DM / "gfx/vk_android/vka_draw.c").read_text(encoding='utf-8')

        def block(first, end):
            start = src.index(first)
            return src[start:src.index(end, start)]

        run_fixture(r"""
#include <assert.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdlib.h>
#include <string.h>
#include <vulkan/vulkan_core.h>
#include "vka_gml.h"
#include "vka_rcgpu.h"
#define DM_GENERIC_HOST 1
#define DM_GAME_RENDER_COND 2
static int gpu;
#define VKA_ENV(k,d) (!strcmp(k, "DM_VK_RC_GPU") ? gpu : (d))
#define vka_auto_rc_gpu(...) 1
#define VRED_ONCE(...) ((void)0)
#define vka_shader_lib_differs() 0
#define vka_static(...) 0
#define vka_scratch(n,align,s) (*(s) = (vka_span){.ptr=scratch}, allow_scratch)
#define vka_addr(a,n,b,c,d) ((n) == 1 ? ++source_reads : 1)
#define vka_tbuf_wrote(a,n) ((void)0)
#define vka_late_gpu(a,n) ((void)0)
#define grid_copy(...) abort()
#define vka_done() done
#define vka_tf_enabled() 0
#define vka_draw_run_break() ((void)0)
static const uint8_t *g_xret[17];
static int g_nxret;
static int allow_scratch, source_reads;
static uint8_t scratch[VKA_GML_BITMAP_BYTES];
typedef struct { VkBuffer buf; VkDeviceSize off; uint8_t *ptr; } vka_span;
static pthread_mutex_t g_tmu = PTHREAD_MUTEX_INITIALIZER;
static struct { int sb_align, ub_join, ub_shadows, driver_id; } V;
static struct { int rc_cat, rc_gpu, rc_slot, rc_inv; } S;
static struct { int buf; } G;
static uint64_t done, g_oq_head;
enum { OQ_N = 64 };
void vka_rc_transfer(uint64_t, uint64_t);
int vka_counter_source(uint64_t);
""" + section("enum { GW_COPY", "// Each draw writes its own log")
    + section("typedef struct {\n    const uint8_t *table;", "static int img_by_mem(")
    + section("static int gml_may_write(", '#include "vka_mip_back.inc"')
    + block("typedef struct { int kind; uint32_t mode, v, type;", "static uint64_t g_frame,")
    + block("enum { RCK_TS", "static int g_rcl")
    + block("static uint64_t g_rcg_lo,", "static int rcg_init(")
    + block("typedef struct { uint64_t addr; unsigned mask, next;", "static void post_run(")
    + block("static int rc_known(", "// DM_VK_RC_LOG=<lines>")
    + obj[obj.index("typedef struct { uint32_t op, size; } op_hdr;"):obj.index("// Payload (immediately follows op_hdr)")]
    + next(line.split("//")[0] for line in obj.splitlines() if "} p_render_cond;" in line)
    + block("static int memu_allowed(", "// One walk from record p;")
    + block("static void rc_side(", "// OP_RENDER_COND on two counter records")
    + block("static int rc_cond(", "static void rc_draw_count(")
    + draw[draw.index("static int gmem_log("):draw.index("// Placeholders for unbound images")] + main)

    def test_completed_counter_results_control_the_next_block(self):
        src = (DM / "gfx/vk_android/vka_exec.c").read_text(encoding='utf-8')
        at = src.index("\n", src.index("            if (q) g_slot_nq[")) + 1
        self.run_counter_fixture(r"""
#include "nvn.h"
static int g_tfc_on, enable_tf, enable_stats, g_cb = 1, measured;
#undef VKA_ENV
#define VKA_ENV(k,d) (!strcmp(k, "DM_VK_RC_MEASURED") ? measured : (d))
#undef vka_tf_enabled
#define vka_tf_enabled() enable_tf
#define ps_mark(t,ad) (enable_stats && (t) == NVN_COUNTER_TYPE_INPUT_VERTICES)
#define ps_value(t) 0
#define VRED(...) ((void)0)
#define post(...) ((void)0)
""" + "".join(src[src.index(k):src.index("\n", src.index(k)) + 1] for k in ("static int tfc_type(", "typedef struct { uint64_t q0, q1; uint32_t lost, fresh; } oq_seg;")) + r"""
static void report(uint64_t t, uint64_t ad) {
    int counted = t == NVN_COUNTER_TYPE_SAMPLES_PASSED;
    oq_seg sg = {.fresh=1};
""" + src[at:src.index("            if (atomic_load_explicit(&g_synclog,", at)] + r"""
}
int main(void) {
    uint64_t pair[4] = {0};
    p_render_cond rc = {.addr=(uintptr_t)pair, .mode=1};
    measured = enable_tf = enable_stats = gpu = G.buf = 1;
    g_rc_rec = 1;
    int types[] = {NVN_COUNTER_TYPE_INPUT_VERTICES, NVN_COUNTER_TYPE_TRANSFORM_FEEDBACK_PRIMITIVES_WRITTEN,
                   NVN_COUNTER_TYPE_PRIMITIVES_GENERATED};
    for (int i=0; i<3; i++) {
        unsigned sub = ++g_n_sub;
        report(types[i], rc.addr);
        assert(!rc_cond(&rc, NULL) && S.rc_cat == RCG_UNKNOWN);
        g_rc_subf[sub].sub = sub; g_rc_subf[sub].fence = ++done + 1; g_n_sub++;
        assert(!rc_cond(&rc, NULL) && S.rc_cat == RCG_UNKNOWN);
        pair[0] = pair[2] = i + 1; done++;
        assert(rc_cond(&rc, NULL) && S.rc_cat == RCG_CPU_SKIP);
        pair[2]++;
        assert(!rc_cond(&rc, NULL) && S.rc_cat == RCG_CPU_DRAW);
        enable_tf = enable_stats = 0;
        report(types[i], rc.addr);
        g_n_sub++;
        pair[0] = pair[2] = 0;
        assert(!rc_cond(&rc, NULL) && S.rc_cat == RCG_UNKNOWN);
        enable_tf = enable_stats = 1;
        // Without the switch a measured report stays a constant: its blocks are drawn
        measured = 0; report(types[i], rc.addr); g_n_sub++; done += 9;
        assert(!rc_cond(&rc, NULL) && S.rc_cat == RCG_UNKNOWN);
        measured = 1;
    }
    free(g_rcm);
}
""")

    def test_depth_resolve_preserves_gpu_render_conditions(self):
        self.run_counter_fixture(r"""
int main(void) {
    uint64_t pair[4] = {0};
    p_render_cond rc = {.addr=(uintptr_t)pair, .mode=1};
    // Simulate a copied, pending query and an in-flight timestamp with known zero count.
    g_n_sub = g_rc_rec = 1;
    rc_note(rc.addr, RCK_OQ, 3, 1, 0);
    rc_note(rc.addr + 16, RCK_TS, 0, 0, 0);
    gpu = G.buf = 1;
    g_rcg_copied = g_oq_head = 4;
    op_hdr ops[] = {{OP_DRAW, 8}, {OP_BARRIER, 8}, {OP_RENDER_COND, 8}};
    assert(!rc_cond(&rc, (const uint8_t *)ops) && S.rc_cat == RCG_GPU && S.rc_slot == 3);
    S.rc_gpu = 0;
    ops[1].op = OP_RESOLVE_DEPTH;
    assert(!memu_allowed(ops[1].op));
    assert(!rc_cond(&rc, (const uint8_t *)ops) && S.rc_cat == RCG_GPU && S.rc_gpu);
    assert(S.rc_slot == 3 && !S.rc_inv);
    op_hdr sub[] = {{OP_RESOLVE_DEPTH, 8}, {OP_END, 8}};
    struct { op_hdr call; const op_hdr *addr; op_hdr next; } list =
        {{OP_CALL, 16}, sub, {OP_RENDER_COND, 8}};
    rc.mode = 0;
    assert(!rc_cond(&rc, (const uint8_t *)&list) && S.rc_cat == RCG_GPU && S.rc_inv);
    unsigned reject[] = {OP_CLEAR_DS, OP_DISPATCH, OP_COPY_B2B, OP_SET_RT};
    for (int i = 0; i < 4; i++) {
        S.rc_gpu = 0;
        ops[1].op = reject[i];
        assert(!rc_cond(&rc, (const uint8_t *)ops) && S.rc_cat == RCG_UNKNOWN && !S.rc_gpu);
    }
    free(g_rcm);
}
""")

    def test_unlogged_store_defers_counter_decisions_until_completion(self):
        self.run_counter_fixture(r"""
int main(void) {
    uint64_t mem[516] = {0}, src = 7, a = (uintptr_t)mem;
    uint64_t *other = mem + 512; other[2] = 7;
    p_render_cond rc = {.addr=a, .mode=0};
    VkDescriptorBufferInfo bi;
    g_n_sub = g_rc_rec = 1;
    rc_note(a, RCK_TS, 0, 0, 0);
    gw_add(GW_COPY, a, 8, (uintptr_t)&src, 0, NULL);
    uint64_t table[3][4] = {{0}, {(uintptr_t)&src, (uintptr_t)&src + 8}, {a, a + sizeof mem}};
    assert(rc_cond(&rc, NULL) && source_reads == 8);
    allow_scratch = 1;
    assert(gmem_log(&bi, (uint8_t *)table, 2) && !g_gml_pending && g_gml_none == 1);
    source_reads = 0;
    assert(!rc_cond(&rc, NULL) && S.rc_cat == RCG_UNKNOWN && !source_reads);
    vka_tex_gw_fill(a, 8, 7);
    assert(!rc_cond(&rc, NULL) && S.rc_cat == RCG_UNKNOWN);
    g_rc_subf[1].sub = 1; g_rc_subf[1].fence = 9;
    g_n_sub++; done = 8;
    assert(!rc_cond(&rc, NULL) && S.rc_cat == RCG_UNKNOWN);
    // A new report without transfers bypasses the ordinary page filter.
    rc.addr = (uintptr_t)other;
    assert(!rc_touched(rc.addr) && !rc_touched(rc.addr + 23));
    rc_note(rc.addr, RCK_TS, 0, 0, 0);
    assert(!rc_cond(&rc, NULL) && S.rc_cat == RCG_UNKNOWN);
    done = 9;
    assert(rc_cond(&rc, NULL) && S.rc_cat == RCG_CPU_SKIP);
    gw_add(GW_COPY, rc.addr, 8, (uintptr_t)&src, 0, NULL);
    assert(!rc_cond(&rc, NULL) && S.rc_cat == RCG_CPU_DRAW && source_reads == 8);
    // When even scratch fails, the descriptor writer can still bind a sink or null log.
    allow_scratch = 0;
    assert(!gmem_log(&bi, (uint8_t *)table, 2));
    assert(!rc_cond(&rc, NULL) && S.rc_cat == RCG_UNKNOWN && source_reads == 8);
    // The next condition may arrive after the recorder has reused the fence slot.
    g_rc_subf[2].sub = 66; g_rc_subf[2].fence = 74;
    g_n_sub = 67; done = 73; g_ngw = 0;
    assert(rc_cond(&rc, NULL) && S.rc_cat == RCG_CPU_SKIP);
    free(g_rcm); free(g_gw);
}
""")

    def test_integer_clear_uses_the_actual_attachment_type(self):
        src = (DM / "gfx/vk_android/vka_exec.c").read_text(encoding='utf-8')
        convert = src[src.index("static void clear_integer_view("):src.index("static const float *clear_floats(")]
        run_fixture(r"""
#include <assert.h>
#include <string.h>
#include <vulkan/vulkan_core.h>
#include "vka_fmtlist.h"
typedef struct { VkFormat vk; int kind; } vka_fmt;
typedef struct { vka_fmt f; vkfl fl; } vka_img;
""" + convert + r"""
static void pair(VkFormat u, VkFormat s, uint32_t max) {
    for (int sign = 0; sign <= 1; sign++) {
        vka_img im = { .f = sign ? (vka_fmt){s, 2} : (vka_fmt){u, 1} };
        vka_fmt f = sign ? (vka_fmt){u, 1} : (vka_fmt){s, 2};
        VkClearColorValue pos = {.uint32 = {max, max/2+1, 0, max/2}};
        VkClearColorValue neg = {.uint32 = {UINT32_MAX, 0u-(max/2+1), 0, max/2}};
        VkClearColorValue v = sign ? pos : neg;
        VkFormat wanted = f.vk;
        im.fl.any = 1;
        clear_integer_view(&im, &f, &v);
        assert(f.vk == wanted && !memcmp(&v, sign ? &pos : &neg, sizeof v));
        im.fl = (vkfl){.x = {wanted}, .nx = 1};
        clear_integer_view(&im, &f, &v);
        assert(f.vk == wanted && !memcmp(&v, sign ? &pos : &neg, sizeof v));
        im.fl = (vkfl){0};
        clear_integer_view(&im, &f, &v);
        assert(f.vk == im.f.vk && f.kind == im.f.kind && !memcmp(&v, sign ? &neg : &pos, sizeof v));
    }
}
int main(void) {
#define CHECK_PAIR(name, max) pair(VK_FORMAT_##name##_UINT, VK_FORMAT_##name##_SINT, max)
    CHECK_PAIR(R8, 255); CHECK_PAIR(R8G8, 255); CHECK_PAIR(R8G8B8A8, 255);
    CHECK_PAIR(R16, 65535); CHECK_PAIR(R16G16, 65535); CHECK_PAIR(R16G16B16A16, 65535);
    CHECK_PAIR(R32, UINT32_MAX); CHECK_PAIR(R32G32, UINT32_MAX);
    CHECK_PAIR(R32G32B32, UINT32_MAX); CHECK_PAIR(R32G32B32A32, UINT32_MAX);
    vka_img im = { .f = {VK_FORMAT_R8G8_SINT, 2} };
    vka_fmt other[] = {{VK_FORMAT_R16_UINT, 1}, {VK_FORMAT_R8G8_UNORM, 0}, im.f};
    for (int i = 0; i < 3; i++) {
        vka_fmt f = other[i];
        VkClearColorValue v = {.uint32 = {255}};
        clear_integer_view(&im, &f, &v);
        assert(f.vk == other[i].vk && v.uint32[0] == 255);
    }
    return 0;
}
""")

    def test_android_command_dispatch_preserves_slot_wrappers(self):
        hle = (DM / 'gfx/nvn/hle_nvn.c').read_text(encoding='utf-8')
        first = hle.index('static void *nvn_lookup(')
        lookup = hle[first:hle.index('\n}', first) + 2]
        run_fixture(r'''
#include <assert.h>
#include <stdatomic.h>
#include <stdint.h>
#include <string.h>
#define __ANDROID__ 1
#define NVN_NFUNC 2
#define LOG(...) ((void)0)
#define LOGQ(...) ((void)0)
static int count;
static int nvn_counting(void) { return count; }
static void nvn_init_slots(void) {}
static void nvn_unimpl_entry(void) {}
static void nvn_big_entry(void) {}
static void nvn_prof_entry(void) {}
static void nvn_nop(void) {}
static void record(void) {}
static const char *nvn_names[] = {"nvnDeviceInitialize", "nvnCommandBufferSetLineWidth"};
static struct { void *fn; } nvn_slot[NVN_NFUNC];
static int slots[4];
static void *nvn_thunk[] = {slots, slots+1}, *nvn_thunk_fast[] = {slots+2, slots+3};
''' + lookup + r'''
int main(void) {
    void *entries[] = {nvn_unimpl_entry, nvn_big_entry, nvn_prof_entry, nvn_nop, record};
    for (count = 0; count <= 1; count++) {
        assert(!nvn_lookup("missing"));
        for (unsigned i = 0; i < NVN_NFUNC; i++) {
            for (unsigned j = 0; j < sizeof entries / sizeof *entries; j++) {
                nvn_slot[i].fn = entries[j];
                void *expected = count ? nvn_thunk[i] :
                    (i == 1 && entries[j] == record ? entries[j] : nvn_thunk_fast[i]);
                assert(nvn_lookup(nvn_names[i]) == expected);
            }
        }
    }
    return 0;
}
''')

    def test_android_control_memory_refills_and_guards(self):
        src = (DM / "gfx/nvn/hle_nvn.c").read_text(encoding='utf-8')

        def part(start, end):
            i = src.index(start)
            return src[i:src.index(end, i)]

        run_fixture(r"""
#include <assert.h>
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <stdatomic.h>
#define __ANDROID__ 1
#include "nvn_obj.h"
#define CB(c) ((cmd_t *)(c))
#define NVN(name, ret, ...) static ret h_##name(__VA_ARGS__)
#define NVN_NOPROTO NVN
#define LOG(...) ((void)0)
#define LOGQ(...) ((void)0)
static _Alignas(8) uint8_t host[128], guest[64], fresh[128], ctl[48], more[272];
static int prepared, commands, controls, lent;
static _Atomic int g_control_records;
static size_t grant;
static void *writes[8];
static size_t sizes[8];
static void dm_guest_write_prepare(void *p, size_t n) {
    assert(prepared < 8);
    for (size_t i = 0; i < n; ++i) assert(((uint8_t *)p)[i] == 0xee);
    writes[prepared] = p;
    sizes[prepared++] = n;
}
static size_t hostseg_size(cmd_t *o, int p, size_t n) { assert(n == 32); return sizeof host; }
static uint8_t *hostseg_take(cmd_t *o, size_t n) { assert(n == sizeof host); lent++; return host; }
uint64_t dm_nvn_frame_count(void) { return 0; }
""" + "#define HOSTSEG_SMALL (4u << 10)\n" + part("#define OP_RESERVE 16", "// Host-supplied segment")
        + part("NVN(nvnCommandBufferAddControlMemory,", "NVN(nvnCommandBufferCopyCommands,")
        + part("NVN(nvnCommandBufferGetCommandMemoryUsed,", "// nvnProgramSetShadersExt") + r"""
static void refill(NVNcommandBuffer *c, NVNcommandBufferMemoryEvent event, size_t n, void *data) {
    assert(data == &prepared);
    if (event == NVN_COMMAND_BUFFER_MEMORY_EVENT_OUT_OF_COMMAND_MEMORY) {
        assert(n == 32);
        commands++;
        cmd_new_segment(CB(c), fresh, sizeof fresh);
    } else {
        assert(event == NVN_COMMAND_BUFFER_MEMORY_EVENT_OUT_OF_CONTROL_MEMORY && n == 256);
        controls++;
        if (grant) h_nvnCommandBufferAddControlMemory(c, more, grant);
    }
}
static void check_usage(NVNcommandBuffer *c, size_t used, size_t size) {
    assert(h_nvnCommandBufferGetControlMemorySize(c) == size);
    assert(h_nvnCommandBufferGetControlMemoryUsed(c) == used);
    assert(h_nvnCommandBufferGetControlMemoryFree(c) == size - used);
}
int main(void) {
    NVNcommandBuffer obj, *c = &obj;
    uint32_t values[] = {0, 1, 0x100, 0x102, 255, UINT32_MAX};
    pool_t pool = {.mem = guest};
    assert(h_nvnCommandBufferInitialize(c, NULL));
    h_nvnCommandBufferSetMemoryCallback(c, refill);
    h_nvnCommandBufferSetMemoryCallbackData(c, &prepared);
    h_nvnCommandBufferBeginRecording(c);
    h_nvnCommandBufferSetShaderScratchMemory(c, NULL, 0, 8);
    h_nvnCommandBufferSetComputeWorkloadPriority(c, 1);
    check_usage(c, 0, 0);
    assert(!controls && !prepared);
    g_control_records = 1;
    g_cs.on = 1;
    cs_op(OP_CLEAR_COLOR_UI, 32);
    cs_op(OP_COUNT_, 64);
    assert(g_cs.op_b[OP_CLEAR_COLOR_UI] == 32 && g_cs.op_n[OP_CLEAR_COLOR_UI] == 1);
    grant = 256;
    for (int i = 0; i < 6; i++) for (int j = 0; j < 6; j++) {
        int ce = !!(uint8_t)values[i], te = !!(uint8_t)values[j];
        memset(guest, 0xaa, sizeof guest);
        memset(host, 0xaa, sizeof host);
        memset(fresh, 0xaa, sizeof fresh);
        memset(ctl, 0xee, sizeof ctl);
        memset(more, 0xee, sizeof more);
        prepared = commands = controls = lent = 0;
        assert(h_nvnCommandBufferInitialize(c, NULL));
        h_nvnCommandBufferSetMemoryCallback(c, refill);
        h_nvnCommandBufferSetMemoryCallbackData(c, &prepared);
        h_nvnCommandBufferSetControlMemoryCallbackEnabled(c, !te);
        h_nvnCommandBufferSetCommandMemoryCallbackEnabled(c, !ce);
        h_nvnCommandBufferSetControlMemoryCallbackEnabled(c, values[j]);
        h_nvnCommandBufferSetCommandMemoryCallbackEnabled(c, values[i]);
        cmd_new_segment(CB(c), guest, 32);
        h_nvnCommandBufferAddControlMemory(c, ctl, 32);
        h_nvnCommandBufferBeginRecording(c);
        uint8_t *first = cmd_alloc(CB(c), 16);
        assert(first == guest && !prepared);
        put_hdr(first, OP_PATCH_SIZE, 16);
        h_nvnCommandBufferSetShaderScratchMemory(c, (NVNmemoryPool *)&pool, 41, 0x100000013ULL);
        assert(prepared == 1 && writes[0] == ctl && sizes[0] == 16);
        assert(ctl[0] == 17 && ctl[1] == 0xee && ctl[2] == 0xee && ctl[3] == 0xee);
        uint8_t *dest;
        uint32_t word;
        memcpy(&word, ctl + 4, 4);
        memcpy(&dest, ctl + 8, 8);
        assert(word == 19 && dest == guest + 41 && !controls);
        check_usage(c, 16, 32);
        assert(h_nvnCommandBufferGetCommandMemoryUsed(c) == 16);
        uint8_t *second = cmd_alloc(CB(c), 16);
        put_hdr(second, OP_PATCH_SIZE, 16);
        assert(second == (ce ? fresh : host) && commands == ce && lent == !ce && !controls);
        op_hdr jump;
        memcpy(&jump, guest + 16, 8);
        memcpy(&dest, guest + 24, 8);
        assert(jump.op == OP_JUMP && jump.size == 16 && dest == second && guest[32] == 0xaa);
        h_nvnCommandBufferSetComputeWorkloadPriority(c, 0xfedc0123);
        assert(controls == te && commands == ce && ctl[32] == 0xee);
        if (te) {
            assert(prepared == 3 && writes[1] == ctl + 16 && sizes[1] == 16);
            assert(ctl[16] == 4 && ctl[23] == 0xee);
            memcpy(&dest, ctl + 24, 8);
            assert(dest == more);
        } else assert(prepared == 2 && more[0] == 0xee);
        uint8_t *p = te ? more : ctl + 16;
        assert(writes[prepared - 1] == p && sizes[prepared - 1] == 8);
        memcpy(&word, p + 4, 4);
        assert(p[0] == 107 && p[1] == 0xee && p[3] == 0xee && word == 0xfedc0123);
        h_nvnCommandBufferSetComputeWorkloadPriority(c, 9);
        check_usage(c, te ? 16 : 32, te ? 256 : 32);
        if (!te) {
            h_nvnCommandBufferSetComputeWorkloadPriority(c, 4);
            assert(prepared == 3 && !controls && ctl[32] == 0xee);
        }
        assert(h_nvnCommandBufferEndRecording(c) == (NVNcommandHandle)guest);
        assert(second[16] == OP_END && second[24] == 0xaa);
        h_nvnCommandBufferBeginRecording(c);
        check_usage(c, te ? 16 : 32, te ? 256 : 32);
        h_nvnCommandBufferAddControlMemory(c, ctl, 32);
        assert(more[16] == 0xee);
        check_usage(c, 0, 32);
    }
    for (grant = 0; grant <= 32; grant++) {
        assert(h_nvnCommandBufferInitialize(c, NULL));
        prepared = controls = 0;
        memset(more, 0xee, sizeof more);
        h_nvnCommandBufferSetMemoryCallback(c, refill);
        h_nvnCommandBufferSetMemoryCallbackData(c, &prepared);
        h_nvnCommandBufferBeginRecording(c);
        h_nvnCommandBufferSetShaderScratchMemory(c, NULL, 123, 0);
        assert(controls == 1 && prepared == (grant == 32));
        check_usage(c, grant == 32 ? 16 : 0, grant);
        if (grant == 32) {
            assert(more[0] == 17);
            for (int k = 4; k < 16; k++) assert(!more[k]);
        }
        for (int k = prepared * 16; k < sizeof more; k++) assert(more[k] == 0xee);
    }
    return 0;
}
""")


    def test_android_integer_clear_record_size_and_values(self):
        src = (DM / "gfx/nvn/hle_nvn.c").read_text(encoding='utf-8')
        record = src[src.index("static void clear_integer("):src.index("NVN(nvnCommandBufferClearColori,")]
        run_fixture(r"""
#include <assert.h>
#include <stdatomic.h>
#include "nvn_obj.h"
#define __ANDROID__ 1
static _Atomic int g_integer_clears;
static p_clear_color_exact cmd;
static size_t used;
static uint32_t recorded;
static void *rec(NVNcommandBuffer *c, uint32_t op, size_t size) {
    assert(size <= sizeof cmd);
    recorded = op;
    used = size + sizeof(op_hdr);
    memset(&cmd, 0xa5, sizeof cmd);
    return &cmd;
}
""" + record + r"""
static void check(int enabled, int sign, const void *values) {
    g_integer_clears = enabled;
    clear_integer(NULL, 3, values, 5, sign);
    assert(cmd.base.index == 3 && cmd.base.mask == 5 && used == 32);
    assert(recorded == (enabled ? (sign ? OP_CLEAR_COLOR_I : OP_CLEAR_COLOR_UI) : OP_CLEAR_COLOR));
    if (enabled) assert(!memcmp(cmd.base.rgba, values, 16));
    for (int i = 0; i < 4; i++) {
        float f = sign ? (float)((const int *)values)[i] : (float)((const uint32_t *)values)[i];
        if (!enabled) assert(cmd.base.rgba[i] == f);
        assert(cmd.words[i] == 0xa5a5a5a5);
    }
}
int main(void) {
    const uint32_t exact[] = {0, 16777215, 16777218, 0xff000000};
    const int negative[] = {INT32_MIN, -16777216, -1, 0};
    for (int on = 0; on <= 1; on++) {
        check(on, 0, exact);
        check(on, 1, negative);
        for (int i = 0; i < 4; i++) {
            uint32_t u[4] = {0};
            int s[4] = {0};
            u[i] = i % 2 ? UINT32_MAX : 16777217;
            s[i] = i % 2 ? INT32_MAX : -16777217;
            check(on, 0, u);
            check(on, 1, s);
        }
    }
    return 0;
}
""")

    def storage_pointer(self, main):
        vk = DM / "gfx/vk_android"
        draw = (vk / "vka_draw.c").read_text(encoding='utf-8')
        code = r"""
#include <assert.h>
#include <pthread.h>
#include <stdatomic.h>
#include "vka_bind.h"
#include "vka_ub_defer.h"
typedef uint64_t VkBuffer, VkDeviceSize;
typedef struct { VkDeviceSize srcOffset, dstOffset, size; } VkBufferCopy;
typedef struct { VkBuffer buf; uint8_t *ptr; VkDeviceSize off; } vka_span;
static pthread_mutex_t g_tmu = PTHREAD_MUTEX_INITIALIZER;
static struct { int ub_join, ub_shadows; } V;
static ub_queue UB;
static ub_memo ub_shadows;
static struct { int valid; uint64_t seq; } ub_shadow;
static struct { int on; } R = {1};
static uint64_t completed, raw, physical, split;
static const uint64_t alias = 0x810ffc;
static int runs;
#define VKA_ENV(k,v) (v)
#define VRED_ONCE(...) assert(0)
#define vka_done() completed
#define vka_rp_prep_fence() 9
#define vka_tbuf_wrote(a,n) ((void)0)
#define vka_late_gpu(a,n) ((void)0)
#define grid_copy(...) assert(0)
#define vka_addr(a,n,...) ((a) != alias)
#define dm_guest_unmapped(...) 0
#define plat_mem_read(...) 1
#define vka_rw_pre(...) ((void)0)
#define vka_rw_point(...) ((void)0)
#define vka_barrier(...) ((void)0)
#define vka_update_inline(...) 0
void inst_reset_on_ub(void) {}
void prefix_update_drop(uint64_t a, uint64_t n, uint64_t off, const char *why) { assert(0); }
void prefix_transfer_note(VkBuffer b, VkDeviceSize o, VkDeviceSize n, const char *why) { assert(0); }
static int g_cb, copies;
static uint8_t scratch[8];
static int vka_scratch(uint64_t n, int align, vka_span *s) {
    assert(n <= sizeof scratch);
    *s = (vka_span){1, scratch, 0};
    return 1;
}
static void record(int cb, VkBuffer from, VkBuffer to, int count, const VkBufferCopy *c) {
    assert(from == 1 && to == 2 && count == 1 && c->dstOffset == physical);
    copies++;  // recorded, not executed
}
static struct { typeof(record) *vkCmdCopyBuffer; } vk = {record};
static uint64_t vka_addr_run(uint64_t a, uint64_t n, VkBuffer *b, VkDeviceSize *o) {
    *b = 2; *o = a; return n;
}
static uint64_t dm_guest_read_mapped(void *dst, uintptr_t a, size_t n) { memcpy(dst, (void *)a, n); return 0; }
static uint64_t vka_buffer_run(uint64_t a, uint64_t n, VkBuffer *b, VkDeviceSize *o, uint64_t *p) {
    runs++;
    *p = a == alias ? physical : a == alias + 4 ? split : a;
    return a == alias && split ? 4 : n;
}
static int gml_may_write(uint64_t a, uint64_t n, uint64_t done) { return a <= raw && raw < a + n; }
"""
        code += section("enum { GW_COPY", "// Each draw writes its own log")
        code += section("static uint64_t gw_base(", "// The storage [mem,")
        code += section("static const gw_t *gw_source(", "// Overlay pending writes")
        code += draw[draw.index("static void ub_apply("):draw.index("// Clears waiting for the pass")]
        code += draw[draw.index("static int cpu_read("):draw.index("int vka_cpu_read(")]
        code += r"""
static uint64_t resolve(int stage, uint64_t addr) {
    vka_bstate s = {0};
    s.ubo[stage][0] = (vka_range){addr - 8, 16};
    dmsh_vk_entry e = {.bind_count = 1};
    dmsh_vk_bind b = {.kind = DMSH_VK_KIND_SBUF_UBO, .off = 8, .desc = 7, .flags = DMSH_VK_BF_RW};
    vka_res r;
    assert(vka_walk(&s, stage, &e, &b, 0, 1, rd_cb, NULL, &r, 1, NULL, NULL, 0) == 1);
    assert(r.what == VKA_R_BUF);
    return r.addr;
}
int main(void) {
""" + main + r"""
    free(UB.e[0].data);
    for (int i = 0; i < g_ngw; i++) free(g_gw[i].data);
    free(g_gw);
}
"""
        run_fixture(code, vk / "vka_bind.c")

    def test_storage_pointer_after_inline_update(self):
        self.storage_pointer(r"""
    unsigned old = 0, target = 0, word;
    uint64_t row = (uintptr_t)&old, next = (uintptr_t)&target, copy = 0;
    physical = (uintptr_t)&row;
    assert(resolve(5, physical) == row);
    assert(vka_rp_ub_defer(physical, 8, &next));
    assert(resolve(0, physical) == next);
    ub_flush();
    assert(copies == 1 && !UB.n && !memcmp(scratch, &next, 8));
    uint64_t addr = resolve(5, physical);
    assert(addr == row || addr == next);
    *(unsigned *)(uintptr_t)addr = 42;
    assert(!old && target == 42 && row == (uintptr_t)&old);
    assert(resolve(0, physical) == next && resolve(5, alias) == next);
    int before = runs;
    assert(rd_cb(NULL, physical, &word, 4) && word == (uint32_t)row && runs == before);

    gw_add(GW_COPY, (uintptr_t)&copy, 8, physical, 0, NULL);
    vka_tex_gw_fill(physical, 4, 123);
    assert(resolve(5, (uintptr_t)&copy) == next);
    assert(resolve(5, physical) == ((next & ~UINT64_C(0xffffffff)) | 123));
    uint32_t hi = 0xabcd;
    split = (uintptr_t)&hi;
    assert(resolve(0, alias) == ((uint64_t)hi << 32 | 123));
    for (int i = 0; i < g_ngw; i++) g_gw[i].fence = 4;
    completed = 4;
    assert(resolve(5, physical) == row);
""")

    def test_storage_pointer_skips_the_log_when_nothing_known_is_pending(self):
        # The early answer may only be wrong towards looking: every address under a known write must look, whatever its size, place and age.
        self.storage_pointer(r"""
    static uint8_t mem[2 << 20];
    uint64_t base = (uintptr_t)mem, seed = 1;
    physical = base;
    for (int round = 0; round < 400; round++) {
        uint64_t lo[24], hi[24];
        g_gwk = (struct gwk){0};
        int n = round % 24 + 1;
        for (int i = 0; i < n; i++) {
            seed = seed * 6364136223846793005ull + 1442695040888963407ull;
            uint64_t size = 1 + (seed >> 40) % (round % 3 ? 700 : 600 << 10);
            lo[i] = base + (seed >> 20) % (sizeof mem - size); hi[i] = lo[i] + size;
            gwk_note(lo[i], hi[i]);
        }
        for (int i = 0; i < n; i++) assert(gwk_over(lo[i] - 7, 8) && gwk_over(hi[i] - 1, 8) && gwk_over((lo[i] + hi[i]) / 2, 8));
    }
    g_gwk = (struct gwk){0};
    gwk_note(base, base + 8); gwk_note(base + 4096, base + (1 << 20));
    assert(gwk_over(base, 8) && !gwk_over(base + 256, 8) && !gwk_over(base + 4088, 8) && gwk_over(base + (1 << 20) - 8, 8) && !gwk_over(base + (1 << 20), 8));
""")

    def test_storage_pointer_in_writable_arena(self):
        self.storage_pointer(r"""
    uint64_t table[] = {0, 0x1111222233334444, 0}, next = 0x5555666677778888;
    physical = (uintptr_t)&table[1];
    vka_tex_gw_opaque((uintptr_t)table, sizeof table);
    assert(resolve(5, physical) == table[1]);
    assert(vka_rp_ub_defer(physical, 4, &next));
    assert(resolve(0, physical) == 0x1111222277778888);  // preserve the open pass's CPU overlay
    ub_flush();
    assert(copies == 1 && resolve(0, physical) == table[1]);  // never mix one known word with an unknown one
    vka_tex_gw_update(physical, 8, &next);
    raw = physical + 7;
    assert(resolve(5, physical) == table[1]);  // pending raw shader store
    raw = 0;
    assert(resolve(5, physical) == next);  // a complete update supersedes the earlier opaque range
""")

    def test_compute_handle_table_follows_gpu_writes(self):
        code = r"""
#include <assert.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <vulkan/vulkan_core.h>
static pthread_mutex_t g_tmu = PTHREAD_MUTEX_INITIALIZER;
static struct { int ub_join, ub_shadows; } V;
static uint64_t recording = 1, completed, finish_on_read;
static int placed;
static int gml_may_write(uint64_t a, uint64_t n, uint64_t done) { return 0; }
#define vka_done() completed
#define vka_rp_prep_fence() recording
#define vka_addr_run(a,n,b,o) (placed ? (n) : 0)
#define vka_buffer_run(a,n,b,o,p) (*(p) = (a), vka_addr_run(a,n,b,o))
#define vka_rp_fence() recording
#define vka_tbuf_wrote(a,n) ((void)0)
#define vka_late_gpu(a,n) ((void)0)
#define grid_copy(src,dst,n,backed) assert(0)  // Diagnostics are off in this fixture.
#define vka_addr(...) 0
#define dm_guest_unmapped(...) 0
static uint64_t dm_guest_read_mapped(void *dst, uintptr_t addr, size_t n) {
    if (placed) { memset(dst, 0, n); return 1; }  // kernel rejects the placed page
    memcpy(dst, (void *)addr, n);
    if (finish_on_read) { completed = finish_on_read; finish_on_read = 0; }
    return 0;
}
"""
        code += section("enum { GW_COPY", "static int mip_moves")
        code += section("static uint64_t gw_base(", "// The storage [mem,")
        code += section("static const gw_t *gw_source(", "const char *vka_tex_index_read(")
        code += r"""
int main(void) {
    uint32_t cpu[] = {11, 12, 13, 14}, words[4], src = 51, id = 21;
    uintptr_t a = (uintptr_t)cpu;
    placed = 1;
    gw_add(GW_UPDATE, a, 4, 0, 0, &id);
    assert(vka_tex_handle_words(a, words, 4));
    assert(words[0] == 21 && words[1] == 12 && cpu[0] == 11);
    gw_add(GW_FILL, a + 16, 4, 0, 99, NULL);
    assert(!vka_tex_handle_words(a, words, 4));  // unrelated write
    id = 31;
    gw_add(GW_UPDATE, a, 4, 0, 0, &id);  // coalesced update in the same submission
    assert(vka_tex_handle_words(a, words, 4) && words[0] == 31);
    assert(!vka_tex_handle_words(a, words, 4));
    gw_add(GW_FILL, a + 4, 4, 0, 41, NULL);
    gw_add(GW_COPY, a + 8, 4, (uintptr_t)&src, 0, NULL);
    assert(vka_tex_handle_words(a, words, 4) && words[1] == 41 && words[2] == 51);
    placed = 0;
    assert(vka_tex_gw_read(a, sizeof cpu, words) && words[0] == 31);
    gw_add(GW_OPAQUE, a + 8, 4, 0, 0, NULL);
    assert(!vka_tex_gw_read(a, sizeof cpu, NULL));  // a full UBO shadow must still reject it
    assert(vka_tex_handle_words(a, words, 4) && words[2] == 0 && words[3] == 14);
    cpu[3] = 61;
    recording++;
    assert(vka_tex_handle_words(a, words, 4) && words[3] == 61);
    // A previous submission lands during the first read. The scan uses one
    // fence cutoff, then retries the opaque word once without a new write.
    for (int i = 0; i < g_ngw; i++) g_gw[i].fence = recording;
    finish_on_read = recording++;
    assert(vka_tex_handle_words(a, words, 4) && words[0] == 31 && !words[2]);
    cpu[2] = 71;
    assert(vka_tex_handle_words(a, words, 4) && words[2] == 71);
    assert(!vka_tex_handle_words(a, words, 4));

    // A copy reads its source at the copy's position in command order.
    uint32_t table[] = {80, 81, 82, 83}, intermediate[4] = {0};
    uintptr_t t = (uintptr_t)table, mid = (uintptr_t)intermediate;
    gw_add(GW_UPDATE, t, 4, 0, 0, &id);
    gw_add(GW_OPAQUE, t + 4, 4, 0, 0, NULL);
    gw_add(GW_FILL, t + 8, 4, 0, 88, NULL);
    gw_add(GW_COPY, mid, 16, t, 0, NULL);
    gw_add(GW_COPY, a, 16, mid, 0, NULL);
    gw_add(GW_OPAQUE, t + 4, 4, 0, 0, NULL);
    gw_add(GW_FILL, t, 16, 0, 99, NULL);
    assert(!vka_tex_gw_read(a, sizeof cpu, NULL));
    assert(vka_tex_handle_words(a, words, 4));
    assert(words[0] == id && !words[1] && words[2] == 88 && words[3] == 83);
    // A partly overwritten unknown word stays unknown until all bytes are known.
    gw_add(GW_UPDATE, a + 4, 2, 0, 0, &id);
    assert(vka_tex_handle_words(a, words, 4) && !words[1]);
    gw_add(GW_UPDATE, a + 6, 2, 0, 0, (uint8_t *)&id + 2);
    assert(vka_tex_handle_words(a, words, 4) && words[1] == id);
    for (int i = 0; i < g_ngw; i++) free(g_gw[i].data);
    free(g_gw);
}
"""
        run_fixture(code)

    def test_compute_handles_precede_aliased_output_writes(self):
        draw = (DM / "gfx/vk_android/vka_draw.c").read_text(encoding='utf-8')
        bind = draw[draw.index("static int bind_sets("):draw.index("static int ahead_images(")]
        # Writable storage can alias the dispatch's input table. Binding that
        # output records an opaque write which would mask the initial handles.
        self.assertLess(bind.index("vka_tex_handle_words("), bind.index("stage_writes("))

    def test_large_image_room(self):
        # Run the prune scheduler and both candidate loops. Model immediate
        # release, no time budget or parked images.
        code = r"""
#include <assert.h>
#include <stdlib.h>
#include "vka_lowram.h"
typedef struct {
    uint64_t last_frame, bytes, pool_frame, last_fence;
    int holds, nkids, is_video, gpu_owned, refs, saver_recurs, gone;
    struct { void *blk; int z; } m;
    void *rs;
} vka_img;
static vka_img images[96], *g_live[96];
static int g_nlive = 10, scans, fail_alloc;
#define realloc(p, n) (fail_alloc ? NULL : realloc(p, n))
#define vka_frame() frame
static uint64_t frame, g_prune_dry, g_img_bytes, g_img_keep, g_img_base_lim, g_img_ws;
static struct { uint64_t keep, cap, dry_bytes, dry_frame, keep_frames, made; } g_img_saver;
static uint64_t g_img_made_b, pass_target;
static int sparse_frames;
static int keep, diag, level = 2, pressed = 1, g_img_tight, g_psi_shrink, pinned, psi = 1, trim;
static struct { unsigned kept; } g_sd;
static uint64_t g_ram_avail, g_ram_total = 15255 * VKTL_MIB, g_load_end_ns;
static vktl_load g_img_load;
#define VKA_ENV(key, def) (!strcmp(key, "DM_VK_IMG_SPARSE_KEEP") ? sparse_frames : !strcmp(key, "DM_VK_RAM_SAVER_ROOM_KEEP") && keep >= 0 ? keep : !strcmp(key, "DM_VK_RAM_SAVER_DIAG") && diag >= 0 ? diag : (def))
#define vka_imem_slack() 0
#define vka_imem_spare_bytes() 0
#define vka_imem_zbytes() 0
#define VLOG(...) ((void)0)
#define now_ns() 0
#define img_pool_dead(im) 0
#define park_once_stale(im, f, pf) 0
#define gpu_redrawn(im) 0
#define gpu_allowed(im) 0
#define vksm_cache_only(im, refs) (!(refs))
"""
        code += section("typedef struct { vka_img *im; uint64_t last;", "} prune_ent;") + "} prune_ent;\n"
        code += section("static int prune_cmp(", "\n") + "\n"
        code += section("static void vka_tex_prune_locked(", "    park_expire(cur_frame);")
        code += r"""
    vktl_cfg cfg = {.psi = psi, .saver = level};
    uint64_t total_bytes = g_img_bytes, g_img_keep_fr = 60;
"""
        code += section("    static uint64_t prune_frame, prune_ns;", "    uint64_t done_fence = vka_done();")
        code += r"""
    scans++;
    uint64_t done_fence = 1, gpu_kept = 0;
    int video = 0, pool_keep = 1, once_pf = 0, ngpu_kept = 0;
#define PBLK(k, im) ((void)0)
"""
        loop = TEX.index("\n", TEX.index("#define PBLK(k, im)"))
        code += TEX[loop:TEX.index("        uint64_t before = g_img_bytes", loop)]
        code += r"""
        g_img_bytes -= bytes;
        c[k].im->bytes = 0; c[k].im->gone = 1;
        total_bytes = g_img_bytes;
    }
    pass_target = target;
"""
        code += section("    if (total_bytes > g_img_base_lim && !cut)", "    if (total_bytes > limit_bytes && !cut)")
        code += r"""
}
static void prune(uint64_t f, uint64_t request) { frame = f; vka_tex_prune_locked(request); }
#define MB VKTL_MIB
// The first three young cuts of the 8 GB run. Only the last age and total size
// were logged. Model equal ages and small allocations in blocks with a hot peer.
static void burst(int f, int n, int age, int tenths, int left, int limit, int ws, int request) {
    static char blocks[8];
    uint64_t bytes = tenths * MB / 10, live = left * MB / 10 + bytes;
    g_img_ws = ws * MB;
    g_img_keep = g_img_base_lim = limit * MB;
    g_img_saver.keep_frames = 60;
    g_ram_avail = 835 * MB;
    pressed = 0;
    for (keep = 0; keep <= 1; keep++) {
        g_img_bytes = live;
        g_nlive = n + 8;
        for (int i = 0; i < g_nlive; i++) {
            g_live[i] = &images[i];
            images[i] = (vka_img){.last_frame = f + keep - (i < n ? age : 8),
                .bytes = i < n ? bytes / n + (i < bytes % n) : MB, .m.blk = &blocks[i % 8]};
        }
        prune(f + keep, request * MB);
        assert(g_img_bytes == (keep ? live : live - bytes));
        for (int i = 0; i < n; i++) assert(!!images[i].bytes == keep);
        for (int i = n; i < g_nlive; i++) assert(images[i].bytes);
    }
}
static void shared_room(void) {
    diag = 1;
    burst(100, 51, 9, 116, 5528, 512, 480, 19);
    burst(200, 70, 25, 188, 6936, 666, 602, 28);
    burst(300, 79, 9, 64, 7272, 666, 602, 16);
    assert(g_sd.kept == 200);
    // With no other prune due, stop the candidate walk as soon as the
    // request is covered. The last upload shares no block and must stay.
    g_img_base_lim = 900 * MB; g_img_bytes = 800 * MB; g_img_ws = 700 * MB;
    g_nlive = 4; keep = 1; diag = 0;
    images[0] = (vka_img){.bytes = MB, .last_frame = 350, .m.blk = images};
    images[1] = (vka_img){.bytes = 2 * MB, .last_frame = 320, .m.blk = images};
    images[2] = (vka_img){.bytes = 14 * MB, .last_frame = 321};
    images[3] = (vka_img){.bytes = MB, .last_frame = 322};
    prune(350, 16 * MB);
    assert(pass_target == 786 * MB && g_img_bytes == pass_target && images[3].bytes);
    g_img_ws = g_img_keep = g_img_base_lim = 700 * MB;
    enum { NORMAL, UNKNOWN, LOW, PRESSED, TIGHT, PENDING, LOADING, TAIL, GPU_GATE, COLD_PEER, OLD,
           LEVEL1, OFF, BURST, ZERO, OTHER_BLOCK, COLLISION, PINNED, NO_PSI, FLOOR, CAP, LONG_WINDOW };
    for (int defaults = 0; defaults <= 1; defaults++) for (int test = NORMAL; test <= LONG_WINDOW; test++) {
        keep = defaults ? -1 : 1; diag = defaults ? -1 : 0;
        int f = 400 + defaults * 50 + test;
        g_img_bytes = 800 * MB;
        g_img_made_b = test == BURST ? 308 * MB : 0;
        g_ram_avail = (test == UNKNOWN ? 0 : test == LOW ? 520 : 835) * MB;
        pressed = test == PRESSED;
        g_img_tight = test == TIGHT;
        g_img_load.frame = test == PENDING || test == LOADING ? f : 0;
        g_img_load.on = test == LOADING;
        g_load_end_ns = test == TAIL;
        g_psi_shrink = test == GPU_GATE;
        level = test == LEVEL1 ? 1 : test == OFF ? 0 : 2;
        pinned = test == PINNED;
        psi = test != NO_PSI;
        g_img_ws = (test == FLOOR ? 785 : 700) * MB;
        g_img_base_lim = (test == LONG_WINDOW ? 900 : 700) * MB;
        g_img_saver.cap = g_img_saver.keep = test == CAP ? 650 * MB : 0;
        g_img_saver.keep_frames = test == LONG_WINDOW ? 300 : 60;
        images[0] = (vka_img){.bytes = MB, .last_frame = f - (test == COLD_PEER ? 9 : 8), .m.blk = images};
        images[1] = (vka_img){.bytes = 2 * MB, .last_frame = f - (test == OLD || test == LONG_WINDOW ? 61 : 60), .m.blk = images};
        if (test == ZERO) images[0].m.z = 1;
        if (test == OTHER_BLOCK) images[1].m.blk = images + 1;
        if (test == COLLISION) {
            static char blocks[1024];
            unsigned j = 1;
            while (j < sizeof blocks && vklr_block_slot(blocks) != vklr_block_slot(blocks + j)) j++;
            assert(j < sizeof blocks);
            images[0].m.blk = blocks; images[1].m.blk = blocks + j;
        }
        images[2] = (vka_img){.bytes = 14 * MB, .last_frame = f - 50};
        images[3] = (vka_img){.bytes = MB, .last_frame = f - 49, .m.blk = images + 3};
        prune(f, 16 * MB);
        // A kept image must not cost a different victim. Unshared and dedicated
        // allocations still go. With 15 MiB above the floor the 14 MiB image
        // no longer fits after the 2 MiB decision. The 1 MiB image still does.
        assert(!!images[1].bytes == (test == NORMAL || test == FLOOR || test == CAP || level < 2));
        assert(!!images[2].bytes == (test == FLOOR || level < 2));
        assert(!!images[3].bytes == (test != FLOOR));
        assert(images[0].bytes);
        assert(g_sd.kept == 200);   // the diagnostic stayed off
    }
}
// A sparse residency image counts nothing in the cache: the oldest of all, it went first and took the cache no nearer its limit (DM_VK_IMG_SPARSE_KEEP)
static void sparse_image(void) {
    for (int test = 0; test < 4; test++) {   // off; kept; unused for longer; memory short
        sparse_frames = test ? test == 2 ? 300 : 1800 : 0; pressed = test == 3; level = 0;
        g_img_bytes = 900 * MB; g_img_ws = g_img_keep = 600 * MB; g_img_base_lim = 890 * MB; g_nlive = 3;
        for (int i = 0; i < 3; i++) { g_live[i] = &images[i]; images[i] = (vka_img){.last_frame = 600 + i, .bytes = i ? 100 * MB : 0, .rs = i ? NULL : images}; }
        prune(1000 + test, 0);
        assert(images[0].gone == (test != 1) && images[1].gone && !images[0].bytes);
    }
}
int main(int argc, char **argv) {
    if (argc > 1 && !strcmp(argv[1], "shared")) { shared_room(); return 0; }
    if (argc > 1 && !strcmp(argv[1], "sparse")) { sparse_image(); return 0; }
    if (argc > 1 && !strcmp(argv[1], "start")) {
        // A miss before the first present must not cause a room pass at the next prepare.
        g_img_base_lim = 900 * MB; g_img_bytes = 800 * MB; g_nlive = 0;
        prune(0, 16 * MB); prune(1, 0);
        assert(!scans);
        return 0;
    }
    int dry_first = argc > 1, warned = argc > 1 && !strcmp(argv[1], "trim");
    if (dry_first && !strcmp(argv[1], "oom")) {
        g_img_bytes = 900 * MB; g_img_base_lim = 800 * MB;
        g_nlive = 1; g_live[0] = images;
        images[0] = (vka_img){.last_frame = 70, .bytes = 16 * MB};
        fail_alloc = 1; prune(100, 16 * MB);
        assert(images[0].bytes && g_img_bytes == 900 * MB);
        fail_alloc = 0; prune(101, 16 * MB);
        assert(!images[0].bytes && g_img_bytes == 884 * MB);
        return 0;
    }
    g_img_bytes = 1024 * MB;
    g_img_ws = 600 * MB;
    g_img_keep = g_img_base_lim = (dry_first ? 990 : 800) * MB;
    for (int i = 0; i < 10; i++) {
        g_live[i] = &images[i];
        images[i] = (vka_img){.last_frame = 65 + i, .bytes = 64 * MB};
    }
    images[0].gpu_owned = 1;
    images[1].saver_recurs = 1;
    images[2].last_fence = 2;
    images[3].refs = 1;
    images[4].holds = 1;
    images[5].pool_frame = 100;
    images[6].is_video = 1;
    images[7].last_frame = 100 - VKTL_WS_FRAMES;
    if (warned) {   // under no limit of its own; a warning takes what was unused for 90 frames and may be uploaded again, nothing else
        g_img_keep = g_img_base_lim = 4000 * MB;
        images[5].pool_frame = 165;
        images[7].last_frame = 75;
        prune(165, 0);
        assert(!scans && g_img_bytes == 1024 * MB);
        trim = 10;
        prune(165, 0);
        assert(scans == 1 && g_img_bytes == 896 * MB && !images[8].bytes && !images[9].bytes);
        for (int i = 0; i < 8; i++) assert(images[i].bytes);
        prune(165, 0);
        assert(scans == 1);
        return 0;
    }
    if (dry_first) {
        prune(100, 0);
        assert(g_prune_dry == 100 && g_img_bytes == 1024 * MB);
    }
    prune(100, 64 * MB);
    assert(g_img_bytes == 960 * MB && !images[8].bytes && images[9].bytes);
    prune(100, 128 * MB);
    assert(g_img_bytes == 896 * MB && !images[9].bytes);
    int done = scans;
    prune(100, 128 * MB);
    assert(scans == done && g_img_bytes == 896 * MB);
    for (int i = 0; i < 8; i++) assert(images[i].bytes);
    images[5].pool_frame = 101;
    images[7].last_frame++;
    images[9].bytes = 64 * MB;
    g_img_ws = 850 * MB;
    prune(101, 64 * MB);
    assert(g_img_bytes == 896 * MB);
    return 0;
}
"""
        run_fixture(code, args=((), ("dry",), ("oom",), ("start",), ("shared",), ("trim",), ("sparse",)))

    def test_saver_returns(self):
        # A slot collision loses a note. Reuse of the same address and shape
        # can instead count a different object. Neither changes the live shield.
        code = r"""
#include <assert.h>
#include "vka_lowram.h"
#include "vka_texprobe.h"
static vktl_gone g_saver_gone[VKTL_GONE_N];
"""
        code += section("// DM_VK_RAM_SAVER_DIAG:", "static void saver_diag_log(")
        code += r"""
int main(void) {
    rc_key old = {42, 1, 0x10000, 8192, 5}, next = old;
    uint64_t k = vktl_gone_key((void *)old.addr, 64, 32, 7), other = k + 1;
    vktl_gone *s = vktl_gone_slot(g_saver_gone, k);
    while (vktl_gone_slot(g_saver_gone, other) != s) other++;
    vktl_gone_note(g_saver_gone, k, 100);
    saver_diag_note(s, old, 9, 0, 1, 1);
    assert(vktl_gone_take(g_saver_gone, k, 130, 1800));
    assert(saver_diag_back(s, old, 130) == 2);
    assert(!vktl_gone_take(g_saver_gone, k, 130, 1800));
    assert(g_sd.cut[0] == 1 && g_sd.back[0] == 1 && g_sd.age[0] == 1 && g_sd.soon == 1);
    vktl_gone_note(g_saver_gone, k, 200);
    saver_diag_note(s, old, 61, 1, 1, 0);
    next.serial++;
    assert(vktl_gone_take(g_saver_gone, k, 2000, 1800));
    assert(saver_diag_back(s, next, 2000) == 1);
    assert(g_sd.repeat == 1 && g_sd.different == 1 && g_sd.back[2] == 1 && g_sd.age[3] == 1);
    vktl_gone_note(g_saver_gone, k, 2100);
    saver_diag_note(s, next, 30, 1, 0, 0);
    next.gen++;
    assert(vktl_gone_take(g_saver_gone, k, 2101, 1800));
    assert(saver_diag_back(s, next, 2101) == 1);
    assert(g_sd.cut[1] == 1 && g_sd.back[1] == 1 && g_sd.different == 2 && g_sd.age[2] == 1);
    vktl_gone_note(g_saver_gone, k, 2200);
    saver_diag_note(s, next, 25, 0, 1, 1);
    vktl_gone_note(g_saver_gone, other, 2201);
    assert(!vktl_gone_take(g_saver_gone, k, 2202, 1800));
    assert(vktl_gone_take(g_saver_gone, other, 2202, 1800));
    assert(!saver_diag_back(s, next, 2202) && g_sd.unknown == 1);
    assert(g_sd.eligible == 2 && g_sd.same == 1 && g_sd.soon == 2);
    return 0;
}
"""
        run_fixture(code)

    def test_cpu_restores_pre_gpu_texture_bytes(self):
        # One 2x1 RGBA32F texture in a shared page. Simulate the dirty clock and device copies.
        code = r"""
#include <assert.h>
#include <stdatomic.h>
#include <stdlib.h>
#include <string.h>
#include <vulkan/vulkan_core.h>
#include "vka_wbfollow.h"
#include "vka_texlimit.h"
typedef struct { uint64_t size; } layout;
typedef struct { unsigned stride; } desc;
typedef struct { uint8_t *mem; layout L; desc d; uint64_t serial; } tex_t;
typedef struct {
    uint8_t *mem, *snap; layout L; desc d; struct { int kind, bpb; } f;
    const void *span;
    uint64_t stamp, edge_h[2], mip_pgen, gw_seen, serial, drawn_seq, wr_frame, wb_fence;
    uint64_t up_rp, hash, head, up_fence;
    int vpool, edged, edge_skipped, inited, par, is_video, samples, from_mem, gpu_owned, wr_run;
    int wb_pending, w, h, aspect; VkImage img;
} vka_img;
static uint8_t gpu[32], page[4096];
static uint64_t clock_, completed, g_by_end[1];
static vka_img *g_by[1], *g_wb[1];
static int g_gw_due, g_nwb, mip_moves, g_reup_beside;
static _Atomic uint64_t g_first_prot_ns, g_first_edge_ns;
#define mip_candidate(im) 0
#define first_read() ((void)0)
#define VLOGQ(...) ((void)0)
#define VRED_ONCE(...) ((void)0)
#define getpagesize() 4096
#define nvn_dirty_block_bytes() 4096
#define nvn_dirty_span(p,n) (&clock_)
#define dm_guest_unmapped(a,n) 0
#define nvn_dirty_now() clock_
#define nvn_dirty_protect(p,n) ((void)0)
#define nvn_dirty_since_span(s,p,n,t) (clock_ > (t))
#define now_ns() 0
static uint8_t *landing;
static uint64_t vka_done(void) {
    if (landing) { memcpy(landing,&(float){1.0f},4); landing=NULL; completed=2; }
    return completed;
}
#define vka_rp_fence() 1
#define vka_fence_use() 2
#define vka_fence_last() 1
#define vka_frame() 1
#define vka_barrier(cb) ((void)0)
#define by_sorted() ((void)0)
#define by_before(a) 1
#define nvn_pool_use(x) ((void)0)
#define pthread_mutex_lock(p) ((void)0)
#define pthread_mutex_unlock(p) ((void)0)
#define img_pool_dead(im) 0
#define gpu_drawn_over(...) 0
#define img_wb_kind(im) 0
#define unref_locked(im) ((void)0)
#define vka_addr(a,n,b,o,s) (*(b)=VK_NULL_HANDLE, *(o)=0, 1)
#define vkCmdCopyImageToBuffer(cb,i,l,b,n,c) copyback(im)
static struct { void (*copyback)(vka_img *); } vk;
static void copyback(vka_img *im) { memcpy(im->mem, gpu, sizeof gpu); }
#define VKA_ENV(k,v) (v)
#define compressed(f) 0
#define vka_nan_on() 0
#define mem_hash(...) 0
static int mip_restore(vka_img *im, VkCommandBuffer cb) {
    memcpy(gpu,&(float){1.0f},4); im->gw_seen=1; return 1;
}
#define grid_source(...) ((void)0)
#define unmapped_content(t, copy) 1
#define g_over_now 0   // 3DECKER-NX: no copy recorded over a new texture
#define over_skip(im, t) 0
#define nvn_tex_linear_stride(d, l, fallback) ((d)->stride ? (d)->stride : (fallback))
#define upload_beside(...) 0
#define late_hash(im,direct) img_edges_take(im)
#define gw_base(c,a,n,done) (memcpy(c,(void *)(a),n), 0)
static int upload(vka_img *im, const tex_t *t, VkCommandBuffer cb) {
    memcpy(gpu, t->mem, sizeof gpu); return 1;
}
"""
        code += section("enum { EDGE_PARTIAL =", "static int mip_cpu_clean(")
        code += section("enum { GW_COPY,", "static _Atomic uint64_t g_ub_write_epoch;")
        code += section("static uint8_t *gw_content(", "// A raw store's address")
        code += section("static uint64_t ft_hash(", "static inline void block_changed(")
        code += section("static void upload_tracked(", "static int upload_fill(")
        code += section("void vka_tex_gw_apply(", "// ---------- Level children")
        code += section("void vka_tex_writeback(", "    // CPU copies bypass") + "}\n"
        run_fixture(code + r"""
int main(int argc, char **argv) {
    uint8_t *p = page + 512;
    uint64_t a = (uintptr_t)p;
    vka_img im = {.mem=p, .span=&clock_, .L={32}, .inited=1, .samples=1, .from_mem=1,
                  .w=2, .h=1, .f={.bpb=16}};
    tex_t t = {.mem=p, .L=im.L};
    gw_t w = {.lo=a, .hi=a+4, .seq=1, .kind=GW_FILL, .value=0x3f800000};
    g_gw=&w; g_by[0]=&im; g_by_end[0]=a+32;
    upload_tracked(&im,&t,0,1);
    page[0]++; clock_++;
    assert(img_edges_clean(&im));  // control, neighbour only
    if (argc == 1) {
        im.gpu_owned=1; im.wb_pending=1;
        g_wb[0]=&im; g_nwb=1; vk.copyback=copyback;
        memcpy(gpu,&w.value,4);
        vka_tex_writeback(0,2);
        assert(!wbf_follows(1,1,im.wb_pending,im.wb_fence,1));
        assert(wbf_follows(1,1,im.wb_pending,im.wb_fence,2));
    } else {
        g_ngw=1; g_gwseq=2;
        if (argc == 2) { g_gw_due=1; vka_tex_gw_apply(0); }
        else {
            if (argc == 4) mip_moves=1; // GPU snapshot replaces guest bytes
            if (argc == 5) { w.fence=2; landing=p; } // lands at the fence check
            upload_tracked(&im,&t,0,1);
        }
        assert(im.gw_seen == 1);
        memcpy(p,&w.value,4); // GPU fill lands
        g_ngw=0;
    }
    completed=2;
    assert(!memcmp(gpu,p,32) && !memcmp(gpu,&w.value,4));
    memset(p,0,4); clock_++;  // CPU resets 1.0 to the original 0.0
    assert(!img_edges_clean(&im));
    upload_tracked(&im,&t,0,0);
    assert(!memcmp(gpu,p,32));
    page[0]++; clock_++;
    assert(img_edges_clean(&im));
}
""", args=((), ("apply",), ("first", "fill"), ("first", "mip", "restore"), ("first", "fill", "just", "landed")))

    def test_pending_texture_update_keeps_placed_storage(self):
        code = r"""
#include <assert.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <vulkan/vulkan_core.h>
static uintptr_t a;
static uint64_t reserved = 12, placed, missing, reads;
#define vka_done() 11
#define vka_rp_prep_fence() reserved
#define dm_guest_unmapped(p,n) missing
static uint64_t vka_addr_run(uint64_t p, uint64_t n, VkBuffer *b, VkDeviceSize *o) {
    if (p < placed) return 0;
    uint64_t rest = 0x10000 - ((p - a) & 0xffff);
    return n < rest ? n : rest;
}
static uint64_t vka_buffer_run(uint64_t a, uint64_t n, VkBuffer *b, VkDeviceSize *o, uint64_t *p) { if (p) *p = a; return vka_addr_run(a, n, b, o); }   // no virtual pool here
// Guest pages may be CPU accessible but unreadable via process_vm_readv.
static uint64_t dm_guest_read_mapped(void *out, uintptr_t p, size_t n) {
    reads++;
    if (p + n <= placed) { memcpy(out, (void *)p, n); return 0; }
    memset(out, 0, n);
    return (n + 4095) / 4096;
}
"""
        code += section("enum { GW_COPY,", "static _Atomic uint64_t g_ub_write_epoch;")
        code += section("static uint64_t gw_base(", "// A raw store's address")
        run_fixture(code + r"""
int main(void) {
    static _Alignas(4096) uint8_t mem[0x34600], expected[sizeof mem];
    uint8_t update[4] = {4,3,2,1};
    memset(mem, 0x5a, sizeof mem);
    memcpy(expected, mem, sizeof mem);
    memcpy(expected + 0x10008, update, sizeof update);
    a = (uintptr_t)mem;
    gw_t w[] = {{a + 0x10008, a + 0x1000c, 0, 7, 0, GW_UPDATE, 0, update}};
    g_gw = w; g_ngw = 1; g_gwseq = 8;
    uint64_t seen;
    // Whole placed range, mixed regular and placed pages, then regular RAM.
    uintptr_t starts[] = {a, a + 4096, a + sizeof mem};
    for (unsigned i = 0; i < 3; i++) {
        placed = starts[i];
        reads = 0;
        uint8_t *c = gw_content(mem, sizeof mem, &seen);
        assert(c && seen == 7 && !memcmp(c, expected, sizeof mem));
        assert(reads == (i != 0));
        free(c);
    }
    // No reservation, expired reservation, or unmapped pages. Never dereference
    // the inaccessible address or acknowledge the incomplete snapshot.
    a = placed = 0x40000;
    w->lo = a + 4; w->hi = a + 8;
    for (int i = 0; i < 3; i++) {
        reserved = i ? 10 + i : 0;
        missing = i == 2;
        uint8_t *c = gw_content((void *)a, 16, &seen);
        assert(c && !c[0] && !memcmp(c + 4, update, 4) && !c[15] && seen == 6);
        free(c);
    }
    // A full overwrite needs no prior bytes, even with inaccessible storage.
    reads = 0;
    w->lo = a; w->hi = a + 16; w->kind = GW_FILL; w->value = 0x07070707;
    uint8_t *filled = gw_content((void *)a, 16, &seen);
    assert(filled && seen == 7 && !reads);
    for (int i = 0; i < 16; i++) assert(filled[i] == 7);
    free(filled);
    w->kind = GW_OPAQUE;
    assert(!gw_content((void *)a, 16, &seen) && seen == 6);
    w->fence = 11;
    assert(!gw_content((void *)a, 16, &seen) && seen == 7);
}
""")

    def test_mip_writeback_checks_actual_segment_bits_and_retains_readers(self):
        source = (DM / "gfx/vk_android/vka_mip_back.inc").read_text(encoding='utf-8')
        code = r"""
#include <assert.h>
#include <pthread.h>
#include <stdlib.h>
#include <string.h>
#include <vulkan/vulkan_core.h>
#include "vka_gml.h"
typedef struct { VkBuffer buf; VkDeviceSize off; uint8_t *ptr; } vka_span;
static pthread_mutex_t g_tmu = PTHREAD_MUTEX_INITIALIZER;
static uint64_t completed = 7;
static struct { int sb_align; } V;
#define vka_done() completed
#define vka_shader_lib_differs() 0
#define VRED_ONCE(...) ((void)0)
#define vka_static(...) 0
"""
        code += section("typedef struct {\n    const uint8_t *table;", "static int img_by_mem(")
        code += source[source.index("enum { MIP_CHECK_MAX"):source.index("// An exact buffer copy")]
        run_fixture(code + r"""
int main(void) {
    uint32_t bits[2][VKA_GML_BITMAP_BYTES / 4] = {{123}, {456}};
    gml_log free_log = {.s.ptr=(uint8_t *)bits[1]};
    gml_log held = {.s.ptr=(uint8_t *)bits[0], .reuse_after=9, .next=&free_log};
    g_gml_free[0]=&held;
    uint8_t table[34 * DMSH_GMEM_MAP_ENTRY] = {0};
    for (unsigned i=1; i<=33; i++) {
        uint64_t r[2]={i*4096,(i+1)*4096};
        memcpy(table+i*DMSH_GMEM_MAP_ENTRY,r,sizeof r);
    }
    VkDescriptorBufferInfo bi;
    assert(vka_tex_gml_take(&bi,table,33));
    assert(g_gml_pending==&free_log && g_gml_free[0]==&held);
    assert(bits[0][0]==123 && !bits[1][0]);
    mip_check out[MIP_CHECK_MAX];
    // Segment numbers include the sink at 0. Cross a word boundary.
    uint64_t a=31*4096, n=3*4096;
    assert(mip_store_checks(a,n,out)==2);
    assert(out[0].word==0 && out[0].mask==0x80000000u);
    assert(out[1].word==1 && out[1].mask==3);
    assert(!mip_store_checks(0,4096,out));
    assert(!mip_store_checks(a+n,1,out));
    bits[1][0]=1u<<30;
    bits[1][1]=2;
    free_log.fence=8;
    assert(mip_store_checks(a,n,out)==2); // queued, never trust a partial bitmap
    completed=8;
    assert(mip_store_checks(a,n,out)==MIP_CONFLICT);
    assert(!mip_store_checks(a,n-4096,out));
    completed=9;
    assert(vka_tex_gml_take(&bi,table,33));
    assert(g_gml_pending==&held && !held.reuse_after && !bits[0][0]);
    assert(mip_store_checks(a,n,out)==MIP_CONFLICT);
    bits[1][1]=0;
    assert(mip_store_checks(a,n,out)==2 && out[0].log==&held);
    free(held.map);
    held.map=NULL;
    assert(mip_store_checks(a,n,out)==MIP_UNKNOWN);
    free(free_log.map);
    g_gml_pending=NULL;
    g_gml_none=1;
    assert(mip_store_checks(a,n,out)==MIP_UNKNOWN);
}
""")

    def test_edge_reads_under_shared_writes(self):
        code = r"""
#include <stdatomic.h>
#include <assert.h>
#include "vka_texlimit.h"
typedef struct {
    uint8_t *mem;
    struct { uint64_t size; } L;
    const void *span;
    uint64_t stamp, edge_h[2], mip_pgen;
    int vpool, edged, edge_skipped;
} vka_img;
static uint64_t generation = 1, granularity, hashed;
static uintptr_t dirty;
static int race;
#define mip_candidate(im) 0
#define first_read() ((void)0)
#define VLOGQ(...) ((void)0)
#define getpagesize() 4096
#define nvn_dirty_block_bytes() granularity
#define nvn_dirty_span(p,n) (&generation)
#define dm_guest_unmapped(a,n) 0
#define nvn_dirty_now() generation
#define nvn_dirty_protect(p,n) ((void)0)
static void wrote(uintptr_t p) { dirty = p & ~(granularity - 1); generation++; }
static int nvn_dirty_since_span(const void *s, const void *p, size_t n, uint64_t t) {
    uintptr_t a = (uintptr_t)p;
    return generation > t && a < dirty + granularity && dirty < a + n;
}
"""
        code += section("enum { EDGE_PARTIAL =", "static int mip_cpu_clean(")
        code += section("static uint64_t ft_hash(", "// The hashes of the first and last pages")
        code += r"""
static uint64_t counted(uintptr_t lo, uintptr_t hi) {
    hashed += hi - lo;
    uint64_t h = ft_hash(lo, hi);
    if (race) { (*(uint8_t *)lo)++; wrote(lo); }
    return h;
}
#define ft_hash counted
"""
        code += section("static int edge_take(", "static inline void block_changed(")
        run_fixture(code + r"""
static void check(uintptr_t pg) {
    granularity = pg;
    static uint8_t pool[5 * 262144];
    uint8_t *p = pool + pg - (uintptr_t)pool % pg + 512;
    vka_img im = {.mem=p, .span=&generation, .stamp=generation, .L={2 * pg}};
    hashed = 0;
    img_edges_take(&im);
    assert(im.edged == EDGE_PARTIAL && hashed == pg);
    wrote((uintptr_t)p - 1);  // neighbour in the first shared block
    hashed = 0;
    assert(img_edges_clean(&im) && hashed == pg && im.stamp == generation);
    hashed = 0;
    wrote((uintptr_t)p + pg);
    assert(!img_edges_clean(&im) && !hashed);
    img_edges_take(&im);
    assert(!im.edged && !hashed);
    im.stamp = generation;
    img_edges_take(&im);
    (*p)++;
    wrote((uintptr_t)p);
    hashed = 0;
    assert(!img_edges_clean(&im) && hashed == pg - 512);
    (*p)--;
    p[2 * pg - 1]++;
    wrote((uintptr_t)p + 2 * pg - 1);
    assert(!img_edges_clean(&im));
    p[2 * pg - 1]--;
    uint64_t before = im.stamp;
    race = 1;  // a write after reading a shared block must not be accepted
    assert(!img_edges_clean(&im) && im.stamp == before);
    im.stamp = generation;
    img_edges_take(&im);
    assert(!im.edged);
    race = 0;
}
int main(void) { check(4096); check(16384); check(65536); check(262144); }
""")

    def test_late_hash_skip_invalidates_baseline(self):
        # late_hash is called only for first uploads of compressed textures.
        code = r"""
#include <assert.h>
#include <stdatomic.h>
#include <string.h>
#include <sys/resource.h>
#include "vka_lowram.h"
#ifndef RUSAGE_THREAD
#define RUSAGE_THREAD RUSAGE_SELF
#endif
typedef struct { int edged, edge_skipped; } vka_img;
typedef int tex_t, VkCommandBuffer;
static int enabled, saver, cpu, block, pressure, hashes, probes;
static _Atomic uint64_t g_first_edge_ns;
#define img_pressed() pressure
#define VKA_ENV(k,d) (!strcmp(k,"DM_VK_RAM_SAVER") ? saver : enabled)
#define nvn_dirty_block_bytes() block
#define probe_cpu(im) (probes++, cpu)
#define now_ns() 0
#define img_edges_take(im) (hashes++)
"""
        code += section("static _Atomic uint64_t g_late_edge_n,", "static void upload_tracked(")
        run_fixture(code + r"""
int main(void) {
    for (int mode = 0; mode <= 2; mode++) {
        saver = mode;
        for (int i = 0; i < 32; i++) {
            enabled = i & 1; pressure = i & 2; cpu = i & 4; block = i & 8;
            int direct = i & 16;
            hashes = probes = g_edge.skip = 0;
            vka_img im = {1, 0};
            late_hash(&im, direct);
            int eligible = enabled && direct && (pressure || (mode == 2 && block));
            int skip = eligible && cpu;
            assert(probes == eligible && hashes == !skip);
            assert(im.edged == !skip && im.edge_skipped == skip && g_edge.skip == skip);
        }
    }
}
""")

    def test_grid_copies_opt_in(self):
        mem = (DM / "gfx/vk_android/vka_mem.c").read_text(encoding='utf-8')
        code = r"""
#include <assert.h>
#include <errno.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
static unsigned reads;
static int fail;
static int plat_mem_read(uintptr_t p, void *dst, size_t bytes) {
    reads++;
    if (fail) return -1;
    memcpy(dst, (const void *)p, bytes);
    return 0;
}
#define fresh_memcpy memcpy
#define mono_ns() 0
#define VLOG(...) ((void)0)
"""
        code += mem[mem.index("enum { GRID_CPU_BYTES"):mem.index("// ---------- Resident keeper")]
        run_fixture(code + r"""
int main(void) {
    static unsigned char src[GRID_CPU_BYTES], dst[GRID_CPU_BYTES];
    unsetenv("DM_MEM_FILEBACK_FRESH");
    unsetenv("DM_VK_GRID_TRACE");
    assert(dm_gfx_guest_memcpy() == (void *)fresh_memcpy);
    setenv("DM_VK_GRID_TRACE", "0", 1);
    assert(dm_gfx_guest_memcpy() == (void *)fresh_memcpy);
    setenv("DM_VK_GRID_TRACE", "2", 1);
    assert(dm_gfx_guest_memcpy() == (void *)grid_cpu_memcpy);
    src[sizeof src-1] = 73;
    grid_cpu_memcpy(dst, src, sizeof src-1);
    assert(!reads && !dst[sizeof dst-1]);
    grid_cpu_memcpy(dst, src, sizeof src);
    assert(reads == 2 && !memcmp(src, dst, sizeof src));
    fail = 1;
    src[0] = 94;
    grid_cpu_memcpy(dst, src, sizeof src);
    assert(reads == 4 && !memcmp(src, dst, sizeof src));
    assert(grid_cpu_sample(src).nz == -1);
    setenv("DM_MEM_FILEBACK_FRESH", "0", 1);
    assert(!dm_gfx_guest_memcpy());
}
""")

    def test_mip_copy_after_shared_block_fault(self):
        source = (DM / "gfx/vk_android/vka_mip_back.inc").read_text(encoding='utf-8')
        code = r"""
#include <stdatomic.h>
#include <assert.h>
#include "vka_texlimit.h"
typedef struct {
    const uint8_t *mem;
    struct { uint64_t size; } L;
    const void *span;
    uint64_t stamp, edge_h[2], gw_seen, mip_pgen;
    int vpool, edged, edge_skipped;
    const void *pool;
    uint64_t pgen, last_frame, wr_frame, gpu_last, block_source, first_fence, gpu_first;
    int track, from_mem, inited, levels, gpu_owned, wt, cpu_dirty, wb_pending, par, nkids;
    int holds, is_video, block_writer, block_wrote;
} vka_img;
static vka_img *g_live[2];
typedef struct { uint64_t lo, hi, seq; } gw_t;
static gw_t g_gw[1];
static int g_ngw, g_nlive, raw_writer, unmapped, race, protections, candidate = 1;
static int g_gml_none, save = 1;
static uint64_t generation = 1, block_size;
static const void *span = &generation;
#define mip_candidate(im) candidate
#define first_read() ((void)0)
#define VLOGQ(...) ((void)0)
#define getpagesize() 4096
#define nvn_dirty_block_bytes() block_size
#define nvn_dirty_span(p,n) span
#define dm_guest_unmapped(a,n) unmapped
#define gml_may_write(...) raw_writer
#define nvn_dirty_now() generation
#define nvn_dirty_since_span(s,p,n,t) (generation > (t))
static void nvn_dirty_protect(const void *p, size_t n) {
    protections++;
    if (race) generation++;
}
"""
        code += section("enum { EDGE_PARTIAL =", "static int mip_cpu_clean(")
        code += section("static uint64_t ft_hash(", "static inline void block_changed(")
        code += "static int eligible(vka_img *im) {\n"
        code += source[source.index("    uintptr_t a = (uintptr_t)im->mem;"):source.index("    VkBuffer dst;")]
        run_fixture(code + r"""
    return 1;
}
static void shared_block(uint64_t granularity) {
    static uint8_t pool[3 * 262144];
    uint8_t *storage = (uint8_t *)(((uintptr_t)pool + 262143) & ~(uintptr_t)262143) + 0xa000;
    const size_t last = 0x34600 - 1;
    block_size = granularity;
    protections = 0;
    storage[last] = 0xa5;
    vka_img im = {.mem = storage, .L = {last + 1}, .span = span, .stamp = generation, .mip_pgen = 7};
    uint64_t uploaded = im.stamp;
    img_edges_take(&im);
    assert(eligible(&im) && !protections);
    generation++;  // an adjacent fault releases the whole protected run, including interior blocks
    assert(eligible(&im) && protections == 1 && im.stamp == uploaded);
    storage[0x18000]++;  // interior write after the run was released, without a second fault
    assert(!eligible(&im) && !img_edges_clean(&im));
    storage[0x18000]--;
    storage[last] = 0;
    assert(!eligible(&im));
    storage[last] = 0xa5;
    race = 1;
    assert(!eligible(&im) && im.stamp == uploaded);  // late fault while protecting
    race = 0;
    unmapped = 1;
    assert(!eligible(&im));
    unmapped = 0;
    span = NULL;
    assert(!eligible(&im));
    span = im.span;
    int before = protections;
    raw_writer = 1;
    assert(!eligible(&im));
    raw_writer = 0;
    g_gml_none = 1;
    assert(!eligible(&im));
    g_gml_none = 0;
    g_gw[g_ngw++] = (gw_t){(uintptr_t)storage, (uintptr_t)storage + 1, 1};
    assert(!eligible(&im));
    g_ngw = 0;
    vka_img alias = im;
    g_live[g_nlive++] = &alias;
    assert(!eligible(&im) && protections == before);
    g_nlive = 0;
    vka_img cpu = im;
    assert(img_edges_clean(&cpu) && cpu.stamp == generation);
    img_edges_take(&im);  // a write since the upload stamp invalidates the baseline
    assert(!eligible(&im));
}
static void old_reader(size_t tile, size_t offset, size_t bytes, uint64_t last, uint64_t frame,
                       uint64_t read_fence, uint64_t write_fence) {
    static uint8_t pool[0x66000];
    vka_img im = {.mem = pool + tile, .L = {0x34600}, .pool = pool, .pgen = 7, .span = span,
                  .stamp = generation, .wr_frame = frame, .gpu_first = write_fence};
    vka_img reader = {.mem = pool + offset, .L = {bytes}, .pool = pool, .pgen = 7, .span = span,
                      .track = 1, .from_mem = 1, .inited = 1, .levels = 1, .last_frame = last, .first_fence = read_fence};
    g_live[0] = &reader;
    g_nlive = 1;
    assert(!eligible(&im));  // an independent copy still requires an exclusive source
    save = 0;
    assert(eligible(&im));
    g_gw[g_ngw++] = (gw_t){(uintptr_t)im.mem, (uintptr_t)im.mem + 1, 1};
    assert(!eligible(&im));
    g_ngw = 0;
    vka_img other;
    g_live[g_nlive++] = &other;  // a second overlap must still be checked
#define BLOCKED(field, value) do { other = reader; other.field = value; assert(!eligible(&im)); } while (0)
    BLOCKED(last_frame, frame + 1);
    if (last == frame) {
        BLOCKED(first_fence, 0);
        BLOCKED(first_fence, write_fence);
        BLOCKED(first_fence, write_fence + 1);
        im.gpu_first = 0;
        BLOCKED(first_fence, read_fence);
        im.gpu_first = write_fence;
    }
    BLOCKED(gpu_owned, 1);
    BLOCKED(gpu_last, 1);
    BLOCKED(wr_frame, 1);
    BLOCKED(wb_pending, 1);
    BLOCKED(cpu_dirty, 1);
    BLOCKED(wt, 1);
    BLOCKED(track, 0);
    BLOCKED(from_mem, 0);
    BLOCKED(pgen, 8);
    BLOCKED(pool, pool + 1);
    BLOCKED(span, NULL);
    BLOCKED(levels, 2);
    BLOCKED(nkids, 1);
    BLOCKED(block_source, 1);
    BLOCKED(holds, 1);
#undef BLOCKED
    g_nlive = 0;
    save = 1;
}
int main(void) {
    // An older single-level texture contains the new chain or lies inside it.
    old_reader(0x2d000, 0, 0x66000, 1855, 1876, 0, 0);
    old_reader(0, 0xf000, 0x22000, 2076, 2077, 0, 0);
    // The two ranges straddle opposite ends, uploaded in earlier submissions.
    old_reader(0, 0x2a000, 0x22000, 18775, 18775, 112680, 112685);
    old_reader(0xb000, 0, 0x22000, 18923, 18923, 113569, 113579);
    shared_block(65536);
    shared_block(262144);
    static uint8_t storage[0x34600];
    vka_img im = {.mem = storage, .L = {sizeof storage}, .span = span, .stamp = generation, .mip_pgen = 7};
    int before = protections;
    block_size = 0;
    img_edges_take(&im);
    block_size = 65536;
    generation++;
    assert(!eligible(&im) && protections == before);  // a partial hash predates coarse tracking
    candidate = 0;
    im.stamp = generation;
    img_edges_take(&im);
    candidate = 1;
    block_size = 262144;
    generation++;
    assert(!eligible(&im) && protections == before);  // ordinary edges do not cover the interior
}
""")

    def test_failed_static_block_releases_only_acquired_resources(self):
        # The write bitmap shares static blocks with shader constants. A failed
        # growth must leave the old block usable and release the partial one.
        shader = (DM / "gfx/vk_android/vka_shader.c").read_text(encoding='utf-8')
        block = shader[shader.index("// ---------- Static memory:"):
                       shader.index("// ---------- Physical pointers")]
        run_fixture(r"""
#include <assert.h>
#include <pthread.h>
#include <vulkan/vulkan_core.h>
typedef struct { VkBuffer buf; uint8_t *ptr; VkDeviceSize off; } vka_span;
static pthread_mutex_t g_mu = PTHREAD_MUTEX_INITIALIZER;
static int fail, errors, buffers, allocations;
static uint8_t data[128];
#define VRED(...) (++errors)
#define vka_mem_type(...) (fail == 2 ? UINT32_MAX : 0u)
// Failed calls may overwrite output handles. A handle is owned only on success.
static VkResult create(VkDevice d, const VkBufferCreateInfo *b, const VkAllocationCallbacks *a, VkBuffer *out) {
    *out = (VkBuffer)(uintptr_t)(9 + buffers);
    if (fail == 1) return VK_ERROR_OUT_OF_HOST_MEMORY;
    ++buffers; return VK_SUCCESS;
}
static void req(VkDevice d, VkBuffer b, VkMemoryRequirements *r) { *r = (VkMemoryRequirements){.size = 4u<<20}; }
static VkResult alloc(VkDevice d, const VkMemoryAllocateInfo *i, const VkAllocationCallbacks *a, VkDeviceMemory *out) {
    *out = (VkDeviceMemory)(uintptr_t)10;
    if (fail == 3) return VK_ERROR_OUT_OF_DEVICE_MEMORY;
    ++allocations; return VK_SUCCESS;
}
static VkResult attach(VkDevice d, VkBuffer b, VkDeviceMemory m, VkDeviceSize off) {
    return fail == 4 ? VK_ERROR_OUT_OF_DEVICE_MEMORY : VK_SUCCESS;
}
static VkResult map(VkDevice d, VkDeviceMemory m, VkDeviceSize o, VkDeviceSize n, VkMemoryMapFlags f, void **p) {
    *p = data; return fail == 5 ? VK_ERROR_MEMORY_MAP_FAILED : VK_SUCCESS;
}
static void destroy(VkDevice d, VkBuffer b, const VkAllocationCallbacks *a) { assert(buffers == 2); --buffers; }
static void release(VkDevice d, VkDeviceMemory m, const VkAllocationCallbacks *a) { assert(allocations == 2); --allocations; }
static struct { VkDevice dev; } V;
static struct {
    PFN_vkCreateBuffer vkCreateBuffer;
    PFN_vkGetBufferMemoryRequirements vkGetBufferMemoryRequirements;
    PFN_vkAllocateMemory vkAllocateMemory;
    PFN_vkBindBufferMemory vkBindBufferMemory;
    PFN_vkMapMemory vkMapMemory;
    PFN_vkDestroyBuffer vkDestroyBuffer;
    PFN_vkFreeMemory vkFreeMemory;
} vk = {create, req, alloc, attach, map, destroy, release};
""" + block + r"""
int main(void) {
    vka_span span;
    assert(vka_static(16, 16, &span) && span.ptr == data);
    for (fail = 1; fail <= 5; ++fail) {
        assert(!vka_static(4u<<20, 16, &span));
        assert(buffers == 1 && allocations == 1 && errors == fail);
        assert(vka_static(16, 16, &span) && span.ptr == data + fail * 16);
    }
    fail = 0;
    VkBuffer first = span.buf;
    assert(vka_static(4u<<20, 16, &span) && buffers == 2 && allocations == 2);
    assert(!span.off && span.buf != first);
    // A buffer used in full has no room for the next shader constant.
    assert(vka_static(16, 32, &span) && span.buf == first && span.off == 96);
    assert(buffers == 2 && allocations == 2);
}
""")

    def test_rejected_published_map_cannot_block_new_storage(self):
        code = r"""
#include <assert.h>
#include <stddef.h>
#include <stdint.h>
typedef struct { int bpb; } vka_fmt;
typedef struct {
    const uint8_t *mem;
    vka_fmt f;
    int gpu_owned, refs, base;
    uint64_t wb_fence, mip_pgen, last_fence;
    int watch, serial;
} vka_img;
typedef struct { const uint8_t *mem; int has_layout, serial; } tex_t;
static int dirty, g_park_reused;
static vka_img *live, *second;
#define live_first(mem,k) live
#define live_next(o,mem,k) ((o) == live ? second : NULL)
#define compressed(f) 0
#define img_pool_dead(o) 0
#define same_shape(o,t,f,learn) ((o)->mem == (t)->mem)
#define sparse_gpu(t,f) 0
#define vksm_get(...) 0
#define share_formats(...) 0
#define drawn_changed(...) 0
#define cpuw_take(...) ((void)0)
#define park_cpu_wrote(o,t) dirty
#define vka_fence_last() 20
"""
        code += section("static void reup_dropped(vka_img *im) {", "static int park_drop_locked(")
        code += r"""
static int park_drop_locked(vka_img *o) {
    assert(o == live && !o->refs && o->last_fence >= 21);
    live = second; second = NULL;
    return 1;
}
"""
        code += section("static int gpu_image_over(", "static int nvn2_sampled_content(")
        code += r"""
static int take(const tex_t *t) {
    vka_fmt f = {0};
    vka_img *im = NULL;
"""
        code += section("int lk, block_candidate = 0;", "            im = o; im->refs++")
        run_fixture(code + r"""
            return 1;
        }
    return 0;
}
int main(void) {
    uint8_t buf[2];
    vka_img old = {.mem=buf,.gpu_owned=1,.mip_pgen=1,.wb_fence=17};
    tex_t t = {.mem=buf};
    live = &old;
    assert(take(&t) && live);  // clean parked map
    dirty = 1;
    old.refs = 1;
    assert(take(&t) && live);  // still referenced
    old.refs = 0;
    t.mem++;
    assert(!take(&t) && live);  // unrelated storage
    t.mem = buf;
    old.wb_fence = 0;
    assert(!take(&t) && live);  // no published copy
    old.wb_fence = 17;
    assert(!take(&t));
    assert(!gpu_image_over(t.mem) && g_park_reused == 1);
    vka_img retained = {.mem=buf, .refs=1};
    live = &old;
    old.last_fence = 25;
    second = &retained;
    assert(take(&t) && live == &retained && g_park_reused == 2);
    assert(old.last_fence == 25);
}
""")

    def test_parked_map_honors_new_contents_and_pool_lifetime(self):
        code = r"""
#include <assert.h>
#include <stdint.h>
#include <stddef.h>
typedef struct {
    const void *pool, *mem;
    struct { size_t size; } L;
    uint64_t pgen, mip_pgen, wb_fence;
    int edged, watch;
} vka_img;
typedef struct { const void *pool, *mem; } tex_t;
static struct park_ent { vka_img *im; int keep, prot; uint64_t stamp; } g_park[1];
static int g_npark=1, dirty, pinned, busy, checks, unchanged=1;
static uint64_t live=7;
#define nvn_dirty_since(...) dirty
#define nvn_dirty_since_span(...) dirty
#define mip_candidate(im) 1
#define drawn_changed(im,t) 0
#define mem_any_mapped(...) 1
#define nvn_pool_try_use() (!busy && (++pinned))
#define nvn_pool_live(...) live
#define nvn_pool_use(on) do {assert(!(on) && pinned==1); pinned--;} while (0)
static int mip_cpu_clean(const vka_img *im) { assert(pinned==1); checks++; return unchanged; }
"""
        code += section("enum { EDGE_PARTIAL =", "static int mip_cpu_clean(")
        code += section("static int park_cpu_wrote(", "static void park_take(")
        run_fixture(code + r"""
int main(void) {
    vka_img im = {.pool=&im,.mem=&im,.pgen=7,.mip_pgen=7,.edged=EDGE_WHOLE};
    tex_t t = {im.pool, im.mem};
    g_park[0] = (struct park_ent){&im,1,1,42};
    assert(!park_cpu_wrote(&im,&t) && !checks);
    dirty=1;
    assert(!park_cpu_wrote(&im,&t) && checks==1 && !pinned);
    unchanged=0;  // includes a game clear to zero
    assert(park_cpu_wrote(&im,&t) && checks==2 && !pinned);
    unchanged=1;
    busy=1;
    assert(park_cpu_wrote(&im,&t) && !pinned);
    busy=0; live++;
    assert(park_cpu_wrote(&im,&t) && !pinned);
    live--; im.edged=0; im.wb_fence=99; g_park[0].prot=0;
    assert(park_cpu_wrote(&im,&t) && !pinned && checks==2);
}
""")

    def test_publish_only_the_committing_draw(self):
        code = r"""
#define img_edges_forget(im) ((im)->edged = 0)
#include <assert.h>
#include <stdint.h>
#include <stddef.h>
typedef struct {
    uint64_t gpu_first, gpu_last, wb_fence, last_fence, mip_pgen, gw_seen;
    struct { size_t size; } L;
    int refs, edged, gpu_again, gpu_until, gpu_pfb, sup_again;
    const void *mem;
} vka_img;
static vka_img *g_live[1];
static int g_nlive=1, g_wb_mips, dirty, dead, stores, failures, conditional;
enum { MIP_CONDITIONAL = 2 };
#include <stdatomic.h>
#include <stdlib.h>
static uint64_t current;
static struct { int ub_join, ub_shadows; } V = {1,0};
#define vka_tbuf_wrote(...) ((void)0)
#define vka_late_gpu(a,n) ((void)0)
#define vka_rp_fence() current
#define img_pool_dead(im) dead
#define nvn_dirty_since_span(...) dirty
static int mip_store(int cb,vka_img *im,uintptr_t target,void *save) {
    assert(cb && target==(uintptr_t)im->mem && !save);
    stores++;
    return failures ? 0 : conditional ? MIP_CONDITIONAL : 1;
}
"""
        code += section("static void gpu_written(", "void vka_img_drawn(")
        code += section("enum { GW_COPY,", "uint64_t vka_ub_write_epoch(")
        code += section("static int gw_room(void) {", "\n") + "\n"
        code += section("static void mip_published(", "void vka_tex_writeback(")
        code += "static void commit(int cb, uint64_t fence) {\n"
        code += section("    // CPU copies bypass", "    pthread_mutex_unlock(&g_tmu);")
        run_fixture(code + r"""
}
int main(void) {
    vka_img im = {.mip_pgen=1,.mem=&im,.refs=1,.edged=2,.L={256}};
    g_live[0]=&im;
    current=101; g_wb_mips=1;
    commit(1,101);  // bound but never drawn
    assert(!stores && !g_wb_mips);
    gpu_written(&im);
    current=102; g_wb_mips=1;  // recording fence cleared at commit
    commit(1,101);
    assert(stores==1 && im.wb_fence==101 && im.last_fence==101 && !im.edged);
    gpu_written(&im);
    assert(im.gpu_first==101 && im.gpu_last==102);
    current=103; g_wb_mips=1;
    conditional=1;
    commit(1,102);  // another draw in this frame
    assert(stores==2 && im.wb_fence==102);
    g_wb_mips=1; commit(1,103);
    gpu_written(&im);
    dirty=1; g_wb_mips=1; commit(1,103);
    dirty=0; dead=1; g_wb_mips=1; commit(1,103);
    dead=0; im.refs=0; g_wb_mips=1; commit(1,103);
    assert(stores==2 && im.wb_fence==102);
    im.refs=1; failures=1; g_wb_mips=1; commit(1,103);
    assert(stores==3 && im.wb_fence==102);
    assert(g_ngw==2 && g_gw[1].seq==im.gw_seen && g_gw[1].kind==GW_OPAQUE);
    assert(!g_gw[0].value && g_gw[1].value);
    assert(g_gw[1].lo==(uintptr_t)&im && g_gw[1].hi-g_gw[1].lo==256 && !g_gw[1].fence);
    assert(g_ub_write_epoch==2);
    free(g_gw);
}
""")

    def test_dirty_published_chain_taken_over_before_paint(self):
        draw = (DM / "gfx/vk_android/vka_draw.c").read_text(encoding='utf-8')
        code = r"""
#define img_edges_forget(im) ((im)->edged = 0)
#include <assert.h>
#include <stdatomic.h>
#include <stdlib.h>
#include <string.h>
#include "vka_texlimit.h"
typedef int VkCommandBuffer;
typedef struct { uint64_t size; } layout;
typedef struct { uint64_t serial; uint8_t *mem; const void *pool; layout L; int has_layout; } tex_t;
typedef struct {
    uint8_t *mem;
    const void *pool, *span;
    layout L;
    uint64_t serial, mip_serial, mip_pgen, pgen, stamp, gw_seen, gpu_first, gpu_last, wb_fence, last_fence;
    int refs, edged, gpu_owned, gpu_again, gpu_until, gpu_pfb, sup_again, inited, cpu_dirty, wb_pending;
} vka_img;
static uint8_t storage[0x34600], gpu[sizeof storage], moved[sizeof storage];
static vka_img *g_live[1];
static int g_nlive=1, g_wb_mips, g_gml_none, busy, raw, unmapped, pinned, uploads, barriers, race, stores;
static uint64_t generation, done, current, live;
static struct { int ub_join, ub_shadows; } V;
enum { MIP_CONDITIONAL = 2 };
#define vka_tbuf_wrote(...) ((void)0)
#define vka_late_gpu(a,n) ((void)0)
#define vka_rp_fence() current
#define vka_done() done
#define img_pool_dead(im) 0
#define mip_candidate(im) 1
#define nvn_dirty_since_span(s,p,n,stamp) (generation > (stamp))
#define nvn_dirty_span(p,n) storage
#define nvn_pool_live(...) live
#define nvn_pool_try_use() (!busy && ++pinned)
#define nvn_pool_use(on) do { assert(!(on) && pinned==1); pinned--; } while (0)
#define dm_guest_unmapped(...) unmapped
#define gml_may_write(...) raw
#define pthread_mutex_lock(...) ((void)0)
#define pthread_mutex_unlock(...) ((void)0)
#define vka_barrier(cb) (barriers++)
#define vka_img_written(im,kind) (g_wb_mips=1)
static void upload_tracked(vka_img *im, const tex_t *t, int cb, int first) {
    assert(cb && !first && pinned && im->mem==t->mem && im->L.size==sizeof gpu);
    uploads++;
    im->stamp=generation;
    memcpy(gpu,t->mem,sizeof gpu);
    if (race) { t->mem[1]=0xdd; generation++; }
}
static int mip_store(int cb,vka_img *im,uintptr_t target,void *save) {
    assert(cb && target==(uintptr_t)im->mem && !save);
    memcpy(im->mem,gpu,sizeof gpu); stores++;
    return 1;
}
"""
        code += section("static void gpu_written(", "void vka_img_drawn(")
        code += section("enum { GW_COPY,", "uint64_t vka_ub_write_epoch(")
        code += section("static int gw_room(void) {", "\n") + "\n"
        code += section("void vka_img_written_at(", "// g_tmu held. A new view").split("\n}\n", 1)[1]
        code += section("static void mip_published(", "void vka_tex_writeback(")
        code += "static void commit(int cb, uint64_t fence) {\n"
        code += section("    // CPU copies bypass", "    pthread_mutex_unlock(&g_tmu);")
        code += "}\nstatic void bind(vka_img *im, const tex_t *t, int g_cb) {\n"
        start = draw.index("\n", draw.index("if (nl < layers) layers = nl;", draw.index('rt_peek("colour"')))
        code += draw[start:draw.index("        if (!im->gpu_first", start)]
        run_fixture(code + r"""
}
static void takeover(uint64_t original,uint64_t next,uint64_t published,uint64_t redraw) {
    memset(storage,0,sizeof storage); memset(gpu,0x55,sizeof gpu);
    live=2075; done=published; current=redraw; generation=2;
    vka_img im={.mem=storage,.L={sizeof storage},.pool=storage,.span=storage,.refs=1,.inited=1,
        .serial=original,.mip_pgen=live,.pgen=live,.stamp=1,.gpu_owned=1,.gpu_last=published,.wb_fence=published};
    tex_t t={.serial=next,.pool=storage,.mem=storage,.L=im.L};
    g_live[0]=&im; g_ngw=uploads=barriers=stores=0;
    bind(&im,&t,1);
    gpu[0]=0x7e; gpu_written(&im);
    commit(1,redraw);
    memcpy(moved,storage,sizeof moved);
    assert(moved[0]==0x7e && !moved[1] && !moved[sizeof moved-1]);
    assert(uploads==1 && stores==1 && !pinned && im.wb_fence==redraw);
    // Partial redraw keeps new CPU bytes. Binding alone never publishes.
    done=current++; t.serial++; storage[1]=0xa4; generation++;
    bind(&im,&t,1); commit(1,current);
    assert(uploads==2 && stores==1 && gpu[1]==0xa4);
    bind(&im,&t,1); gpu[0]=0x28; gpu_written(&im); commit(1,current);
    assert(uploads==2 && stores==2 && storage[0]==0x28 && storage[1]==0xa4);
    done=current++;
    storage[0]=0xba; generation++;
    bind(&im,&t,1);  // no refresh on a second bind of the same serial
    assert(uploads==2);
#define SKIP(change) do { vka_img copy=im; tex_t other=t; other.serial++; change; \
    bind(&copy,&other,1); assert(uploads==2 && !pinned && copy.stamp==im.stamp); } while (0)
    generation--;
    SKIP((void)0);
    generation++;
    SKIP(other.mem++);
    SKIP(other.L.size--);
    SKIP(copy.gpu_last++);
    SKIP(copy.wb_fence=0);
    SKIP(copy.mip_pgen++);
    SKIP(other.pool=storage+1);
    SKIP(other.serial=original);
    SKIP(other.has_layout=1);
    SKIP(done--); done++;
    SKIP(live++); live--;
    SKIP(busy=1); busy=0;
    SKIP(unmapped=1); unmapped=0;
    SKIP(raw=1); raw=0;
    SKIP(g_gw[0].seq=im.gw_seen+1); g_ngw=0;
#undef SKIP
    t.serial++; race=1;
    bind(&im,&t,1); race=0;
    bind(&im,&t,1); gpu[1]=0xff; gpu_written(&im); commit(1,current);
    assert(uploads==3 && !pinned && stores==2 && storage[1]==0xdd);
}
int main(void) {
    takeover(546572,559763,97823,99467);
    takeover(661886,689696,111953,115547);
    free(g_gw);
}
""")

    def test_published_storage_refreshes_only_older_views_after_completion(self):
        code = r"""
#include <assert.h>
#include <stdint.h>
#include <stdatomic.h>
#include <stdlib.h>
typedef struct { uint64_t size; } layout;
typedef struct { int serial, d; layout L; uint8_t *mem; } tex_t;
typedef struct {
    uint8_t *mem;
    layout L;
    int from_mem, gpu_owned, vpool, track, serial, d, loads;
    uint64_t mip_pgen, gw_seen;
    int watch;
} vka_img;
static vka_img *g_live[4];
static int g_nlive=4, g_live_gen=1, keep_sorted, mip_moves;
static struct { int ub_join, ub_shadows; } V;
static uint64_t completed;
typedef struct log_ { struct log_ *next; uint64_t fence; } gml_log;
static gml_log *g_gml_pending;
#define pthread_mutex_lock(...) ((void)0)
#define pthread_mutex_unlock(...) ((void)0)
#define vka_done() completed
#define VKA_ENV(...) keep_sorted
#define img_pool_dead(...) 0
#define VLOGQ(...) ((void)0)
#define rc_on() 0
#define rc_writes(...) ((void)0)
#define vka_tbuf_wrote(...) ((void)0)
#define vka_late_gpu(a,n) ((void)0)
#define upload_tracked(im, ...) ((im)->loads++)
#define upload_fill(im, ...) ((im)->loads++)
"""
        code += section("enum { GW_COPY,", "uint64_t vka_ub_write_epoch(")
        code += section("static int img_by_mem(", "static int gw_room(void) {")
        code += section("static int gw_room(void) {", "\n") + "\n"
        code += section("static void mip_published(", "void vka_tex_writeback(")
        code += section("void vka_tex_gw_commit(", "\n}") + "\n}\n"
        code += "static void retire(void) {\n"
        code += section("    if (g_ngw) {\n        // The images whose content", "    // Tracked images whose pages")
        run_fixture(code + r"""
}
int main(int argc,char **argv) {
    keep_sorted = atoi(argv[1]);
    uint8_t mem[128];
    vka_img producer={.mem=mem,.L={64},.from_mem=1,.gpu_owned=1,.mip_pgen=8};
    vka_img older={.mem=mem+32,.L={16},.from_mem=1,.track=1};
    vka_img current=older, neighbor=older;
    neighbor.mem=mem+64;
    g_live[0]=&producer;
    mip_published(&producer);
    vka_tex_gw_commit(11);
    current.gw_seen=producer.gw_seen;
    g_live[1]=&older; g_live[2]=&current; g_live[3]=&neighbor;
    completed=10; retire();
    assert(g_ngw==1 && !older.loads && producer.mip_pgen==8);
    completed=11; retire(); retire();
    assert(!g_ngw && older.loads==1 && !current.loads && !neighbor.loads);
    assert(producer.mip_pgen==8 && !producer.loads);
    // A second real writer to the same memory supersedes the producer.
    vka_img other=producer;
    mip_published(&other);
    vka_tex_gw_commit(12);
    retire();
    assert(g_ngw==1 && producer.mip_pgen==8);
    completed=12; retire();
    assert(!g_ngw && !producer.mip_pgen && !producer.loads && older.loads==2);
    assert(current.loads==1 && !neighbor.loads);
    free(g_gw);
}
""", args=(("0",), ("1",)))

    def test_mip_copy_requires_matching_storage_and_no_newer_writes(self):
        source = (DM / "gfx/vk_android/vka_mip_back.inc").read_text(encoding='utf-8')
        code = r"""
#include <assert.h>
#include <stdint.h>
#include <pthread.h>
#include "vka_texlimit.h"
#include <vulkan/vulkan_core.h>
typedef struct {
    const uint8_t *mem;
    struct { uint64_t size; } L;
    uint64_t mip_pgen, gw_seen;
    int from_mem, gpu_owned, vpool, watch;
} vka_img;
typedef struct { uint64_t lo, hi, seq; } gw_t;
typedef struct { int unused; } mip_snapshot;
static vka_img image = {(void *)0x40000, {0x34600}, 7, 2, 1, 1};
static unsigned copies;
static pthread_mutex_t g_tmu = PTHREAD_MUTEX_INITIALIZER;
#define nvn_pool_use(v) ((void)0)
#define img_pool_dead(i) 0
#define live_first(a,k) (&image) // a linear scan can return an unrelated image
#define live_next(i,a,k) NULL
#define mip_store(cb,im,dst,save) (++copies)
#define gw_add(...) ((void)0)
"""
        code += source[source.index("void vka_tex_gw_copy("):source.index("// The upload batch")]
        code += section("#define GW_TAKES(im)", "\n") + "\n"
        code += """
static void retire(gw_t *w) {
    vka_img *im = &image;
    if (!GW_TAKES(im) || (uintptr_t)im->mem >= w->hi) return;
    do {
        uint64_t a = (uintptr_t)im->mem;
""" + section("if (w->lo >= a + im->L.size || im->gw_seen", "if (keep && !GW_TAKES") + """
    } while (0);
}
int main(void) {
    VkCommandBuffer cb = (VkCommandBuffer)1;
    vka_tex_gw_copy(cb, 0x100000, 0x200000, 0x34600);
    vka_tex_gw_copy(cb, 0x40000, 0x200000, 0x34400);
    vka_tex_gw_copy(cb, 0x40000, 0x41000, 0x34600);
    assert(!copies);
    retire(&(gw_t){0x40000,0x40001,2});
    retire(&(gw_t){0x74600,0x74610,3});
    vka_tex_gw_copy(cb, 0x40000, 0x200000, 0x34600);
    assert(copies == 1);
    retire(&(gw_t){0x745ff,0x74610,4});
    vka_tex_gw_copy(cb, 0x40000, 0x200000, 0x34600);
    assert(copies == 1 && image.gpu_owned && !image.mip_pgen);
}
"""
        run_fixture(code)

    def test_mip_snapshot_only_supplies_the_current_copy(self):
        source = (DM / "gfx/vk_android/vka_mip_back.inc").read_text(encoding='utf-8')
        code = r"""
#include <assert.h>
#include <stdint.h>
#include <vulkan/vulkan_core.h>
typedef struct {
    uintptr_t mem;
    struct { uint64_t size; } L;
    struct { unsigned format; } d;
    unsigned w, h, levels, usage;
    VkImage img;
    uint64_t gw_seen;
} vka_img;
enum { GW_COPY, GW_OPAQUE };
typedef struct { uint64_t lo, hi, src, seq, fence; uint32_t kind, value; uint8_t *data; } gw_t;
static gw_t g_gw[2];
static int g_ngw, copies, g_gml_none;
#define vka_rp_fence() 45
#define vka_rp_cb() ((VkCommandBuffer)1)
#define vka_rp_is_open() 0
#define mip_candidate(im) 1
#define vka_barrier(cb) ((void)0)
#define gml_may_write(...) 0
static void copy(VkCommandBuffer cb, VkBuffer b, VkImage i, VkImageLayout layout, uint32_t n, const VkBufferImageCopy *r) {
    assert(n == 9 && r[8].bufferOffset == 2048);
    copies++;
}
static struct { PFN_vkCmdCopyBufferToImage vkCmdCopyBufferToImage; } vk = {copy};
"""
        code += source[source.index("typedef struct {\n    VkBuffer buf;"):source.index("static int mip_store(")]
        code += source[source.index("static const gw_t *mip_find("):]
        code += r"""
int main(void) {
    vka_img im = {8192, {0x34600}, {13}, 260, 260, 9, VK_IMAGE_USAGE_TRANSFER_DST_BIT};
    mip_snapshot snap = {0, 45, 260, 260, 9, 13};
    snap.regions[8].bufferOffset = 2048;
    g_gw[0] = (gw_t){8192, 8192+0x34600, 4096, 8, 0, GW_COPY, 0, (uint8_t *)&snap};
    g_ngw = 1;
    assert(!mip_restore(&im, (VkCommandBuffer)2)); // independent upload batch
    snap.fence--;
    assert(!mip_restore(&im, vka_rp_cb()));
    snap.fence++;
    g_gw[0].fence = 45;
    assert(!mip_restore(&im, vka_rp_cb()));
    g_gw[0].fence = 0;
    g_gw[0].hi--;
    assert(!mip_restore(&im, vka_rp_cb()));
    g_gw[0].hi++;
    im.d.format++;
    assert(!mip_restore(&im, vka_rp_cb()));
    im.d.format--;
    g_gw[1] = (gw_t){8191, 8193, 0, 9, 0, GW_OPAQUE};
    g_ngw++;
    assert(!mip_restore(&im, vka_rp_cb()) && !copies && !im.gw_seen);
    g_gw[1].hi = 8192;
    g_gml_none = 1;
    assert(!mip_restore(&im, vka_rp_cb()) && !copies && !im.gw_seen);
    g_gml_none = 0;
    assert(mip_restore(&im, vka_rp_cb()) && copies == 1 && im.gw_seen == 8);
}
"""
        run_fixture(code)

    def test_atlas_feedback(self):
        code = r"""
#include <assert.h>
#include "vka_poolslot.h"
#include <stdatomic.h>
static _Atomic uint32_t versions[4], *g_tver = versions;
enum { PFB_RING = 2 };
static vkps g_sv[1];
static struct { unsigned n; } g_pfb_r[PFB_RING];
static uint64_t now_ns(void) { return 20; }
"""
        code += section("enum { AO_POOL,", "static void atlas_start(")
        code += section("// DM_VK_ATLAS_OBSERVE.", "static void atlas_event(")
        code += section("static uint32_t atlas_ver(", "static void atlas_at(")
        run_fixture(code + r"""
int main(void) {
    atlas_image a[] = {{.serial=11}, {.serial=22}};
    g_ao.im = a; g_ao.n = 2; g_ao.start = 10; g_ao.end = 40;
    uint32_t bits = 1u << 3;
    g_pfb_r[0].n = g_pfb_r[1].n = sizeof bits;
    atlas_watch(3);
    vkps_put(g_sv, 3, &a[0], 11, NULL);
    atlas_feedback(0, &bits);  // pre-load copy
    assert(!a[0].first);
    atlas_capture(1);
    g_tver[3]++;
    vkps_put(g_sv, 3, &a[1], 22, NULL);  // ID reused before readback
    atlas_feedback(1, &bits);
    assert(a[0].count[AO_POOL] == 1 && a[0].read == 20 && a[0].first == 20);
    assert(!a[1].read && !a[1].first && g_ao.changed == 1);
    atlas_note(a + 1, AO_DIRECT, 40);
    assert(!a[1].first);
    vkps_free(g_sv);
    free(g_ao.slot);
}
""")

    def test_slots_of_destroyed_images(self):
        code = r"""
#include <assert.h>
#include <stdlib.h>
#include <vulkan/vulkan_core.h>
#include "vka_poolslot.h"
#include "vka_texlimit.h"
#define vksm_hslot(p, n) ((size_t)(p) % (n))
#define vka_atlas_on() 0
#define atlas_write(...) ((void)0)
#define vka_qtrace(...) ((void)0)
static int g_slots_incomplete;
static VkImageView expected;
#define VKA_ENV(k, d) (d)
#define VLOGQ(...) ((void)0)
enum { PFB_NULL = 2 };
typedef struct view_ent { VkImageView v; struct view_ent *next; } view_ent;
typedef int vka_imem, vka_imem_blkinfo;
typedef struct { view_ent *views; uint64_t serial; vka_imem m; uint32_t slots; } vka_img;
typedef struct { vka_img *im; } smap_ent;
static vkps g_sv[3];
static int slot_retire(void) { return 1; }
#define slot_dim(e) 1
#define vka_tbuf_pool_on() 0
#define vka_tex_id_is_buffer(id) 0
#define vka_placeholder_made(d) ((VkImageView)0)
static uint8_t st[8], *g_pfb_st = st;
static struct { void *img; } g_treg[8];
static int g_ntreg = 8, writes[3][8];
static VkDescriptorSet g_set = (VkDescriptorSet)1;
static struct { int null_desc; VkDriverId driver_id; VkDevice dev; } V = {.null_desc = 1};
static smap_ent remade;
static smap_ent *map_get(uint64_t s) { return s == 10 ? &remade : NULL; }
static void update(VkDevice d, uint32_t n, const VkWriteDescriptorSet *w, uint32_t c, const void *p) {
    (void)d; (void)c; (void)p;
    for (uint32_t i = 0; i < n; i++) { assert(w[i].pImageInfo->imageView == expected); writes[w[i].dstBinding][w[i].dstArrayElement]++; }
}
static struct { void (*vkUpdateDescriptorSets)(VkDevice, uint32_t, const VkWriteDescriptorSet *, uint32_t, const void *); } vk = {update};
"""
        code += section("static int atlas_view(", "void vka_atlas_draw(")
        code += section("static int u64_cmp(", "// The images kept past their release")
        code += section("typedef struct { const void *blk; vka_img *im;", "static drain_stats g_load_drain;")
        code += section("static int slot_put_locked(int b, int id, VkImageView v, uint64_t serial, vka_img *im, int why) {", "// DM_VK_POOL_HANDLES_LOG=")
        # Stop at the allocator. Early passes must reject bad slots before touching the layout.
        code += section("static int load_reserve(", "    int fit = vka_imem_plan(") + "    return 1;\n}\n"
        run_fixture(code + r"""
int main(void) {
    int a, b, c; VkImageView old = (VkImageView)&a, new = (VkImageView)&b, other = (VkImageView)&c;
    view_ent v = {new, NULL}; vka_img im = {&v}; remade.im = &im;
    vkps_put(&g_sv[0], 1, new, 10, NULL);    // evicted and made again: the new image has its texture's serial
    vkps_put(&g_sv[0], 2, old, 10, NULL);    // still the old image of that texture
    vkps_put(&g_sv[0], 3, other, 20, NULL);  // gone, no new image
    vkps_put(&g_sv[0], 4, other, 30, NULL);  // not destroyed
    vkps_put(&g_sv[2], 5, other, 20, NULL);  // a storage slot
    uint64_t gone[] = {20, 10};
    slots_clear_locked(gone, 2);
    assert(!writes[0][1] && g_sv[0].e[1].v == new && !(st[1] & PFB_NULL));
    assert(writes[0][2] == 1 && (st[2] & PFB_NULL));
    assert(writes[0][3] == 1 && (st[3] & PFB_NULL));
    assert(!writes[0][4] && vkps_serial(&g_sv[0], 4) == 30);
    assert(writes[2][5] == 1 && !st[5]);
    vkps_free(&g_sv[0]); vkps_free(&g_sv[2]);

    im.serial = 10;
    drain_ent e = {.im = &im}; drain_stats stats = {0};
    vkps_put(&g_sv[0], 1, new, 10, NULL);
    vkps_put(&g_sv[2], 2, new, 10, NULL);
    load_budget lim = {4, 8, 4096, 1, 1};
    assert(!load_reserve(&e, 1, NULL, &lim, &stats, 0) && stats.slot == 1);
    vkps_put(&g_sv[2], 2, new, 20, NULL);
    lim = (load_budget){4, 8, 4096, 2, 1};
    assert(!load_reserve(&e, 1, NULL, &lim, &stats, 0) && stats.slot == 2);
    vkps_put(&g_sv[2], 2, new, 10, NULL);
    lim = (load_budget){4, 8, 4096, 2, 1};
    assert(load_reserve(&e, 1, NULL, &lim, &stats, 0) && !lim.visits && !lim.writes);
    view_ent replacement = {old, NULL}; vka_img dest = {&replacement, 10};
    expected = old;
    assert(move_slots(&im, &dest, NULL));
    assert(writes[0][1] == 1 && writes[2][2] == 1 && g_sv[0].e[1].v == old && g_sv[2].e[2].v == old);
    vkps_free(&g_sv[0]); vkps_free(&g_sv[2]);
}
""")

    def test_pressure_returns_free_heap(self):
        mem = (DM / "gfx/vk_android/vka_mem.c").read_text(encoding='utf-8')
        self.assertIn("heap_pressure();", mem[mem.index("static void *maps_main("):mem.index("static void maps_start_once(")])
        code = r"""
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include "vka_lowram.h"
static int pressed, saver, step = -1, calls, reads;
static uint64_t now = 1;
static char msg[512];
#define VKA_ENV(k,d) (!strcmp(k, "DM_VK_RAM_SAVER") ? saver : step < 0 ? (d) : step)
#define VLOGQ(g,...) snprintf(msg, sizeof msg, __VA_ARGS__)
#define vka_strong_pressed() pressed
#define mono_ns() now
#define M_PURGE 42
static struct mallinfo { size_t fordblks, uordblks; } heap;
static struct mallinfo mallinfo(void) { reads++; return heap; }
static int mallopt(int op, int v) { assert(op == M_PURGE && !v); return ++calls; }
static int vkrs_status(uint64_t *a, uint64_t *w) { *a = (100 - calls) * VKTL_MIB; *w = 50 * VKTL_MIB; return 1; }
"""
        code += mem[mem.index("static void heap_pressure("):mem.index("static void *maps_main(")]
        code += r"""
int main(void) {
    heap.fordblks = 77 * VKTL_MIB;
    saver = 2; heap_pressure(); pressed = 1; saver = 1; heap_pressure();
    saver = 2; step = 0; heap_pressure(); assert(!reads && !calls);
    step = -1; heap.fordblks = 64 * VKTL_MIB - 1;
    heap_pressure(); assert(reads == 1 && !calls);
    heap.fordblks++; heap_pressure(); assert(calls == 1 && strstr(msg, "100.0 -> 99.0"));
    heap.fordblks = 175 * VKTL_MIB; now += 29999999999ull;
    heap_pressure(); assert(calls == 1);
    now++; heap_pressure(); assert(calls == 2);
    now += 60000000000ull; heap_pressure(); assert(calls == 2);   // same free memory
    heap.fordblks = 5 * VKTL_MIB; heap_pressure();
    heap.fordblks += 64 * VKTL_MIB - 1; heap_pressure(); assert(calls == 2);
    heap.fordblks++; heap_pressure(); assert(calls == 3);
    step = 32; now += 30000000000ull;
    heap.fordblks += 32 * VKTL_MIB; heap_pressure(); assert(calls == 4);
}
"""
        run_fixture(code)

    def test_quiet_staging(self):
        dev = (DM / "gfx/vk_android/vka_dev.c").read_text(encoding='utf-8')
        def part(first, end):
            start = dev.index(first)
            return dev[start:dev.index(end, start)]
        code = r"""
#include <assert.h>
#include <pthread.h>
#include <stdatomic.h>
#include <string.h>
#include "vka_hwm.h"
#define MB (1ull << 20)
typedef uint64_t VkDeviceSize, VkBuffer, VkDeviceMemory, VkSemaphore;
static int saver = 2, quiet_cap = -2, manual = -1;
#define VKA_ENV(k,d) (!strcmp(k, "DM_VK_SCRATCH_IDLE_MB") ? manual : !strcmp(k, "DM_VK_SCRATCH_QUIET_MB") ? (quiet_cap == -2 ? (d) : quiet_cap) : saver)
#define VKA_ENVF(k,d) (d)
#define VLOGQ(...) ((void)0)
#define now_ns() 10000000000ull
#define vka_done() 7
enum { VK_SUCCESS = 0, VK_ERROR_DEVICE_LOST = -4, VK_TIMEOUT = 2, VK_STRUCTURE_TYPE_SEMAPHORE_WAIT_INFO };
typedef int VkResult;
typedef struct { int type, semaphoreCount; VkSemaphore *pSemaphores; const uint64_t *pValues; } VkSemaphoreWaitInfo;
#define vka_device_lost(why) (hung = 1)
#define vka_hang_ns() 1000
#define vka_load_staging() 1
#define VRED(...) ((void)0)
static int hung, timeout_on_query, query_error;
static struct { int dev; } V;
static int counter(int dev, VkSemaphore sem, uint64_t *value) {
    if (timeout_on_query) hung = 1;
    *value = query_error ? UINT64_MAX : 3;
    return query_error;
}
static uint64_t waited; static int wait_error;
static int wait_upload(int dev, const VkSemaphoreWaitInfo *wi, uint64_t timeout) {
    assert(!hung && *wi->pValues > waited);   // never wait twice for the same completed batch
    if (wait_error) return wait_error;
    waited = *wi->pValues;
    return VK_SUCCESS;
}
static struct { typeof(&counter) vkGetSemaphoreCounterValue; typeof(&wait_upload) vkWaitSemaphores; } vk = {counter, wait_upload};
#define vka_hung() hung
"""
        code += part("typedef struct sblk {", "static sblk *sblk_new(")
        code += part("static vkhw g_hwm;", "static void sblk_free(")
        code += r"""
static void sblk_free(sblk *b) {
    assert(b->size && b->fence && sblk_idle(b, vka_done(), up_done()));
    g_scratch_bytes -= b->size; b->size = 0;
}
"""
        code += part("static sblk *g_ready;", "// Ready blocks:")
        code += r"""
static int refuse, asked; static sblk made_block = {.size = 1};
static sblk *sblk_new(VkDeviceSize n, int indices) { return asked++ < refuse ? NULL : &made_block; }
#define nanosleep(...) ((void)0)
"""
        code += part("static sblk *sblk_again(", "// Keep the usual allocator's")
        code += part("static void retire(int c,", "// ---------- Upload batches")
        code += part("static uint64_t g_n_ubatch,", "int vka_up_on(")
        code += part("void vka_up_throttle(", "void vka_up_stats(")
        code += r"""
static void refused(void) {   // a block the driver refused: what the GPU is done with goes back first, what it still reads stays
    sblk uploading = {.up = 1, .size = 16*MB, .fence = 4}, done = {.next = &uploading, .size = 16*MB, .fence = 7};
    g_utl = 1; g_busy = &done; g_scratch_bytes = 32*MB;
    timeout_on_query = 1; assert(!sblk_again(MB, 0) && !asked && done.size && g_busy == &done);   // the GPU hung at that very reading: nothing is given back
    hung = timeout_on_query = 0;
    assert(sblk_again(MB, 0) == &made_block && asked == 1 && !done.size && g_busy == &uploading && uploading.size);
    g_busy = NULL; g_scratch_bytes = 0;
}
int main(void) {
    refused();
    g_utl = 1; query_error = 1; assert(up_done() == 0); query_error = 0;
    sblk b[16] = {0};
    for (int i = 0; i < 16; i++) {
        b[i].size = i < 13 ? 4*MB : 16*MB;
        g_scratch_bytes += b[i].size;
        if (i < 14) { b[i].fence = 7; b[i].next = g_busy; g_busy = &b[i]; }
        else { b[i].next = g_ready; g_ready = &b[i]; g_ready_bytes += b[i].size; }
    }
    b[13].up = 1; b[13].fence = 3;   // retired upload
    b[12].up = 1; b[12].fence = 4;   // still in flight even though done is 7
    vka_scratch_pressure(1, 0); retire(0, 8); assert(g_scratch_bytes == 100*MB);
    quiet_cap = -1; vka_scratch_pressure(1, 100); retire(0, 8); assert(g_scratch_bytes == 100*MB);
    quiet_cap = -2; manual = 32; vka_scratch_pressure(1, 200); retire(0, 8); assert(g_scratch_bytes == 100*MB);
    manual = -1; saver = 1; vka_scratch_pressure(1, 300); retire(0, 8); assert(g_scratch_bytes == 100*MB);
    saver = 2; timeout_on_query = 1; vka_scratch_pressure(1, 350); retire(0, 8);
    assert(hung && g_scratch_bytes == 100*MB && b[12].size);
    hung = timeout_on_query = 0;
    saver = 2; vka_scratch_pressure(1, 400); retire(0, 8);
    assert(g_scratch_bytes == 44*MB && !b[13].size && b[12].size && g_ready_bytes == 32*MB);
    sblk open = {.size=4*MB}, upload = {.size=4*MB};
    g_open[0] = &open; g_open[1] = &upload; g_scratch_bytes += 8*MB;
    quiet_cap = 0; vka_scratch_pressure(1, 400); retire(0, 8);
    assert(g_scratch_bytes == 52*MB);   // do not churn within the same quiet interval
    vka_scratch_pressure(1, 500); retire(0, 9);
    assert(g_scratch_bytes == 44*MB && open.size && upload.size && b[12].size && g_ready == &b[15]);

    // A failed counter read cannot undo a successful wait or authorize a free.
    sblk first = {.size=32*MB, .up=1, .fence=5}, second = {.size=32*MB, .up=1, .fence=6, .next=&first};
    first.next = g_busy; g_busy = &second; g_scratch_bytes += 64*MB; query_error = -1;
    vka_up_throttle(); assert(waited == 5 && g_n_uwait == 2 && !hung);   // batches 4 and 5
    vka_up_throttle(); assert(waited == 5 && g_n_uwait == 2 && !hung);   // next miss, same completed batches
    assert(up_wait(4) && g_n_uwait == 2);   // a slot comes round again
    wait_error = VK_TIMEOUT;
    assert(!up_wait(6) && !up_wait(6) && waited == 5 && g_n_uwait == 4);   // neither wait proves completion
    wait_error = 0;
    // Device loss on the upload query also bars freeing ordinary staging.
    first.up = 0; query_error = VK_ERROR_DEVICE_LOST;
    vka_scratch_pressure(1, 600); retire(0, 10);
    assert(hung && first.size && second.size && g_scratch_bytes == 108*MB);
    hung = 0;
    assert(up_wait(6) && hung && waited == 5);
}
"""
        run_fixture(code)

    def drain_fixture(self, operations):
        code = r"""
#include <assert.h>
#include <stdatomic.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "vka_texlimit.h"
#include "vka_poolslot.h"
#define MB (1ull << 20)
#define VK_MAX_MEMORY_TYPES 32
#define VK_NULL_HANDLE NULL
typedef const void *VkImageView;
typedef struct view_ent { struct view_ent *next; VkImageView v; int f; } view_ent;
typedef int VkCommandBuffer;
typedef int VkImage;
typedef struct { void *blk; int z; } vka_imem;
typedef struct { vka_imem m; int gpu_owned, nkids, refs, smap_n, is_video, holds;
                 uint64_t pfb_frame, last_frame, last_fence, first_fence, bytes, serial; view_ent *views; const void *pool;
                 VkImage img; uint32_t usage, aspect, w, h, depth, levels, layers; } vka_img;
#define VKA_SMAP_IM vka_img
#include "vka_smap.h"
static vkps g_sv[3];
static int g_set = 1;
static void move_slot(int b, uint32_t id, VkImageView view, uint64_t serial) {
    assert(vkps_put(&g_sv[b], id, view, serial, NULL));
}
typedef struct { uint32_t runs, type; uint64_t used, room; int spare; } vka_imem_blkinfo;
static vktl_load g_img_load;
static _Atomic uint64_t g_stage_until;
static uint64_t g_load_end_ns, now = 1, fence = 9, done = 7, g_img_bytes, g_img_evict_b, g_img_evict_n;
static int g_slots_incomplete, g_nlive = 2, moves, fit, switch_on = 1;
static _Atomic int g_tgen;
#define memo_flush() (g_tgen++)
static vka_img *g_live[10];
static int attempts, bounded_pass;
static uint64_t queued, completed;
#define vka_tick_queued() queued
#define vka_tick_done() completed
static struct { int cap, drain_freed; } g_img_saver;
static vktl_psi g_psi;
static int strong, early_on = -1;
#define VKA_ENV(k, d) (!strcmp(k, "DM_VK_RAM_SAVER") ? strong : !strcmp(k, "DM_VK_IMG_LOAD_PACK") && early_on >= 0 ? early_on : strcmp(k, "DM_VK_IMG_LOAD_DRAIN") ? (d) : switch_on)
#define now_ns() now
#define vka_rp_prep_fence() fence
#define vka_done() done
static uint64_t vka_imem_returns(uint64_t *p, uint64_t *i) { if (p) *p = 0; if (i) *i = 0; return 0; }
static uint64_t slack_bytes = 16*MB, used = 5*MB;
#define vka_imem_slack() slack_bytes
#define vka_imem_blk_info(m, b) (*(b) = (vka_imem_blkinfo){2, 0, used, 8*MB-used})
#define img_keep_frames_env() 300
#define dm_movie_playing() 0
#define img_movable(im) (!(im)->holds)
#define img_unmovable(im) 0
#define MV_NWHY 1
static const char *g_mv_why[] = {"held"};
#define redirty_id(...) abort()
#define redirty_ids(...) abort()
#define prune_ids_gather(...) 0
#define VLOGQ(...) ((void)0)
"""
        code += section("typedef struct { vka_img *im; uint64_t last;", "} prune_ent;") + "} prune_ent;\n"
        code += section("typedef struct { uint32_t k, id; } rd_pair;", "static int rdp_cmp")
        code += section("typedef struct { const void *blk; vka_img *im;", "// Whether an image may")
        code += section("static int drain_view(drain_slots *slots, uint64_t serial, VkImageView old, VkImageView replacement) {", "// DM_VK_POOL_HANDLES_LOG")
        code += section("static int drain_slots_ok(", "// At submission start under")
        code += section("static void stage_update(", "static vktl_load g_img_load;")
        return code + operations + section("static int load_drain_tick(", "static void vka_tex_prune_locked(")

    def test_ordinary_drain(self):
        code = self.drain_fixture(r"""
static int marked;
#define vka_rp_image_move() (++marked)
static int evicted, avoided, block, made, failed, freed, barriers, handles[4], pack, finished, changed_size;
enum { VKA_PACK_CANCEL, VKA_PACK_LOAD, VKA_PACK_IDLE };
#define vka_imem_plan(src, plan, n) (assert(pack && (n) == 2), (plan)[0].blk = (plan)[1].blk = &pack, ++attempts)
#define vka_imem_finish(src, plan, n, how) (finished = (how))
#define vka_barrier(cb) (++barriers)
#define vka_imem_avoid(a, n) (avoided = (n))
#define img_evict_(...) (++evicted)
#define VIEWS(im) ((im)->views)
typedef struct { uint64_t size; } VkMemoryRequirements;
typedef struct { uint32_t aspect, level, base, layers; } VkImageSubresourceLayers;
typedef struct { VkImageSubresourceLayers src; int a[3]; VkImageSubresourceLayers dst; int b[3]; uint32_t extent[3]; } VkImageCopy;
#define image_create_handle(im, out) (assert((im)->usage == 7), *(out) = ++made, 0)
#define vka_imem_bind_move(img, plan) (assert(!avoided && (plan)->blk == &pack), 1)
#define vka_mem_type(...) 0
#define vka_imem_bind_kind(img, mt, mr, kind, out) (assert(avoided && !changed_size), (out)->blk = &block, 0)
#define image_create_view(n, fmt, t, asp, l, nl, a, na, swz, out) (assert((n)->usage == 7), *(out) = &handles[fmt], (fmt) == failed)
#define vka_img_barrier(...) ((void)0)
#define vka_fence_last() (fence + 2)
#define img_let(n, f) (assert((f) == (pack ? fence : fence + 3)), free(n))
#define img_kids_to(im, n) ((void)0)
static void requirements(int dev, VkImage img, VkMemoryRequirements *mr) { mr->size = MB + changed_size; }
static void copy(int cb, VkImage old, int l, VkImage dst, int r, uint32_t count, VkImageCopy *c) {
    assert(dst != old && count == 2 && c[1].src.layers == 6 && c[1].extent[0] == 32);
    moves++;
}
#define VK_IMAGE_LAYOUT_GENERAL 1
static struct { int dev; } V;
static struct { typeof(&requirements) vkGetImageMemoryRequirements; typeof(&copy) vkCmdCopyImage; } vk = {requirements, copy};
static void img_destroy(vka_img *n) {
    assert(n->m.blk == (pack || changed_size ? NULL : &block));
    while (n->views) { view_ent *v = n->views; n->views = v->next; free(v); freed++; }
    free(n);
}
""" + section("static vka_img *move_create(", "static int g_slots_incomplete;") +
            section("static int img_move(", "// Follow the cache's load edges"))
        run_fixture(code + r"""
int main(void) {
    // An ordinary, more than half empty block with two live images.
    vka_img a = {.m.blk=&a, .bytes=MB, .gpu_owned=1, .usage=7, .levels=2, .layers=6, .w=64}, b = a;
    g_live[0] = &a; g_live[1] = &b;
    g_img_bytes = used = 2*MB; slack_bytes = 300*MB;
    done = 10; fence = 12; img_drain_blocks(1, 1);   // 11 parked whole, 12 went first
    fence = 11; img_drain_blocks(60, 1); assert(!moves && !evicted);
    done = 12; fence = 13; img_drain_blocks(61, 1); assert(moves == 2 && !avoided);
    done = 13; fence = 14; queued = 1;   // a previous part of this fence is still running
    img_drain_blocks(121, 1); assert(moves == 2);
    completed = 1; img_drain_blocks(122, 1); assert(moves == 4);
    done = 14; fence = 15; g_slots_incomplete = 1;
    img_drain_blocks(182, 1); assert(moves == 4);
    // Timeout still frees a block consisting entirely of cold CPU images.
    a.gpu_owned = b.gpu_owned = 0; a.last_frame = b.last_frame = 1;
    img_drain_blocks(600, 1);
    assert(moves == 4 && evicted == 2 && !avoided && !attempts && g_tgen == 2);

    // A foreign view keeps the whole mixed block, including the cold image.
    g_slots_incomplete = 0; b.gpu_owned = 1; b.serial = 42;
    view_ent v = {.v=&b, .f=2}, unused = {&v, &evicted, 3}, first = {&unused, &block, 1}; b.views = &first;
    vkps_put(&g_sv[0], 3, &block, 42, NULL);
    vkps_put(&g_sv[0], 7, &b, 42, NULL);
    vkps_put(&g_sv[0], 32767, &b, 42, NULL);
    vkps_put(&g_sv[2], 9, &b, 17, NULL);
    img_drain_blocks(660, 1); assert(moves == 4 && evicted == 2);
    vkps_put(&g_sv[2], 9, &b, 42, NULL);
    vkps_put(&g_sv[0], 5, &b, 17, NULL);
    img_drain_blocks(720, 1); assert(moves == 4 && evicted == 2);
    vkps_put(&g_sv[0], 5, &a, 17, NULL);   // unrelated handle
    // A failed second view leaves the old views intact, with no copy or descriptor write.
    int old = b.img; a.gpu_owned = 1; failed = 2;
    img_drain_blocks(780, 1);
    assert(moves == 5 && freed == 1 && b.img == old && b.views == &first && g_sv[0].e[3].v == &block && g_sv[2].e[9].v == &b);
    failed = 0;
    img_drain_blocks(840, 1); assert(moves == 7 && evicted == 2 && b.first_fence == 15 && b.last_fence == 15);
    assert(b.views->v == &handles[1] && b.views->next->v == &handles[2] && !b.views->next->next);
    assert(g_sv[0].e[3].v == &handles[1] && g_sv[0].e[5].v == &a);
    assert(g_sv[0].e[7].v == &handles[2] && g_sv[2].e[9].v == &handles[2]);
    assert(g_sv[0].e[32767].v == &handles[2] && g_img_bytes == 2*MB);
    assert(barriers == 4 && g_tgen == barriers && marked == moves);
    changed_size = 1; img_drain_blocks(900, 1); changed_size = 0;
    assert(moves == 7 && g_img_bytes == 2*MB && g_tgen == barriers && !avoided);
    free(b.views->next); free(b.views);

    // Before load confirmation Strong must still reserve both images, including the unused view.
    slack_bytes = 40*MB;   // (above the cap the ordinary drain goes first)
    b.views = &first; pack = 1; strong = 2; g_img_load.frame = 841; g_psi.pressed = 1;
    vkps_put(&g_sv[0], 3, &block, 42, NULL);
    vkps_put(&g_sv[0], 7, &b, 42, NULL);
    vkps_put(&g_sv[0], 32767, &b, 42, NULL);
    vkps_put(&g_sv[2], 9, &b, 42, NULL);
    failed = 3; finished = -1;
    img_drain_blocks(910, 1);
    assert(attempts == 1 && finished == VKA_PACK_CANCEL && moves == 7 && b.views == &first && g_sv[0].e[3].v == &block);
    assert(marked == moves);
    failed = 0; img_drain_blocks(925, 1);
    assert(attempts == 2 && finished == VKA_PACK_LOAD && moves == 9 && marked == moves && a.m.blk == &pack && b.m.blk == &pack);
    assert(b.views->next->v == &handles[3] && g_sv[0].e[3].v == &handles[1] && g_sv[2].e[9].v == &handles[2]);
    free(b.views->next->next); free(b.views->next); free(b.views);
    vkps_free(&g_sv[0]); vkps_free(&g_sv[2]);
}
""")

    def test_load_drain(self):
        code = self.drain_fixture(r"""
#define load_reserve(e, n, dst, budget, stats, idle) (++attempts, bounded_pass = (budget)->bounded, assert((n) == 2), \
    assert(!bounded_pass || ((budget)->images == 4 && (budget)->views == 8 && (budget)->visits == 262144 && (budget)->writes == 8)), \
    (dst)[0] = (e)[0].im, (dst)[1] = (e)[1].im, fit)
#define vka_barrier(cb) assert(moves % 2 == 0)
#define vka_imem_avoid(...) abort()
#define img_move(im, cb, dst, slots) (assert((im) == (dst)), ++moves)
#define img_evict_(...) abort()
""")
        code += r"""
int main(void) {
    // One cold CPU and one GPU image, in a more than half full block below the normal cap.
    vka_img a = {.m.blk=&a, .bytes=2*MB, .last_frame=1}, b = {.m.blk=&a, .bytes=3*MB, .gpu_owned=1};
    g_live[0] = &a; g_live[1] = &b;
    strong = 2;
    vktl_load next = {.frame = 400, .made = 8*MB};
    stage_update(&next, 23*MB, now); assert(!vka_load_staging());
    stage_update(&next, 24*MB, now); assert(vka_load_staging() && !next.on);
    next.frame = 0; stage_update(&next, 24*MB, now);
    now += 2000000000; assert(vka_load_staging());
    next.frame = 480; stage_update(&next, 40*MB, now);
    now += 2000000000; assert(vka_load_staging());
    strong = 0; assert(!vka_load_staging());
    g_img_load.on = 1;
    switch_on = 0; img_drain_blocks(500, 1); assert(!g_load_drain.start);
    switch_on = 1; fit = 1; img_drain_blocks(501, 1); assert(g_load_drain.start && !moves);
    fence = 8; img_drain_blocks(502, 1); assert(!moves);  // 9 already started
    done = 9; fence = 10; fit = 0; img_drain_blocks(503, 1); assert(!moves);
    fit = 1; img_drain_blocks(506, 1); assert(moves == 2 && g_tgen == 1);
    g_img_load.on = 0; g_load_end_ns = now; stage_update(&g_img_load, 0, now); now += 2000000000;
    img_drain_blocks(507, 1); assert(g_load_drain.start && moves == 2 && g_stage_until > now);
    img_drain_blocks(509, 1); assert(moves == 4 && g_load_drain.copied == 10*MB);
    now += 1000000000; stage_update(&g_img_load, 0, now); img_drain_blocks(512, 1); assert(!g_load_drain.start && moves == 4 && !g_stage_until);
    strong = 2; slack_bytes = 96*MB;
    img_drain_blocks(600, 1); assert(moves == 4);   // oversized source
    used = MB; g_live[0]->bytes = g_live[1]->bytes = MB/2;
    g_img_load.frame = 605; img_drain_blocks(660, 1); assert(moves == 4);   // pending load
    g_img_load.frame = 0; g_slots_incomplete = 1;
    img_drain_blocks(720, 1); assert(moves == 4);
    g_slots_incomplete = 0; img_drain_blocks(780, 1); assert(moves == 6 && !g_load_drain.copied);
    img_drain_blocks(781, 1); assert(moves == 6);
    // Even two blocks that would fit together in the copy budget take two passes.
    used = MB / 2; a.bytes = b.bytes = MB / 4;
    vka_img c = a, d = b; c.m.blk = d.m.blk = &c;
    g_live[2] = &c; g_live[3] = &d; g_nlive = 4;
    img_drain_blocks(840, 1); assert(moves == 8);
    vka_img extra[6];
    for (int i = 0; i < 6; i++) {
        extra[i] = a; extra[i].m.blk = &extra[i & ~1]; g_live[i + 4] = &extra[i];
    }
    g_nlive = 10; attempts = fit = 0;
    img_drain_blocks(900, 1); assert(moves == 8 && attempts == 4);
    // Sustained pressure before the first wave of images. Both normal and
    // GPU images must move together, with neither eligible for eviction.
    g_nlive = 2; fit = 1; g_img_load.frame = 901;
    img_drain_blocks(961, 1); assert(!g_load_drain.start);
    g_psi.pressed = 1; early_on = 0;
    img_drain_blocks(962, 1); assert(!g_load_drain.start);
    early_on = 1; switch_on = 0;
    img_drain_blocks(963, 1); assert(!g_load_drain.start);
    switch_on = 1; g_slots_incomplete = 1;
    img_drain_blocks(964, 1); assert(g_load_drain.incomplete && moves == 8);
    g_slots_incomplete = 0; done = 8;
    img_drain_blocks(965, 1); assert(!g_load_drain.busy && moves == 8);   // last regular pass at 961
    img_drain_blocks(979, 1); assert(g_load_drain.busy == 1 && moves == 8);
    img_drain_blocks(980, 1); assert(g_load_drain.busy == 1);
    done = 9;
    img_drain_blocks(993, 1); assert(moves == 8);
    img_drain_blocks(994, 1); assert(moves == 10 && !g_img_load.on && bounded_pass);
    img_drain_blocks(1008, 1); assert(moves == 10);
    slack_bytes = 32*MB - 1;
    img_drain_blocks(1009, 1); assert(moves == 10);
    slack_bytes = 32*MB; a.bytes = b.bytes = 3*MB;
    img_drain_blocks(1024, 1); assert(moves == 10 && g_load_drain.budget);
    g_img_load.on = 1;
    img_drain_blocks(1027, 1); assert(moves == 12 && !bounded_pass);
    g_img_load.on = g_img_load.frame = 0;
    img_drain_blocks(1028, 1); assert(!g_load_drain.start);
    // A pending load must not suppress the ordinary drain's timeout.
    g_img_load.frame = 1030; slack_bytes = 257*MB; done = 8;
    uint64_t timeouts = g_drain_mv_timeout;
    img_drain_blocks(1150, 1);
    assert(!g_load_drain.start && g_drain_mv_timeout == timeouts + 1 && moves == 12);
}
"""
        run_fixture(code)

    def test_load_block_fit(self):
        vk = DM / "gfx/vk_android"
        mem = (vk / "vka_imgmem.c").read_text(encoding='utf-8')
        def part(first, end):
            start = mem.index(first)
            return mem[start:mem.index(end, start)]
        code = r"""
#include <assert.h>
#include <pthread.h>
#include <vulkan/vulkan_core.h>
#include "vka_extents.h"
#include "vka_imgspare.h"
#include "vka_zshare.h"
static int saver = 2;
#define VKA_ENV(k,d) (!strcmp(k, "DM_VK_RAM_SAVER") ? saver : (d))
#define VRED_ONCE(...) abort()
#define dedicated_free(m) abort()
static vkz_tab Z;
static struct { VkDevice dev; VkPhysicalDeviceProperties props; } V;
static void release(VkDevice dev, VkDeviceMemory dm, void *a) {}
static struct { typeof(&release) vkFreeMemory; } vk = {release};
"""
        code += next(line for line in (vk / "vka.h").read_text(encoding='utf-8').splitlines() if "} vka_imem;" in line) + "\n"
        code += next(line for line in (vk / "vka.h").read_text(encoding='utf-8').splitlines() if "VKA_PACK_IDLE" in line) + "\n"
        code += part("#define UNIT", "// Allocations made")
        code += part("static int take(", "// Recheck the driver")
        code += part("static void block_release(", "// For the stats line:")
        code += r"""
static iblock *block(void) {
    iblock *b = calloc(1, sizeof *b);
    b->dm = (VkDeviceMemory)b; b->next = g_blocks[0]; g_blocks[0] = b; S.blocks++;
    assert(vke_init(&b->free, 16)); return b;
}
static vka_imem run(iblock *b, int n, int align) {
    VkMemoryRequirements mr = {.size = n * UNIT}; vka_imem m = {0};
    assert(take(b, 0, n, align, &mr, &m)); return m;
}
int main(void) {
    V.props.limits.maxMemoryAllocationCount = UINT32_MAX;
    assert(BLOCK == 4ull << 20);
    saver = 0;
    assert(BLOCK == 4ull << 20);   // a live change must leave the existing unit counts alone
    iblock edge = {0};
    assert(vke_init(&edge.free, BLOCK / UNIT));
    vka_imem body = run(&edge, BLOCK / UNIT - 16, 16);
    vka_imem tail = run(&edge, 16, 16), over;
    assert(tail.off + tail.size == BLOCK && tail.off % 4096 == 0);
    assert(!take(&edge, 0, 1, 1, &(VkMemoryRequirements){.size = UNIT}, &over));
    assert(!give_run(&body) && !give_run(&tail) && vke_empty(&edge.free) && !S.runs);
    vke_fini(&edge.free);
    iblock *a = block(), *b = block();
    vka_imem x = run(a, 4, 1), y = run(a, 2, 4), dst[2] = {0};
    vka_imem p = run(b, 6, 1), q = run(b, 1, 1), r = run(b, 2, 1);
    const vka_imem *src[] = {&x, &y};
    // Seven free units, six needed, but alignment pushes the second past the end.
    assert(!vka_imem_plan(src, dst, 2));
    assert(!a->draining && b->free.used == 9 && S.runs == 5 && S.req_bytes == 15 * UNIT);
    assert(vka_imem_plan(src, dst, 2) == -1);
    vka_imem_free(&r);
    assert(vka_imem_plan(src, dst, 2) == 1 && dst[1].off == 12 * UNIT);
    vka_imem_finish(&x, dst, 2, 0);  // e.g. failed view creation
    assert(!a->draining && b->free.used == 7 && vka_imem_plan(src, dst, 2) == -1);
    vka_imem_free(&q);
    assert(vka_imem_plan(src, dst, 2) == 1);
    vka_imem_finish(&x, dst, 2, 1);
    vka_imem_free(&x); assert(avoided(a));
    vka_imem_free(&y); assert(!avoided(a) && S.blocks == 2);
    VkMemoryRequirements mr = {.size = 5 * UNIT};
    assert(place(NULL, 0, 0, 5, 1, &mr, &x) && x.blk == a);
    vka_imem_free(&x); vka_imem_free(&p); vka_imem_free(&dst[0]); vka_imem_free(&dst[1]);
    assert(S.blocks == 1 && S.freed == 1 && !S.runs);
    assert(S.returned == 4ull << 20);
    // The first move left the spare. With that spare present, a second
    // source is returned, but only when its last old image retires.
    assert(!S.packed);
    iblock *c = block(), *d = block();
    x = run(c, 1, 1); y = run(c, 1, 1); p = run(d, 12, 1);
    assert(vka_imem_plan(src, dst, 2) == 1);
    vka_imem_finish(&x, dst, 2, VKA_PACK_LOAD);
    uint64_t packed;
    vka_imem_free(&x); assert(vka_imem_returns(&packed, NULL) == BLOCK && !packed);
    vka_imem_free(&y); assert(vka_imem_returns(&packed, NULL) == 2 * BLOCK && packed == BLOCK);
    vka_imem_free(&p); vka_imem_free(&dst[0]); vka_imem_free(&dst[1]);
    assert(S.blocks == 1 && !S.runs && S.packed == BLOCK);
    block_release(a);
}
"""
        run_fixture(code)

    @staticmethod
    def image_memory(real=False):
        """vka_imgmem.c's blocks over a driver that counts allocations; real: with the memory of larger images (dedicated, its spares and the space in blocks) instead of none"""
        vk = DM / "gfx/vk_android"
        mem, hdr = (vk / "vka_imgmem.c").read_text(encoding='utf-8'), (vk / "vka.h").read_text(encoding='utf-8').splitlines()
        def part(first, end):
            start = mem.index(first)
            return mem[start:mem.index(end, start)]
        code = r"""
#include <assert.h>
#include <pthread.h>
#include <stdatomic.h>
#include <time.h>
#include <unistd.h>
#include <vulkan/vulkan_core.h>
#include "vka_extents.h"
#include "vka_imgspare.h"
#include "vka_bigahead.h"
#include "vka_zshare.h"
static uint64_t avail_mb = 8192;
static void vka_ram_now(uint64_t *t, uint64_t *a) { *t = 16ull << 30; *a = avail_mb << 20; }
static _Atomic int on = 1, fail, refuse_once, made, mine, live; static pthread_t self;
static int hole_mb = 16;
#define VKA_ENV(k,d) (!strcmp(k, "DM_VK_IMGMEM_READY") ? on : !strcmp(k, "DM_VK_IMGMEM_BLOCK_MB") ? BLOCK_MB : !strcmp(k, "DM_VK_IMGMEM_HOLE_MB") ? hole_mb : (d))
#define VRED_ONCE(...) abort()
#define VLOGQ(...) ((void)0)
#define pthread_setname_np(...) ((void)0)
#define anon_hint() NULL
static uint64_t skip_ns;
static uint64_t now_ns(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return t.tv_sec * 1000000000ull + t.tv_nsec + skip_ns; }
static vkz_tab Z;
static struct { VkDevice dev; VkPhysicalDeviceProperties props; uint64_t max_alloc; } V;
static void release(VkDevice dev, VkDeviceMemory dm, void *a) { live--; }
static VkResult allocate(VkDevice d, const VkMemoryAllocateInfo *ai, const void *a, VkDeviceMemory *m) {
    usleep(20000); if (fail || atomic_exchange(&refuse_once, 0)) return VK_ERROR_OUT_OF_DEVICE_MEMORY;
    live++; mine += pthread_equal(self, pthread_self()) != 0; *m = (VkDeviceMemory)(uintptr_t)++made; return VK_SUCCESS;
}
static VkResult bind(VkDevice d, VkImage i, VkDeviceMemory m, VkDeviceSize o) { return VK_SUCCESS; }
static struct { typeof(&release) vkFreeMemory; typeof(&allocate) vkAllocateMemory; typeof(&bind) vkBindImageMemory; } vk = {release, allocate, bind};
"""
        code += next(line for line in hdr if "} vka_imem;" in line) + "\n"
        code += next(line for line in hdr if "VKA_PACK_IDLE" in line) + "\n"
        code += part("#define UNIT", "void vka_imem_made(")
        code += "VkResult vka_imem_bind_kind(VkImage, uint32_t, const VkMemoryRequirements *, int, vka_imem *);\nvoid vka_imem_free(vka_imem *);\n"
        if real:
            code += "#include <math.h>\n#define VKA_ENVF(k, d) (d)\n#define vka_load_staging() 0\n#define wants_dedicated(img) ((img) != VK_NULL_HANDLE)\n"
            code += part("static int sharable(", "// With RAM saver on") + part("static vksp_tab g_sp, g_sps;", "static int take(")
        else:
            code += "#define dedicated_free(m) abort()\n#define dedicated(...) VK_ERROR_OUT_OF_DEVICE_MEMORY\n#define sharable(...) 1\nstatic int place(const iblock *, uint32_t, int, uint32_t, uint32_t, const VkMemoryRequirements *, vka_imem *);\n"
        code += part("static int take(", "// Recheck the driver")
        code += part('// "Block made ahead"', "// Zero-shared memory (")
        code += part("static void block_release(", "// For the stats line:")
        code += part("static int ready_drop(void) {", "// The block an image's memory is in")
        return code + r"""
static void settle(void) { pthread_mutex_lock(&g_imu); while (g_making) pthread_cond_wait(&g_rdcv, &g_imu); pthread_mutex_unlock(&g_imu); }
"""

    def test_block_made_ahead(self):
        code = "#define BLOCK_MB 4\n" + self.image_memory() + r"""
static vka_imem image(void) {   // a quarter of a block
    vka_imem m; VkMemoryRequirements mr = {.size = 1 << 20, .alignment = 4096};
    assert(!vka_imem_bind_kind(VK_NULL_HANDLE, 0, &mr, 0, &m)); return m;
}
int main(void) {
    self = pthread_self();
    vka_imem m[16];
    m[0] = image(); assert(mine == 1); settle(); assert(made == 2 && S.blocks == 2 && S.ahead == 1);
    for (int i = 1; i < 16; i++) m[i] = image();   // faster than the helper: waits for it, never allocates beside it
    settle(); assert(mine == 1 && made == 5 && S.blocks == 5 && live == 5);
    // Short of memory: the empty block goes, and the next need is met here until the pause is over
    pthread_mutex_lock(&g_imu); int held = ready_held(); pthread_mutex_unlock(&g_imu);
    assert(held && ready_drop() == 1 && S.blocks == 4 && live == 4 && !ready_drop());
    vka_imem x = image(); settle(); assert(mine == 2 && made == 6);
    skip_ns = READY_PAUSE_NS; vka_imem y = image(); settle(); assert(mine == 2 && made == 7);
    // A failed helper pauses too
    pthread_mutex_lock(&g_imu); ready_held(); pthread_mutex_unlock(&g_imu); ready_drop();
    skip_ns *= 2; fail = 1; vka_imem z = image(); settle(); assert(made == 7 && g_ready_after > now_ns()); fail = 0;
    vka_imem_free(&x); vka_imem_free(&y); vka_imem_free(&z);
    for (int i = 0; i < 16; i++) vka_imem_free(&m[i]);
    assert(!S.runs && S.blocks == 1 && live == 1);   // one empty block stays, as without the helper
    // Off: as before
    skip_ns *= 2; on = 0; for (int i = 0; i < 5; i++) m[i] = image();
    settle(); assert(mine == 3 && S.blocks == 2);
    pthread_mutex_lock(&g_imu); held = ready_held(); pthread_mutex_unlock(&g_imu); assert(!held);
    for (int i = 0; i < 5; i++) vka_imem_free(&m[i]);
    on = 1; ready_drop(); assert(!live && !S.blocks);
}
"""
        run_fixture(code)

    def test_larger_images_take_space_in_blocks(self):
        code = "#define BLOCK_MB 64\n" + self.image_memory(True) + r"""
#define MB (1ull << 20)
static vka_imem image(uint64_t size, VkImage img) {
    vka_imem m; VkMemoryRequirements mr = {.size = size, .alignment = 4096};
    assert(!vka_imem_bind_kind(img, 0, &mr, 0, &m) && m.size >= size && !(m.off % 4096)); return m;
}
int main(void) {
    self = pthread_self(); on = 0; V.max_alloc = 1ull << 32;
    vka_imem a = image(12 * MB, VK_NULL_HANDLE); assert(!a.blk && made == 1);           // no block there: an allocation of its own, and none is made for it
    vka_imem s = image(MB, VK_NULL_HANDLE); assert(s.blk && made == 2);
    vka_imem b = image(12 * MB, VK_NULL_HANDLE), c = image(16 * MB, VK_NULL_HANDLE);
    assert(b.blk == s.blk && c.blk == s.blk && made == 2 && S.holes == 2);              // free space of the block, no allocation
    assert(b.off >= MB && (c.off >= b.off + 12 * MB || b.off >= c.off + 16 * MB));      // beside the others
    vka_imem d = image(17 * MB, VK_NULL_HANDLE), e = image(12 * MB, (VkImage)(uintptr_t)1);
    assert(!d.blk && !e.blk && made == 4);                                              // over a quarter of a block; one the driver wants alone
    hole_mb = 0; vka_imem f = image(8 * MB, VK_NULL_HANDLE); assert(!f.blk && made == 5); hole_mb = 16;
    vka_imem_free(&f); vka_imem g = image(8 * MB, VK_NULL_HANDLE); assert(!g.blk && made == 5);   // a spare of its size goes first
    vka_imem h = image(16 * MB, VK_NULL_HANDLE); assert(h.blk && made == 5);
    vka_imem i = image(16 * MB, VK_NULL_HANDLE); assert(i.blk && made == 5);
    vka_imem j = image(16 * MB, VK_NULL_HANDLE); assert(!j.blk && made == 6 && S.blocks == 1);    // the block is full
    vka_imem_free(&b); vka_imem k = image(10 * MB, VK_NULL_HANDLE); assert(k.blk && made == 6);   // its space again
    vka_imem *all[] = {&a, &s, &c, &d, &e, &g, &h, &i, &j, &k};
    for (unsigned n = 0; n < sizeof all / sizeof *all; n++) vka_imem_free(all[n]);
    assert(!S.runs && !S.run_bytes && !S.ded && S.blocks == 1);
    spare_free(1); assert(live == 1);                                                   // the one empty block
    // refused memory: that block goes too, and the image gets its own
    refuse_once = 1; vka_imem r = image(12 * MB, (VkImage)(uintptr_t)1); assert(!r.blk && live == 1 && !S.blocks && S.freed == 1);
    vka_imem_free(&r);
}
"""
        run_fixture(code)

    def test_memory_of_large_textures_ahead(self):
        code = "#define BLOCK_MB 64\n" + self.image_memory(True) + r"""
#define MB (1ull << 20)
static const VkMemoryRequirements BIG = {.size = 189 * MB, .alignment = 4096};
static vka_imem image(uint64_t serial, VkImage img) { vka_imem m; vka_imem_ahead_for = serial; assert(!vka_imem_bind_kind(img, 0, &BIG, 0, &m) && m.size == BIG.size && !m.blk); return m; }
static void *helper(void *a) { while (vka_imem_ahead_make()) {} return a; }
int main(void) {
    self = pthread_self(); on = 0; V.max_alloc = 1ull << 32; pthread_t th; vka_imem m[4];
    // two textures made ready before their draws: the recording thread asks for no memory
    vka_imem_ahead_want(1, VK_NULL_HANDLE, 0, &BIG); vka_imem_ahead_want(2, VK_NULL_HANDLE, 0, &BIG); vka_imem_ahead_want(3, (VkImage)(uintptr_t)1, 0, &BIG);
    assert(g_ba.n == 2 && !made);                                                       // (the driver wants the third one's memory named after its image)
    pthread_create(&th, NULL, helper, NULL); pthread_join(th, NULL);
    m[1] = image(2, VK_NULL_HANDLE); m[0] = image(1, VK_NULL_HANDLE); assert(made == 2 && !mine && !g_ba.n && S.ded == 2 && m[0].dm != m[1].dm);
    // drawn while the helper is at it: the memory in work is waited for, and none is asked for twice
    vka_imem_ahead_want(4, VK_NULL_HANDLE, 0, &BIG); pthread_create(&th, NULL, helper, NULL); usleep(5000);
    m[2] = image(4, VK_NULL_HANDLE); pthread_join(th, NULL); assert(made == 3 && !mine && !g_ba.n);
    m[3] = image(3, (VkImage)(uintptr_t)1); assert(made == 4 && mine == 1);
    for (int i = 0; i < 4; i++) vka_imem_free(&m[i]);
    spare_free(1); assert(!live && !S.ded && !S.ded_bytes);
    // never drawn: given back with its texture, after a minute, or when memory runs short
    vka_imem_ahead_want(5, VK_NULL_HANDLE, 0, &BIG); vka_imem_ahead_want(6, VK_NULL_HANDLE, 0, &BIG); vka_imem_ahead_want(7, VK_NULL_HANDLE, 0, &BIG); helper(NULL); assert(live == 3);
    vka_imem_ahead_gone(5); assert(live == 2 && vka_imem_ahead_age() == 2);
    skip_ns = BA_AGE_NS; assert(!vka_imem_ahead_age() && !live);
    vka_imem_ahead_want(8, VK_NULL_HANDLE, 0, &BIG); helper(NULL); assert(live == 1); spare_free(1); assert(!live && !g_ba.n);
    // too little memory left, or none to be had: nothing is kept, and the draw asks itself
    int n = made; avail_mb = 2100; vka_imem_ahead_want(9, VK_NULL_HANDLE, 0, &BIG); helper(NULL); assert(made == n && !g_ba.n); avail_mb = 8192;
    fail = 1; vka_imem_ahead_want(10, VK_NULL_HANDLE, 0, &BIG); helper(NULL); assert(made == n && !g_ba.n && !live); fail = 0;
    m[0] = image(10, VK_NULL_HANDLE); assert(live == 1); vka_imem_free(&m[0]); spare_free(1); assert(!live);
}
"""
        run_fixture(code)

    def staging_fixture(self):
        worker = (DM / "gfx/vk_android/vka_worker.c").read_text(encoding='utf-8')
        replay = (DM / "gfx/vk_android/vka_exec.c").read_text(encoding='utf-8')
        code = r"""
#include <assert.h>
#include <stdio.h>
#include "nvn_obj.h"
#include "vka_qsched.h"
#include "vka_staging.h"
#define mtl_addr(...) 1
#define vka_tex_raw_pending(...) raw
#define vka_as_note(...) ((void)0)
#define vka_copy_rec(c) (c)
#define VKA_ENV(k,d) (d)
#define VLOG(...) ((void)0)
#define VRED_ONCE(...) assert(0)
static int raw;
static size_t dm_copy_span(const tex_t *t, const NVNcopyRegion *r, int64_t row, int64_t img, int64_t *a, int64_t *b) { return 1; }
"""
        code += worker[worker.index("enum { J_SUB"):worker.index("enum { NJOB")]
        code += worker[worker.index("typedef struct stgs {"):worker.index("size_t dm_copy_span(")]
        code += worker[worker.index("static int stg_mode("):worker.index("int vka_worker_on(void) {")]
        code += worker[worker.index("static void fence_syncs("):worker.index("// ---------- The mtl_* calls")]
        code += r"""
typedef struct { op_hdr h; union { p_copy_b2t copy; p_wait_event event; const void *call; }; } cmd;
static uint8_t src;
static tex_t texture;
static uint32_t signal_word;
#define COPY {{OP_COPY_B2T, sizeof(cmd)}, .copy = {.tex = &texture, .src = (uintptr_t)&src}}
#define WAIT {{OP_WAIT_EVENT, sizeof(cmd)}, .event = {&signal_word, 0, 1}}
#define END {{OP_END, 8}}
static void submit(const cmd *list) {
    job_t j = {J_SUB};
    int cap = 0, sq = stg_queue(1);
    fence_syncs((const uint8_t *)list, 1, 0, &j, &cap, &sq);
    free(j.ws);
    g_stg_cur = j.stg; g_stg_at = 0;
}
static int replay_wait(const cmd *w, int park) {
    op_hdr h = w->h;
    const uint8_t *p = (const uint8_t *)w, *g_xret[QS_NRET];
    const void *a = p + 8;
    qs_cont cont, *g_pk = &cont;
    int g_nxret = 0;
#define vka_hung() 0
#define vka_wait_pass(...) (!park)
    switch (h.op) {
"""
        start = replay.index("        case OP_WAIT_EVENT: case OP_WAIT_SYNC:\n")
        return code + replay[start:replay.index("        case OP_REPORT_COUNTER:", start)] + r"""
    }
    return 0;
}
static int upload(const cmd *c) {
    uint64_t n;
    const uint8_t *p = vka_staging_kept(&c->copy, 0, 0, &n);
    if (p) assert(n == 1);
    return p ? *p : src;
}
static void finish(void) {
    stg_free(g_stg_cur); g_stg_cur = NULL;
    assert(!g_stg_bytes);
}
"""

    def test_upload_after_event_does_not_teach_reuse(self):
        run_fixture(self.staging_fixture() + r"""
int main(int argc, char **argv) {
    setenv("DM_VK_STAGING_KEEP", argv[1], 1);
    cmd list[] = {WAIT, COPY, END};
    int stale = 0;
    for (int i = 1; i <= VKS_LEARN + 1; i++) {
        submit(list);
        src = i;  // the producer finishes between submission and its signal
        assert(!replay_wait(list, 0));
        if (upload(list + 1) != i) stale++;
        finish();
    }
    fprintf(stderr, "changes counted after an event: %d, stale uploads: %d\n", (int)g_stg_seen, stale);
    assert(!g_stg_seen && !stale);
    cmd normal[] = {COPY, END};  // the next submission has no wait
    src = 7; submit(normal); src = 9;
    if (argv[1][0] == '2') assert(upload(normal) == 7 && !g_stg_seen);
    else assert(upload(normal) == 9 && g_stg_seen == 1);
    finish();
}
""", args=(("1",), ("2",)))

    def test_upload_repeated_across_parked_event(self):
        run_fixture(self.staging_fixture() + r"""
int main(void) {
    setenv("DM_VK_STAGING_KEEP", "1", 1);
    cmd sub[] = {COPY, END};
    cmd call = {{OP_CALL, sizeof(cmd)}, .call = sub};
    cmd list[] = {call, WAIT, call, END};
    submit(list);
    src = 1;
    assert(upload(sub) == 1 && g_stg_seen == 1);
    assert(replay_wait(list + 1, 1));
    g_stg_at = 0;  // qs_run_cb restarts the lookup when the submission resumes
    src = 2;
    assert(upload(sub) == 2 && g_stg_seen == 1);
    finish();
}
""")

    def test_learned_reuse_still_keeps_uploads_after_event(self):
        run_fixture(self.staging_fixture() + r"""
int main(int argc, char **argv) {
    setenv("DM_VK_STAGING_KEEP", argv[1], 1);
    cmd plain[] = {{{OP_WAIT_SYNC, sizeof(cmd)}}, COPY, END};
    cmd waited[] = {WAIT, COPY, END};
    for (int i = 0; i < VKS_LEARN; i++) {
        g_stg_bytes = VKS_CAP;  // no room for the automatic copy in mode 2
        submit(plain);
        g_stg_bytes = 0;
        src++;
        assert(!replay_wait(plain, 0));
        assert(upload(plain + 1) == src && g_stg_seen == i + 1);
        finish();
    }
    assert(vka_stg_keeping());
    for (int park = 0; park <= 1; park++) {
        src = 7; submit(waited); src = 9;
        assert(replay_wait(waited, park) == park);
        uint64_t n;
        assert(!vka_staging_kept(&waited[1].copy, 1, 0, &n));
        assert(!vka_staging_kept(&waited[1].copy, 0, 1, &n));
        assert(upload(waited + 1) == 7);
        raw = 1;
        assert(upload(waited + 1) == 9);  // pending raw store
        raw = 0;
        if (park) {
            vka_stg_gpu((uintptr_t)&src, 1);
            assert(upload(waited + 1) == 9);  // the GPU was given the block after submission
        }
        finish();
    }
}
""", args=(("1",), ("2",)))

    def test_upload_batch_claims(self):
        code = r"""
#include <assert.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <time.h>
#include <sys/resource.h>
#include <unistd.h>
typedef int nvn_texdesc;
#define nvn_dirty_protect(p, n) ((void)0)
#define dm_guest_unmapped(a, n) 0
#define dm_guest_read_mapped(d, a, n) ((void)0)
#define VRED_ONCE(...) ((void)0)
#define edge_take(...) 0
#define VKA_ENV(name, def) (def)
#define vka_fp_host(name) ((void)0)
#define pthread_setname_np(...) ((void)0)
#define now_ns() 0
#define touch_active() 0
#define getrusage(...) (-1)
static _Atomic uint64_t g_ra_helper_maj, g_ra_helper_min;
static _Atomic int visits[8];
#define nvn_deswizzle_rows(d, lv, ly, src, dst, pitch, y0, y1) (atomic_fetch_add(&visits[y0], 1), 0)
#define nvn_deswizzle_rect(...) -1
"""
        code += (DM / "gfx/vk_android/vka_upmt.h").read_text(encoding='utf-8')
        code += r"""
int main(void) {
    alarm(10);  // A missed completion wakeup must fail the test.
    up_part parts[8] = {0};
    for (unsigned i = 0; i < 8; i++) parts[i].y0 = i;
    for (int batch = 0; batch < 4000; batch++) {
        unsigned n = batch & 1 ? 2 : 8;
        int fail;
        assert(up_parallel(&parts[8 - n], n, 1 << 20, &fail) && !fail);
        for (unsigned i = 0; i < 8; i++) assert(atomic_exchange(&visits[i], 0) == (i >= 8 - n));
    }
}
"""
        run_fixture(code)

    def test_strong_parked_map(self):
        code = r"""
#include <assert.h>
#include "vka_texlimit.h"
typedef struct { uint64_t size; } layout;
typedef struct { uint64_t *mem; layout L; } vka_img;
static struct park_ent { vka_img *im; uint64_t frame, stamp, sample; int keep, prot, sampled; } g_park[1];
static int g_npark = 1, dirty, tracked = 1, unmapped;
#define nvn_dirty_since(mem, size, stamp) (dirty)
#define nvn_dirty_span(mem, size) (tracked)
#define dm_guest_read_mapped(dst, addr, size) (*(dst) = *(uint64_t *)(addr), unmapped)
"""
        code += section("static int park_once_stale(", "static void park_expire(")
        code += r"""
int main(void) {
    uint64_t slot = 0;
    vka_img im = {&slot, {8}};
    g_park[0] = (struct park_ent){&im, 5, 7, 1, 2, 1, 1};
    dirty = 1;
    assert(!park_once_stale(&im, 100, 30));  // neighbouring write, zero slot
    slot = 1;
    assert(!park_once_stale(&im, 100, 30));  // unchanged pre-existing data on a dirty page
    slot = 2;
    tracked = 0;
    assert(!park_once_stale(&im, 100, 30));
    tracked = 1; unmapped = 1;
    assert(!park_once_stale(&im, 100, 30));
    unmapped = 0;
    assert(park_once_stale(&im, 100, 30));
    assert(!park_once_stale(&im, 100, 120));  // live increase to the ordinary window
    dirty = 0;
    assert(!park_once_stale(&im, 100, 30));  // old bytes
    dirty = 1;
    g_park[0].keep = 1;
    assert(!park_once_stale(&im, 100, 30));  // read after drawing
    g_park[0].keep = 0;
    assert(!park_once_stale(&im, 100, 30));
}
"""
        run_fixture(code)

    def test_bound_alias_does_not_overwrite_or_redraw(self):
        code = r"""
#include <assert.h>
#include "vka_texlimit.h"
#include <stdatomic.h>
typedef struct {
    struct { uint64_t size; } L;
    struct { int width, height, format; } d;
    struct { int vk; } f;
    unsigned levels, layers, depth;
    char *mem;
    uint64_t gpu_first, gpu_last, gpu_until, last_frame, wr_frame, wr_prev, wr_run, kept_ns;
    uint64_t drawn_seq, drawn_n;
    int gpu_again, gpu_pfb, sup_again, gpu_owned;
} vka_img;
enum { VKA_SUP_BIND = 1, VKA_SUP_CLEAR, VK_FORMAT_R32_SFLOAT };
static int frame = 50;
static uint64_t g_gwseq = 1;
static vktl_kind g_kinds[VKTL_KINDS];
#define drawn_watch(im) ((void)0)
#define vka_rp_fence() (100 + frame)
#define vka_frame() frame
#define block_changed(im) ((void)0)
#define gpr_note(im) ((void)0)
#define vka_pso_kept_every(ns) ((void)(ns))
#define vka_later_running() 0
"""
        code += section("static void frame_drawn(", "void vka_tex_frame_drawn(")
        code += section("static void gpu_written(", "void vka_img_drawn(")
        code += "static void mark(vka_img *im, int kind) {\n"
        code += section("    block_changed(im);   // a direct GPU write", "    if (kind && vka_sup_diag())")
        code += "}\n"
        code += section("static int overwrite_writer(", "static void img_overwritten_out(")
        run_fixture(code + r"""
static int displaced(vka_img *im, vka_img **w, int nw, uint64_t cur) {
    assert(cur > im->last_frame);
    return overwrite_writer(im, w, nw, 0, 1) < nw;
}
static int overwritten(vka_img *im, vka_img *alias) {
    return displaced(im, &alias, 1, frame);
}
int main(void) {
    char data[512];
    vka_img old = {.mem=data+64, .L={128}, .last_frame=40, .wr_frame=39};
    vka_img next = {.mem=data, .L={512}, .sup_again=1, .wr_frame=35, .gpu_first=135};
    mark(&next, VKA_SUP_BIND);
    assert(!overwritten(&old, &next));
    assert(next.gpu_owned && next.sup_again);
    gpu_written(&next);
    mark(&next, VKA_SUP_BIND);
    assert(!next.sup_again && overwritten(&old, &next));
    old.last_frame = frame++;
    next.sup_again = 1;
    mark(&next, VKA_SUP_CLEAR);
    assert(!next.sup_again && overwritten(&old, &next));

    // A lower depth level is read again after draws to overlapping targets.
    old = (vka_img){.mem=data+64, .L={128}, .d={240,135}, .f={VK_FORMAT_R32_SFLOAT},
                    .levels=1, .layers=1, .last_frame=3049, .wr_frame=3049};
    vka_img large = {.mem=data+32, .L={384}, .d={480,270}, .f={VK_FORMAT_R32_SFLOAT},
                     .levels=1, .layers=1, .wr_frame=3059, .gpu_first=1};
    next.wr_frame = 3050;
    vka_img *aliases[] = {&next, &large};
    assert(!displaced(&old, aliases, 2, 3060));
    assert(!displaced(&old, aliases+1, 1, 3060));
    next.mem = data+48;
    next.L.size = 320;
    vka_img *reverse[] = {&large, &next};
    assert(!displaced(&old, reverse, 2, 3060));
    next.mem = data;
    next.L.size = sizeof data;
    // A later scene reused this level 2,124 frames after the shortcut removed it.
    old.last_frame = old.wr_frame = 16992;
    next.wr_frame = 17111;
    assert(!displaced(&old, aliases, 1, 17112));
    assert(!displaced(&old, aliases, 1, 19236));
    old.last_frame = old.wr_frame = 3049;
    next.wr_frame = 3050;
    // The same targets survived intervening draws from unrelated colour and shadow maps.
    assert(!displaced(&old, aliases, 1, 3063));
    large.gpu_last = 1;
    frame = 3060;
    mark(&large, VKA_SUP_BIND);
    assert(!large.gpu_first && !displaced(&old, aliases, 2, 3060));
    old.d.width = 480; old.d.height = 270;
    assert(!displaced(&old, aliases, 1, 3063));
    old.f.vk = 0;
    assert(displaced(&old, aliases, 1, 3063));
    old.f.vk = VK_FORMAT_R32_SFLOAT;
    old.layers = 2;
    assert(displaced(&old, aliases, 1, 3063));
    old.layers = 1;
    old.L.size = VKTL_MIB + 1;
    next.L.size = 2 * old.L.size;
    assert(displaced(&old, aliases, 1, 3063));
    old.L.size = VKTL_MIB;
    assert(!displaced(&old, aliases, 1, 3063));

    // Frame 5830. The depth level was needed again at 5832. Draws and a clear
    // covered all but 512 bytes of the range, each touching only part of it.
    static char pool[0x6e0000];
    old = (vka_img){.mem=pool+0x31f600, .L={0x258000}, .d={960,540}, .f={VK_FORMAT_R32_SFLOAT},
                    .levels=1, .layers=1, .last_frame=5819, .wr_frame=5818};
    vka_img a = {.mem=pool+0x17ba00, .L={0x258000}, .wr_frame=5830, .gpu_first=1};
    vka_img b = {.mem=pool+0x22fe00, .L={0x258000}, .wr_frame=5830, .gpu_first=1};
    vka_img c = {.mem=pool+0x488000, .L={0x258000}, .wr_frame=5830, .gpu_first=1};
    vka_img *partials[] = {&a, &b, &c};
    assert(!displaced(&old, partials, 3, 5830));
    old.last_frame = old.wr_frame;
    assert(displaced(&old, partials, 3, 5830));
    old.last_frame = 5819;
    a.L.size = 0x577600 - 0x17ba00;
    assert(displaced(&old, partials, 3, 5830));
}
""")

    def test_gpu_prune_regret(self):
        code = r"""
#include <assert.h>
#include <stdatomic.h>
#include "vka_texlimit.h"
typedef struct vka_img {
    struct vka_img *par;
    const void *mem;
    struct { unsigned width, height, format; } d;
    uint64_t first_fence, wr_frame, gpu_first, gpu_last, gpu_until;
    unsigned gpu_again, gpu_pfb, sup_again;
    _Atomic uint8_t gpu_history;
} vka_img;
#define VRED(...) ((void)0)
#define vka_frame() 42
#define vka_rp_fence() 100
PRODUCTION
int main(void) {
    vka_img im = {.mem=&im, .d={8, 8, 10}, .first_fence=95};
    uint64_t key = vktl_gone_key(im.mem, 8, 8, 10);
    gpu_gone(&im, 10, GPU_LOAD);
    im.gpu_again = gpu_take(key, 40, 1);
    assert(im.gpu_again == GPU_LOAD && !gpu_take(key, 40, 1));
    im.wr_frame = 42;  // bound only
    vka_img_read(&im);
    vka_img_read(&im);
    assert(g_gpu_regret == 1 && im.gpu_history && !im.gpu_again);
    gpu_gone(&im, 41, GPU_GATE);
    im.gpu_again = gpu_take(key, 42, 1);
    assert(im.gpu_again == GPU_GATE);
    vka_img_drawn(&im);
    vka_img_read(&im);
    gpu_read(&im, 39, 94);  // before this incarnation
    gpu_read(&im, 42, 100);
    assert(!im.gpu_again && g_gpu_regret == 1 && im.gpu_history);
    gpu_read(&im, 41, 98);  // feedback delayed past the redraw
    gpu_read(&im, 41, 98);
    assert(g_gpu_regret == 2 && g_gpu_evicted[GPU_GATE] == 1 && g_gpu_evicted[GPU_LOAD] == 1);
    gpu_gone(&im, 44, GPU_GATE);
    assert(!gpu_take(key, 45, 0) && !gpu_take(key, 46, 1));
}
"""
        run_fixture(code.replace("PRODUCTION", section("enum { GPU_LOAD =", "static uint64_t g_sup_keep")))

    def test_pool_refresh_keeps_pending_readers_and_registration(self):
        code = r"""
#include <assert.h>
#include <stddef.h>
#include <stdint.h>
#include <pthread.h>
#include <stdatomic.h>
#include <vulkan/vulkan_core.h>
typedef struct { struct { uint64_t serial; const uint8_t *mem; } t; int img; } treg_ent;
typedef struct { uint64_t serial; int gpu_owned, gpu_first, inited, from_mem, mode, wr_frame, pdead, vretry;
    const uint8_t *mem;
} vka_img;
enum { ST_ZERO, ST_FILL, ST_TRACK, ST_SPARSE };
typedef struct { vka_img *im; } smap_ent;
static uint8_t memory[3];
static treg_ent g_treg[3] = {[1] = {{7, memory+1}, 0}, [2] = {{7, memory+2}, 0}};
static vka_img image = {.serial = 7, .gpu_owned = 1, .gpu_first = 1};
static smap_ent entry = {&image};
static smap_ent *map_get(uint64_t s) { return &entry; }
"""
        code += section("enum { PFB_BYTES =", "static _Atomic int g_pfb =")
        code += r"""
static uint8_t state[3], flags[3], *g_tdflag = flags, *g_pfb_st = state;
static int g_pool_refresh, g_pool_retry, g_set = 1, g_ntreg = 3, g_ntex_slots = 3;
static int g_tdirty, g_ntd, g_tdcap, share = 1;
static int treg_dead(int id, const treg_ent *e);
static uint64_t nvn_pool_fin(void) { return 0; }
#define VKA_ENV(name, fallback) share
#define tbuf_slot(id) 0   // no buffer textures here
"""
        code += section("enum { NP_MAX =", "static void write_tex(")
        code += r"""
static pthread_mutex_t g_tmu = PTHREAD_MUTEX_INITIALIZER;
static uint64_t g_pool_last_read, done;
static uint64_t vka_done(void) { return done; }
static VkImageView g_null_view;
static int writes, change, dead, alias, failed_view, fail_both, tries[3];
static int treg_dead(int id, const treg_ent *e) { return dead; }
static int storage_has_image(const treg_ent *e, vka_img **registered) {
    if (!alias) *registered = map_get(e->t.serial)->im;
    return alias;
}
static int img_pool_dead(vka_img *im) { return im->pdead; }
#define dirty(...) (++g_ntd)
static int slot_put_locked(int b, int id, VkImageView v, uint64_t serial, vka_img *im, int why) {
    assert((id == 1 || id == 2) && serial == 7); return 1;
}
static void write_tex(int id, VkCommandBuffer cb, VkWriteDescriptorSet *w, VkDescriptorImageInfo *ii, vka_img **of) {
    static vka_img named = {.serial = 7};
    if (fail_both) {
        assert(++tries[id] == 1);
        *of = NULL; ii->imageView = g_null_view; null_pend_add(id);
        return;
    }
    if (failed_view && id == 1) {
        assert(failed_view++ == 1); *of = NULL; ii->imageView = g_null_view; null_pend_add(id);
        return;
    }
    *of = &named; ii->imageView = (VkImageView)1; state[id] &= ~PFB_NULL;
    if (change) flags[id] = 1;   // re-registered while write_tex let go of g_tmu
}
static struct { VkDevice dev; } V;
static void update(VkDevice d, uint32_t n, const VkWriteDescriptorSet *w, uint32_t c, const VkCopyDescriptorSet *p) { writes++; }
static struct { PFN_vkUpdateDescriptorSets vkUpdateDescriptorSets; } vk = {update};
"""
        code += section("void vka_tex_null_flush(VkCommandBuffer cb) {", "// Handle tables (DM_VK_POOL_HANDLES")
        code += r"""
static void notify_slot(void) {
    state[1] |= PFB_NULL; null_pend_add(1); null_pend_note(memory+1);
    vka_tex_null_flush((VkCommandBuffer)1);
}
int main(int argc, char **argv) {
    if (argc > 1) {
        alias = 1;
        state[1] = state[2] = PFB_NULL;
        share = 0; null_pend_add(1); assert(!g_nnp);
        share = 1;
        if (*argv[1] == 'u') {
            alias = 0;
            image = (vka_img){.serial = 7, .mem = memory+1, .mode = ST_FILL, .from_mem = 1};
            notify_slot(); assert(!writes);
            image.inited = 1; image.from_mem = 0; notify_slot(); assert(!writes);
            image.from_mem = 1; image.mode = ST_ZERO; notify_slot(); assert(!writes);
            image.mode = ST_FILL; notify_slot(); assert(!writes);
            image.mode = ST_TRACK; notify_slot(); assert(!writes);
            image.mode = ST_SPARSE; image.vretry = 1; notify_slot(); assert(!writes);
            image.vretry = 0; image.wr_frame = 1; notify_slot(); assert(!writes);
            image.wr_frame = 0; image.pdead = 1; notify_slot(); assert(!writes);
            image.pdead = 0; image.mem = memory+2; notify_slot(); assert(!writes);
            image.mem = memory+1; dead = 1; notify_slot(); assert(!writes);
            dead = 0; g_pool_last_read = 13; notify_slot(); assert(!writes && g_pool_retry);
            done = 13; vka_tex_null_flush((VkCommandBuffer)1); assert(writes == 1 && !g_nnp);
            image.vretry = 1; notify_slot(); assert(writes == 1 && g_nnp == 1);
            image.vretry = 0; notify_slot(); assert(writes == 2 && !g_nnp);
        } else if (*argv[1] == 'r') {
            change = 1; notify_slot(); assert(!writes && (state[1] & PFB_NULL));
            change = flags[1] = 0; notify_slot(); assert(writes == 1 && !g_nnp);
        } else if (*argv[1] == 'b') {
            alias = 0; g_pool_refresh = fail_both = 1;
            null_pend_add(1); null_pend_add(2); null_pend_note(memory+1);
            vka_tex_null_flush((VkCommandBuffer)1);
            assert(tries[1] == 1 && tries[2] == 1 && !writes && g_nnp == 2);
            fail_both = 0; null_pend_note(memory+1);
            vka_tex_null_flush((VkCommandBuffer)1); assert(writes == 2 && !g_nnp);
        } else if (*argv[1] == 'd') {
            for (int i = 0; i < NP_MAX; i++) null_pend_add(1);
            null_pend_add(2); null_pend_note(memory+2);
            assert(g_nnp == 2 && g_np_ready);
            vka_tex_null_flush((VkCommandBuffer)1); assert(!g_nnp && writes == 2);
            notify_slot(); assert(!g_nnp && writes == 3);
        } else {
            failed_view = 1;
            null_pend_add(1); null_pend_add(2); null_pend_note(memory+1);
            vka_tex_null_flush((VkCommandBuffer)1);
            assert(failed_view == 2 && writes == 1 && g_nnp == 1 && g_np[0] == 1);
            failed_view = 0; null_pend_note(memory+1);
            vka_tex_null_flush((VkCommandBuffer)1); assert(!g_nnp && writes == 2);
        }
        return 0;
    }
    notify_slot(); assert(!writes);   // default off
    g_pool_refresh = 1;
    done = 15; g_pool_last_read = 16;
    notify_slot(); assert(!writes && !g_ntd);   // no bypass through the dirty list
    g_pool_last_read = 19; done = 16;
    vka_tex_null_flush((VkCommandBuffer)1); assert(!writes);   // parked reader still counts
    done = 19;
    vka_tex_null_flush((VkCommandBuffer)1); assert(writes == 1 && !g_nnp);
    dead = 1; notify_slot(); assert(writes == 1);
    dead = 0; image.serial = 8; notify_slot(); assert(writes == 1);
    image.serial = 7; image.gpu_first = 0; notify_slot(); assert(writes == 1);
    image.gpu_first = 1; flags[1] = 1; notify_slot(); assert(writes == 1);
    flags[1] = 0; change = 1; notify_slot(); assert(writes == 1 && (state[1] & PFB_NULL));
    flags[1] = change = 0; failed_view = 1; notify_slot(); assert(writes == 1 && g_nnp == 1);
    failed_view = g_pool_refresh = 0; alias = 1; notify_slot(); assert(writes == 2);
}
"""
        run_fixture(code, args=((), ("duplicates",), ("alias",), ("both",), ("registration",), ("uploaded",)))

    def test_pending_texture_ids_reusable_after_prune(self):
        code = r"""
#include <assert.h>
#include <stddef.h>
#include <stdint.h>
#include <stdatomic.h>
#define VKA_ENV(name, fallback) fallback
"""
        code += section("enum { PFB_BYTES =", "static _Atomic int g_pfb =")
        code += section("enum { NP_MAX =", "static void null_pend_add(")
        code += r"""
static uint8_t st[NP_MAX+2], *g_pfb_st = st;
typedef struct { int img; struct { uint64_t serial; const uint8_t *mem; } t; } treg_ent;
static treg_ent g_treg[NP_MAX+2];
static uint64_t finalized;
static int checks;
static uint64_t nvn_pool_fin(void) { return finalized; }
static int treg_dead(int id, const treg_ent *e) { checks++; return finalized && id > 2; }
static int g_ntreg = NP_MAX+2;
"""
        code += section("static void null_pend_add(", "static void null_pend_note(")
        code += r"""
int main(void) {
    for (int id = 1; id <= NP_MAX+1; id++) {
        g_treg[id].t.serial = id; g_treg[id].t.mem = st+id;
        st[id] = PFB_WANT | PFB_MADE | PFB_NULL;
        null_pend_add(id);
    }
    assert(g_nnp == NP_MAX && !(st[NP_MAX+1] & PFB_PENDING));
    st[1] &= ~PFB_NULL;
    g_treg[2].img = 1;
    null_pend_prune();
    assert(g_nnp == NP_MAX-2 && st[1] == (PFB_WANT|PFB_MADE));
    assert(st[2] == (PFB_WANT|PFB_MADE|PFB_NULL));
    null_pend_add(NP_MAX+1); g_treg[2].img = 0; null_pend_add(2);
    assert(g_nnp == NP_MAX && (st[NP_MAX+1] & PFB_PENDING));
    assert(!checks);
    finalized++;
    st[1] |= PFB_NULL; null_pend_add(1);
    assert(g_nnp == 2 && (st[1] & PFB_PENDING) && (st[2] & PFB_PENDING));
    int checked = checks;
    null_pend_prune(); assert(checks == checked);
    g_treg[2].t.mem = NULL; null_pend_prune(); assert(g_nnp == 1);
    g_ntreg = 1;
    null_pend_prune();
    assert(!g_nnp);
    for (int id = 1; id <= NP_MAX+1; id++) assert(!(st[id] & PFB_PENDING));
}
"""
        run_fixture(code)

    def test_sampler_startup_policy(self):
        code = r"""
#include <assert.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <vulkan/vulkan_core.h>
#include <stdatomic.h>
#include "nvn_obj.h"
#include "vka_sampboost.h"
static int switch_value, created;
#define VKA_ENVF(name, def) (def)   // (4bc4821f4: DM_VK_ANISO and DM_VK_LOD_BIAS, off)
#define VLOG(...) ((void)0)
#define VKA_ENV(name, def) switch_value
#define VRED_ONCE(...) ((void)0)
static struct { VkDevice dev; VkPhysicalDeviceProperties props; int minmax, border_max; } V;
static VkResult create(VkDevice d, const VkSamplerCreateInfo *ci, const VkAllocationCallbacks *a, VkSampler *s) {
    *s = (VkSampler)(uintptr_t)++created; return VK_SUCCESS;
}
static void destroy(VkDevice d, VkSampler s, const VkAllocationCallbacks *a) {}
static struct {
    PFN_vkCreateSampler vkCreateSampler;
    PFN_vkDestroySampler vkDestroySampler;
    PFN_vkUpdateDescriptorSets vkUpdateDescriptorSets;
} vk = {create, destroy, NULL};
static samp_par g_sreg[2];
static int *g_sdirty, g_nsd, g_sdcap;
static uint8_t *g_sdflag;
static int g_pool_refresh, g_pool_retry;
static uint64_t g_pool_last_read;
static uint32_t g_nsamp_slots;
"""
        code += section("typedef struct { samp_par p; VkSampler", "static VkSampler *g_sres")
        code += section("static VkSamplerAddressMode wrap(", "static VkComponentSwizzle")
        code += section("static void dirty(int **list, int *n, int *cap, uint8_t **flag, int nslots, int id) {",
                        "static void treg(")
        code += r"""
static int g_nsreg = 2;
static VkDescriptorSet g_set;
static VkSampler prepare(void) {
    enum { BATCH = 64 };
    VkWriteDescriptorSet w[BATCH]; VkDescriptorImageInfo ii[BATCH]; int nw = 0;
"""
        code += section("    for (int k = 0; k < g_nsd; k++)", "    if (nw) vk.vkUpdateDescriptorSets")
        code += r"""
    assert(nw <= 1 && (!nw || w[0].dstArrayElement == 1));
    return nw ? ii[0].sampler : VK_NULL_HANDLE;
}
"""
        code += section("void vka_bindless_init(void) {", "    if (!V.uab)") + "}\n"
        code += r"""
int main(int argc, char **argv) {
    switch_value = argc == 2;
    vka_bindless_init();
    switch_value = !switch_value;
    samp_par p = {0};
    V.props.limits.maxSamplerAllocationCount = 35;
    assert(!sampler_of(&p, 0));   // unresolved pair before bindless initialization
    g_nsamp_slots = 2;
    assert(sampler_of(&p, 0));
    g_sreg[1].lod_bias = 1;
    dirty(&g_sdirty, &g_nsd, &g_sdcap, &g_sdflag, 4096 * 4, 1);
    assert(prepare() == (VkSampler)(uintptr_t)2);
    g_sreg[1].lod_bias = 2;
    dirty(&g_sdirty, &g_nsd, &g_sdcap, &g_sdflag, 4096 * 4, 1);
    if (argc == 2) {
        assert(prepare() == (VkSampler)(uintptr_t)3);
        assert(sampler_of(&g_sreg[1], 0) == (VkSampler)(uintptr_t)3 && g_nsamp_legacy == 2);
        p.lod_bias = 3;
        assert(!sampler_of(&p, 1) && created == 3);
    } else {
        assert(!prepare() && created == 2);
    }
    assert(!prepare());
    free(g_samp); free(g_sdirty); free(g_sdflag);
}
"""
        run_fixture(code, args=((), ("expanded",)))

    def test_separate_sampler_formats(self):
        draw = (DM / "gfx/vk_android/vka_draw.c").read_text(encoding='utf-8')
        start = draw.index("VkSampler vka_samp_view_rec(")
        stage = draw[start:draw.index("// Specialize the loop", start)]
        stage = stage[:stage.index("        case VK_DESCRIPTOR_TYPE_UNIFORM_BUFFER:")] + stage[stage.index("        case VK_DESCRIPTOR_TYPE_COMBINED_IMAGE_SAMPLER:"):]
        stage = stage[:stage.index("        case VK_DESCRIPTOR_TYPE_UNIFORM_TEXEL_BUFFER:")] + stage[stage.index('        default: VRED_ONCE("descriptor type'):]
        code = r"""
#include <assert.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdlib.h>
#include <string.h>
#include <vulkan/vulkan_core.h>
#include "nvn_obj.h"
#include "vka_shlib.h"
#include "vka_bind.h"
static struct grid_tag { uint64_t key; int tid; unsigned binding; int stage; } vka_grid_tag;
typedef struct { uint64_t key; const vka_shlib *lib; const dmsh_vk_entry *e; } vka_shader;
typedef int vka_dstate, c0_at;
static struct { int null_desc, minmax, descriptor_join, replay_hot; } V;
static struct { int n; uint64_t ad[512]; uint8_t dim[512]; VkWriteDescriptorSet w[512];
                VkDescriptorBufferInfo bi[512]; VkDescriptorImageInfo ii[512]; } g_w;
static int g_prof, g_ps[6], g_skip_dev[1];
static pthread_mutex_t g_tmu = PTHREAD_MUTEX_INITIALIZER;
static _Atomic uint32_t *g_sver;
int vka_direct_pools = 1;
static int modules_read;
static const uint32_t module[] = {
    0x07230203, 0x10000, 0, 45, 0,
    4u<<16|71, 1, 33, 0,   4u<<16|71, 2, 33, 12,  // image array and scalar
    4u<<16|71, 3, 33, 13,  4u<<16|71, 4, 33, 14,  // sampler array and scalar
    4u<<16|71, 5, 33, 0,   4u<<16|71, 5, 34, 1,   // same binding number in the pool set
    4u<<16|71, 6, 33, 15,  4u<<16|71, 7, 33, 16,
    4u<<16|43, 20, 8, 1,
    5u<<16|65, 20, 22, 1, 30,  5u<<16|65, 20, 23, 3, 30,
    4u<<16|61, 20, 24, 22, 4u<<16|61, 20, 25, 23, 5u<<16|86, 20, 26, 24, 25,
    4u<<16|61, 20, 27, 2,  4u<<16|61, 20, 28, 4,  5u<<16|86, 20, 29, 27, 28,
    5u<<16|86, 20, 31, 24, 28,  // the scalar sampler can also sample any image array element
    5u<<16|65, 20, 32, 5, 30,   4u<<16|61, 20, 33, 32, 4u<<16|61, 20, 34, 6, 5u<<16|86, 20, 35, 33, 34,
    5u<<16|65, 20, 36, 1, 8,    4u<<16|61, 20, 37, 36, 4u<<16|61, 20, 38, 7, 5u<<16|86, 20, 39, 37, 38
};
const dmsh_vk_module *vka_shlib_module(const vka_shlib *l, const dmsh_vk_entry *e, int variant) {
    static dmsh_vk_module mod; return &mod;
}
uint32_t *vka_shlib_spirv(const vka_shlib *l, const dmsh_vk_module *m, size_t *bytes, char *err, size_t n) {
    uint32_t *w = malloc(sizeof module); memcpy(w, module, sizeof module);
    modules_read++; *bytes = sizeof module; return w;
}
#define SAMP_IDS 16384
#define VKA_ENV(name,def) (def)
#define VRED_ONCE(...) ((void)0)
#define VRED(...) ((void)0)
#define VLOGQ(...) ((void)0)
#define VKS_FEATURE 0
#define cntvct() 0
#define vka_slot_img_samp(...) 0
#define vka_tex_id_is_buffer(t) 0
#define vka_tbuf_image_view_format(...) VK_NULL_HANDLE
#define vka_tbuf_image_view(...) VK_NULL_HANDLE
#define vka_tex_sampled_view_rec(t,cb,dim,f) (*(f)=(VkFormat)(t),(VkImageView)(uintptr_t)1)
#define binding_view(...) ((VkImageView)(uintptr_t)1)
#define vka_tex_id_target(t) 0
#define vka_tex_id_can_cube(t) 0
#define vka_tex_id_desc(...) ((void)0)
#define class_note(...) ((void)0)
#define vka_atlas_on() 0
#define tex_peek(...) ((void)0)
#define placeholder(...) VK_NULL_HANDLE
#define placeholder_format(...) VK_FORMAT_UNDEFINED
#define LINEAR ((VkSampler)(uintptr_t)1)
#define NEAREST ((VkSampler)(uintptr_t)2)
#define vka_samp_id_rec(id) LINEAR
#define vka_samp_default() NEAREST
#define feats(f) ((f) == VK_FORMAT_R32_UINT ? 0u : VK_FORMAT_FEATURE_SAMPLED_IMAGE_FILTER_LINEAR_BIT)
static const samp_par *direct_sampler(int id) {
    static const samp_par p = {.minf=NVN_MIN_FILTER_LINEAR,.magf=NVN_MAG_FILTER_LINEAR}; return &p;
}
#define sampler_of(p, expanded) ((p)->magf == NVN_MAG_FILTER_LINEAR ? LINEAR : NEAREST)
"""
        code += section("VkSampler vka_samp_view_rec(", "// The format of the same texel size") + stage
        code += r"""
int main(void) {
    vka_res r[] = {
        {.desc=VK_DESCRIPTOR_TYPE_SAMPLER, .binding=13, .sid=1},
        {.desc=VK_DESCRIPTOR_TYPE_SAMPLED_IMAGE,.binding=0,.what=VKA_R_TEX,.tid=VK_FORMAT_R32_UINT},
        {.desc=VK_DESCRIPTOR_TYPE_COMBINED_IMAGE_SAMPLER,.binding=10,.what=VKA_R_TEX,.tid=VK_FORMAT_R8G8B8A8_UNORM,.sid=1},
        {.desc=VK_DESCRIPTOR_TYPE_SAMPLER,.binding=13,.elem=1,.sid=1},
        {.desc=VK_DESCRIPTOR_TYPE_SAMPLED_IMAGE,.binding=0,.elem=1,.what=VKA_R_TEX,.tid=VK_FORMAT_R8G8B8A8_UNORM},
        {.desc=VK_DESCRIPTOR_TYPE_SAMPLED_IMAGE,.binding=12,.what=VKA_R_TEX,.tid=VK_FORMAT_R8G8B8A8_UNORM},
        {.desc=VK_DESCRIPTOR_TYPE_SAMPLER,.binding=14,.sid=1},
        {.desc=VK_DESCRIPTOR_TYPE_SAMPLER,.binding=15,.sid=1},
        {.desc=VK_DESCRIPTOR_TYPE_SAMPLER,.binding=16,.sid=1}
    };
    dmsh_vk_entry entry = {0}; vka_shlib lib = {0}; vka_shader sh = {.e=&entry,.lib=&lib};
    vka_shader pool_shader = sh;
    int pool = 0;
#define WRITE(count, filter) do { g_w.n=0; assert(stage_write_descriptors(NULL, 1, pool ? &pool_shader : &sh, r, count, pool, NULL, filter, 0)); } while (0)
    WRITE(3, 0); assert(g_w.ii[0].sampler == LINEAR);
    WRITE(3, 1); assert(g_w.ii[0].sampler == NEAREST && g_w.ii[2].sampler == LINEAR && !modules_read);
    WRITE(7, 1); assert(g_w.ii[0].sampler == NEAREST && g_w.ii[3].sampler == LINEAR && g_w.ii[6].sampler == NEAREST);
    r[4].tid = VK_FORMAT_R32_UINT; r[1].tid = VK_FORMAT_R8G8B8A8_UNORM;
    WRITE(7, 1); assert(g_w.ii[0].sampler == LINEAR && g_w.ii[3].sampler == NEAREST && g_w.ii[6].sampler == NEAREST);
    assert(modules_read == 1);
    pool = 1; WRITE(9, 1); assert(g_w.ii[7].sampler == LINEAR && g_w.ii[8].sampler == NEAREST);
    r[4].tid = VK_FORMAT_R8G8B8A8_UNORM; r[1].tid = VK_FORMAT_R32_UINT;
    WRITE(9, 1); assert(g_w.ii[0].sampler == NEAREST && g_w.ii[7].sampler == LINEAR && g_w.ii[8].sampler == LINEAR);
    assert(modules_read == 2);
}
"""
        run_fixture(code)

    def test_texture_copy_staging_allocation(self):
        hle = (DM / "gfx/nvn/hle_nvn.c").read_text(encoding='utf-8')
        start = hle.index("int nvn_tex_mirror_t2t(")
        end = hle.index("\n}", start) + 2
        code = r"""
#include <assert.h>
#include <stdlib.h>
#include "nvn_obj.h"
#define malloc(n) NULL
#define nvn_deswizzle(...) (abort(), -1)
#define mirror_prepare(...) 0
#define write_region_bl(...) 0
"""
        code += hle[start:end]
        code += r"""
int main(void) {
    uint8_t src[64], dst[64];
    tex_t t = {.mem=src, .d={.target=NVN_TEXTURE_TARGET_2D, .format=NVN_FORMAT_RGBA8, .width=4, .height=4, .levels=1}};
    tex_t d = t; d.mem = dst;
    NVNcopyRegion r = {.width=4, .height=4, .depth=1};
    assert(nvn_tex_mirror_t2t(&t, 0, 0, &r, &d, 0, 0, &r) == -1);
}
"""
        run_fixture(code, DM / "gfx/nvn/nvn_tex.c")

    def test_buffer_image_numeric_class(self):
        tbuf = (DM / "gfx/vk_android/vka_tbuf.c").read_text(encoding='utf-8')

        def part(first, end):
            start = tbuf.index(first)
            return tbuf[start:tbuf.index(end, start)]

        code = r"""
#include <assert.h>
#include <pthread.h>
#include <stdatomic.h>
#include <vulkan/vulkan_core.h>
#include <stdlib.h>
#include "dmsh_abi_vk.h"
#define NIMG 2
#define NBUCKET 4096
#define vka_frame() 9u
#define vka_rp_sub() 9u
#define tbuf_mode() 1
#define vka_tex_id_is_buffer(id) ((id) == 7)
#define vka_ub_overlaps(a,n) 0
static pthread_mutex_t g_mu = PTHREAD_MUTEX_INITIALIZER;
typedef struct { struct { VkFormat view; } f; int format; unsigned elems; uint64_t addr, bytes; } tb_t;
#define VKA_ENV(name, def) (def)
static tb_t tex = {{VK_FORMAT_R32_UINT}, 13, 16, 0x1000, 64};
static int tb_of(int id, tb_t *t) { *t = tex; return id == 7; }
static uint64_t vka_buffer_run(uint64_t a, uint64_t n, VkBuffer *b, VkDeviceSize *o, uint64_t *p) { if (p) *p = a; return n; }   // no virtual pool here
"""
        vka_h = (DM / "gfx/vk_android/vka.h").read_text(encoding='utf-8')
        code += vka_h[vka_h.index("typedef struct { VkDeviceMemory dm;"):].split("\n", 1)[0] + "\n"   # vka_imem: an image's memory
        code += part("typedef struct { uint64_t addr, bytes, last, copied_sub;", "static void img_free")
        code += part("static int shape(", "static timg *img_make")
        code += part("int vka_tbuf_pending(", "void vka_tbuf_refresh(")
        code += part("VkImageView vka_tbuf_image_view_format(", "VkImageView vka_tbuf_image_view(")
        code += r"""
int main(void) {
    int dims[] = {1, 1 | DMSH_VK_DIM_UINT, 1 | DMSH_VK_DIM_SINT};
    assert(vka_tbuf_pending(7, 1));
    g_i[0] = (timg){.addr=tex.addr, .bytes=tex.bytes, .elems=tex.elems, .format=tex.format,
                    .is2d=1, .copied_sub=vka_rp_sub(), .v=(VkImageView)(uintptr_t)3};
    img_link(0);
    g_ni = 1;
    for (unsigned i = 0; i < sizeof dims / sizeof *dims; i++) {
        VkFormat fmt;
        assert(!vka_tbuf_pending(7, dims[i]));
        assert(vka_tbuf_image_view_format(7, dims[i], &fmt) == g_i[0].v && fmt == VK_FORMAT_R32_UINT);
    }
    assert(vka_tbuf_pending(7, 0));
    vka_tbuf_wrote(tex.addr + tex.bytes, 4); assert(!vka_tbuf_pending(7, 1));
    vka_tbuf_wrote(tex.addr + 4, 4); assert(vka_tbuf_pending(7, dims[1]));
    tex.format++; assert(!vka_tbuf_image_view_format(7, dims[1], NULL));
}
"""
        run_fixture(code)

    def buffer_images(self, main):
        tbuf = (DM / "gfx/vk_android/vka_tbuf.c").read_text(encoding='utf-8')
        vka_h = (DM / "gfx/vk_android/vka.h").read_text(encoding='utf-8')

        def part(first, end, text=tbuf):
            start = text.index(first)
            return text[start:text.index(end, start)]

        code = r"""
#include <assert.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdlib.h>
#include <string.h>
#include <vulkan/vulkan_core.h>
#include "dmsh_abi_vk.h"
enum { ROW = 16384, NIMG = 8, NBUCKET = 4096, IDLE = 300, MAXH = 64 };
#define MIB (1ull << 20)
static uint64_t frame;
static int max_images = NIMG, max_mb = 1024, reds;
static int env(const char *k, int d) { return !strcmp(k, "DM_VK_TBUF_IMAGES") ? max_images : !strcmp(k, "DM_VK_TBUF_IMAGES_MB") ? max_mb : d; }
#define VKA_ENV(k, d) env(k, d)
static enum { PLACED, MISSING, SHORT, UNALIGNED } placement; static uint64_t backing, fence = 8, done = 7; static int pooled, transitions;
#define VRED(...) do { assert(placement != PLACED); reds++; } while (0)
#define vka_tbuf_pool_on() pooled
#define vka_rp_fence() fence
#define vka_rp_prep_fence() 0
#define vka_done() done
#define VRED_ONCE(...) (reds++)
#define VLOGQ(...) ((void)0)
#define vka_frame() frame
#define vka_rp_sub() frame
#define tbuf_mode() 1
#define vka_tex_id_is_buffer(id) 1
#define vka_ub_overlaps(a,n) 0
#define vka_barrier(cb) ((void)0)
#define not_placed(...) (assert(placement == MISSING || placement == SHORT), reds++, 0)
#define vka_mem_type(...) 0u
#define vka_fence_last() 7
static pthread_mutex_t g_mu = PTHREAD_MUTEX_INITIALIZER;
typedef struct { VkFormat vk, view; uint32_t bpb; int kind; } fmt_t;
typedef struct { int id, format; uint64_t addr, bytes; uint32_t elems; fmt_t f; } tb_t;
// texture ID k: 16 * k texels at 0x10000 * k, an image whose memory is k MiB
static int tb_of(int id, tb_t *t) { *t = (tb_t){id, 13, 0x10000ull * (unsigned)id, 64ull * (unsigned)id, 16u * (unsigned)id, {VK_FORMAT_R32_UINT, VK_FORMAT_R32_UINT, 4}}; return 1; }
static uint64_t vka_addr_run(uint64_t a, uint64_t n, VkBuffer *b, VkDeviceSize *o) { *b = VK_NULL_HANDLE; *o = 0; return n; }
static uint32_t page[32], copied[MAXH][32], waits[32];
// backing: a virtual pool has texture 2's pages there (0: no virtual pool)
static uint64_t vka_buffer_run(uint64_t a, uint64_t n, VkBuffer *b, VkDeviceSize *o, uint64_t *p) {
    if (backing && a == 0x20000) a = backing;
    vka_addr_run(a, n, b, o); if (p) *p = a;
    if (backing && a == backing) *b = (VkBuffer)page;
    if (placement == UNALIGNED) *o = 2;
    return placement == MISSING ? 0 : placement == SHORT ? n - 4 : n;
}
static struct { VkDevice dev; struct { struct { uint32_t maxImageDimension1D, maxImageDimension2D; } limits; } props; } V = {.props.limits = {16384, 16384}};
static uintptr_t made; static uint64_t size_of[MAXH], held, short_by, spare_mib, after_fence; static int gone[MAXH], binds, no_mem;
static VkResult create_image(VkDevice d, const VkImageCreateInfo *c, const VkAllocationCallbacks *a, VkImage *o) {
    made++; assert(made < MAXH); size_of[made] = c->extent.width / 16 * MIB - short_by; *o = (VkImage)made; return VK_SUCCESS;
}
static void requirements(VkDevice d, VkImage i, VkMemoryRequirements *r) { *r = (VkMemoryRequirements){size_of[(uintptr_t)i], 4096, 1}; }
static VkResult create_view(VkDevice d, const VkImageViewCreateInfo *c, const VkAllocationCallbacks *a, VkImageView *o) { *o = (VkImageView)c->image; return VK_SUCCESS; }
static void destroy_view(VkDevice d, VkImageView v, const VkAllocationCallbacks *a) { assert(!gone[(uintptr_t)v]); }
static void destroy_image(VkDevice d, VkImage i, const VkAllocationCallbacks *a) { assert(!gone[(uintptr_t)i]); gone[(uintptr_t)i] = 1; }
static void barrier(VkCommandBuffer cb, VkPipelineStageFlags s, VkPipelineStageFlags t, VkDependencyFlags f, uint32_t nm, const VkMemoryBarrier *m, uint32_t nb, const VkBufferMemoryBarrier *b,
                    uint32_t ni, const VkImageMemoryBarrier *i) { transitions += (int)ni; }
static void copy(VkCommandBuffer cb, VkBuffer b, VkImage i, VkImageLayout l, uint32_t n, const VkBufferImageCopy *r) {
    if (b == (VkBuffer)page) memcpy(done + 1 < fence ? waits : copied[(uintptr_t)i], page, r->imageExtent.width * sizeof *page);   // (waits: the parts before this one have not run yet)
}
static struct { __typeof__(create_image) *vkCreateImage; __typeof__(requirements) *vkGetImageMemoryRequirements; __typeof__(create_view) *vkCreateImageView; __typeof__(destroy_view) *vkDestroyImageView;
                __typeof__(destroy_image) *vkDestroyImage; __typeof__(barrier) *vkCmdPipelineBarrier; __typeof__(copy) *vkCmdCopyBufferToImage; }
    vk = {create_image, requirements, create_view, destroy_view, destroy_image, barrier, copy};
"""
        code += part("typedef struct { VkDeviceMemory dm;", "\n", vka_h)
        code += r"""
// The shared image memory as its callers see it (vka_imgmem.c): memory of the kind made from the game's storage, given back after vkDestroyImage. An image's memory is
// a run of 256-byte units in a block, or (spare_mib) an allocation of its own that held another image before and is larger than asked
static uint64_t holds_of(const vka_imem *m) { return m->blk ? m->units * 256ull : m->size; }
static VkResult vka_imem_bind_kind(VkImage img, uint32_t type, const VkMemoryRequirements *mr, int kind, vka_imem *m) {
    memset(m, 0, sizeof *m); assert(!type && !kind && mr->size == size_of[(uintptr_t)img]);
    m->dm = (VkDeviceMemory)img; m->size = mr->size; binds++;
    if (spare_mib) { m->size = spare_mib * MIB; spare_mib = 0; } else { m->blk = &binds; m->units = (uint32_t)((mr->size + 255) / 256); }
    held += holds_of(m); return VK_SUCCESS;
}
static void vka_imem_free(vka_imem *m) { if (!m->dm) return; assert(gone[(uintptr_t)m->dm]); held -= holds_of(m); memset(m, 0, sizeof *m); }
// vka_after: the work waits until the GPU is done (gpu_done)
static struct { void (*fn)(void *); void *arg; } after[MAXH]; static int nafter;
static void vka_after(uint64_t fence, void (*fn)(void *), void *arg) { assert(nafter < MAXH); after_fence = fence; after[nafter].fn = fn; after[nafter++].arg = arg; }
#define vka_retire vka_after
static void gpu_done(void) { for (int i = 0; i < nafter; i++) after[i].fn(after[i].arg); nafter = 0; }
static void *no_malloc(size_t n) { return no_mem ? NULL : malloc(n); }
#define malloc(n) no_malloc(n)
"""
        code += part("typedef struct { uint64_t addr, bytes, last, copied_sub;", "// DM_VK_TBUF_RECOPY=1")
        code += "static int g_force;\n"
        code += part("int vka_tbuf_pending(", "// ---------- Buffer textures read through the pool")
        code += part("// ---------- Buffer textures read through the pool", "enum { POOL_IDS") + tbuf[tbuf.index("enum { POOL_IDS"):]
        code += r"""
static timg *img_of(int id) { tb_t t; tb_of(id, &t); return img_find(&t, 1); }
static void read_tex(int id) {   // as a draw: the copy when one is pending, then the view
    if (vka_tbuf_pending(id, 1)) vka_tbuf_refresh(id, 1, (VkCommandBuffer)(uintptr_t)1);
    const timg *x = img_of(id); assert(x && vka_tbuf_image_view_format(id, 1, NULL) == (VkImageView)x->img);
}
"""
        run_fixture(code + main)

    def test_buffer_images_drop_move_and_limits(self):
        """A dropped image's slot goes to the last one; the limits by count and by bytes take the longest unread; idle images go with no new one made; the memory is the shared image memory's"""
        self.buffer_images(r"""
static void no_image(int id) {   // a draw of a texture that gets no image: nothing is made, and its slot reads nothing
    uintptr_t was = made;
    if (vka_tbuf_pending(id, 1)) vka_tbuf_refresh(id, 1, (VkCommandBuffer)(uintptr_t)1);
    assert(!vka_tbuf_image_view_format(id, 1, NULL) && !img_of(id) && made == was);
}
static void holds(const char *ids, uint64_t mib) {   // the list is these textures' images, each found by the hash, and the byte total is what their memory holds
    uint64_t sum = 0;
    assert(g_ni == (int)strlen(ids));
    for (int i = 0; i < g_ni; i++) { const timg *x = img_of(ids[i] - '0'); assert(x); sum += holds_of(&x->m); }
    assert(sum == mib * MIB && g_ibytes == sum);
}
int main(void) {
    for (int k = 1; k <= 5; k++) { frame = 1000 + (unsigned)k; read_tex(k); }   // five images, read in frames 1001 to 1005
    holds("12345", 15); assert(binds == 5 && held == 15 * MIB);
    // no memory for the record its destruction waits in: the image stays
    no_mem = 1; img_drop(1); no_mem = 0;
    holds("12345", 15); assert(img_of(2) == &g_i[1] && !nafter && held == 15 * MIB);
    // dropped: the last image takes the slot, and the hash still finds each one
    img_drop(1);
    holds("1345", 13); assert(!img_of(2) && img_of(1) == &g_i[0] && img_of(5) == &g_i[1] && img_of(3) == &g_i[2] && img_of(4) == &g_i[3]);
    assert(held == 15 * MIB); gpu_done(); assert(held == 13 * MIB);   // its memory goes back once the GPU is done, after its image
    // a GPU write into the moved image's memory marks it at its new slot
    vka_tbuf_wrote(0x50000 + 8, 4);
    assert(g_i[1].dirty && !g_i[0].dirty && !g_i[2].dirty && !g_i[3].dirty && vka_tbuf_pending(5, 1));
    // the limit by count, lowered live: the longest unread goes (texture 1, read in frame 1001), and the next one for a new image (texture 3)
    max_images = 3; frame = 1006; read_tex(5);
    holds("345", 12);
    frame = 1007; read_tex(6);
    holds("456", 15); gpu_done(); assert(held == 15 * MIB);
    // over the count none read in this frame goes: with the list full of them a new image is not made (one line in the log)
    read_tex(4); read_tex(5); no_image(7);
    holds("456", 15); assert(reds == 1);
    // in the next frame the list is full of images read in the frame before: the new image is made and one of those goes (texture 4), so a frame can read as many
    // images as the list holds, all at new addresses
    frame = 1008; read_tex(7);
    holds("567", 18); assert(reds == 1);
    read_tex(5); read_tex(6); no_image(4);   // (and again none read in this frame)
    holds("567", 18); assert(reds == 2);
    frame = 1009; read_tex(5); read_tex(7); frame = 1010; read_tex(7);   // (texture 6 is now the longest unread, then 5)
    // the limit by bytes, 16 MiB, lowered live: the longest unread goes (texture 6)
    max_images = NIMG; max_mb = 16; frame = 1020; read_tex(1);
    holds("157", 13);
    // counted as what the memory holds, not as what was asked: 3 MiB less 100 bytes asked would fit, the 4 MiB allocation handed back does not (texture 5 goes)
    short_by = 100; spare_mib = 4; read_tex(3);
    holds("137", 12);
    // over the limit in bytes the images in use stay and the new one is made (one line in the log)
    read_tex(7); read_tex(8);
    holds("1378", 20); assert(reds == 3);
    frame = 1021; read_tex(9);
    holds("13789", 29); assert(reds == 4);
    frame = 1022; read_tex(2);   // two frames on they go, the longest unread first, until the limit holds
    holds("239", 15); assert(reds == 4);
    gpu_done(); assert(held == 15 * MIB && after_fence == 8);   // (destroyed after the submission being recorded: the last fence reserved + 1)
    // as a frame begins, with no image made or read: over a limit lowered live the longest unread go, then the ones not read for IDLE frames, every 60 frames
    uintptr_t was = made; max_mb = 4;
    no_mem = 1; vka_tbuf_frame(frame = 1100); no_mem = 0; holds("239", 15);   // (no memory for a record: nothing goes, and the sweep ends)
    vka_tbuf_frame(frame = 1160); holds("2", 2);
    vka_tbuf_frame(frame = 1219); holds("2", 2);
    vka_tbuf_frame(frame = 1322); holds("2", 2);   // (read in frame 1022: 300 frames ago, not more)
    vka_tbuf_frame(frame = 1382); holds("", 0);
    gpu_done(); assert(!held && made == was && binds == (int)made);
    // a search that found none to go over the bytes (both were read in this frame or the one before) does not end the one over the count in the same frame
    max_images = 2; max_mb = 2; frame = 1400; read_tex(1); frame = 1401; read_tex(2);
    holds("12", 3); assert(reds == 5);
    read_tex(3);
    holds("23", 5); assert(reds == 6);
    gpu_done(); assert(held == 5 * MIB && binds == (int)made);
}
""")

    def test_buffer_images_through_the_pool(self):
        """DM_VK_POOL_TBUF: which buffer textures get a copy in their slot, for how long, when it may be read, and what a write or a lost mapping does to it. After asterwake's tests (GPL-3.0)"""
        self.buffer_images(r"""
#define CB ((VkCommandBuffer)(uintptr_t)1)
static uintptr_t view(int id, uint64_t prep, uint64_t last) { return (uintptr_t)vka_tbuf_pool_view(id, CB, prep, last); }
static void fresh(void) { while (g_npool_id) { g_npool_id--; } atomic_fetch_add(&g_pool_gen, 1); while (g_ni) assert(img_drop(0)); gpu_done(); reds = 0; transitions = 0; frame += 1000; memset(copied, 0, sizeof copied); fence = 8; done = 7; }
static void lifetime(void) {
    frame = 100;
    assert(!view(1, 100, 0) && !vka_tbuf_pool_id(0));   // nobody read it: no copy
    vka_tbuf_pool_read(1); uintptr_t v = view(1, 100, 0); assert(v && v == (uintptr_t)img_of(1)->v);
    vka_tbuf_frame(frame = 500); gpu_done();   // the presented frame runs ahead while the pool's set still names it
    assert(!gone[v] && (uintptr_t)img_of(1)->v == v);
    assert(vka_tbuf_pool_id(0) == 1 && !view(1, 101, 0));   // the next prepare takes it out of the slot
    vka_tbuf_frame(frame = 600); gpu_done(); assert(gone[v] && !held);
    for (int i = 1; i < POOL_IDS + 4; i++) vka_tbuf_pool_read(i);
    assert(vka_tbuf_pool_id(POOL_IDS - 1) && !vka_tbuf_pool_id(POOL_IDS) && reds == 3);
}
static void written(void) {   // stores name the backing pages of a virtual pool; the copy is made again before the next read, and only then
    backing = 0x50000; page[1] = 0x40000000; read_tex(1); vka_tbuf_pool_read(2);
    uintptr_t v = view(2, 1, 0); assert(v && copied[v][1] == page[1]);
    vka_tbuf_wrote(backing + sizeof page, 4); assert(!vka_tbuf_pool_stale());
    page[1] = 7; vka_tbuf_wrote(backing + 4, 4); assert(vka_tbuf_pool_stale());
    vka_tbuf_pool_refresh(CB); assert(copied[v][1] == 7 && !vka_tbuf_pool_stale());
    assert(img_drop(0)); gpu_done();   // the cache moves the image: its source goes with it
    page[1] = 9; vka_tbuf_wrote(backing + 4, 4); vka_tbuf_pool_refresh(CB); assert(copied[v][1] == 9);
}
static void returning(void) {   // a cached image comes back to its slot: not before the work that read the pool meanwhile is done
    page[1] = 1; vka_tbuf_pool_read(2); uintptr_t v = view(2, 1, 0); assert(v && copied[v][1] == 1);
    frame += POOL_IDLE + 1; assert(!view(2, 2, 8) && !vka_tbuf_pool_id(0) && img_of(2));
    frame++; done = 30; fence = 33; page[1] = 4; vka_tbuf_pool_read(2); assert(!view(2, 3, 32) && waits[1] == 4);
    frame++; done = 32; fence = 34; memcpy(copied[v], waits, sizeof waits); page[1] = 5; assert(view(2, 4, 33) == v && copied[v][1] == 4 && waits[1] == 5);
}
static void lost(void) {   // the mapping goes: the old contents leave the slot and the bindings; the layout stays; back after the work that failed is done
    vka_tbuf_pool_read(2); uint64_t prep = 1; uintptr_t v = view(2, prep, 0); assert(v);
    for (int e = MISSING; e <= UNALIGNED; e++) {
        placement = e; frame++; done = fence++; assert(!view(2, ++prep, done) && !vka_tbuf_image_view(2, 1) && reds == e);
        placement = PLACED; frame++; fence++; assert(!view(2, ++prep, fence - 1));
        done = fence - 1; frame++; fence++; page[1] = 20u + (unsigned)e; assert(view(2, ++prep, fence - 1) == v && transitions == 1);
    }
}
int main(void) { pooled = 1; lifetime(); fresh(); written(); fresh(); returning(); fresh(); lost(); return 0; }
""")

    def test_rotating_direct_pools(self):
        code = r"""
#include <assert.h>
#include <unistd.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdlib.h>
#include <string.h>
#include <vulkan/vulkan_core.h>
#include "nvn_obj.h"
#include "vka_bind.h"
static pthread_mutex_t g_tmu = PTHREAD_MUTEX_INITIALIZER;
static int *g_tdirty, g_ntd, g_tdcap, *g_sdirty, g_nsd, g_sdcap;
static uint8_t *g_tdflag, *g_sdflag, *g_pfb_st;
enum { PFB_NEW = 16 };
static _Atomic uint32_t *g_tver, *g_sver;
static _Atomic uint8_t *g_tisbuf;
static samp_par *g_sreg;
static VkSampler *g_sres;
static int g_nsreg, g_nsres;
#define nvn_pool_live(...) 1
#define VKA_ENV(k,d) vka_direct_pools
#define idlog_id(id) 0
#define idlog_watch(s) ((void)0)
#define vka_atlas_on() 0
#define atlas_event(...) ((void)0)
#define VLOG(...) ((void)0)
#define VRED_ONCE(...) ((void)0)
"""
        code += section("typedef struct { tex_t t; view_t v; uint8_t has_v, img;", "// The image made again from texture level base")
        code += section("static void dirty(int **list, int *n, int *cap, uint8_t **flag, int nslots, int id) {",
                        "void mtl_set_tex_pool_n")
        code += section("static int capture_id(", "int vka_cap_cpuw")
        hle = (DM / "gfx/nvn/hle_nvn.c").read_text(encoding='utf-8')
        start = hle.index("static p_bind_handles *bind_handles(")
        code += r"""
#define __ANDROID__ 1
static p_bind_handles recorded;
static struct { int tex_base, samp_base; } pools = {TEX_IDS, SAMP_IDS};
#define CB(c) (&pools)
#define RECN(...) (&recorded)
#define LOG(...) ((void)0)
"""
        code += hle[start:hle.index("\n}", start) + 2]
        code += r"""
int main(int argc, char **argv) {
    no_reservation = argc > 1;
    vka_bstate state = {0};
    dmsh_vk_entry shader = {.bind_count = 3};
    dmsh_vk_bind binds[] = {{.kind=DMSH_VK_KIND_TEX_C2A, .off=DMSH_C2_TEX, .skind=DMSH_VK_KIND_SAMP_C2A, .soff=DMSH_C2_SAMP},
                           {.kind=DMSH_VK_KIND_IMG}, {.kind=DMSH_VK_KIND_TEX, .skind=DMSH_VK_KIND_SAMP_TEX}};
    vka_res out[3];
    const uint32_t local = 7 | (2u << 20);
    uint64_t handle = (1ull << 32) | local;
    state.tex[1][0] = bind_handles(NULL, OP_BIND_TEX, 1, 0, 1, &handle)->h[0];
    assert(recorded.stage == (1 | VKA_LOCAL_STAGE) && state.tex[1][0] >> 32 == local);
    handle = 4u << 20; state.samp[1][0] = bind_handles(NULL, OP_BIND_SAMP, 1, 0, 1, &handle)->h[0];
    handle = 8; state.img[1][0] = bind_handles(NULL, OP_BIND_IMG, 1, 0, 1, &handle)->h[0];
    for (int pool = 0; pool < 3; pool++) {
        state.tex_base = pool * TEX_IDS;
        state.samp_base = pool * SAMP_IDS;
        tex_t texture = {.serial = 1u + pool}; texture.d.target = NVN_TEXTURE_TARGET_BUFFER;
        samp_par sampler = {.lod_bias = 1 + pool};
        mtl_reg_tex(state.tex_base + 7, &texture, NULL);
        mtl_reg_samp(state.samp_base + 6, &sampler);
        assert(vka_walk(&state, 1, &shader, binds, 0, 0, NULL, NULL, out, 3, NULL, NULL, 0) == 3);
        assert(out[0].tid == state.tex_base + 7 && out[0].sid == state.samp_base + 6);
        assert(out[1].tid == state.tex_base + 8 && out[2].tid == out[0].tid && out[2].sid == state.samp_base + 2);
        assert(vka_tex_id_is_buffer(out[0].tid) && direct_texture(out[0].tid)->t.serial == texture.serial);
        assert(direct_sampler(out[0].sid)->lod_bias == sampler.lod_bias);
        assert(g_high_tex.count == pool && g_high_samp.count == pool && g_ntreg == 1024 && g_nsreg == 256);
    }
    uint8_t driver[DMSH_DRV_SIZE]; uint32_t word;
    vka_drv_fill(&state, 1, 2, 1, driver); memcpy(&word, driver + DMSH_C2_TEX, sizeof word); assert(word == local);
    assert(!direct_texture(3 * TEX_IDS + 7) && !direct_sampler(3 * SAMP_IDS + 6));
    assert(g_high_tex.count == 2 && g_high_samp.count == 2);
    int actual, n; uint8_t hv, img; tex_t t; view_t v; samp_par sp;
    assert(vka_cap_treg(1, REG_PAGE + 7, &actual, &t, &v, &hv, &img, &n) && actual == 2 * TEX_IDS + 7 && n == 2 * REG_PAGE && t.serial == 3);
    assert(vka_cap_sreg(1, REG_PAGE + 6, &actual, &sp, &n) && actual == 2 * SAMP_IDS + 6 && n == 2 * REG_PAGE && sp.lod_bias == 3);
    actual = 2 * TEX_IDS + 7; t.serial = 4; mtl_reg_tex(actual, &t, NULL);
    assert(direct_texture(actual)->t.serial == 4 && g_high_tex.count == 2);
    vka_direct_pools = 0;
    assert(vka_walk(&state, 1, &shader, binds, 0, 0, NULL, NULL, out, 3, NULL, NULL, 0) == 3);
    assert(out[0].tid == 7 && out[0].sid == 7 && out[1].tid == 8);
    assert(!direct_texture(actual) && !direct_sampler(2 * SAMP_IDS + 6));
    vka_direct_pools = 1; assert(direct_texture(actual)->t.serial == 4);
    state.tex[1][0] = local; state.samp[1][0] = 4u << 20;
    assert(vka_walk(&state, 1, &shader, binds, 0, 0, NULL, NULL, out, 3, NULL, NULL, 0) == 3);
    assert(out[0].tid == 7 && out[0].sid == 6);
    // A second pool may start well above the first pool's last written slot.
    const int id = (1 << 17) - 1;
    t.serial = 5; mtl_reg_image(id, &t, &v);
    assert(g_ntreg == id + 1 && direct_texture(7)->t.serial == 1);
    video_registrations(5, 640);
    assert(direct_texture(id)->t.d.stride == 640 && !direct_texture(7)->t.d.stride);
    if (!no_reservation) {   // nothing in between took memory
        size_t pg = (size_t)sysconf(_SC_PAGESIZE); unsigned char resident;
        assert(!mincore((void *)((uintptr_t)&g_treg[id / 2] & ~(pg - 1)), pg, (void *)&resident) && !(resident & 1));
    }
    assert(!vka_cap_treg(0, id / 2, &actual, &t, &v, &hv, &img, &n) && n == id + 1);
    assert(vka_cap_treg(0, id, &actual, &t, &v, &hv, &img, &n) && actual == id && t.serial == 5 && img);
    // The walk keeps the order of the IDs, across groups side by side and gaps, and a break ends it.
    mtl_reg_tex(REG_PAGE, &t, NULL); mtl_reg_tex(REG_PAGE - 1, &t, NULL);
    int expected[] = {7, REG_PAGE - 1, REG_PAGE, id}, seen = 0, looked = 0;
    TREG_EACH(i) { looked++; if (g_treg[i].t.serial) assert(seen < 4 && i == expected[seen++]); }
    assert(seen == 4 && looked == 3 * REG_PAGE - 1);
    TREG_EACH(i) if (g_treg[i].t.serial) { seen--; break; }
    assert(seen == 3);
    mtl_reg_tex(TEX_IDS - 1, &t, NULL);
    assert(g_ntreg == TEX_IDS && direct_texture(TEX_IDS - 1)->t.serial == 5 && direct_texture(TEX_IDS + 7)->t.serial == 2);
}
"""
        run_fixture(code, DM / "gfx/vk_android/vka_bind.c", args=((), ("fragmented",)))


    def test_keep_windows_follow_out_of_ram(self):   # VKA_ENV keeps a call site's first value until a live env line, so a default that follows g_img_tight never changed (e8v, 484)
        import re
        nest = r'[^()]*(?:\([^()]*(?:\([^()]*\)[^()]*)*\)[^()]*)*'
        for key, default in re.findall(r'VKA_ENVF?\("([A-Z0-9_]+)",\s*(' + nest + r')\)', TEX):
            self.assertNotIn("g_img_tight", default, key)
        for key in ("DM_VK_IMG_KEEP_FRAMES", "DM_VK_RAM_SAVER_KEEP_FRAMES"):
            self.assertIn('vklr_keep_window(VKA_ENVF("%s", NAN)' % key, TEX)


if __name__ == "__main__":
    unittest.main()
