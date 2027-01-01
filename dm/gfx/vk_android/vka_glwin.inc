// 3DECKER-NX: games that draw their whole frame with OpenGL (they import eglCreateWindowSurface, or no nvnBootstrapLoader: GameMaker, LÖVE, MonoGame and other engines; a few,
// Shantae, show a movie with NVN first, and both windows go to the same presenter). Included at the end of vka_gl.c, by both
// replays (vk_android, vk_android_mali). Nothing here is reached by another NVN game, those with an
// OpenGL UI and no window of its own included (NARUTO X BORUTO CONNECTIONS): glw_find and vka_gl_import answer only when gl_game() is true.
//
// The phone's own OpenGL ES driver draws (a Vulkan driver the player chose, Turnip, has no OpenGL), and our own Vulkan presenter shows the frames, as those of an NVN game:
//   · the game's window surface is a pbuffer of its configuration; the framebuffer 0 it draws into is that pbuffer
//   · eglSwapBuffers copies framebuffer 0, turned the right way up, into a texture over an AHardwareBuffer, waits for that copy, and gives the buffer to the replay
//     (hle_nvn.c nvn_glwin_*), which copies it into a window texture and presents it
// so aspect, filters, overlay, frame limit, frame generation, screenshots, pause and resume and a new Android window are the presenter's and need nothing here. Handing the
// Android window to EGL instead (peanuts-native #995 by frankzzz) loses them, and needs a pacing of its own.
// The names a game asks (window surface, queries, the desktop calls) and what a game expects of each were learned from peanuts-native #995 (frankzzz), #1204, #3147, #3148
// (Filip722) and #3154 (stiben7), all GPL-3.0-or-later; the desktop conversions below are #3154's.
#include "../vk_android/vka_glsl_fix.h"
#include "../vk_android/vka_gl150.h"
#include "../vk_android/vka_glbc.h"
#include "../vk_android/vka_glff.h"
#include <stdlib.h>
#include <unistd.h>
void dm_vi_layer_size(int *w, int *h);   // dm/gfx/hle_vi.c
int dm_opmode(void);                     // dm/host/hle_oe.c
int nvn_glwin_open(int w, int h, uint64_t serial[3]);   // dm/gfx/nvn/hle_nvn.c
void nvn_glwin_close(void);
uint64_t nvn_glwin_show(int slot, int interval);

static int gl_game(void) {   // decided once main's symbols are known: the loader binds imports after every module is mapped
    static _Atomic int is = -1; int v = atomic_load_explicit(&is, memory_order_relaxed);
    int (*has)(const char *) = dm_guest_imports ? dm_guest_imports : dm_game_imports;   // 3DECKER-NX: a 32-bit game's imports are not in the loader's list: each one was an OpenGL game
    if (v < 0) { v = has("eglCreateWindowSurface") || !has("nvnBootstrapLoader"); atomic_store_explicit(&is, v, memory_order_relaxed); }
    return v;
}

// A name of these games' own table, never in the host's import table (swhle), so other games see no difference
typedef struct { const char *name; const void *fn; } glw_ent;
#define GLW(name, ret, ...)                                                                         \
    static ret w_##name(__VA_ARGS__) __attribute__((used));                                        \
    GLSTUB(w_##name);                                                                               \
    static ret w_##name(__VA_ARGS__)

// ---------- The window ----------
#define GW_N 3
typedef struct { AHardwareBuffer *ahb; EGLImageKHR img; GLuint tex, fbo; uint64_t sync, fence; } gw_slot;
static struct {
    EGLSurface pb; EGLConfig cfg; unsigned gen; int pw, ph;   // the pbuffer, at least 1920x1080: a smaller picture is its lower left part, so a change of size needs no new surface
    int lw, lh;            // the size the game was told
    int w, h, wider;       // the picture's size now; frames in a row whose viewport was larger than it
    int open, cur, pending, slow, quick, interval;   // pending: a frame drawn and not shown yet (gw_swap), -1 none
    EGLContext ctx; unsigned long long frames; gw_slot s[GW_N];
} g_gw = {.pending = -1, .interval = 1};
static struct { __typeof__(&glBlitFramebuffer) Blit; __typeof__(&glGenFramebuffers) GenFb; __typeof__(&glDeleteFramebuffers) DelFb; __typeof__(&glCheckFramebufferStatus) Status;
                __typeof__(&glIsEnabled) IsEnabled; __typeof__(&glEnable) Enable; __typeof__(&glDisable) Disable; } GW;

// The size the game's layer has: what it asked vi::CreateLayer, else the display's of the operation mode (oe::GetDefaultDisplayResolution answers the same)
static void gw_layer(int *w, int *h) {
    *w = *h = 0; dm_vi_layer_size(w, h);
    if (*w <= 0 || *h <= 0) { int con = dm_opmode() == 1; *w = con ? 1920 : 1280; *h = con ? 1080 : 720; }
}
static int gw_is(EGLSurface s) { return s != EGL_NO_SURFACE && s == g_gw.pb; }

GLW(eglChooseConfig, EGLBoolean, EGLDisplay d, const EGLint *attr, EGLConfig *cfg, EGLint n, EGLint *num) {
    REAL(eglChooseConfig); if (!r_) return EGL_FALSE;
    EGLint a[64], got = 0; int k = 2 * vkg_config_attrs(attr, a, 60), st = 0;
    for (int i = 0; i < k; i += 2) {
        if (a[i] == EGL_SURFACE_TYPE) { if (a[i + 1] != EGL_DONT_CARE) a[i + 1] = (a[i + 1] & ~EGL_WINDOW_BIT) | EGL_PBUFFER_BIT; st = 1; }
        if (a[i] == EGL_SAMPLES || a[i] == EGL_SAMPLE_BUFFERS) a[i + 1] = 0;   // OpenGL ES cannot turn a multisampled picture over while it resolves it
    }
    if (!st) { a[k++] = EGL_SURFACE_TYPE; a[k++] = EGL_PBUFFER_BIT; }
    a[k] = EGL_NONE;
    FP_IN; EGLBoolean ok = r_(d, a, cfg, n, &got);
    if (!ok || !got) {
        const EGLint any[] = {EGL_RENDERABLE_TYPE, EGL_OPENGL_ES3_BIT, EGL_SURFACE_TYPE, EGL_PBUFFER_BIT, EGL_RED_SIZE, 8, EGL_GREEN_SIZE, 8, EGL_BLUE_SIZE, 8, EGL_ALPHA_SIZE, 8,
                              EGL_DEPTH_SIZE, 24, EGL_STENCIL_SIZE, 8, EGL_NONE};
        GRED("eglChooseConfig: the system has no configuration for the game's attributes (%d of them): RGBA8 with depth 24 and stencil 8 instead", k / 2);
        got = 0; ok = r_(d, any, cfg, n, &got);
    }
    FP_OUT;
    if (num) *num = got;
    return ok;
}
// The desktop version a game asked for, past 3.3: its loader reads the version's text and wants that one (glGetString). A 3.x request keeps the system's text, by which engines that
// know OpenGL ES (LÖVE, GameMaker) take their ES paths
static _Atomic int g_desk_major = -1, g_desk_minor = -1;
GLW(eglCreateContext, EGLContext, EGLDisplay d, EGLConfig cfg, EGLContext share, const EGLint *attr) {
    int maj = -1, min = -1;
    for (int i = 0; attr && attr[i] != EGL_NONE; i += 2) { if (attr[i] == VKG_CONTEXT_MAJOR_VERSION) maj = attr[i + 1]; if (attr[i] == VKG_CONTEXT_MINOR_VERSION) min = attr[i + 1]; }
    EGLContext c = h_eglCreateContext(d, cfg, share, attr);
    GLOG("eglCreateContext: the game asked %s %d.%d (-1: not named)%s", g_desktop_api ? "OpenGL" : "OpenGL ES", maj, min, c == EGL_NO_CONTEXT ? ": refused" : "");
    int tma, tmi; if (c != EGL_NO_CONTEXT && g_desktop_api && (maj >= 4 || gl_low_es3()) && vkg_desktop_text(maj, min, &tma, &tmi)) { g_desk_major = tma; g_desk_minor = tmi; }
    return c;
}
GLW(eglDestroyContext, EGLBoolean, EGLDisplay d, EGLContext c) {
    EGLBoolean ok = h_eglDestroyContext(d, c);
    if (ok && c == g_gw.ctx) g_gw.ctx = EGL_NO_CONTEXT;   // its framebuffers are gone: a new context, even of the same handle, gets its own
    return ok;
}
GLW(eglCreateWindowSurface, EGLSurface, EGLDisplay d, EGLConfig cfg, void *win, const EGLint *attr) {
    (void)win;
    if (g_gw.pb != EGL_NO_SURFACE && g_gw.gen != atomic_load(&g_egl_gen)) g_gw.pb = EGL_NO_SURFACE;   // (eglTerminate destroyed it)
    gw_layer(&g_gw.lw, &g_gw.lh);
    if (g_gw.pb != EGL_NO_SURFACE && g_gw.cfg == cfg && g_gw.lw <= g_gw.pw && g_gw.lh <= g_gw.ph) return g_gw.pb;   // a game may destroy its surface and make it again (#995)
    for (int i = 0; attr && attr[i] != EGL_NONE; i += 2) if (attr[i] == 0x309D /* EGL_GL_COLORSPACE */ && attr[i + 1] == 0x3089 /* sRGB */) GRED("the game asked for an sRGB window surface: it gets a linear one");
    REAL(eglCreatePbufferSurface); if (!r_) return EGL_NO_SURFACE;
    int pw = g_gw.lw > 1920 ? g_gw.lw : 1920, ph = g_gw.lh > 1080 ? g_gw.lh : 1080;
    const EGLint a[] = {EGL_WIDTH, pw, EGL_HEIGHT, ph, EGL_NONE};
    FP_IN;
    EGLSurface s = r_(d, cfg, a);
    if (s == EGL_NO_SURFACE) {   // a configuration the game found another way (eglGetConfigs) without pbuffers: the nearest one with them
        REAL(eglGetConfigAttrib); __typeof__(&eglChooseConfig) choose = (__typeof__(&eglChooseConfig))sym("eglChooseConfig");
        static const EGLint want[] = {EGL_RED_SIZE, EGL_GREEN_SIZE, EGL_BLUE_SIZE, EGL_ALPHA_SIZE, EGL_DEPTH_SIZE, EGL_STENCIL_SIZE};
        EGLint q[20], n = 0; int k = 0; q[k++] = EGL_SURFACE_TYPE; q[k++] = EGL_PBUFFER_BIT; q[k++] = EGL_RENDERABLE_TYPE; q[k++] = EGL_OPENGL_ES3_BIT;
        for (int i = 0; i < 6; i++) { EGLint v = 0; if (r_) r_(d, cfg, want[i], &v); q[k++] = want[i]; q[k++] = v; }
        q[k] = EGL_NONE; EGLConfig c2 = NULL;
        __typeof__(&eglCreatePbufferSurface) mk = (__typeof__(&eglCreatePbufferSurface))sym("eglCreatePbufferSurface");
        if (choose && choose(d, q, &c2, 1, &n) && n) s = mk(d, c2, a);
    }
    FP_OUT;
    if (s == EGL_NO_SURFACE) { GRED("no %dx%d pbuffer for the game's window (%#x): it has no picture", pw, ph, h_eglGetError()); return s; }
    // (a surface this one replaces is left to eglTerminate: it may still be current on a thread)
    g_gw.pb = s; g_gw.cfg = cfg; g_gw.gen = atomic_load(&g_egl_gen); g_gw.pw = pw; g_gw.ph = ph;
    GLOG("the game's window: %dx%d, drawn by the system's OpenGL ES, shown by the Vulkan presenter", g_gw.lw, g_gw.lh);
    return s;
}
GLW(eglDestroySurface, EGLBoolean, EGLDisplay d, EGLSurface s) {
    if (gw_is(s)) return EGL_TRUE;   // kept for the next eglCreateWindowSurface
    REAL(eglDestroySurface); if (!r_) return EGL_FALSE; FP_IN; EGLBoolean ok = r_(d, s); FP_OUT; return ok;
}
GLW(eglQuerySurface, EGLBoolean, EGLDisplay d, EGLSurface s, EGLint a, EGLint *v) {
    if (gw_is(s) && v && (a == EGL_WIDTH || a == EGL_HEIGHT)) { gw_layer(&g_gw.lw, &g_gw.lh); *v = a == EGL_WIDTH ? g_gw.lw : g_gw.lh; return EGL_TRUE; }
    REAL(eglQuerySurface); if (!r_) return EGL_FALSE; FP_IN; EGLBoolean ok = r_(d, s, a, v); FP_OUT; return ok;
}
GLW(eglSurfaceAttrib, EGLBoolean, EGLDisplay d, EGLSurface s, EGLint a, EGLint v) {
    if (gw_is(s)) return EGL_TRUE;
    REAL(eglSurfaceAttrib); if (!r_) return EGL_FALSE; FP_IN; EGLBoolean ok = r_(d, s, a, v); FP_OUT; return ok;
}
// 0 (no wait) becomes 1: an engine that steps once a swap would run at whatever rate the phone reaches (#995 measured twice the speed on a 120 Hz panel)
GLW(eglSwapInterval, EGLBoolean, EGLDisplay d, EGLint n) { (void)d; g_gw.interval = n < 1 ? 1 : n > 4 ? 4 : n; return EGL_TRUE; }

// A game that never sets an interval and moves one step a frame for 30 frames a second (Yu-Gi-Oh! Legacy of the Duelist: Link Evolution): DM_GL_HALF_RATE=1, its option, keeps each
// frame for two display ticks at least. After nx2android's DM_GL_SWAP_INTERVAL (rospec14, MIT)
static int gw_interval(int asked, int half) { return half && asked < 2 ? 2 : asked; }
static int gw_half(void) { static int on = -1; if (on < 0) { const char *e = getenv("DM_GL_HALF_RATE"); on = e && atoi(e) == 1; if (on) GLOG("at most half the display's 60 ticks (DM_GL_HALF_RATE)"); } return on; }

static void gw_free(int gl) {   // gl: the context that made the GL names is current
    if (g_gw.open) nvn_glwin_close();
    for (int i = 0; i < GW_N; i++) {
        gw_slot *s = &g_gw.s[i];
        if (s->sync) sync_free(s->sync);
        if (gl && s->fbo) GW.DelFb(1, &s->fbo);
        if (gl && s->tex) G.DeleteTextures(1, &s->tex);
        if (s->img != EGL_NO_IMAGE_KHR) G.DestroyImage(g_dpy, s->img);
        if (s->ahb) AHardwareBuffer_release(s->ahb);
        memset(s, 0, sizeof *s);
    }
    g_gw.open = 0; g_gw.pending = -1; g_gw.cur = g_gw.slow = g_gw.quick = 0;
}
static int gw_make(int w, int h, EGLContext ctx) {   // with the game's context current; its bindings are put back
    if (!GW.Blit) {
        GW.GenFb = (__typeof__(GW.GenFb))sym("glGenFramebuffers"); GW.DelFb = (__typeof__(GW.DelFb))sym("glDeleteFramebuffers"); GW.Status = (__typeof__(GW.Status))sym("glCheckFramebufferStatus");
        GW.IsEnabled = (__typeof__(GW.IsEnabled))sym("glIsEnabled"); GW.Enable = (__typeof__(GW.Enable))sym("glEnable"); GW.Disable = (__typeof__(GW.Disable))sym("glDisable");
        GW.Blit = (__typeof__(GW.Blit))sym("glBlitFramebuffer");
    }
    if (!g_native_buffer || !G.NativeClientBuffer || !G.CreateImage || !G.ImageTexture2D || !GW.Blit) { GRED("the system's OpenGL ES cannot draw into an AHardwareBuffer: the game has no picture"); return 0; }
    for (int k = 0; k < 8; k++) { GLenum pre = G.GetError(); if (!pre) break; if (!g_pend_err) g_pend_err = pre; }   // the game's own errors stay the game's
    GLint tex = 0, dfb = 0, rfb = 0; G.GetIntegerv(GL_TEXTURE_BINDING_2D, &tex); G.GetIntegerv(GL_DRAW_FRAMEBUFFER_BINDING, &dfb); G.GetIntegerv(GL_READ_FRAMEBUFFER_BINDING, &rfb);
    int ok = 1;
    for (int i = 0; i < GW_N && ok; i++) {
        gw_slot *s = &g_gw.s[i];
        // CPU_READ_RARELY: a linear buffer, as in share_make
        AHardwareBuffer_Desc ad = {.width = (uint32_t)w, .height = (uint32_t)h, .layers = 1, .format = AHARDWAREBUFFER_FORMAT_R8G8B8A8_UNORM,
                                   .usage = AHARDWAREBUFFER_USAGE_GPU_SAMPLED_IMAGE | AHARDWAREBUFFER_USAGE_GPU_COLOR_OUTPUT | AHARDWAREBUFFER_USAGE_CPU_READ_RARELY};
        if (AHardwareBuffer_allocate(&ad, &s->ahb) || !s->ahb) { s->ahb = NULL; ok = 0; break; }
        const EGLint ia[] = {EGL_IMAGE_PRESERVED_KHR, EGL_TRUE, EGL_NONE};
        s->img = G.CreateImage(g_dpy, EGL_NO_CONTEXT, EGL_NATIVE_BUFFER_ANDROID, G.NativeClientBuffer(s->ahb), ia);
        if (s->img == EGL_NO_IMAGE_KHR) { ok = 0; break; }
        G.GenTextures(1, &s->tex); G.BindTexture(GL_TEXTURE_2D, s->tex); G.ImageTexture2D(GL_TEXTURE_2D, s->img);
        G.TexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_NEAREST); G.TexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_NEAREST);
        GW.GenFb(1, &s->fbo); G.BindFramebuffer(GL_DRAW_FRAMEBUFFER, s->fbo); G.FramebufferTexture2D(GL_DRAW_FRAMEBUFFER, GL_COLOR_ATTACHMENT0, GL_TEXTURE_2D, s->tex, 0);
        ok = GW.Status(GL_DRAW_FRAMEBUFFER) == GL_FRAMEBUFFER_COMPLETE;
    }
    G.BindTexture(GL_TEXTURE_2D, (GLuint)tex); G.BindFramebuffer(GL_DRAW_FRAMEBUFFER, (GLuint)dfb); G.BindFramebuffer(GL_READ_FRAMEBUFFER, (GLuint)rfb);
    GLenum err = G.GetError();
    if (!ok || err) { GRED("the frames' %dx%d AHardwareBuffers (GL error %#x, EGL %#x): the game has no picture", w, h, err, h_eglGetError()); gw_free(1); return 0; }
    uint64_t serial[GW_N];
    if (!nvn_glwin_open(w, h, serial)) { GRED("the Vulkan presenter did not start: the game has no picture"); gw_free(1); return 0; }
    pthread_mutex_lock(&g_mu);
    for (int i = 0; i < GW_N && g_nbind < (int)(sizeof g_bind / sizeof *g_bind); i++) { AHardwareBuffer_acquire(g_gw.s[i].ahb); g_bind[g_nbind++] = (bind_t){serial[i], g_gw.s[i].ahb}; }
    atomic_store(&g_any_bind, 1);
    pthread_mutex_unlock(&g_mu);
    if (!V.gl_ahb) GRED("this Vulkan driver cannot import AHardwareBuffers: the game's picture stays black (try another driver)");
    g_gw.open = 1; g_gw.w = w; g_gw.h = h; g_gw.ctx = ctx;
    GLOG("the game's frames: %dx%d", w, h);
    return 1;
}
static void gw_show(int i) {
    gw_slot *s = &g_gw.s[i];
    if (!sync_wait(s->sync, 2000000000ull)) GRED("OpenGL took more than 2 s for a frame: shown as it is");
    sync_free(s->sync); s->sync = 0;
    s->fence = nvn_glwin_show(i, gw_interval(g_gw.interval, gw_half()));   // paces the game too, as nvnWindowAcquireTexture does
}
GLW(eglSwapBuffers, EGLBoolean, EGLDisplay d, EGLSurface surf) {
    (void)d;
    pthread_once(&g_fn_once, fn_load);
    EGLContext ctx = G.CurrentContext ? G.CurrentContext() : EGL_NO_CONTEXT;
    if (!gw_is(surf)) return EGL_TRUE;   // (nothing to swap on a pbuffer of the game's)
    if (ctx == EGL_NO_CONTEXT) return EGL_FALSE;
    FP_IN;
    int lw, lh; gw_layer(&lw, &lh);
    if (lw > g_gw.pw) lw = g_gw.pw;
    if (lh > g_gw.ph) lh = g_gw.ph;
    static int tw, th; if (lw != tw || lh != th) { tw = lw; th = lh; g_gw.wider = 0; }   // a new layer or operation mode: its size again
    GLint vp[4] = {0}, dfb = 0, rfb = 0; G.GetIntegerv(GL_VIEWPORT, vp); G.GetIntegerv(GL_DRAW_FRAMEBUFFER_BINDING, &dfb); G.GetIntegerv(GL_READ_FRAMEBUFFER_BINDING, &rfb);
    int w = lw, h = lh;
    // A game that draws a larger picture than its layer (1920x1080 in handheld mode) shows all of it: from the 8th frame in a row, so one odd viewport changes nothing
    if (!dfb && !vp[0] && !vp[1] && vp[2] >= lw && vp[3] >= lh && (vp[2] > lw || vp[3] > lh) && vp[2] <= g_gw.pw && vp[3] <= g_gw.ph) { if (g_gw.wider < 8) g_gw.wider++; } else if (!dfb) g_gw.wider = 0;
    if (g_gw.wider >= 8) { w = dfb ? g_gw.w : vp[2]; h = dfb ? g_gw.h : vp[3]; }
    if (g_gw.open && (w != g_gw.w || h != g_gw.h || ctx != g_gw.ctx)) gw_free(ctx == g_gw.ctx);
    static int refused; if (!g_gw.open && (refused || !gw_make(w, h, ctx))) { refused = 1; FP_OUT; usleep(16000); return EGL_TRUE; }
    int k = g_gw.cur; gw_slot *s = &g_gw.s[k];
    if (s->fence) { if (!mtl_wait(s->fence, 2000000000ull)) GRED("Vulkan took more than 2 s to read a frame"); s->fence = 0; }
    int sc = GW.IsEnabled(GL_SCISSOR_TEST); if (sc) GW.Disable(GL_SCISSOR_TEST);
    G.BindFramebuffer(GL_READ_FRAMEBUFFER, 0); G.BindFramebuffer(GL_DRAW_FRAMEBUFFER, s->fbo);
    GW.Blit(0, 0, w, h, 0, h, w, 0, GL_COLOR_BUFFER_BIT, GL_NEAREST);   // row 0 is the bottom in GL and the top in the window texture
    G.BindFramebuffer(GL_DRAW_FRAMEBUFFER, (GLuint)dfb); G.BindFramebuffer(GL_READ_FRAMEBUFFER, (GLuint)rfb);
    if (sc) GW.Enable(GL_SCISSOR_TEST);
    if (!g_gw.frames++) { GLenum e = G.GetError(); if (e) GRED("the first frame's copy: GL error %#x (possibly an earlier call of the game's)", e); }
    s->sync = sync_from_gl(NULL);
    FP_OUT;
    g_gw.cur = (k + 1) % GW_N;
    // The picture goes to Vulkan when OpenGL has finished it. Waiting here makes the CPU and the GPU take turns, which a light game never notices; after three frames in a row that
    // took the GPU over 4 ms, each swap shows the frame before instead (its copy is done by then) and the two work side by side, one frame later. Every 64th frame looks if it
    // can go back
    if (g_gw.pending >= 0) {
        int p = g_gw.pending;
        if (g_gw.frames % 64 == 0) g_gw.quick = sync_wait(s->sync, 4000000) ? g_gw.quick + 1 : 0;
        if (g_gw.quick >= 3) { sync_free(g_gw.s[p].sync); g_gw.s[p].sync = 0; g_gw.pending = -1; g_gw.slow = g_gw.quick = 0; gw_show(k); }
        else { gw_show(p); g_gw.pending = k; }
    } else {
        g_gw.slow = sync_wait(s->sync, 4000000) ? 0 : g_gw.slow + 1;
        if (g_gw.slow >= 3) { g_gw.pending = k; g_gw.quick = 0; } else gw_show(k);
    }
    return EGL_TRUE;
}

// ---------- Desktop OpenGL ----------
GLW(glGetString, const GLubyte *, GLenum n) {   // GL_VERSION in desktop GL's form for a game that made an OpenGL 4 context (vkg_desktop_version, #3154)
    const GLubyte *v = h_glGetString(n);
    if (n != GL_VERSION || !v || g_desk_major <= 0) return v;
    static char buf[256]; vkg_desktop_version(buf, sizeof buf, g_desk_major, g_desk_minor, (const char *)v);
    return (const GLubyte *)buf;
}
// The game's GLSL with what NVIDIA's compiler takes and OpenGL ES's refuses changed (vka_glsl_fix.h, vka_gl150.h). A source none of them changes goes as the game gave it
GLW(glShaderSource, void, GLuint sh, GLsizei n, const GLchar *const *src, const GLint *len) {
    REAL(glShaderSource); if (!r_) return;
    FP_IN;
    char *joined = NULL, *out = n > 0 && src ? vkg_gl150(n, src, len) : NULL;
    size_t tot = 0; int changes = 0;
    if (!out && n > 0 && src) {
        for (GLsizei i = 0; i < n; i++) tot += src[i] ? (len && len[i] >= 0 ? (size_t)len[i] : strlen(src[i])) : 0;
        if ((joined = malloc(tot + 1))) {
            size_t at = 0;
            for (GLsizei i = 0; i < n; i++) if (src[i]) { size_t l = len && len[i] >= 0 ? (size_t)len[i] : strlen(src[i]); memcpy(joined + at, src[i], l); at += l; }
            joined[at] = 0;
            GLint type = 0; __typeof__(&glGetShaderiv) gsi = (__typeof__(&glGetShaderiv))sym("glGetShaderiv"); if (gsi) gsi(sh, GL_SHADER_TYPE, &type);
            char *es = vkgs_desktop(joined, at, type == GL_FRAGMENT_SHADER);
            if (es) { free(joined); joined = es; at = strlen(es); }
            char *odd = vkgs_es3_odd(joined, at, type == GL_FRAGMENT_SHADER);
            if (odd) { free(joined); joined = odd; at = strlen(odd); }
            out = vkgs_fix(joined, at, &changes);
            if (!out && (es || odd)) { out = joined; joined = NULL; }
        }
    }
    if (out) {
        static _Atomic int told; if (!atomic_exchange(&told, 1)) GLOG("shaders with what only the console's compiler takes: changed for OpenGL ES (the first is shader %u)", sh);
        const GLchar *one = out; r_(sh, 1, &one, NULL);
    } else r_(sh, n, src, len);
    FP_OUT;
    free(out); free(joined);
}
GLW(glCompileShader, void, GLuint sh) {   // a shader the driver refuses is what a black or partial picture comes from: the first six are in the log
    h_glCompileShader(sh);
    static _Atomic int told;
    REAL(glGetShaderiv); __typeof__(&glGetShaderInfoLog) il = (__typeof__(&glGetShaderInfoLog))sym("glGetShaderInfoLog");
    FP_IN; GLint ok = 1; if (r_) r_(sh, GL_COMPILE_STATUS, &ok);
    if (!ok) {   // once more without a ; after a body (vkgs_body_semi), then with a mix() that takes a bool (vkgs_mix_bool); the game's own source is put back when that is not it either
        __typeof__(&glGetShaderSource) gs = (__typeof__(&glGetShaderSource))sym("glGetShaderSource"); __typeof__(&glShaderSource) ss = (__typeof__(&glShaderSource))sym("glShaderSource");
        __typeof__(&glCompileShader) cs = (__typeof__(&glCompileShader))sym("glCompileShader");
        GLint n = 0; r_(sh, GL_SHADER_SOURCE_LENGTH, &n); char *was = gs && ss && cs && n > 1 ? malloc((size_t)n) : NULL;
        if (was) {
            gs(sh, n, NULL, was); const GLchar *one = was; char *semi = vkgs_body_semi(was, strlen(was)), *mix = NULL;
            if (semi) { one = semi; ss(sh, 1, &one, NULL); cs(sh); r_(sh, GL_COMPILE_STATUS, &ok); }
            if (!ok && (mix = vkgs_mix_bool(one, strlen(one)))) { one = mix; ss(sh, 1, &one, NULL); cs(sh); r_(sh, GL_COMPILE_STATUS, &ok); }
            if (!ok && one != was) { one = was; ss(sh, 1, &one, NULL); cs(sh); }
            free(semi); free(mix); free(was);
        }
    }
    if (!ok && il && atomic_load(&told) < 6) { char m[600] = ""; il(sh, sizeof m, NULL, m); atomic_fetch_add(&told, 1); LOG("[RED] [gl] shader %u does not compile in the system's OpenGL ES: %s", sh, m); }
    FP_OUT;
}
// Colour-index images through a palette: GL's compatibility pixel transfer (glColorTable, GL_INDEX_SHIFT / GL_INDEX_OFFSET), which the game's texture loader sets for its
// paletted images. ES has neither, so glTexImage2D expands a GL_COLOR_INDEX image to RGBA8 through the palette, as the Mac's upload does (CV_INDEX)
#define VKG_COLOR_INDEX 0x1900
#define VKG_COLOR_TABLE 0x80D0
#define VKG_INDEX_SHIFT 0x0D12
#define VKG_INDEX_OFFSET 0x0D13
static uint32_t g_palette[256]; static int g_npalette, g_index_shift, g_index_offset;
GLW(glPixelTransferi, void, GLenum p, GLint v) {
    if (p == VKG_INDEX_SHIFT) g_index_shift = v; else if (p == VKG_INDEX_OFFSET) g_index_offset = v; else GRED("glPixelTransferi(%#x): not implemented (desktop GL only)", p);
}
GLW(glColorTable, void, GLenum target, GLenum ifmt, GLsizei w, GLenum format, GLenum type, const void *table) {
    if (target != VKG_COLOR_TABLE || type != GL_UNSIGNED_BYTE || (format != GL_RGBA && format != GL_RGB) || w <= 0 || !table) { GRED("glColorTable(%#x, %#x, %d, %#x, %#x): not implemented", target, ifmt, w, format, type); return; }
    g_npalette = w > 256 ? 256 : w; const uint8_t *t = table;
    for (int i = 0; i < g_npalette; i++)
        g_palette[i] = format == GL_RGBA ? (uint32_t)t[4 * i] | t[4 * i + 1] << 8 | t[4 * i + 2] << 16 | (uint32_t)t[4 * i + 3] << 24 : (uint32_t)t[3 * i] | t[3 * i + 1] << 8 | t[3 * i + 2] << 16 | 0xff000000u;
    static _Atomic int told; if (!atomic_exchange(&told, 1)) GLOG("paletted textures (glColorTable, %d entries): expanded to RGBA8 at upload, index shift %d", w, g_index_shift);
}
// Fixed-function texturing, which the game's programs replace (the Mac's layer ignores it too)
GLW(glTexEnvi, void, GLenum t, GLenum p, GLint v) { (void)t; (void)p; (void)v; }
// ES has only the float form
GLW(glClearDepth, void, double d) { REAL(glClearDepthf); if (!r_) return; FP_IN; r_((GLfloat)d); FP_OUT; }
// GL 4.5's direct state access form of glEnableVertexAttribArray: the vertex array bound for the call, the game's binding put back
GLW(glEnableVertexArrayAttrib, void, GLuint vao, GLuint i) {
    REAL(glEnableVertexAttribArray); if (!r_) return;
    static __typeof__(&glBindVertexArray) bind; static __typeof__(&glGetIntegerv) geti;
    if (!bind) bind = (__typeof__(bind))sym("glBindVertexArray");
    if (!geti) geti = (__typeof__(geti))sym("glGetIntegerv");
    if (!bind || !geti) return;
    FP_IN; GLint was = 0; geti(GL_VERTEX_ARRAY_BINDING, &was);
    if ((GLuint)was != vao) bind(vao);
    r_(i);
    if ((GLuint)was != vao) bind((GLuint)was);
    FP_OUT;
}
// Desktop GL upload combinations OpenGL ES refuses, made into the ES ones (the Mac's layer, hle_gl.m fmt_pick, takes the same):
//   · a depth format with float data (Digimon's depth target: DEPTH_COMPONENT24, GL_FLOAT): ES pairs float depth data only with DEPTH_COMPONENT32F; desktop's 32-bit
//     unsigned normalized depth has no ES format, 24 bits are the nearest
//   · BGRA bytes (GL_BGRA, GL_UNSIGNED_BYTE) into an RGBA texture: ES takes BGRA only into a BGRA_EXT texture, which it cannot render into; the bytes are swapped to RGBA
//   · an unsized internal format ES has no unsized form of (GL_RED, GL_RG; desktop's component counts 1 to 4), or that ES takes only with byte data (GL_RGB, GL_RGBA with
//     float data): the sized format of the data's type. Digimon's movie planes are GL_RED and GL_RG textures of bytes (refused, so the YUV shader read zeros: a green picture)
static GLint es_internal_format(GLint ifmt, GLenum ty) {
    int depth = ifmt == GL_DEPTH_COMPONENT || ifmt == GL_DEPTH_COMPONENT16 || ifmt == GL_DEPTH_COMPONENT24 || ifmt == 0x81A7 /* GL_DEPTH_COMPONENT32 */;
    if (depth && ty == GL_FLOAT) return GL_DEPTH_COMPONENT32F;
    if (ifmt == 0x81A7) return GL_DEPTH_COMPONENT24;
    int half = ty == GL_HALF_FLOAT || ty == 0x8D61 /* GL_HALF_FLOAT_OES */, fl = ty == GL_FLOAT;
    switch (ifmt) {
        case GL_RED: case 1: return fl ? GL_R32F : half ? GL_R16F : ty == GL_UNSIGNED_BYTE ? GL_R8 : ifmt;
        case GL_RG: case 2: return fl ? GL_RG32F : half ? GL_RG16F : ty == GL_UNSIGNED_BYTE ? GL_RG8 : ifmt;
        case GL_RGB: case 3: return fl ? GL_RGB32F : half ? GL_RGB16F : GL_RGB;
        case GL_RGBA: case 4: return fl ? GL_RGBA32F : half ? GL_RGBA16F : GL_RGBA;
    }
    return ifmt;
}
static GLint g_saved_align = 4, g_saved_row;
static void unpack_tight(int on) {   // a converted image is tightly packed: alignment 4, no row length, the game's put back after the upload
    static __typeof__(&glGetIntegerv) geti; static __typeof__(&glPixelStorei) store;
    if (!geti) geti = (__typeof__(geti))sym("glGetIntegerv");
    if (!store) store = (__typeof__(store))sym("glPixelStorei");
    if (!geti || !store) return;
    if (on) { geti(GL_UNPACK_ALIGNMENT, &g_saved_align); geti(GL_UNPACK_ROW_LENGTH, &g_saved_row); store(GL_UNPACK_ALIGNMENT, 4); store(GL_UNPACK_ROW_LENGTH, 0); }
    else { store(GL_UNPACK_ALIGNMENT, g_saved_align); store(GL_UNPACK_ROW_LENGTH, g_saved_row); }
}
// The game's BGRA8 image (its unpack alignment and row length; none from a pixel unpack buffer) as tightly packed RGBA8, malloc'd; NULL when there is nothing to convert
static void *bgra_to_rgba(const void *p, GLsizei w, GLsizei h) {
    static __typeof__(&glGetIntegerv) geti; if (!geti) geti = (__typeof__(geti))sym("glGetIntegerv");
    if (!p || w <= 0 || h <= 0 || !geti) return NULL;
    GLint align = 4, row = 0, pbo = 0; geti(GL_UNPACK_ALIGNMENT, &align); geti(GL_UNPACK_ROW_LENGTH, &row); geti(GL_PIXEL_UNPACK_BUFFER_BINDING, &pbo);
    if (pbo) { GRED("BGRA image from a pixel unpack buffer: not converted"); return NULL; }
    size_t sp = (size_t)(row > 0 ? row : w) * 4; if (align > 1) sp = (sp + align - 1) / align * align;
    uint8_t *d = malloc((size_t)w * h * 4); if (!d) return NULL;
    for (GLsizei y = 0; y < h; y++) {
        const uint8_t *s = (const uint8_t *)p + y * sp; uint8_t *o = d + (size_t)y * w * 4;
        for (GLsizei x = 0; x < w; x++) { o[4 * x] = s[4 * x + 2]; o[4 * x + 1] = s[4 * x + 1]; o[4 * x + 2] = s[4 * x]; o[4 * x + 3] = s[4 * x + 3]; }
    }
    return d;
}
// An upload the system refuses, once for each kind of upload; the error stays the game's
static void upload_check(GLint ifmt, GLenum f, GLenum ty, GLsizei w, GLsizei h) {
    static _Thread_local uint64_t seen[64]; static _Thread_local int nseen; uint64_t key = (uint64_t)(ifmt & 0xffff) << 32 | (uint64_t)(f & 0xffff) << 16 | (ty & 0xffff);
    for (int i = 0; i < nseen; i++) if (seen[i] == key) return;
    if (nseen == 64) return;
    seen[nseen++] = key;
    pthread_once(&g_fn_once, fn_load);
    GLenum e = G.GetError ? G.GetError() : 0; if (!e) return;
    if (!g_pend_err) g_pend_err = e;
    LOG("[RED] [gl] glTexImage2D / glTexSubImage2D internal format %#x, format %#x, type %#x, %dx%d: GL error %#x (or from an earlier call)", ifmt, f, ty, w, h, e);
}
GLW(glTexImage2D, void, GLenum t, GLint l, GLint ifmt, GLsizei w, GLsizei h, GLint b, GLenum f, GLenum ty, const void *p) {
    REAL(glTexImage2D); if (!r_) return;
    if (f != VKG_COLOR_INDEX) {
        FP_IN;
        GLint es_ifmt = es_internal_format(ifmt ? ifmt : (GLint)f, ty);   // (0: FM24 Touch asks it so, and the console's driver takes the data's format: nx2android's note)
        void *conv = NULL;
        if (f == GL_BGRA_EXT && ty == GL_UNSIGNED_BYTE && ifmt != GL_BGRA_EXT) { conv = bgra_to_rgba(p, w, h); f = GL_RGBA; }   // (a BGRA_EXT texture is OpenGL ES's own: as it is)
        if (conv) unpack_tight(1);
        r_(t, l, es_ifmt, w, h, b, f, ty, conv ? conv : p);
        if (conv) unpack_tight(0);
        upload_check(ifmt, f, ty, w, h);
        FP_OUT; free(conv); return;
    }
    if (ty != GL_UNSIGNED_BYTE || w <= 0 || h <= 0) { GRED("glTexImage2D: colour-index image of type %#x: not implemented", ty); return; }
    static __typeof__(&glGetIntegerv) geti; static __typeof__(&glPixelStorei) store;
    if (!geti) geti = (__typeof__(geti))sym("glGetIntegerv");
    if (!store) store = (__typeof__(store))sym("glPixelStorei");
    FP_IN;
    GLint align = 4, row = 0, pbo = 0;
    if (geti) { geti(GL_UNPACK_ALIGNMENT, &align); geti(GL_UNPACK_ROW_LENGTH, &row); geti(GL_PIXEL_UNPACK_BUFFER_BINDING, &pbo); }
    uint32_t *rgba = NULL;
    if (p && !pbo) {
        size_t sp = (size_t)(row > 0 ? row : w); if (align > 1) sp = (sp + align - 1) / align * align;
        rgba = malloc((size_t)w * h * 4);
        if (rgba) for (GLsizei y = 0; y < h; y++) {
            const uint8_t *src = (const uint8_t *)p + y * sp;
            for (GLsizei x = 0; x < w; x++) {
                int k = ((int)src[x] << g_index_shift) + g_index_offset;
                rgba[(size_t)y * w + x] = g_npalette ? g_palette[k < 0 ? 0 : k >= g_npalette ? g_npalette - 1 : k] : 0xff000000u | src[x] * 0x10101u;
            }
        }
    } else if (pbo) GRED("glTexImage2D: colour-index image from a pixel unpack buffer: not implemented, the texture is made empty");
    if (store) { store(GL_UNPACK_ALIGNMENT, 4); store(GL_UNPACK_ROW_LENGTH, 0); }
    r_(t, l, GL_RGBA8, w, h, b, GL_RGBA, GL_UNSIGNED_BYTE, pbo ? NULL : rgba);
    if (store) { store(GL_UNPACK_ALIGNMENT, align); store(GL_UNPACK_ROW_LENGTH, row); }
    FP_OUT;
    free(rgba);
}
GLW(glTexSubImage2D, void, GLenum t, GLint l, GLint x, GLint y, GLsizei w, GLsizei h, GLenum f, GLenum ty, const void *p) {
    REAL(glTexSubImage2D); if (!r_) return;
    FP_IN;
    void *conv = NULL;
    if (f == GL_BGRA_EXT && ty == GL_UNSIGNED_BYTE) {   // only into a texture glTexImage2D made RGBA; one that is BGRA_EXT takes the bytes as they are
        __typeof__(&glGetTexLevelParameteriv) lp = (__typeof__(&glGetTexLevelParameteriv))sym("glGetTexLevelParameteriv"); GLint in = 0;
        if (lp) lp(t, l, GL_TEXTURE_INTERNAL_FORMAT, &in);
        if (in != GL_BGRA_EXT && in != 0x93A1 /* GL_BGRA8_EXT */ && (conv = bgra_to_rgba(p, w, h))) f = GL_RGBA;
    }
    if (f == 0x1906 /* GL_ALPHA */ || f == 0x1909 /* GL_LUMINANCE */ || f == 0x190A /* GL_LUMINANCE_ALPHA */) {   // into storage glTexStorage2D made R8 or RG8 (below)
        __typeof__(&glGetTexLevelParameteriv) lp = (__typeof__(&glGetTexLevelParameteriv))sym("glGetTexLevelParameteriv"); GLint in = 0;
        if (lp) lp(t, l, GL_TEXTURE_INTERNAL_FORMAT, &in);
        if (in == GL_R8) f = GL_RED; else if (in == GL_RG8) f = GL_RG;
    }
    if (conv) unpack_tight(1);
    r_(t, l, x, y, w, h, f, ty, conv ? conv : p);
    if (conv) unpack_tight(0);
    upload_check(0, f, ty, w, h);
    FP_OUT; free(conv);
}
// Storage in a format OpenGL ES has no sized form of: ALPHA, LUMINANCE and LUMINANCE_ALPHA (Layton's Mystery Journey DX+'s font, nx2android's note) are R8 / RG8 read through a
// swizzle; a BC format the driver lacks is the plain one its blocks are decoded into
static int bc_wanted(GLenum fmt, vkgb_fmt *o) {   // fmt is BC and the driver does not list it
    if (!vkgb_of(fmt, o)) return 0;
    static GLint list[256]; static int n = -1; REAL(glGetIntegerv); if (!r_) return 0;
    if (n < 0) { GLint k = 0; r_(GL_NUM_COMPRESSED_TEXTURE_FORMATS, &k); if (k > 0 && k <= 256) r_(GL_COMPRESSED_TEXTURE_FORMATS, list); else k = 0; n = k; }
    for (int i = 0; i < n; i++) if ((GLenum)list[i] == fmt) return 0;
    static _Atomic int told; if (!atomic_exchange(&told, 1)) GLOG("BC textures (the first: %#x) are decoded by the CPU: this OpenGL ES driver has no such format", fmt);
    return 1;
}
GLW(glTexStorage2D, void, GLenum t, GLsizei l, GLenum f, GLsizei w, GLsizei h) {
    REAL(glTexStorage2D); if (!r_) return;
    __typeof__(&glTexParameteri) tp = (__typeof__(&glTexParameteri))sym("glTexParameteri");
    FP_IN; vkgb_fmt b; GLenum as = f; int la = f == 0x190A, lum = f == 0x1909, al = f == 0x1906;
    if (bc_wanted(f, &b)) as = b.ifmt; else if (lum || al) as = GL_R8; else if (la) as = GL_RG8;
    r_(t, l, as, w, h);
    if (tp && (la || lum || al)) {
        GLint c = al ? GL_ZERO : GL_RED;
        tp(t, GL_TEXTURE_SWIZZLE_R, c); tp(t, GL_TEXTURE_SWIZZLE_G, c); tp(t, GL_TEXTURE_SWIZZLE_B, c); tp(t, GL_TEXTURE_SWIZZLE_A, al ? GL_RED : la ? GL_GREEN : GL_ONE);
    }
    FP_OUT;
}
// Desktop GL's four swizzles in one call, which Darkest Dungeon sets on its colour tables (nxnative's note): OpenGL ES sets them one by one
GLW(glTexParameteriv, void, GLenum t, GLenum pn, const GLint *v) {
    REAL(glTexParameteriv); if (!r_) return;
    FP_IN;
    if (pn == 0x8E46 /* GL_TEXTURE_SWIZZLE_RGBA */ && v) for (int i = 0; i < 4; i++) r_(t, GL_TEXTURE_SWIZZLE_R + (GLenum)i, v + i);
    else r_(t, pn, v);
    FP_OUT;
}
// The texels of a BC image (malloc'd), from the game's memory or its bound pixel unpack buffer; NULL when it gave none or too few
static uint8_t *bc_texels(const vkgb_fmt *b, const void *p, GLsizei size, GLsizei w, GLsizei h) {
    if (w <= 0 || h <= 0 || size < 0 || (size_t)size < vkgb_size(b, (uint32_t)w, (uint32_t)h)) return NULL;
    REAL(glGetIntegerv); GLint pbo = 0; if (r_) r_(GL_PIXEL_UNPACK_BUFFER_BINDING, &pbo);
    __typeof__(&glMapBufferRange) map = (__typeof__(&glMapBufferRange))sym("glMapBufferRange"); __typeof__(&glUnmapBuffer) unmap = (__typeof__(&glUnmapBuffer))sym("glUnmapBuffer");
    if (pbo) p = map && unmap ? map(GL_PIXEL_UNPACK_BUFFER, (GLintptr)p, size, GL_MAP_READ_BIT) : NULL;
    uint8_t *d = p ? malloc((size_t)w * h * b->bpp) : NULL;
    if (d) vkgb_decode(b, p, (uint32_t)w, (uint32_t)h, d);
    if (pbo && p) unmap(GL_PIXEL_UNPACK_BUFFER);
    return d;
}
static void bc_unpack(int on) {   // decoded texels are tight and in our memory: the game's unpack state is set aside
    static const GLenum k[] = {GL_UNPACK_ALIGNMENT, GL_UNPACK_ROW_LENGTH, GL_UNPACK_SKIP_ROWS, GL_UNPACK_SKIP_PIXELS}; static _Thread_local GLint was[4], pbo;
    __typeof__(&glGetIntegerv) geti = (__typeof__(&glGetIntegerv))sym("glGetIntegerv"); __typeof__(&glPixelStorei) store = (__typeof__(&glPixelStorei))sym("glPixelStorei");
    __typeof__(&glBindBuffer) bind = (__typeof__(&glBindBuffer))sym("glBindBuffer"); if (!geti || !store || !bind) return;
    if (on) { geti(GL_PIXEL_UNPACK_BUFFER_BINDING, &pbo); if (pbo) bind(GL_PIXEL_UNPACK_BUFFER, 0); }
    for (int i = 0; i < 4; i++) { if (on) geti(k[i], &was[i]); store(k[i], on ? i == 0 : was[i]); }
    if (!on && pbo) bind(GL_PIXEL_UNPACK_BUFFER, (GLuint)pbo);
}
GLW(glCompressedTexImage2D, void, GLenum t, GLint l, GLenum f, GLsizei w, GLsizei h, GLint bd, GLsizei size, const void *p) {
    vkgb_fmt b; FP_IN; int dec = bc_wanted(f, &b);
    if (dec) {
        REAL(glTexImage2D); uint8_t *d = bc_texels(&b, p, size, w, h);
        bc_unpack(1); if (r_) r_(t, l, (GLint)b.ifmt, w, h, bd, b.fmt, b.type, d); bc_unpack(0);
        free(d);
    }
    FP_OUT;
    if (!dec) h_glCompressedTexImage2D(t, l, f, w, h, bd, size, p);
}
GLW(glCompressedTexSubImage2D, void, GLenum t, GLint l, GLint x, GLint y, GLsizei w, GLsizei h, GLenum f, GLsizei size, const void *p) {
    vkgb_fmt b; FP_IN;
    if (bc_wanted(f, &b)) {
        REAL(glTexSubImage2D); uint8_t *d = bc_texels(&b, p, size, w, h);
        if (d && r_) { bc_unpack(1); r_(t, l, x, y, w, h, b.fmt, b.type, d); bc_unpack(0); }
        free(d);
    } else { REAL(glCompressedTexSubImage2D); if (r_) r_(t, l, x, y, w, h, f, size, p); }
    FP_OUT;
}
// Desktop calls OpenGL ES has no form of, which a game may call without a check: a fill mode other than FILL is not drawn as asked; markers of a debugger do nothing (nx2android)
GLW(glPolygonMode, void, GLenum face, GLenum mode) { (void)face; if (mode != 0x1B02 /* GL_FILL */) GRED("glPolygonMode %#x: OpenGL ES fills only", mode); }
GLW(glFrameTerminatorGREMEDY, void, void) {}
GLW(glStringMarkerGREMEDY, void, GLsizei n, const void *s) { (void)n; (void)s; }
GLW(glDepthRange, void, double n, double f) { REAL(glDepthRangef); if (!r_) return; FP_IN; r_((GLfloat)n, (GLfloat)f); FP_OUT; }
GLW(glDrawBuffer, void, GLenum m) { REAL(glDrawBuffers); if (!r_) return; if (m == 0x0405 /* GL_BACK_LEFT */ || m == 0x0402) m = GL_BACK; FP_IN; r_(1, &m); FP_OUT; }
GLW(glMapBuffer, void *, GLenum t, GLenum access) {
    REAL(glMapBufferRange); __typeof__(&glGetBufferParameteriv) gp = (__typeof__(&glGetBufferParameteriv))sym("glGetBufferParameteriv"); if (!r_ || !gp) return NULL;
    GLint n = 0; FP_IN; gp(t, GL_BUFFER_SIZE, &n);
    void *p = r_(t, 0, n, access == 0x88B8 /* READ_ONLY */ ? GL_MAP_READ_BIT : access == GL_WRITE_ONLY_OES ? GL_MAP_WRITE_BIT : GL_MAP_READ_BIT | GL_MAP_WRITE_BIT); FP_OUT;
    return p;
}

#define E(n) {#n, w_##n##_bs}
static const glw_ent g_glw[] = {
    E(eglChooseConfig), E(eglCreateContext), E(eglDestroyContext), E(eglCreateWindowSurface), E(eglDestroySurface), E(eglQuerySurface), E(eglSurfaceAttrib), E(eglSwapInterval), E(eglSwapBuffers),
    E(glGetString), E(glShaderSource), E(glCompileShader), E(glTexImage2D), E(glTexSubImage2D), E(glPixelTransferi), E(glColorTable), E(glTexEnvi), E(glClearDepth), E(glDepthRange),
    E(glEnableVertexArrayAttrib), E(glDrawBuffer), E(glMapBuffer), E(glTexStorage2D), E(glTexParameteriv), E(glCompressedTexImage2D), E(glCompressedTexSubImage2D), E(glPolygonMode), E(glFrameTerminatorGREMEDY),
    E(glStringMarkerGREMEDY),
};
#undef E
#include "../vk_android/vka_glff.inc"   // OpenGL 1.x's calls (DM_GL_FIXED)
// What a GL game gets for a name: this file's, the shared table's (vka_gl.c, hle.h swhle), the system's own as it is, or its core form for an ARB / EXT / OES / ANGLE name the system lacks.
// LIMBO imports the functions as _glClear (its engine's own table): the underscore goes
static void *glw_find(const char *name) {
    if (name && name[0] == '_' && name[1] == 'g' && name[2] == 'l' && name[3] >= 'A' && name[3] <= 'Z') name++;
    if (!name || (strncmp(name, "gl", 2) && strncmp(name, "egl", 3)) || !gl_game()) return NULL;
    char core[64]; size_t n = strlen(name); if (n >= sizeof core) return NULL;
    for (int k = 0; k < 2; k++) {
        for (size_t i = 0; ff_on() && i < sizeof g_glff / sizeof *g_glff; i++) if (!strcmp(g_glff[i].name, name)) return (void *)(uintptr_t)g_glff[i].fn;
        for (size_t i = 0; i < sizeof g_glw / sizeof *g_glw; i++) if (!strcmp(g_glw[i].name, name)) return (void *)(uintptr_t)g_glw[i].fn;
        unsigned long sz = 0; const hle_ent *sec = (const hle_ent *)plat_table("swhle", &sz);
        for (unsigned long i = 0; sec && i < sz / sizeof *sec; i++) if (!strcmp(sec[i].name, name)) { if (vkg_wide_is_wrapped(name) && !sym(name)) break; return sec[i].fn; }
        pthread_mutex_lock(&g_mu); FP_IN; void *f = fwd_of(name); FP_OUT; pthread_mutex_unlock(&g_mu);
        if (f) return f;
        size_t cut = n < 8 || k ? 0 : !strcmp(name + n - 5, "ANGLE") ? 5 : !strcmp(name + n - 3, "ARB") || !strcmp(name + n - 3, "EXT") || !strcmp(name + n - 3, "OES") ? 3 : 0;
        if (!cut) {   // a desktop name that OpenGL ES has as an extension only (glBufferStorage, glClipControl)
            if (k || n + 4 > sizeof core || strncmp(name, "gl", 2)) return NULL;
            memcpy(core, name, n); memcpy(core + n, "EXT", 4);
            pthread_mutex_lock(&g_mu); FP_IN; f = fwd_of(core); FP_OUT; pthread_mutex_unlock(&g_mu);
            return f;
        }
        memcpy(core, name, n - cut); core[n - cut] = 0; name = core;
    }
    return NULL;
}
// hle.c resolve_import: a GL game's direct imports, which the shared table names only in part
void *vka_gl_import(const char *name) { return glw_find(name); }
