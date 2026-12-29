// The Vulkan shader library reader (android/SHADERS.md "Library format"): one file per game, dmsh_vk.lib, made by dm/gfx/tools/vk_android_build.py. Plain C with no Vulkan,
// so the Mac unit test (dm/host/tests t_android_shlib) runs the same code against a real library. The replay (vka_shader.c) maps the file once and takes modules from it by key
#pragma once
#include <stddef.h>
#include <stdint.h>
#include "../nvn/dmsh_abi_vk.h"

typedef struct {
    const uint8_t *base; size_t size;          // the whole file (mapped, or a caller's buffer)
    const dmsh_vk_header *h;
    const dmsh_vk_entry *ent; const dmsh_vk_bind *bind; const dmsh_vk_module *mod; const uint8_t *blob;
    _Atomic uint64_t *hash;   // one cached content hash per entry in an immutable file mapping
    uint32_t *same;   // per entry the first one that is the same shader under another key (vka_shlib_same); NULL: every entry is its own
    int mapped;   // 1: base is a mapping of the file (vka_shlib_open); 2: base is a malloc'd image of one entry (vka_shlib_extract); vka_shlib_close undoes either
    int by_abi;   // taken by its abi only: its chain or vk_chain is not the host's (an older library played while its update runs); 1 = the host's ABI, 2 = a compatible older one
    unsigned differs;   // taken by an older ABI of vka_abi_compat.h (by_abi too): what its modules do otherwise (VKA_ABI_*); 0 for the host's own ABI
} vka_shlib;

// Checks a library image against what the host was built with: magic, version, chain, vk_chain and game (NULL = not checked), then every table and range inside the file and the
// entries' key order. abi (the host's DMSH_VK_ABI; NULL = versions only): a library whose chain or vk_chain differs is still taken when its header's abi is this one (by_abi),
// or, when abi is this host's DMSH_VK_ABI, a compatible older one (vka_abi_compat.h; differs says what to follow), the rule for an older library while its delta update runs
// (android/SHADERS.md#delta-updates). 1 = usable; else 0 and err says why (one line)
int vka_shlib_check(vka_shlib *L, const void *base, size_t size, const char *chain, const char *vk_chain, const char *game, const char *abi, char *err, size_t errn);
// Maps path read-only and checks it as above
int vka_shlib_open(vka_shlib *L, const char *path, const char *chain, const char *vk_chain, const char *game, const char *abi, char *err, size_t errn);
// For the live layer, report the file actually opened across a concurrent rename. Returns 1 on success,
// 0 for a transient open/stat/map error, -1 for an invalid file. On 1 or -1, opened receives the file's identity.
struct stat;
int vka_shlib_open_file(vka_shlib *L, const char *path, const char *chain, const char *vk_chain, const char *game, const char *abi, char *err, size_t errn, struct stat *opened);
void vka_shlib_close(vka_shlib *L);
// Entry e of L as a library of its own: one malloc'd image of L's header (translator answers, ABI) with e (rebased), its bindings, its module records and its blob bytes (c1
// and every module), checked like a file. The run-time shader layer's shaders keep such a copy (vka_shader.c), so no shader points into a layer file that a newer one
// replaces and its mapping can go. Its entry hash (vka_shlib_entry_hash) is e's in L. 1 = *out usable (vka_shlib_close frees it); 0 = out of memory or a bad entry (err)
int vka_shlib_extract(vka_shlib *out, const vka_shlib *L, const dmsh_vk_entry *e, char *err, size_t errn);
// An empty library: no entries, its header (h, the caller's storage, which must outlive L) the host's own (chain, vk_chain, game, abi; NULL = left zero) with the translator
// answers sg (subgroup_size) and sa (ssbo_align) the host's tools build with. Played when a pack has no library but the run-time shader layer may make every shader
// (vka_shader.c lib_load, android/SHADERS.md "Shaders the library lacks"): every key is a miss. 1 = L usable (0 only for a header string of the wrong length)
int vka_shlib_empty(vka_shlib *L, dmsh_vk_header *h, const char *chain, const char *vk_chain, const char *game, const char *abi, uint16_t sg, uint16_t sa, char *err, size_t errn);

// After an update that moved the library version: the run-time layer an earlier version left in layers (<layer folder>/lib, folders v-<version>), to be played while this
// version's is being made. It must read as this host's own ABI and translator answers and hold more shaders than this version's (cur, 12 hex digits) has so far; of several, the
// newest that holds at least half of what the fullest does (one that only ran for a moment is passed over). 1 = its file's path in out
int vka_shlib_older_layer(const char *layers, const char *cur, const char *chain, const char *game, const char *abi, uint16_t sg, uint16_t sa, char *out, size_t n);

uint64_t vka_shlib_key(const uint8_t md[8]);   // the host's 8-byte program key (prog_key) as the library's sort key: its 16 hex digits read as one big-endian number
const dmsh_vk_entry *vka_shlib_find(const vka_shlib *L, uint64_t key);   // NULL = not in the library
static inline const dmsh_vk_bind *vka_shlib_binds(const vka_shlib *L, const dmsh_vk_entry *e) { return L->bind + e->bind; }
const dmsh_vk_module *vka_shlib_module(const vka_shlib *L, const dmsh_vk_entry *e, int variant);   // NULL = no module of that variant
// Offsets in the blob: the low 32 bits and the high bits of their records (a blob past 4 GiB; 0 in a smaller one)
static inline uint64_t vka_shlib_c1_off(const dmsh_vk_entry *e) { return (uint64_t)e->c1_off_hi << 32 | e->c1_off; }
static inline uint64_t vka_shlib_mod_off(const dmsh_vk_module *m) { return (uint64_t)m->off_hi << 32 | m->off; }
static inline const uint8_t *vka_shlib_c1(const vka_shlib *L, const dmsh_vk_entry *e) { return e->c1_len ? L->blob + vka_shlib_c1_off(e) : NULL; }
// The module's SPIR-V words, decompressed when stored with zstd: malloc'd (the caller frees), *nbytes its size. NULL with err on a bad module
uint32_t *vka_shlib_spirv(const vka_shlib *L, const dmsh_vk_module *m, size_t *nbytes, char *err, size_t errn);
// Where the vertex shaders' set-0 bindings start: 0 as the library has them, or VKA_VS_LAST, behind every other stage's range (vka_pso.c vka_order_init, before the first
// shader). vka_shlib_spirv then gives a vertex module with its set-0 bindings moved there; whoever takes a vertex entry's binding records moves them too (vka_shader.c make_new)
enum { VKA_VS_LAST = 5 * DMSH_VK_STAGE_BINDINGS };   // (compute has the vertex range, so this one is free; the hosts' own bindings of vertex stages start at 381)
extern uint32_t vka_vs_base;
// The place of the pixel shader's bindings behind the vertex shader's (DM_VK_FREE_PARTS, vka_pso.c pad_units), in units of one descriptor (64 bytes with Turnip)
enum { VKA_PAD_UNITS = 16, VKA_PAD_BINDING = DMSH_VK_STAGE_FS * DMSH_VK_STAGE_BINDINGS - 1 };   // (the geometry stage's last binding: a geometry shader that uses it gets no padding)
extern int vka_free_parts;
static inline uint32_t vka_pad_size(uint32_t desc, uint32_t ssbo) { return desc == 7 ? ssbo : desc == 1 ? 2 : 1; }   // VkDescriptorType: a storage buffer, a combined image sampler
static inline uint32_t vka_pad_start(uint32_t units) { return units <= VKA_PAD_UNITS ? VKA_PAD_UNITS : (units + VKA_PAD_UNITS - 1) / VKA_PAD_UNITS * VKA_PAD_UNITS; }
// Adds `add` to the binding of every variable of a vertex module's descriptor set 0, in place; the number moved, 0 for a module of another stage
int vka_shlib_move_vertex(uint32_t *w, size_t nw, uint32_t add);
// The device's VkSubgroupFeatureFlags (vka_dev.c, once known): a profile edit whose module declares a subgroup capability outside them is not applied (vka_shlib_spirv).
// Until it is called every edit applies, as before
void vka_shlib_device_subgroup_ops(uint32_t ops);
// What an entry is, as one number for the pipeline cache's stamp (vka_pso.c, vka_pckeep.h): the 64-byte entry with its positions in the file zeroed (first module, first
// binding, c1 offset), its binding records, its c1 bytes, and each module record (offset zeroed) with its bytes as stored. Two libraries give the same number for an entry
// whose shader is byte for byte the same, wherever it lies in each file and whatever their headers say (a restamped library, a delta update's reused entries); never 0
uint64_t vka_shlib_entry_hash(const vka_shlib *L, const dmsh_vk_entry *e);
// The first entry of L that is e's shader under another key: a vertex or pixel shader, the same entry but for its key, the same bindings, and c1 bytes and modules at the same
// place in the file, where the library's writer puts equal ones (vk_android_build.py write_library; a library made before that has none), so only the tables are read. e itself
// when there is none, and before vka_shlib_find_same looked (once, for a library opened from its file). e: an entry of L's table
void vka_shlib_find_same(vka_shlib *L);
const dmsh_vk_entry *vka_shlib_same(const vka_shlib *L, const dmsh_vk_entry *e);
// A header string (chain, vk_chain, game, inputs: 16 bytes NUL padded) as a C string
void vka_shlib_str(const char field[16], char out[17]);
