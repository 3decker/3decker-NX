// PEANUTS: which draws are not skipped while their pipeline is made in the background (dm/gfx/vk_android/vka_psosync.h vkps_why; vka_draw.c draw_body): a draw
// into a small target (a layered one up to 128 a side), a draw that writes memory, a draw into a block-compressed target the engine copies back at the pass end,
// the size limits' edges, and that every other draw stays skipped
#include <stdio.h>
#include <string.h>
#include "../../gfx/vk_android/vka_psosync.h"

static int fails;
#define CHECK(c, ...) do { if (!(c)) { fails++; printf("FAIL %s:%d: ", __FILE__, __LINE__); printf(__VA_ARGS__); printf("\n"); } } while (0)

static vkps_draw draw(uint32_t w, uint32_t h, int writes) { vkps_draw d = {0}; d.w = w; d.h = h; d.writes = writes; return d; }
static vkps_draw layered(uint32_t w, uint32_t h, uint32_t layers) { vkps_draw d = draw(w, h, 0); d.layers = layers; return d; }   // PEANUTS: a cube map or array
static vkps_draw copied_back(uint32_t w, uint32_t h) { vkps_draw d = draw(w, h, 0); d.copyback = 1; return d; }   // a block-compressed target drawn through its shadow (bcrt_attach)

int main(void) {
    // One thread initialising storage buffers can publish counters to the CPU before the next dispatch.
    dmsh_vk_entry e = {.local = {1, 1, 1}, .bind_count = 2};
    dmsh_vk_bind b[] = {{.kind = DMSH_VK_KIND_CBUF}, {.kind = DMSH_VK_KIND_SBUF, .flags = DMSH_VK_BF_RW}};
    CHECK(vkps_single_buffer_writer(&e, b, 1, 1, 1, 0), "counter initialisation");
    CHECK(!vkps_single_buffer_writer(&e, b, 1, 1, 1, 1), "indirect group count");
    CHECK(!vkps_single_buffer_writer(&e, b, 1, 2, 1, 0), "two groups");
    e.local[2] = 2;
    CHECK(!vkps_single_buffer_writer(&e, b, 1, 1, 1, 0), "two threads per group");
    e.local[2] = 1;
    b[1].kind = DMSH_VK_KIND_IMG;
    b[1].desc = 3;   // VK_DESCRIPTOR_TYPE_STORAGE_IMAGE
    CHECK(!vkps_single_buffer_writer(&e, b, 1, 1, 1, 0), "image write");
    b[1].desc = 5;   // VK_DESCRIPTOR_TYPE_STORAGE_TEXEL_BUFFER
    CHECK(vkps_single_buffer_writer(&e, b, 1, 1, 1, 0), "indirect arguments in a texel buffer");
    b[1].flags = 0;
    CHECK(!vkps_single_buffer_writer(&e, b, 1, 1, 1, 0), "read-only texel buffer");
    b[1].flags = DMSH_VK_BF_RW; b[1].desc = 0;
    b[1].kind = DMSH_VK_KIND_SBUF_UBO;
    CHECK(vkps_single_buffer_writer(&e, b, 1, 1, 1, 0), "buffer address from a uniform");
    b[1].flags = 0;
    CHECK(!vkps_single_buffer_writer(&e, b, 1, 1, 1, 0), "read-only buffer");

    // The same kernel fills a 16x16 indirection table once and a full-size image elsewhere.
    e = (dmsh_vk_entry){.local = {8, 8, 1}, .bind_count = 2};
    b[0] = (dmsh_vk_bind){.desc = 6};   // uniform buffer
    b[1] = (dmsh_vk_bind){.desc = 3, .dim = 1, .count = 1, .flags = DMSH_VK_BF_RW};   // 2D storage image
    CHECK(vkps_small_image_writer(&e, b, 2, 2, 1, 0), "16x16 table initialisation");
    CHECK(vkps_small_image_writer(&e, b, 8, 8, 1, 0), "64x64 including the local size");
    CHECK(!vkps_small_image_writer(&e, b, 9, 8, 1, 0), "one workgroup over the limit");
    CHECK(!vkps_small_image_writer(&e, b, 160, 90, 1, 0), "1280x720 with the same shader");
    CHECK(!vkps_small_image_writer(&e, b, 2, 2, 1, 1), "unknown dispatch size");
    b[1].flags = 0;
    CHECK(!vkps_small_image_writer(&e, b, 2, 2, 1, 0), "read-only image");
    b[1].flags = DMSH_VK_BF_RW;
    b[0] = b[1];
    CHECK(!vkps_small_image_writer(&e, b, 2, 2, 1, 0), "two outputs");
    b[0] = (dmsh_vk_bind){.desc = 1};   // combined image sampler
    CHECK(!vkps_small_image_writer(&e, b, 2, 2, 1, 0), "a filter with a sampled input");
#ifdef VKPS_KEPT
    // 3DECKER-NX: the same kernel with its shared memory in the spill buffer; another storage buffer still counts
    b[0] = (dmsh_vk_bind){.desc = 7, .kind = DMSH_VK_KIND_SHARED_SPILL, .count = 1, .flags = DMSH_VK_BF_RW};   // VK_DESCRIPTOR_TYPE_STORAGE_BUFFER
    CHECK(vkps_small_image_writer(&e, b, 2, 2, 1, 0), "its shared memory in the spill buffer");
    CHECK(!vkps_small_image_writer(&e, b, 160, 90, 1, 0), "1280x720 with its shared memory in the spill buffer");
    CHECK(!vkps_dispatch_kept(&e, b, 160, 90, 1, 0, 0), "a large dispatch of a library's own spill stays skipped");
    CHECK(vkps_dispatch_kept(&e, b, 160, 90, 1, 0, 1), "a program rewritten for this device's shared memory");
    CHECK(vkps_dispatch_kept(&e, b, 0, 0, 0, 1, 1), "the same, its size on the GPU");
    CHECK(vkps_dispatch_kept(&e, b, 2, 2, 1, 0, 0), "a small image writer");
    b[0].kind = DMSH_VK_KIND_SBUF;
    CHECK(!vkps_small_image_writer(&e, b, 2, 2, 1, 0), "a second output in a storage buffer");
    CHECK(!vkps_dispatch_kept(&e, b, 2, 2, 1, 0, 0), "a second output, not rewritten");
#endif

    vkps_draw d;
    // Draws into larger targets that write no memory stay skipped: the scene, a full-screen pass, a shadow map, a cube face
    d = draw(1280, 720, 0); CHECK(vkps_why(&d) == 0, "the scene's target");
    d = draw(1920, 1080, 0); CHECK(vkps_why(&d) == 0, "1920x1080");
    d = draw(2048, 2048, 0); CHECK(vkps_why(&d) == 0, "a shadow map");
    d = draw(128, 128, 0); CHECK(vkps_why(&d) == 0, "a 128x128 target");
    // Small targets: both sides within the limit, and a size that is known
    d = draw(64, 64, 0); CHECK(vkps_why(&d) == VKPS_SMALL, "64x64");
    d = draw(1, 1, 0); CHECK(vkps_why(&d) == VKPS_SMALL, "1x1");
    d = draw(64, 1, 0); CHECK(vkps_why(&d) == VKPS_SMALL, "64x1");
    d = draw(256, 16, 0); CHECK(vkps_why(&d) == 0, "256x16: one side over");
    d = draw(16, 256, 0); CHECK(vkps_why(&d) == 0, "16x256: the other side over");
    d = draw(65, 64, 0); CHECK(vkps_why(&d) == 0, "65x64");
    d = draw(64, 65, 0); CHECK(vkps_why(&d) == 0, "64x65");
    d = draw(0, 0, 0); CHECK(vkps_why(&d) == 0, "size not known");
    d = draw(0, 32, 0); CHECK(vkps_why(&d) == 0, "one side not known");
    // PEANUTS: small layered targets: a capture's cube map (Crisis Core Reunion's 128x128x6 RGBA16F cubes) or array, up to 128 a side with more than one layer
    d = layered(128, 128, 6); CHECK(vkps_why(&d) == VKPS_SMALL, "a 128x128 cube");
    d = layered(96, 96, 2); CHECK(vkps_why(&d) == VKPS_SMALL, "a small 2-layer array");
    d = layered(32, 32, 6); CHECK(vkps_why(&d) == VKPS_SMALL, "a 32x32 cube, small either way");
    d = layered(129, 128, 6); CHECK(vkps_why(&d) == 0, "a cube just over the layered limit");
    d = layered(128, 129, 6); CHECK(vkps_why(&d) == 0, "the other side just over");
    d = layered(256, 256, 6); CHECK(vkps_why(&d) == 0, "a 256x256 cube");
    d = layered(1024, 1024, 4); CHECK(vkps_why(&d) == 0, "shadow cascades in an array");
    d = layered(0, 0, 6); CHECK(vkps_why(&d) == 0, "a layered target of unknown size");
    // One layer keeps the 2D limit, whether the layers are given as 1 or not at all
    d = layered(128, 128, 1); CHECK(vkps_why(&d) == 0, "128x128, one layer");
    d = layered(65, 65, 1); CHECK(vkps_why(&d) == 0, "65x65, one layer");
    d = layered(64, 64, 1); CHECK(vkps_why(&d) == VKPS_SMALL, "64x64, one layer");
    // Block-compressed targets drawn through their shadow and copied back into the texture at the pass end (bcrt_attach): kept at any size
    d = copied_back(64, 128); CHECK(vkps_why(&d) == VKPS_COPYBACK, "the 64x128 shadow of a 256x512 BC3 target (Mario Golf's Mii compressor)");
    d = copied_back(128, 128); CHECK(vkps_why(&d) == VKPS_COPYBACK, "the 128x128 shadow of a 512x512 BC3 target");
    d = copied_back(256, 512); CHECK(vkps_why(&d) == VKPS_COPYBACK, "a 256x512 copied-back target");
    d = copied_back(1920, 1080); CHECK(vkps_why(&d) == VKPS_COPYBACK, "a full-size copied-back target");
    d = copied_back(65, 64); CHECK(vkps_why(&d) == VKPS_COPYBACK, "copied back, just over the small size");
    d = copied_back(0, 0); CHECK(vkps_why(&d) == VKPS_COPYBACK, "a copied-back target of unknown size");
    // The same sizes without the flag stay skipped: an ordinary 64x128 or 128x128 per-frame target is not kept
    d = draw(64, 128, 0); CHECK(vkps_why(&d) == 0, "64x128 not copied back");
    d = draw(256, 512, 0); CHECK(vkps_why(&d) == 0, "256x512 not copied back");
    // Draws that write memory, whatever the target
    d = draw(1280, 720, 1); CHECK(vkps_why(&d) == VKPS_WRITES, "writes memory");
    d = draw(0, 0, 1); CHECK(vkps_why(&d) == VKPS_WRITES, "writes memory, no target (the rasterizer off)");
    d = draw(65, 64, 1); CHECK(vkps_why(&d) == VKPS_WRITES, "writes memory, just over the small size");
    d = layered(256, 256, 6); d.writes = 1; CHECK(vkps_why(&d) == VKPS_WRITES, "writes memory, a large cube");   // PEANUTS
    // 3DECKER-NX: a draw again over its own depth: only where the game's option asks (q.equal), and after every other reason
    CHECK(vkps_redraw(1, 1, 0, 3), "depth EQUAL, not written"); CHECK(!vkps_redraw(0, 1, 0, 3), "no depth target"); CHECK(!vkps_redraw(1, 0, 0, 3), "no depth test");
    CHECK(!vkps_redraw(1, 1, 1, 3), "it writes depth"); CHECK(!vkps_redraw(1, 1, 0, 2) && !vkps_redraw(1, 1, 0, 4), "LESS, LEQUAL");
    d = draw(1280, 720, 0); CHECK(!vkps_why(&d), "not asked for"); d.equal = 1; CHECK(vkps_why(&d) == VKPS_EQUAL, "a draw again over its own depth"); d.writes = 1; CHECK(vkps_why(&d) == VKPS_WRITES, "it also writes memory");
    d = draw(16, 16, 1); CHECK(vkps_why(&d) == VKPS_SMALL, "both apply: the small target is the reason");
    d = copied_back(256, 512); d.writes = 1; CHECK(vkps_why(&d) == VKPS_WRITES, "writes memory, a copied-back target");
    d = copied_back(16, 16); CHECK(vkps_why(&d) == VKPS_SMALL, "small and copied back: the small target is the reason");
    d = layered(128, 128, 6); d.copyback = 1; CHECK(vkps_why(&d) == VKPS_SMALL, "a small layered copied-back target: the small target is the reason");
    d = layered(256, 256, 6); d.copyback = 1; CHECK(vkps_why(&d) == VKPS_COPYBACK, "a large copied-back cube");
    CHECK(VKPS_COPYBACK != 0 && VKPS_COPYBACK != VKPS_SMALL && VKPS_COPYBACK != VKPS_WRITES, "the copy back is a reason of its own");
    CHECK(VKPS_SMALL != 0 && VKPS_WRITES != 0 && VKPS_SMALL != VKPS_WRITES, "the reasons are apart and not 0");
    CHECK(strcmp(vkps_name(VKPS_SMALL), vkps_name(VKPS_WRITES)) && strcmp(vkps_name(0), vkps_name(VKPS_SMALL)) && strcmp(vkps_name(0), vkps_name(VKPS_WRITES)), "the reasons' names differ");
    // A material tile blends colour and surface data together. The same formats in a scene pass stay asynchronous.
    vka_gkey k = {.samples = 1, .ncolor = 3, .cfmt = {50, 44, 44}};   // BGRA8 sRGB, two BGRA8 UNORM
    for (unsigned i = 0; i < k.ncolor; i++) { k.att[i].mask = 15; k.att[i].en = 1; }
    d = draw(136, 136, 0); d.key = &k;
    CHECK(vkps_why(&d) == VKPS_TILE, "blended material tile");
    d.h = 96;
    CHECK(!vkps_why(&d), "non-square pass");
    d.h = d.w;
    k.dfmt = 126;   // D32_SFLOAT
    CHECK(!vkps_why(&d), "scene with depth");
    k.dfmt = 0;
    k.att[0].en = 0;
    CHECK(!vkps_why(&d), "no blending on the colour target");
    k.att[0].en = 1;
    k.att[0].mask = 0;
    CHECK(!vkps_why(&d), "no colour output");
    k.att[0].mask = 15;
    k.cfmt[0] = k.cfmt[1];
    CHECK(!vkps_why(&d), "only linear targets");
    // 3DECKER-NX: a dispatch whose shader writes a 3D image is not skipped, whatever else it binds; one that reads it, or writes 2D images and buffers, is
#define B(k, f, d) {.kind = (k), .flags = (f), .dim = (d)}
#define VOL(want, what, ...) do { dmsh_vk_bind v[] = {__VA_ARGS__}; dmsh_vk_entry q = {.local = {8, 8, 8}, .bind_count = sizeof v / sizeof *v}; CHECK(vkps_volume_writer(&q, v) == (want), what); } while (0)
    VOL(1, "writes a volume", B(DMSH_VK_KIND_CBUF, 0, 0), B(DMSH_VK_KIND_IMG, DMSH_VK_BF_RW, 2));
    VOL(1, "an integer volume", B(DMSH_VK_KIND_IMG, DMSH_VK_BF_RW, 2 | DMSH_VK_DIM_UINT));
    VOL(1, "a volume by its handle in a uniform buffer", B(DMSH_VK_KIND_IMG_UBO, DMSH_VK_BF_RW, 2));
    VOL(1, "atomics on a volume", B(DMSH_VK_KIND_IMG, DMSH_VK_BF_ATOMIC, 2 | DMSH_VK_DIM_UINT));
    VOL(0, "only reads volumes", B(DMSH_VK_KIND_IMG, 0, 2), B(DMSH_VK_KIND_TEX, 0, 2));
    VOL(0, "writes 2D images, an array, a cube and a buffer", B(DMSH_VK_KIND_IMG, DMSH_VK_BF_RW, 1), B(DMSH_VK_KIND_IMG, DMSH_VK_BF_RW, 1 | DMSH_VK_DIM_ARRAY), B(DMSH_VK_KIND_IMG, DMSH_VK_BF_RW, 3), B(DMSH_VK_KIND_SBUF, DMSH_VK_BF_RW, 2));
    { dmsh_vk_entry q = {0}; CHECK(!vkps_volume_writer(&q, NULL), "no bindings"); }
    printf(fails ? "t_android_psosync: %d FAILED\n" : "t_android_psosync: ok\n", fails);
    return fails != 0;
}
