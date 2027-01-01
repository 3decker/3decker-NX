// PEANUTS: the Unreal 4.27 allocator's page alignment outside the small pools (hle_uemalloc.c align_of, #236)
// Run with section garbage collection: only the allocator alignment policy is needed, not the guest loader.
#include <stdbool.h>
#include "../hle_uemalloc.c"
#include <assert.h>

// What the allocator's file calls as it loads (hle.c, loader.c)
void gate_obs_set(int id, void (*fn)(uint64_t *regs, int param)) { (void)id; (void)fn; }
module_t *g_mod; int g_nmod;

// UE 4.20 to 4.24: the slot after GetDescriptiveName (17) is kept too, which GCreateMalloc calls where the build has OnMallocInitialized (nxnative 9b9b8212)
static void initialized(void *self) { *(int *)self = 1; }
static void ue4_20_tail(void) {
    void *guest[19] = {0}; guest[18] = (void *)initialized;
    fill((const uint8_t *)guest, UE4_20, "test");
    assert(g_vt[3] == (void *)m_Malloc && g_vt[5] == (void *)m_Free);
    int called = 0; ((void (*)(void *))g_vt[18])(&called); assert(called == 1);
}
int main(void) {
    ue4_20_tail();
    ue4_page_allocations = true;
    assert(align_of(0xf000, 64) == 4096);
    assert(align_of(128 * 1024, 16) == 64 * 1024);   // 3DECKER: a whole number of 64 KB (was 16)
    assert(align_of(96 * 1024, 16) == 16);
    assert(align_of(128 * 1024 + 1, 0) == 4096);
    assert(align_of(64, 8192) == 8192);
    // 3DECKER: whole 64 KB blocks are 64 KB aligned (rpmalloc spans over FMemory, Princess Peach Showtime!), in either mode
    assert(align_of(64 * 1024, 16) == 64 * 1024 && align_of(128 * 1024, 0) == 64 * 1024 && align_of(64 * 1024 * 37, 4096) == 64 * 1024);
    assert(align_of(128 * 1024, 128 * 1024) == 128 * 1024);
    // 3DECKER-NX: page-aligned blocks of 64 KB and more that are no whole number of 64 KB (LEGO Horizon Adventures; Peanuts Native #1607)
    assert(align_of(0x401000, 4096) == 64 * 1024 && align_of(0x11000, 16384) == 64 * 1024 && align_of(0xf000, 4096) == 4096 && align_of(0x401000, 2048) == 4096);
    ue4_page_allocations = false;
    assert(align_of(0x401000, 4096) == 64 * 1024 && align_of(0x401000, 2048) == 2048 && align_of(0x401000, 128 * 1024) == 128 * 1024);
    assert(align_of(64 * 1024, 16) == 64 * 1024);
    assert(align_of(64 * 1024 + 16, 16) == 16);
    assert(align_of(0xf000, 64) == 64);
    assert(align_of(128 * 1024 + 1, 0) == 16);
    // PEANUTS(upstream-candidate): #455. A 16-aligned block below 16 bytes asks malloc for 16: jemalloc's 8-byte class is 8-aligned (PhysX refuses it, Tetris Effect: Connected, #455)
    assert(malloc16_size(0) == 16 && malloc16_size(1) == 16 && malloc16_size(8) == 16);
    assert(malloc16_size(16) == 16 && malloc16_size(17) == 17 && malloc16_size(4096) == 4096);
    return 0;
}
