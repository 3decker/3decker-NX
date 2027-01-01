/* See a32_gl.h. */
#include <pthread.h>
#include <stdint.h>
#include <string.h>
#include "a32_bridge.h"
#include "a32_gl.h"

static const a32_glsig g_sigs[] = {
#include "a32_gl_sigs.h"
};

static const a32_glsig *find(const char *name) {
    int lo = 0, hi = (int)(sizeof g_sigs / sizeof *g_sigs) - 1;
    while (lo <= hi) {
        int mid = (lo + hi) / 2, c = strcmp(g_sigs[mid].name, name);
        if (!c) return &g_sigs[mid];
        if (c < 0) lo = mid + 1; else hi = mid - 1;
    }
    return NULL;
}
const a32_glsig *a32_gl_sig(const char *name) {
    if (!name || (strncmp(name, "gl", 2) && strncmp(name, "egl", 3))) return NULL;   /* most names of a game are neither */
    const a32_glsig *s = find(name);
    char core[64]; size_t n = strlen(name);
    if (s || n < 6 || n >= sizeof core || (strcmp(name + n - 3, "EXT") && strcmp(name + n - 3, "OES") && strcmp(name + n - 3, "ARB") && strcmp(name + n - 3, "KHR"))) return s;
    memcpy(core, name, n - 3); core[n - 3] = 0;   /* an extension's name of a core function takes the same arguments */
    return find(core);
}

/* The driver's strings are above 4 GB, where the game cannot read them: one copy of each below it, kept for the run. Without room, or when there are more than
   the table holds, an empty string: a game compares these texts, a null pointer would end it */
#define STRINGS 1024
#define ARENA (64u << 10)
static void *(*g_low)(size_t);
static pthread_mutex_t g_mu = PTHREAD_MUTEX_INITIALIZER;
static const char *g_str[STRINGS]; static int g_nstr;
static char *g_at; static size_t g_left;
void a32_gl_init(void *(*low)(size_t)) { g_low = low; }
static const char *low_string(const char *s) {
    if (!s || !((uint64_t)(uintptr_t)s >> 32)) return s;
    const char *r = NULL;
    size_t n = strlen(s) + 1;
    pthread_mutex_lock(&g_mu);
    for (int i = 0; i < g_nstr && !r; i++) if (!strcmp(g_str[i], s)) r = g_str[i];
    if (!r && g_nstr < STRINGS) {
        if (n > g_left) {
            size_t size = n > ARENA ? n : ARENA; char *p = g_low ? g_low(size) : NULL;
            if (p) { g_at = p; g_left = size; }
        }
        if (n <= g_left) { memcpy(g_at, s, n); r = g_str[g_nstr++] = g_at; g_at += n; g_left -= n; }
    }
    if (!r && g_nstr) r = g_str[0] + strlen(g_str[0]);
    pthread_mutex_unlock(&g_mu);
    return r;
}

static const char *(*r_glGetString)(uint32_t);
static const char *gl_string(uint32_t name) { return low_string(r_glGetString(name)); }
static const char *(*r_glGetStringi)(uint32_t, uint32_t);
static const char *gl_stringi(uint32_t name, uint32_t i) { return low_string(r_glGetStringi(name, i)); }
static const char *(*r_eglQueryString)(void *, int32_t);
static const char *egl_string(void *d, int32_t name) { return low_string(r_eglQueryString(d, name)); }

/* each EGLConfig is a pointer: 4 bytes of the game's array, 8 of the host's */
#define CONFIGS 64
static uint32_t (*r_eglChooseConfig)(void *, const int32_t *, void **, int32_t, int32_t *);
static uint32_t egl_choose(void *d, const int32_t *attr, uint32_t *out, int32_t n, int32_t *num) {
    void *cfg[CONFIGS] = {0}; int32_t got = 0;
    if (!out) return r_eglChooseConfig(d, attr, NULL, 0, num);
    uint32_t ok = r_eglChooseConfig(d, attr, cfg, n < 0 ? 0 : n > CONFIGS ? CONFIGS : n, &got);
    for (int32_t i = 0; ok && i < got && i < n && i < CONFIGS; i++) if (!a32_proxy_guest((uint64_t)(uintptr_t)cfg[i], &out[i])) got = i;   /* no room for more stand-ins */
    if (num) *num = got;
    return ok;
}

static void gl_debug_callback(const void *cb, const void *user) { (void)cb; (void)user; }   /* the driver would call the game's 32-bit code, from its own threads */

static const struct { const char *name; void *fn; void **real; } g_own[] = {
    {"glGetString", (void *)gl_string, (void **)&r_glGetString}, {"glGetStringi", (void *)gl_stringi, (void **)&r_glGetStringi}, {"eglQueryString", (void *)egl_string, (void **)&r_eglQueryString},
    {"eglChooseConfig", (void *)egl_choose, (void **)&r_eglChooseConfig}, {"glDebugMessageCallback", (void *)gl_debug_callback, NULL},
};
void *a32_gl_fn(const char *name, void *real) {
    for (size_t i = 0; real && i < sizeof g_own / sizeof *g_own; i++) if (!strcmp(g_own[i].name, name)) {
        if (g_own[i].real) *g_own[i].real = real;
        return g_own[i].fn;
    }
    return real;
}
