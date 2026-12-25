// Command memory a game adds right at the end of the list it recorded last (hle_nvn.c nvnCommandBufferAddCommandMemory), and records made inside the game's own command memory
// callback (cmd_alloc_keep). The same file in dm/gfx/nvn and s2/dm/gfx/nvn. Tested by dm/host/tests/t_nvn_cmdmem.c
#ifndef NVN_CMDMEM_H
#define NVN_CMDMEM_H
#include <stddef.h>
#include <stdint.h>
#include <string.h>
// The bytes to leave alone at the start of new command memory [start, start + n): the END of the list the command buffer recorded last, or 0. On the console a list's extent is
// kept in control memory, so the GetCommandMemoryUsed a game reads before EndRecording is all the list takes. The host writes an 8-byte END after those bytes; a game that adds its next
// memory at start + that Used recorded over it, and the replay ran on from the first list into the next (Pokemon Mystery Dungeon: Rescue Team DX drew its hail 2 to 4 times a frame).
// The kept bytes count as used, so start + Used stays the write position. An empty list's END is its handle: memory added there again is the game recording over that list.
// begin, cur: the last recording's first record and the write position after its END. After Peanuts Native 6686a9456 (pull request #3094)
enum { NVN_CMD_END = 8 };
static inline size_t nvn_cmd_end_kept(uint32_t recording, const uint8_t *begin, const uint8_t *cur, const uint8_t *start, size_t n, uint32_t op_end) {
    if (recording == 1 || !cur || (uintptr_t)start + NVN_CMD_END != (uintptr_t)cur || start == begin || n <= 2 * NVN_CMD_END) return 0;
    uint32_t h[2]; memcpy(h, start, sizeof h);   // the command buffer wrote these bytes last
    return h[0] == op_end && h[1] == NVN_CMD_END ? NVN_CMD_END : 0;
}
// A callback may record on the buffer it is asked to feed: Cars 3 fences the chunk it retires (nvnCommandBufferFenceSync) before it adds the next one, for which the console keeps room. The
// host has none and called the callback again, until the stack ran out. cmd_t.in_cb marks a buffer whose callback runs: a record made then goes to a small host segment. Such a
// segment that hangs off no guest bytes is never given back by the game's grants, so it is taken back once this many frames old. After nxnative 044902fd6 (MIT)
enum { NVN_CMD_CB_FRAMES = 300 };
static inline int nvn_cmd_cbseg_old(int cbseg, uintptr_t org_hi, uint64_t frame, uint64_t now) { return cbseg && !org_hi && now > frame + NVN_CMD_CB_FRAMES; }
#endif
