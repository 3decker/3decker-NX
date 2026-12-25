// 3DECKER-NX: a queue's own copies of its render targets between submissions (vka_exec.c, DM_VK_RT_OWN), apart from Vulkan so the host test runs it (t_android_rtown.c).
// A SET_RT record holds snapshots of its texture objects in the game's command memory (hle_nvn.c tex_snap) and the queue state keeps pointers to them. NVN keeps a queue's
// targets from one submission to the next, but the record's memory is the game's again once the submission has completed: a game that sets its targets in one submission and
// draws or clears in a later one was replayed with whatever it had written there since (Rhythm Heaven Groove, found by JohnnyM93 for Peanuts Native c7e53ebcc).
// So before a submission goes to the GPU the targets still pointed to are copied into the queue state. Within a submission the pointers are the records', as before: what
// keeps a pass open (vka_draw.c rt_same) does not change. The includer has nvn_obj.h's p_set_rt and tex_t
#ifndef VKA_RTOWN_H
#define VKA_RTOWN_H
typedef struct { tex_t t[9]; } vka_rtown;   // the 8 colour targets, then depth

static inline void vka_rtown_keep(p_set_rt *rt, vka_rtown *o) {
    int n = rt->n < 0 ? 0 : rt->n > 8 ? 8 : rt->n;
    for (int i = 0; i < n; i++) if (rt->color[i] && rt->color[i] != &o->t[i]) { o->t[i] = *rt->color[i]; rt->color[i] = &o->t[i]; }
    if (rt->depth && rt->depth != &o->t[8]) { o->t[8] = *rt->depth; rt->depth = &o->t[8]; }
}
// After a queue state was copied whole: its targets name its own copies, not those of the state it came from
static inline void vka_rtown_moved(p_set_rt *rt, vka_rtown *to, const vka_rtown *from) {
    for (int i = 0; i < 8; i++) if (rt->color[i] == &from->t[i]) rt->color[i] = &to->t[i];
    if (rt->depth == &from->t[8]) rt->depth = &to->t[8];
}
#endif
