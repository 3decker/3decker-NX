// 3DECKER-NX: which shader or program the phone's OpenGL ES refuses in a game that draws part of its picture with OpenGL beside NVN (NARUTO X BORUTO Ultimate Ninja STORM
// CONNECTIONS: its whole interface), and the driver's own words. The pure part of vka_gl.c, kept apart for the host test (dm/host/tests/t_android_glcheck.c): it calls
// OpenGL only through vkgc_gl. Asking a driver for a shader's status right after glCompileShader makes it finish the compile there and then, so nothing is asked early:
//   · the game asks for the status itself: the answer it gets is looked at, no call of ours unless it is a refusal
//   · a program first used (glUseProgram) whose link nobody asked about: its status is asked once, when the driver needs the link done anyway
// A refusal is told with its message on one line, VKGC_MAX of them. What is not seen: a program refused, never asked about and never used
#pragma once
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>

#define VKGC_MAX 6
#define VKGC_COMPILE_STATUS 0x8B81
#define VKGC_LINK_STATUS 0x8B82
#define VKGC_SHADER_TYPE 0x8B4F
typedef struct {   // the system's functions (any may be NULL: then what needs it is left out)
    void (*shader_iv)(uint32_t, uint32_t, int32_t *), (*program_iv)(uint32_t, uint32_t, int32_t *);
    void (*shader_log)(uint32_t, int32_t, int32_t *, char *), (*program_log)(uint32_t, int32_t, int32_t *, char *);
    void (*attached)(uint32_t, int32_t, int32_t *, uint32_t *);
    uint8_t (*is_program)(uint32_t);
    void (*say)(const char *line);
} vkgc_gl;
// Compiled (0) or linked (1) and not asked about since, by name; past 65535 two names share a bit, which costs one question more or a refusal not told
typedef struct { _Atomic uint32_t wait[2][2048]; _Atomic int links, told; } vkgc_state;

static inline void vkgc_made(vkgc_state *t, int program, uint32_t name) {   // before glCompileShader / glLinkProgram
    uint32_t b = 1u << (name & 31);
    if (name && !(atomic_fetch_or(&t->wait[program][name >> 5 & 2047], b) & b) && program) atomic_fetch_add(&t->links, 1);
}
static inline int vkgc_take(vkgc_state *t, int program, uint32_t name) {   // 1: it was waiting for the question, and no longer is
    uint32_t b = 1u << (name & 31);
    if (!(atomic_load_explicit(&t->wait[program][name >> 5 & 2047], memory_order_relaxed) & b) || !(atomic_fetch_and(&t->wait[program][name >> 5 & 2047], ~b) & b)) return 0;
    if (program) atomic_fetch_sub(&t->links, 1);
    return 1;
}
static inline void vkgc_one_line(char *o, size_t room, const char *p) {   // a driver's message has several lines: one, so that it stays whole in the log and in a report
    size_t n = 0;
    while (*p && n + 4 < room) {
        if ((unsigned char)*p >= ' ') { o[n++] = *p++; continue; }
        while (*p && (unsigned char)*p <= ' ') p++;
        if (n && *p) { o[n++] = ' '; o[n++] = '/'; o[n++] = ' '; }
    }
    o[n] = 0;
}
static inline void vkgc_tell(vkgc_state *t, const vkgc_gl *g, int program, uint32_t name) {
    if (atomic_fetch_add(&t->told, 1) >= VKGC_MAX) return;
    char m[301] = "", w[400], line[520]; const char *what = "program"; int32_t type = 0;
    void (*text)(uint32_t, int32_t, int32_t *, char *) = program ? g->program_log : g->shader_log;
    if (text) text(name, (int32_t)sizeof m, NULL, m);
    m[sizeof m - 1] = 0; vkgc_one_line(w, sizeof w, m);
    if (!program) { if (g->shader_iv) g->shader_iv(name, VKGC_SHADER_TYPE, &type); what = type == 0x8B31 ? "vertex shader" : type == 0x8B30 ? "fragment shader" : "shader"; }
    snprintf(line, sizeof line, "beside NVN: %s %u does not %s in the system's OpenGL ES: %s", what, name, program ? "link" : "compile", w[0] ? w : "(the driver gives no message)");
    g->say(line);
}
// The game asked for a shader's or a program's status and got v
static inline void vkgc_asked(vkgc_state *t, const vkgc_gl *g, int program, uint32_t name, uint32_t what, int32_t v) {
    if (what == (program ? VKGC_LINK_STATUS : VKGC_COMPILE_STATUS) && vkgc_take(t, program, name) && !v) vkgc_tell(t, g, program, name);
}
// Before glUseProgram: a program linked and not asked about yet; when it did not link, first its shaders that did not compile
static inline void vkgc_used(vkgc_state *t, const vkgc_gl *g, uint32_t name) {
    if (!name || !atomic_load_explicit(&t->links, memory_order_relaxed) || !vkgc_take(t, 1, name)) return;
    if (!g->program_iv || !g->is_program || !g->is_program(name)) return;   // (a name that is no program: a question would leave the game an error that is not its own)
    int32_t ok = 1; g->program_iv(name, VKGC_LINK_STATUS, &ok);
    if (ok) return;
    uint32_t sh[8]; int32_t n = 0; if (g->attached && g->shader_iv) g->attached(name, 8, &n, sh);
    for (int32_t i = 0; i < n && i < 8; i++) { int32_t c = 1; if (vkgc_take(t, 0, sh[i])) { g->shader_iv(sh[i], VKGC_COMPILE_STATUS, &c); if (!c) vkgc_tell(t, g, 0, sh[i]); } }
    vkgc_tell(t, g, 1, name);
}
