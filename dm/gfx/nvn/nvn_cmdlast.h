// 3DECKER-NX: the last command buffer calls of a thread, for the crash report's line after "null from:" (hle_nvn.c nvn_cmd_last_say). SnowRunner stops in its own command buffer class right
// after nvnCommandBufferIsRecording: the report says which pointer is null, not what the host had answered before. Names, sizes and code offsets only.
// Each thread writes its own few entries, without locks; a call repeated from the same place only counts. Tested by dm/host/tests/t_nvn_cmdlast.c
#ifndef NVN_CMDLAST_H
#define NVN_CMDLAST_H
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
enum { CL_INIT, CL_CALLBACK, CL_ADD_CMD, CL_ADD_CTL, CL_BEGIN, CL_END, CL_END_EMPTY, CL_IS_REC, CL_CMD_USED, CL_CMD_FREE, CL_CMD_SIZE, CL_CTL_USED, CL_CTL_FREE, CL_CTL_SIZE, CL_ASK_CMD, CL_ASK_CTL, CL_KINDS };
#define NVN_CMDLAST_N 16
#define NVN_CMDLAST_ROW 4   // entries in one line: a report cuts a line at 500 characters
typedef struct { uint64_t buf, val, from; uint32_t kind, times; } nvn_cmdlast_e;
typedef struct { nvn_cmdlast_e e[NVN_CMDLAST_N]; uint32_t n; } nvn_cmdlast;   // n: entries ever made; the newest is (n - 1) % NVN_CMDLAST_N
static inline void nvn_cmdlast_put(nvn_cmdlast *l, uint32_t kind, uint64_t buf, uint64_t val, uint64_t from) {
    nvn_cmdlast_e *p = &l->e[(l->n - 1) % NVN_CMDLAST_N];
    if (l->n && p->kind == kind && p->buf == buf && p->val == val && p->from == from) { p->times++; return; }
    l->e[l->n++ % NVN_CMDLAST_N] = (nvn_cmdlast_e){buf, val, from, kind, 1};
}
// The next NVN_CMDLAST_ROW entries from *at on (0 at first), oldest first, into out. name: an address as module+offset. 0: no more
static inline int nvn_cmdlast_text(const nvn_cmdlast *l, uint32_t *at, void (*name)(uint64_t a, char *b, size_t n), char *out, size_t n) {
    static const char *const what[CL_KINDS] = {"Initialize", "SetMemoryCallback", "AddCommandMemory", "AddControlMemory", "BeginRecording", "EndRecording", "EndRecording (empty)", "IsRecording",
        "GetCommandMemoryUsed", "GetCommandMemoryFree", "GetCommandMemorySize", "GetControlMemoryUsed", "GetControlMemoryFree", "GetControlMemorySize", "host asks for command memory", "host asks for control memory"};
    size_t k = 0; if (!n) return 0;
    out[0] = 0; if (l->n > NVN_CMDLAST_N && *at < l->n - NVN_CMDLAST_N) *at = l->n - NVN_CMDLAST_N;
    if (*at >= l->n) return 0;
    for (int c = 0; c < NVN_CMDLAST_ROW && *at < l->n; c++, ++*at) {
        const nvn_cmdlast_e *e = &l->e[*at % NVN_CMDLAST_N]; char pc[96] = ""; if (k >= n) continue;
        if (e->from) name(e->from, pc, sizeof pc);
        int w = snprintf(out + k, n - k, "%s%s %#llx = %#llx%s%s", k ? "; " : "", e->kind < CL_KINDS ? what[e->kind] : "?", (unsigned long long)e->buf, (unsigned long long)e->val, pc[0] ? " at " : "", pc);
        if (w > 0) k += (size_t)w;
        if (e->times > 1 && k < n && (w = snprintf(out + k, n - k, " x%u", e->times)) > 0) k += (size_t)w;
    }
    return 1;
}
static __thread nvn_cmdlast t_cmdlast __attribute__((unused));   // hle_nvn.c's, read by nvn_cmd_last_say on the thread that crashed
#define CMD_LAST(kind, c, v) nvn_cmdlast_put(&t_cmdlast, kind, (uint64_t)(uintptr_t)(c), (uint64_t)(v), (uint64_t)(uintptr_t)__builtin_return_address(0))
#endif
