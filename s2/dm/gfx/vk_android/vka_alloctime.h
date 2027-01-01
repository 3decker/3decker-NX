// 3DECKER-NX: the time vkAllocateMemory takes on the thread that records, by how much memory the phone had free when it was asked (DM_VK_ALLOC_TIME=1; the wrapper is in
// vka_hostmem.c). It answers one question: are the slow frames of a game that remakes its render targets slow because memory is short (ms per MiB rises as free memory falls),
// or because it asks for a lot (ms per MiB is level)? Timing the call on the replay thread is TheRealBeaw's idea (GPL-3.0-or-later); the table by free memory is ours.
// Pure, tested on the host (dm/host/tests/t_android_hostmem.c)
#ifndef VKA_ALLOCTIME_H
#define VKA_ALLOCTIME_H
#include <stdint.h>
#include <stdio.h>
enum { VKAT_N = 5 };
static const uint32_t vkat_under[VKAT_N - 1] = {100, 300, 600, 1200};   // MiB free
typedef struct { uint64_t n, bytes, ns, max_ns; } vkat_row;
typedef struct { vkat_row r[VKAT_N]; uint64_t t0; } vkat;   // one thread writes and reads it (the recorder)

static inline int vkat_at(uint64_t free_bytes) { int k = 0; while (k < VKAT_N - 1 && free_bytes >= (uint64_t)vkat_under[k] << 20) k++; return k; }
static inline void vkat_add(vkat *a, uint64_t free_bytes, uint64_t bytes, uint64_t ns) {
    vkat_row *r = &a->r[vkat_at(free_bytes)];
    r->n++; r->bytes += bytes; r->ns += ns; if (ns > r->max_ns) r->max_ns = ns;
}
// Whether the table is due: every `every` ns, counted from the first call. The table covers the whole run since the switch went on, so the last line of a log is the answer
static inline int vkat_due(vkat *a, uint64_t now, uint64_t every) {
    if (!a->t0) { a->t0 = now; return 0; }
    if (now - a->t0 < every) return 0;
    a->t0 = now; return 1;
}
static inline void vkat_text(const vkat *a, char *o, size_t n) {
    size_t l = 0;
#define VKAT_P(...) do { if (l < n) { int pn_ = snprintf(o + l, n - l, __VA_ARGS__); if (pn_ > 0) l += (size_t)pn_; } } while (0)
    VKAT_P("GPU memory asked for while recording, by free memory:");
    int any = 0;
    for (int k = 0; k < VKAT_N; k++) {
        const vkat_row *r = &a->r[k]; if (!r->n) continue;
        char w[24]; if (k < VKAT_N - 1) snprintf(w, sizeof w, "under %u MiB", vkat_under[k]); else snprintf(w, sizeof w, "%u MiB or more", vkat_under[k - 1]);
        VKAT_P("%s %s: %llu calls, %.1f MiB, %.1f ms (%.3f ms per MiB, longest %.1f ms)", any ? ";" : "", w, (unsigned long long)r->n, r->bytes / 1048576.0, r->ns / 1e6,
               r->bytes ? r->ns / 1e6 / (r->bytes / 1048576.0) : 0.0, r->max_ns / 1e6);
        any = 1;
    }
    if (!any) VKAT_P(" none");
#undef VKAT_P
}
#endif
