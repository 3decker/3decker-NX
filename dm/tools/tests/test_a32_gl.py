"""3DECKER-NX: EGL and OpenGL for a 32-bit game (dm/host/a32/a32_gl.c; Rune Factory 4 Special, report #7590): the functions' kinds, and the calls of
a32_host_app.c (gl_host, gl_far, gl_proc, gl_call) through the real bridge, built for this computer with a driver of the test's own."""
import re
import sys
import tempfile
import unittest
from pathlib import Path

import hostcc

REPO = Path(__file__).resolve().parents[3]
A32 = REPO / 'dm/host/a32'
sys.path.insert(0, str(REPO / 'dm/tools'))
import a32_glsigs as glsigs   # noqa: E402

SIGS = {n: (r, p) for n, r, p in re.findall(r'^\{"(\w+)", "(\w)", "(\w*)"\},$', (A32 / 'a32_gl_sigs.h').read_text(encoding='utf-8'), re.M)}

MAIN = r'''
#include <assert.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include "a32_bridge.h"
#include "a32_gl.h"
#define LOG(...) (fprintf(stderr, __VA_ARGS__), fputc('\n', stderr))
typedef struct { const char *name; void *fn; } hle_ent;
const char a32_thunks[1]; uint64_t a32_thunk_call(uint64_t i, const uint64_t *x) { (void)i; (void)x; return 0; }
/* the host call for this computer: eight words and eight floating-point registers, then the words on the stack */
void a32_hostcall(void *fn, const uint64_t *x, const uint64_t *v, const uint64_t *st, uint64_t n, uint64_t *out) {
    double d[8]; memcpy(d, v, sizeof d); (void)n;
    out[0] = ((uint64_t (*)(uint64_t, uint64_t, uint64_t, uint64_t, uint64_t, uint64_t, double, double, double, double, double, double, double, double, uint64_t, uint64_t, uint64_t, uint64_t))fn)
             (x[0], x[1], x[2], x[3], x[4], x[5], d[0], d[1], d[2], d[3], d[4], d[5], d[6], d[7], x[6], x[7], n ? st[0] : 0, n > 1 ? st[1] : 0);
}
static __thread a32_ctx *t_cur;
static void dm_core_lock_back(void) {}
static void where_enter(const char *w, uint32_t n, uint32_t lr, uint32_t sp) { (void)w; (void)n; (void)lr; (void)sp; }
static void where_leave(void) {}
static int first_call(_Atomic int *c) { return !atomic_exchange(c, 1); }

/* the driver: objects and strings above 4 GB */
static char g_high[64]; static int displays, asked; static float color[4]; static const char *src0; static int lens; static long off; static unsigned drawn[4];
static void *d_display(void *n) { assert(!n); displays++; return g_high; }
static uint32_t d_choose(void *d, const int32_t *at, void **cfg, int32_t n, int32_t *num) { assert(d == g_high && at[0] == 0x3038); for (int i = 0; cfg && i < n && i < 2; i++) cfg[i] = g_high + 16 * (i + 1); *num = 2; return 1; }
static void *d_context(void *d, void *cfg, void *share, const int32_t *at) { assert(d == g_high && cfg == g_high + 32 && !share && !at); return g_high + 48; }
static const char *d_string(uint32_t n) { (void)n; asked++; return "OpenGL ES 3.2 a test"; }
static void d_clear(float r, float g, float b, float a) { color[0] = r; color[1] = g; color[2] = b; color[3] = a; }
static void d_source(uint32_t s, int32_t n, const char *const *str, const int32_t *len) { assert(s == 5 && n == 2); src0 = str[1]; lens = len ? len[0] : -1; }
static void d_draw(uint32_t m, int32_t n, uint32_t t, const void *p) { drawn[0] = m; drawn[1] = (unsigned)n; drawn[2] = t; off = (long)p; }
static void d_source_n(uint32_t s, int32_t n, const char *const *str, const int32_t *len) { (void)s; (void)len; lens = n; src0 = n > 0 ? str[n - 1] : 0; }
static char *fence = (char *)0x7000000000; static int made, gone; static void *last;
static void *n_fence(uint32_t a, uint32_t b) { (void)a; (void)b; made++; return fence += 16; }
static void d_delete(void *s) { assert(s); last = s; gone++; }
static uint32_t n_wait(void *s, uint32_t f, uint64_t t) { assert(f == 1 && t == 0x0123456789ABCDEF); last = s; return s ? 0x911A : 0x911D; }
static void *d_image(void *a, void *b, uint32_t c, void *d, const void *e) { (void)a; (void)b; (void)c; (void)d; (void)e; return fence += 16; }
static void *d_proc(const char *n) { return !strcmp(n, "glHint") ? (void *)g_high : NULL; }
static const hle_ent g_table[] = {{"eglGetProcAddress", (void *)d_proc}, {"glFenceSync", (void *)n_fence}, {"glDeleteSync", (void *)d_delete}, {"glClientWaitSync", (void *)n_wait}, {"eglCreatePbufferFromClientBuffer", (void *)d_image}, {"glTransformFeedbackVaryings", (void *)d_source_n},
    {"eglGetDisplay", (void *)d_display}, {"eglChooseConfig", (void *)d_choose}, {"eglCreateContext", (void *)d_context}, {"glGetString", (void *)d_string},
    {"glClearColor", (void *)d_clear}, {"glShaderSource", (void *)d_source}, {"glDrawElements", (void *)d_draw}};
static const void *plat_table(const char *n, unsigned long *sz) { assert(!strcmp(n, "swhle")); *sz = sizeof g_table; return g_table; }
typedef struct { uint64_t host; const char *name; a32_bridge plan; const char *why; _Atomic int called; } far_t;
static struct { struct { const char *name; uint32_t symtab, strtab, nsym; } mods[2]; int n_mods; } g_rt; typedef __typeof__(g_rt.mods[0]) a32_module;
SLOT
HOST
IMPORTS
FAR
CALL
static uint8_t *low_at; static void *low(size_t n) { void *p = low_at; low_at += n; return p; }
static uint32_t at32(const void *p) { assert(!((uint64_t)(uintptr_t)p >> 32)); return (uint32_t)(uintptr_t)p; }
static slot_t slot(const char *name) {
    slot_t s; memset(&s, 0, sizeof s); s.name32 = (char *)name; s.gl = a32_gl_sig(name); assert(s.gl);
    assert(!a32_bridge_plan(&s.plan, s.gl->name, s.gl->ret, s.gl->params, NULL)); s.plan.null_ok = 1;   /* as bind */
    return s;
}
static int call(const char *name, a32_ctx *c) { slot_t s = slot(name); c->r[14] = 0x1234; c->next_pc = 0; int r = gl_call(&s, 1, c); assert(r <= 0 || c->next_pc == 0x1234); return r; }
static uint8_t *no_low(size_t n) { (void)n; return NULL; }
int main(void) {
    uint8_t *m = mmap((void *)0x20000000, 1 << 20, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS | MAP_FIXED, -1, 0); assert(m == (uint8_t *)0x20000000);
    uint32_t *w = (uint32_t *)m; a32_ctx c; memset(&c, 0, sizeof c); c.r[13] = at32(m + 0x8000);
    /* no room below 4 GB: an empty text of the game's own memory, never a null pointer */
    a32_gl_init((void *(*)(size_t))no_low); a32_gl_empty((char *)m + 0x700); c.r[0] = 0x1F02;
    assert(call("glGetString", &c) == 1 && c.r[0] == at32(m + 0x700));
    low_at = m + 0x10000; a32_gl_init(low);
    assert((uint64_t)(uintptr_t)g_high >> 32 && !a32_proxy_init(0x40000000, 0x10000));
    c.r[0] = 0; assert(call("eglGetDisplay", &c) == 1 && displays == 1);
    uint32_t dpy = c.r[0]; assert(dpy && a32_proxy_host(dpy) == (uint64_t)(uintptr_t)g_high);
    /* eglChooseConfig(dpy, attributes, configs, 4, &count): the fifth argument is on the stack; each configuration takes 4 bytes of the game's array */
    w[0] = 0x3038; w[10] = w[11] = 0; w[12] = 0xAAAAAAAA; w[20] = 99; *(uint32_t *)(uintptr_t)c.r[13] = at32(&w[20]);
    c.r[0] = dpy; c.r[1] = at32(w); c.r[2] = at32(&w[10]); c.r[3] = 4;
    assert(call("eglChooseConfig", &c) == 1 && c.r[0] == 1 && w[20] == 2 && w[12] == 0xAAAAAAAA && a32_proxy_host(w[11]) == (uint64_t)(uintptr_t)(g_high + 32));
    c.r[0] = dpy; c.r[1] = at32(w); c.r[2] = 0; c.r[3] = 0;
    assert(call("eglChooseConfig", &c) == 1 && w[20] == 2);
    c.r[0] = dpy; c.r[1] = w[11]; c.r[2] = c.r[3] = 0;
    assert(call("eglCreateContext", &c) == 1 && a32_proxy_host(c.r[0]) == (uint64_t)(uintptr_t)(g_high + 48));
    for (int i = 0; i < 2; i++) { c.r[0] = 0x1F02; assert(call("glGetString", &c) == 1 && !strcmp((char *)(uintptr_t)c.r[0], "OpenGL ES 3.2 a test") && c.r[0] == at32(m + 0x10000)); }
    c.r[0] = 9; assert(call("eglSwapBuffers", &c) == 0 && c.r[0] == 9);   /* the driver has none: the caller answers 0 */
    /* eglGetProcAddress: a stand-in the game calls later (a32_host_miss → gl_far) */
    strcpy((char *)m + 0x900, "glClearColor"); c.r[0] = at32(m + 0x900);
    assert(call("eglGetProcAddress", &c) == 1 && c.r[0]);
    far_t *f = gl_far(a32_proxy_host(c.r[0])); assert(f->host && !f->why && !strcmp(f->name, "glClearColor"));
    float in[4] = {0.25f, 0.5f, 0.75f, 1.0f}; memcpy(c.d, in, sizeof in);
    assert(!a32_bridge_call(&f->plan, &c) && !memcmp(color, in, sizeof in));
    for (int i = 0; i < 3; i++) { static const char *const no[] = {"glMapBufferRange", "glViewport", "nvnDeviceInitialize"}; strcpy((char *)m + 0x900, no[i]); c.r[0] = at32(m + 0x900); assert(call("eglGetProcAddress", &c) == 1 && !c.r[0]); }
    strcpy((char *)m + 0x900, "glHint"); c.r[0] = at32(m + 0x900); assert(call("eglGetProcAddress", &c) == 1 && c.r[0] && !strcmp(gl_far(a32_proxy_host(c.r[0]))->name, "glHint"));
    w[40] = at32(m + 0x900); w[41] = at32(m + 0xA00); w[42] = 7; c.r[0] = 5; c.r[1] = 2; c.r[2] = at32(&w[40]); c.r[3] = at32(&w[42]);
    assert(call("glShaderSource", &c) == 1 && src0 == (char *)m + 0xA00 && lens == 7);
    c.r[0] = 4; c.r[1] = 6; c.r[2] = 0x1403; c.r[3] = 0x60;
    assert(call("glDrawElements", &c) == 1 && drawn[1] == 6 && off == 0x60);
    assert(a32_gl_sig("glBindBufferARB") == a32_gl_sig("glBindBuffer") && !a32_gl_sig("glMapBufferRangeEXT") && !a32_gl_sig("memcpy") && !a32_gl_sig("glslcSetAllocator"));
    /* as many strings as a call has; a negative count is the driver's to refuse */
    uint32_t *many = (uint32_t *)(m + 0x20000);
    for (int n = 0; n < 5000; n++) many[n] = at32(m + 0x40000 + n);
    for (int n = 64; n <= 5000; n = n == 64 ? 65 : n * 77 > 5000 && n < 5000 ? 5000 : n * 77) {
        c.r[0] = 5; c.r[1] = (uint32_t)n; c.r[2] = at32(many); c.r[3] = 0;
        assert(call("glTransformFeedbackVaryings", &c) == 1 && lens == n && src0 == (char *)m + 0x40000 + n - 1);
    }
    c.r[0] = 5; c.r[1] = (uint32_t)-1; c.r[2] = at32(many); assert(call("glTransformFeedbackVaryings", &c) == 1 && lens == -1);
    /* a sync object a frame: its number is used again, and the bridge's own table (4,095 places here) does not fill */
    for (int i = 0; i < 10000; i++) {
        c.r[0] = 0x9117; c.r[1] = 0; assert(call("glFenceSync", &c) == 1 && c.r[0] == 1);
        c.r[1] = 1; c.r[2] = 0x89ABCDEF; c.r[3] = 0x01234567; assert(call("glClientWaitSync", &c) == 1 && c.r[0] == 0x911A && last == fence);
        c.r[0] = 1; assert(call("glDeleteSync", &c) == 1 && gone == i + 1 && last == fence);
    }
    c.r[0] = 1; assert(call("glDeleteSync", &c) == 1 && gone == 10000); c.r[0] = 1; c.r[1] = 1; c.r[2] = 0x89ABCDEF; c.r[3] = 0x01234567; assert(call("glClientWaitSync", &c) == 1 && c.r[0] == 0x911D && !last);
    /* never deleted: 0 once the numbers are given, and the driver's object is not kept */
    for (int i = 0; i < 65536; i++) { c.r[0] = 0x9117; assert(call("glFenceSync", &c) == 1 && c.r[0]); }
    c.r[0] = 0x9117; assert(call("glFenceSync", &c) == 1 && !c.r[0] && gone == 10001 && last == fence);
    /* the bridge's table full: a null pointer, and the game goes on */
    int k = 0; for (; k < 5000; k++) { c.r[0] = c.r[1] = c.r[2] = c.r[3] = 0; *(uint32_t *)(uintptr_t)c.r[13] = 0; assert(call("eglCreatePbufferFromClientBuffer", &c) == 1); if (!c.r[0]) break; }
    assert(k > 4000 && k < 4096);
    /* what the 32-bit main imports : an undefined symbol of it, not one it defines or another module's */
    memset(m + 0x50000, 0, 0x100); strcpy((char *)m + 0x50101, "nvnBootstrapLoader"); strcpy((char *)m + 0x50121, "eglCreateWindowSurface"); m[0x50100] = 0;
    uint32_t *sym = (uint32_t *)(m + 0x50000); sym[4] = 1; sym[8] = 0x21; sym[11] = 5 << 16;
    for (int i = 0; i < 2; i++) { g_rt.mods[i].name = i ? "main" : "rtld"; g_rt.mods[i].symtab = at32(sym); g_rt.mods[i].strtab = at32(m + 0x50100); g_rt.mods[i].nsym = 3; }
    g_rt.n_mods = 1; assert(!game_imports("nvnBootstrapLoader"));
    g_rt.n_mods = 2; assert(game_imports("nvnBootstrapLoader") && !game_imports("eglCreateWindowSurface") && !game_imports("eglGetDisplay"));
    sym[11] = 0; assert(game_imports("eglCreateWindowSurface") && !gl_picture());   /* NVN and a window function: an NVN game, unless its profile says so */
    setenv("DM_A32_GL_PICTURE", "1", 1); assert(gl_picture()); setenv("DM_A32_GL_PICTURE", "0", 1); assert(!gl_picture());
    g_rt.n_mods = 1; assert(gl_picture()); unsetenv("DM_A32_GL_PICTURE");   /* no NVN import: OpenGL is all it has */
    setenv("DM_A32_GL", "0", 1); assert(!gl_on());
    return 0;
}
'''


class Kinds(unittest.TestCase):
    def test_table(self):
        self.assertGreater(len(SIGS), 380)
        self.assertEqual(list(SIGS), sorted(SIGS), 'a32_gl_sig searches it by halves')
        for name, want in {'eglGetDisplay': ('p', 'p'), 'eglMakeCurrent': ('w', 'pppp'), 'glBufferData': ('v', 'wzpw'), 'glClientWaitSync': ('w', 'pwx'), 'glUniform4f': ('v', 'wffff'),
                           'glShaderSource': ('v', 'wwAp'), 'glIsSync': ('b', 'p'), 'glClearDepth': ('v', 'd')}.items():
            self.assertEqual(SIGS[name], want, name)
        for name in glsigs.REFUSED: self.assertNotIn(name, SIGS)

    def test_a_32_bit_game_is_asked_for_its_own_imports(self):
        """A 32-bit game answers for itself (gl_picture, run in Calls); the rule of the 64-bit ones stays"""
        inc = (REPO / 'dm/gfx/vk_android/vka_glwin.inc').read_text(encoding='utf-8')
        game = inc[inc.index('static int gl_game(void) {'):]; game = game[:game.index('\n}')]
        self.assertIn('v = dm_guest_gl_game ? dm_guest_gl_game() : dm_game_imports("eglCreateWindowSurface") || !dm_game_imports("nvnBootstrapLoader");', game)
        app = (A32 / 'a32_host_app.c').read_text(encoding='utf-8')
        self.assertLess(app.index('a32_load(&g_rt, dir, names'), app.index('dm_guest_gl_game = gl_picture;'))
        self.assertIn('a32_gl_empty(e);', app)
        self.assertIn('s->plan.null_ok = s->gl != NULL;', app); self.assertIn('f->plan.null_ok = 1;', app)

    def test_covers_the_functions_the_64_bit_side_declares(self):
        src = (REPO / 'dm/gfx/vk_android/vka_gl.c').read_text(encoding='utf-8')
        names = set(re.findall(r'^(?:HOOK|FWDV)\((e?gl[A-Z]\w+)', src, re.M)) | set(re.findall(r'^FWD\([^,]+, (gl\w+)', src, re.M))
        self.assertGreater(len(names), 90); self.assertEqual(names - set(SIGS), set())

    def test_the_headers_give_this_table(self):
        found = sorted(Path.home().glob('AppData/Local/Android/Sdk/ndk/*/toolchains/llvm/prebuilt/*/sysroot/usr/include')) + sorted(Path.home().glob('Android/Sdk/ndk/*/toolchains/llvm/prebuilt/*/sysroot/usr/include'))
        if not found: self.skipTest('no NDK')
        self.assertEqual(glsigs.header(glsigs.scan(found[-1])), (A32 / 'a32_gl_sigs.h').read_text(encoding='utf-8'))


@unittest.skipIf(sys.platform == 'win32', 'the guest\'s memory has to be below 4 GB: hostcc\'s mmap takes no address')
class Calls(unittest.TestCase):
    def test_a_32_bit_game_calls_egl_and_gl(self):
        app = (A32 / 'a32_host_app.c').read_text(encoding='utf-8')
        cut = lambda a, b: app[app.index(a):app.index(b, app.index(a))]   # noqa: E731
        source = MAIN.replace('SLOT\n', cut('typedef struct { char *name32;', '\n') + '\n').replace('HOST\n', cut('__attribute__((weak)) void *vka_gl_import', '/* 3DECKER-NX: dm_game_imports for the 32-bit main')).replace('IMPORTS\n', cut('static int game_imports(', 'static uint32_t bind(')) \
            .replace('FAR\n', cut('#define GLFAR', 'int a32_host_miss(')).replace('CALL\n', cut('static int gl_call(', 'int a32_host_bridge('))
        with tempfile.TemporaryDirectory() as d:
            c, exe = Path(d) / 't.c', Path(d) / 't.exe'
            c.write_text(source, encoding='utf-8')
            built = hostcc.run(['cc', '-Wall', '-Wno-unused-function', '-I', str(A32), '-o', str(exe), str(c), str(A32 / 'a32_bridge.c'), str(A32 / 'a32_gl.c'), '-lpthread'], capture_output=True, text=True)
            self.assertEqual(built.returncode, 0, built.stderr)
            ran = hostcc.subprocess.run([str(exe)], capture_output=True, text=True, timeout=60)
            self.assertEqual(ran.returncode, 0, ran.stderr)


if __name__ == '__main__':
    unittest.main()
