// 3DECKER-NX: OpenGL 1.x's calls for a game whose option asks for them (DM_GL_FIXED=1: UnMetal, which has no shader at all), over the phone's OpenGL ES 3 (vka_glff.h; after nxnative's
// fixed pipeline for the Mac, seedds, MIT). Included by vka_glwin.inc. Without the option none of these names is given out, so other games see what they saw. The arrays are vertex
// attributes of the default vertex array, which OpenGL ES reads from the game's memory as desktop GL does; a draw with no program current is drawn with this file's
static int ff_on(void) { static int on = -1; if (on < 0) { const char *e = getenv("DM_GL_FIXED"); on = e && atoi(e) == 1; if (on) GLOG("OpenGL 1.x's fixed pipeline over OpenGL ES 3 (DM_GL_FIXED)"); } return on; }
static ff_state F; static pthread_once_t g_ff_once = PTHREAD_ONCE_INIT; static void ff_start(void) { ff_init(&F); }
#define FFN(f) ((__typeof__(&f))sym(#f))
static struct {
    __typeof__(&glUseProgram) Use; __typeof__(&glUniformMatrix4fv) M4; __typeof__(&glUniform1f) U1f; __typeof__(&glUniform3i) U3i; __typeof__(&glUniform2i) U2i; __typeof__(&glUniform4fv) U4fv;
    __typeof__(&glUniform1i) U1i; __typeof__(&glVertexAttrib4fv) Attr; __typeof__(&glVertexAttribPointer) Ptr; __typeof__(&glEnableVertexAttribArray) On; __typeof__(&glDisableVertexAttribArray) Off;
    __typeof__(&glActiveTexture) Unit; __typeof__(&glDrawArrays) Arrays; __typeof__(&glDrawElements) Elements; __typeof__(&glBindBuffer) BindBuffer; __typeof__(&glIsProgram) IsProgram;
    EGLContext ctx; GLuint prog; GLint mvp, tm, ps, tex, env, envc, at, ref; int failed;
} FG;
static void ff_error(GLenum e) { if (!g_pend_err) g_pend_err = e; }
static int ff_load(void) {   // what the calls below use; 0 without an OpenGL ES 3
    pthread_once(&g_fn_once, fn_load); pthread_once(&g_ff_once, ff_start);
    if (FG.Use) return 1;
    FG.M4 = FFN(glUniformMatrix4fv); FG.U1f = FFN(glUniform1f); FG.U3i = FFN(glUniform3i); FG.U2i = FFN(glUniform2i); FG.U4fv = FFN(glUniform4fv); FG.U1i = FFN(glUniform1i);
    FG.Attr = FFN(glVertexAttrib4fv); FG.Ptr = FFN(glVertexAttribPointer); FG.On = FFN(glEnableVertexAttribArray); FG.Off = FFN(glDisableVertexAttribArray); FG.Unit = FFN(glActiveTexture);
    FG.Arrays = FFN(glDrawArrays); FG.Elements = FFN(glDrawElements); FG.BindBuffer = FFN(glBindBuffer); FG.IsProgram = FFN(glIsProgram);
    if (!FG.M4 || !FG.U3i || !FG.Attr || !FG.Ptr || !FG.On || !FG.Off || !FG.Unit || !FG.Arrays || !FG.Elements || !FG.BindBuffer || !FG.IsProgram) return 0;
    FG.Use = FFN(glUseProgram);
    return FG.Use != NULL;
}
static int ff_unit(void) { GLint u = GL_TEXTURE0; if (ff_load()) G.GetIntegerv(GL_ACTIVE_TEXTURE, &u); return u - GL_TEXTURE0; }
static GLuint ff_shader(GLenum type, const char *src) {
    GLuint s = FFN(glCreateShader)(type); GLint ok = 0;
    FFN(glShaderSource)(s, 1, &src, NULL); FFN(glCompileShader)(s); FFN(glGetShaderiv)(s, GL_COMPILE_STATUS, &ok);
    if (!ok) { char m[400] = ""; FFN(glGetShaderInfoLog)(s, sizeof m, NULL, m); GRED("the fixed pipeline's %s shader: %s", type == GL_VERTEX_SHADER ? "vertex" : "pixel", m); }
    return s;
}
static int ff_program(void) {   // the program in this context (a context that shares names with the one it was made in has it already)
    EGLContext c = G.CurrentContext ? G.CurrentContext() : EGL_NO_CONTEXT;
    if (c == EGL_NO_CONTEXT || FG.failed) return 0;
    if (FG.prog && (FG.ctx == c || FG.IsProgram(FG.prog))) { FG.ctx = c; return 1; }
    GLuint v = ff_shader(GL_VERTEX_SHADER, FF_VS), f = ff_shader(GL_FRAGMENT_SHADER, FF_FS), p = FFN(glCreateProgram)(); GLint ok = 0;
    FFN(glAttachShader)(p, v); FFN(glAttachShader)(p, f); FFN(glLinkProgram)(p); FFN(glGetProgramiv)(p, GL_LINK_STATUS, &ok); FFN(glDeleteShader)(v); FFN(glDeleteShader)(f);
    if (!ok) { FG.failed = 1; GRED("the fixed pipeline's program does not link: the game has no picture"); return 0; }
    __typeof__(&glGetUniformLocation) loc = FFN(glGetUniformLocation);
    FG.mvp = loc(p, "u_mvp"); FG.tm = loc(p, "u_tm"); FG.ps = loc(p, "u_ps"); FG.tex = loc(p, "u_tex"); FG.env = loc(p, "u_env"); FG.envc = loc(p, "u_envc"); FG.at = loc(p, "u_at"); FG.ref = loc(p, "u_ref");
    FG.prog = p; FG.ctx = c;
    GLOG("fixed pipeline: the first draw with no program current");
    return 1;
}
// Before a draw: 1 = the fixed pipeline is set (ff_after puts "no program" back), 0 = the game's own program draws, -1 = nothing to draw
static int ff_before(void) {
    if (!ff_load()) return 0;
    GLint cur = 0; G.GetIntegerv(GL_CURRENT_PROGRAM, &cur); if (cur) return 0;
    if (!(F.arrays & 1) || !ff_program()) return -1;
    float mvp[16]; ff_mul(mvp, ff_top(&F.pr), ff_top(&F.mv));
    FG.Use(FG.prog);
    FG.M4(FG.mvp, 1, GL_FALSE, mvp); FG.M4(FG.tm, 1, GL_FALSE, ff_top(&F.tx[0])); FG.U1f(FG.ps, F.psize); FG.U1i(FG.tex, 0);
    GLint tex = 0, ifmt = GL_RGBA;
    if (F.tex2d & 1) {
        int u = ff_unit(); if (u) FG.Unit(GL_TEXTURE0);
        G.GetIntegerv(GL_TEXTURE_BINDING_2D, &tex);
        if (tex && G.GetTexLevelParameteriv) G.GetTexLevelParameteriv(GL_TEXTURE_2D, 0, GL_TEXTURE_INTERNAL_FORMAT, &ifmt);
        if (u) FG.Unit((GLenum)(GL_TEXTURE0 + u));
    }
    if (F.tex2d & ~1u) GRED("GL_TEXTURE_2D enabled past texture unit 0: the fixed pipeline textures from unit 0 only");
    FG.U3i(FG.env, tex != 0, ff_env_index(F.env[0]), ff_base((uint32_t)ifmt)); FG.U4fv(FG.envc, 1, F.envc[0]);
    FG.U2i(FG.at, F.atest, (GLint)(F.afunc - GL_NEVER)); FG.U1f(FG.ref, F.aref);
    if (!(F.arrays & 4)) FG.Attr(3, F.color);   // (a disabled array reads the current value; texture coordinates' is OpenGL ES's own start, (0, 0, 0, 1))
    return 1;
}
static void ff_after(void) { FG.Use(0); }
static void ff_draw_quads(int first, GLsizei n, const void *src, int size) {   // OpenGL ES has no quads: triangles over the same vertices
    if (n < 4) return;
    GLint ib = 0; G.GetIntegerv(GL_ELEMENT_ARRAY_BUFFER_BINDING, &ib);
    if (src && ib) { GRED("GL_QUADS from an index buffer: not drawn"); return; }
    uint32_t few[6 * 64], *ix = n / 4 <= 64 ? few : malloc((size_t)(n / 4) * 6 * sizeof *ix); if (!ix) return;
    int k = ff_quads(ix, first, n, src, size);
    if (ib) FG.BindBuffer(GL_ELEMENT_ARRAY_BUFFER, 0);
    FG.Elements(GL_TRIANGLES, k, GL_UNSIGNED_INT, ix);
    if (ib) FG.BindBuffer(GL_ELEMENT_ARRAY_BUFFER, (GLuint)ib);
    if (ix != few) free(ix);
}
#define FFW(name, ret, ...) GLW(name, ret, __VA_ARGS__)
FFW(glDrawArrays, void, GLenum m, GLint first, GLsizei n) {
    int own, q; FP_IN; own = ff_before();
    if (own > 0) { GLenum p = ff_prim(m, &q); if (q) ff_draw_quads(first, n, NULL, 0); else FG.Arrays(p, first, n); ff_after(); }
    FP_OUT; if (!own) h_glDrawArrays(m, first, n);
}
FFW(glDrawElements, void, GLenum m, GLsizei n, GLenum t, const void *ix) {
    int own, q; FP_IN; own = ff_before();
    if (own > 0) { GLenum p = ff_prim(m, &q); if (q) ff_draw_quads(0, n, ix, t == GL_UNSIGNED_BYTE ? 1 : t == GL_UNSIGNED_SHORT ? 2 : 4); else FG.Elements(p, n, t, ix); ff_after(); }
    FP_OUT; if (!own) h_glDrawElements(m, n, t, ix);
}
FFW(glDrawRangeElements, void, GLenum m, GLuint lo, GLuint hi, GLsizei n, GLenum t, const void *ix) { (void)lo; (void)hi; w_glDrawElements(m, n, t, ix); }
// ---------- Arrays and the current colour ----------
static void ff_pointer(GLuint i, GLint size, GLenum type, int norm, GLsizei stride, const void *p) {
    if (!ff_load()) return;
    if (type == 0x140A /* GL_DOUBLE */ || size > 4) { GRED("a fixed-function array of doubles or BGRA components: OpenGL ES reads neither"); return; }
    FP_IN; FG.Ptr(i, size, type, norm && type != GL_FLOAT && type != GL_HALF_FLOAT, stride, p); FP_OUT;
}
FFW(glVertexPointer, void, GLint size, GLenum type, GLsizei stride, const void *p) { ff_pointer(0, size, type, 0, stride, p); }
FFW(glColorPointer, void, GLint size, GLenum type, GLsizei stride, const void *p) { ff_pointer(3, size, type, 1, stride, p); }
FFW(glNormalPointer, void, GLenum type, GLsizei stride, const void *p) { (void)type; (void)stride; (void)p; }   // (no lighting: nothing reads it)
FFW(glTexCoordPointer, void, GLint size, GLenum type, GLsizei stride, const void *p) { if (!F.cunit) ff_pointer(8, size, type, 0, stride, p); }
FFW(glClientActiveTexture, void, GLenum u) { if (u >= GL_TEXTURE0 && u < GL_TEXTURE0 + FF_UNITS) F.cunit = (int)(u - GL_TEXTURE0); else ff_error(GL_INVALID_ENUM); }
static void ff_client(GLenum a, int on) {
    if (!ff_load()) return;
    int bit = a == 0x8074 ? 1 : a == 0x8075 ? 2 : a == 0x8076 ? 4 : a == 0x8078 && !F.cunit ? 8 : 0;   // GL_VERTEX_ARRAY, NORMAL, COLOR, TEXTURE_COORD
    if (!bit) { if (a != 0x8078) GRED("glEnableClientState(%#x): not implemented", a); return; }
    F.arrays = on ? F.arrays | (uint32_t)bit : F.arrays & ~(uint32_t)bit;
    if (bit == 2) return;
    GLuint i = bit == 1 ? 0 : bit == 4 ? 3 : 8; FP_IN; if (on) FG.On(i); else FG.Off(i); FP_OUT;
}
FFW(glEnableClientState, void, GLenum a) { ff_client(a, 1); }
FFW(glDisableClientState, void, GLenum a) { ff_client(a, 0); }
static void ff_color(float r, float g, float b, float a) { pthread_once(&g_ff_once, ff_start); F.color[0] = r; F.color[1] = g; F.color[2] = b; F.color[3] = a; }
FFW(glColor4f, void, GLfloat r, GLfloat g, GLfloat b, GLfloat a) { ff_color(r, g, b, a); }
FFW(glColor3f, void, GLfloat r, GLfloat g, GLfloat b) { ff_color(r, g, b, 1); }
FFW(glColor4fv, void, const GLfloat *v) { ff_color(v[0], v[1], v[2], v[3]); }
FFW(glColor4ub, void, uint32_t r, uint32_t g, uint32_t b, uint32_t a) { ff_color((r & 0xff) / 255.f, (g & 0xff) / 255.f, (b & 0xff) / 255.f, (a & 0xff) / 255.f); }
FFW(glColor3ub, void, uint32_t r, uint32_t g, uint32_t b) { ff_color((r & 0xff) / 255.f, (g & 0xff) / 255.f, (b & 0xff) / 255.f, 1); }
FFW(glPointSize, void, GLfloat s) { pthread_once(&g_ff_once, ff_start); F.psize = s; }
// ---------- Matrices ----------
static ff_stack *ff_stk(void) { pthread_once(&g_ff_once, ff_start); return ff_cur(&F, F.mode == FF_TEXTURE ? ff_unit() : 0); }
FFW(glMatrixMode, void, GLenum m) { pthread_once(&g_ff_once, ff_start); if (m >= FF_MODELVIEW && m <= FF_TEXTURE) F.mode = m; else ff_error(GL_INVALID_ENUM); }
FFW(glLoadIdentity, void, void) { ff_ident(ff_top(ff_stk())); }
FFW(glLoadMatrixf, void, const GLfloat *m) { memcpy(ff_top(ff_stk()), m, 64); }
FFW(glMultMatrixf, void, const GLfloat *m) { float *t = ff_top(ff_stk()); ff_mul(t, t, m); }
FFW(glPushMatrix, void, void) { if (!ff_push(ff_stk())) ff_error(0x503); }   // STACK_OVERFLOW
FFW(glPopMatrix, void, void) { if (!ff_pop(ff_stk())) ff_error(0x504); }     // STACK_UNDERFLOW
FFW(glRotatef, void, GLfloat a, GLfloat x, GLfloat y, GLfloat z) { ff_rotate(ff_top(ff_stk()), a, x, y, z); }
FFW(glTranslatef, void, GLfloat x, GLfloat y, GLfloat z) { ff_translate(ff_top(ff_stk()), x, y, z); }
FFW(glScalef, void, GLfloat x, GLfloat y, GLfloat z) { ff_scale(ff_top(ff_stk()), x, y, z); }
FFW(glRotated, void, double a, double x, double y, double z) { ff_rotate(ff_top(ff_stk()), (float)a, (float)x, (float)y, (float)z); }
FFW(glTranslated, void, double x, double y, double z) { ff_translate(ff_top(ff_stk()), (float)x, (float)y, (float)z); }
FFW(glScaled, void, double x, double y, double z) { ff_scale(ff_top(ff_stk()), (float)x, (float)y, (float)z); }
FFW(glOrtho, void, double l, double r, double b, double t, double n, double f) { if (!ff_ortho(ff_top(ff_stk()), l, r, b, t, n, f)) ff_error(GL_INVALID_VALUE); }
FFW(glOrthof, void, GLfloat l, GLfloat r, GLfloat b, GLfloat t, GLfloat n, GLfloat f) { if (!ff_ortho(ff_top(ff_stk()), l, r, b, t, n, f)) ff_error(GL_INVALID_VALUE); }
FFW(glFrustum, void, double l, double r, double b, double t, double n, double f) { if (!ff_frustum(ff_top(ff_stk()), l, r, b, t, n, f)) ff_error(GL_INVALID_VALUE); }
FFW(glGetFloatv, void, GLenum p, GLfloat *v) {
    pthread_once(&g_ff_once, ff_start);
    if (p == 0x0BA6) memcpy(v, ff_top(&F.mv), 64); else if (p == 0x0BA7) memcpy(v, ff_top(&F.pr), 64); else if (p == 0x0B00 /* CURRENT_COLOR */) memcpy(v, F.color, 16); else h_glGetFloatv(p, v);
}
// ---------- The texture environment, the alpha test, what glEnable takes ----------
static void ff_env(GLenum t, GLenum p, float v) {
    int u = ff_unit();
    if (t != 0x2300 /* GL_TEXTURE_ENV */ || p != 0x2200 /* GL_TEXTURE_ENV_MODE */ || ff_env_index((uint32_t)v) < 0) { GRED("glTexEnv(%#x, %#x, %#x): not implemented", t, p, (unsigned)v); return; }
    if (u >= 0 && u < FF_UNITS) F.env[u] = (uint32_t)v;
}
FFW(glTexEnvf, void, GLenum t, GLenum p, GLfloat v) { ff_env(t, p, v); }
static void w_ffTexEnvi(GLenum t, GLenum p, GLint v) __attribute__((used)); GLSTUB(w_ffTexEnvi);   // (glTexEnvi: this file's of the same name does nothing, for games with programs)
static void w_ffTexEnvi(GLenum t, GLenum p, GLint v) { ff_env(t, p, (float)v); }
FFW(glTexEnvfv, void, GLenum t, GLenum p, const GLfloat *v) {
    int u = ff_unit(); if (p != 0x2201 /* GL_TEXTURE_ENV_COLOR */) { ff_env(t, p, v[0]); return; }
    if (u >= 0 && u < FF_UNITS) for (int k = 0; k < 4; k++) F.envc[u][k] = v[k] < 0 ? 0 : v[k] > 1 ? 1 : v[k];
}
FFW(glAlphaFunc, void, GLenum f, GLfloat r) { pthread_once(&g_ff_once, ff_start); if (f < GL_NEVER || f > GL_ALWAYS) { ff_error(GL_INVALID_ENUM); return; } F.afunc = f; F.aref = r < 0 ? 0 : r > 1 ? 1 : r; }
FFW(glShadeModel, void, GLenum m) { if (m != 0x1D01 /* GL_SMOOTH */) GRED("glShadeModel(%#x): drawn smooth", m); }
FFW(glHint, void, GLenum t, GLenum m) { REAL(glHint); if ((t >= 0x0C50 && t <= 0x0C54) || !r_) return; FP_IN; r_(t, m); FP_OUT; }   // (perspective, point, line, polygon and fog hints: desktop's)
static int ff_cap(GLenum c, int on) {   // 1: a capability OpenGL ES does not have, kept here
    if (c == GL_TEXTURE_2D) { int u = ff_unit(); if (u >= 0 && u < 32) F.tex2d = on ? F.tex2d | 1u << u : F.tex2d & ~(1u << u); return 1; }
    if (c == 0x0BC0 /* GL_ALPHA_TEST */) { pthread_once(&g_ff_once, ff_start); F.atest = on; return 1; }
    if ((c >= 0x0B50 && c <= 0x0B60) || c == 0x0BA1 || (c >= 0x0C60 && c <= 0x0C63) || (c >= 0x4000 && c <= 0x4007) || c == 0x0B10 || c == 0x0B20 || c == 0x0B41 || c == 0x0DE0) {
        if (on && (c == 0x0B50 || c == 0x0B60 || (c >= 0x0C60 && c <= 0x0C63))) GRED("glEnable(%#x): lighting, fog and texture coordinate generation are not implemented", c);
        return 1;
    }
    return 0;
}
FFW(glEnable, void, GLenum c) { if (!ff_cap(c, 1)) h_glEnable(c); }
FFW(glDisable, void, GLenum c) { if (!ff_cap(c, 0)) h_glDisable(c); }
FFW(glIsEnabled, GLboolean, GLenum c) {
    if (c == GL_TEXTURE_2D) { int u = ff_unit(); return u >= 0 && u < 32 ? F.tex2d >> u & 1 : 0; }
    if (c == 0x0BC0) return (GLboolean)F.atest;
    REAL(glIsEnabled); if (!r_) return 0; FP_IN; GLboolean v = r_(c); FP_OUT; return v;
}
// ---------- Textures ----------
FFW(glTexParameteri, void, GLenum t, GLenum p, GLint v) {
    if (p == 0x8191 /* GL_GENERATE_MIPMAP */) { if (v) GRED("GL_GENERATE_MIPMAP: not implemented"); return; }
    h_glTexParameteri(t, p, (p == GL_TEXTURE_WRAP_S || p == GL_TEXTURE_WRAP_T) && v == 0x2900 /* GL_CLAMP */ ? GL_CLAMP_TO_EDGE : v);
}
FFW(glTexParameterf, void, GLenum t, GLenum p, GLfloat v) {
    if (p == GL_TEXTURE_WRAP_S || p == GL_TEXTURE_WRAP_T || p == 0x8191) { w_glTexParameteri(t, p, (GLint)v); return; }
    REAL(glTexParameterf); if (!r_) return; FP_IN; r_(t, p, v); FP_OUT;
}
static void w_ffTexImage2D(GLenum t, GLint l, GLint ifmt, GLsizei w, GLsizei h, GLint b, GLenum f, GLenum ty, const void *p) __attribute__((used)); GLSTUB(w_ffTexImage2D);
static void w_ffTexImage2D(GLenum t, GLint l, GLint ifmt, GLsizei w, GLsizei h, GLint b, GLenum f, GLenum ty, const void *p) { w_glTexImage2D(t, l, (GLint)ff_es_ifmt((uint32_t)ifmt), w, h, b, f, ty, p); }
// ---------- The context ----------
static EGLBoolean w_ffChooseConfig(EGLDisplay d, const EGLint *attr, EGLConfig *cfg, EGLint n, EGLint *num) __attribute__((used)); GLSTUB(w_ffChooseConfig);
static EGLBoolean w_ffChooseConfig(EGLDisplay d, const EGLint *attr, EGLConfig *cfg, EGLint n, EGLint *num) {   // one an OpenGL ES 3 context can use, also when the game names no kind
    EGLint a[64]; int k = 0;
    for (int i = 0; attr && attr[i] != EGL_NONE && k < 58; i += 2) if (attr[i] != EGL_RENDERABLE_TYPE && attr[i] != EGL_CONFORMANT) { a[k++] = attr[i]; a[k++] = attr[i + 1]; }
    a[k++] = EGL_RENDERABLE_TYPE; a[k++] = EGL_OPENGL_ES3_BIT; a[k] = EGL_NONE;
    return w_eglChooseConfig(d, a, cfg, n, num);
}
static EGLContext w_ffCreateContext(EGLDisplay d, EGLConfig cfg, EGLContext share, const EGLint *attr) __attribute__((used)); GLSTUB(w_ffCreateContext);
static EGLContext w_ffCreateContext(EGLDisplay d, EGLConfig cfg, EGLContext share, const EGLint *attr) {   // a desktop context of no named version, or of 1.x / 2.x, would be OpenGL ES 1 or 2 here
    const EGLint es3[] = {EGL_CONTEXT_CLIENT_VERSION, 3, EGL_NONE}; int maj = 0; (void)attr;
    for (int i = 0; attr && attr[i] != EGL_NONE; i += 2) if (attr[i] == EGL_CONTEXT_CLIENT_VERSION) maj = attr[i + 1];
    EGLContext c = w_eglCreateContext(d, cfg, share, maj >= 3 ? attr : es3);
    if (c != EGL_NO_CONTEXT && g_desk_major <= 0) { g_desk_major = maj >= 3 ? maj : 2; g_desk_minor = maj >= 3 ? 0 : 1; }   // (glGetString answers "2.1.0 ...": a loader of these games reads desktop's form)
    return c;
}
static const GLubyte *w_ffGetString(GLenum n) __attribute__((used)); GLSTUB(w_ffGetString);
static const GLubyte *w_ffGetString(GLenum n) {
    const GLubyte *v = w_glGetString(n); if (n != GL_EXTENSIONS || !v) return v;
    static char *all; if (!all) { static const char more[] = "GL_EXT_framebuffer_object GL_ARB_framebuffer_object GL_ARB_multitexture "; size_t l = strlen((const char *)v); char *s = malloc(l + sizeof more); if (!s) return v; memcpy(s, more, sizeof more - 1); memcpy(s + sizeof more - 1, v, l + 1); all = s; }
    return (const GLubyte *)all;
}
#define E(n) {#n, w_##n##_bs}
#define EF(n, f) {#n, w_##f##_bs}
static const glw_ent g_glff[] = {
    EF(eglChooseConfig, ffChooseConfig), EF(eglCreateContext, ffCreateContext), EF(glGetString, ffGetString), EF(glTexEnvi, ffTexEnvi), EF(glTexImage2D, ffTexImage2D),
    E(glDrawArrays), E(glDrawElements), E(glDrawRangeElements), E(glVertexPointer), E(glColorPointer), E(glNormalPointer), E(glTexCoordPointer), E(glClientActiveTexture), E(glEnableClientState),
    E(glDisableClientState), E(glColor4f), E(glColor3f), E(glColor4fv), E(glColor4ub), E(glColor3ub), E(glPointSize), E(glMatrixMode), E(glLoadIdentity), E(glLoadMatrixf), E(glMultMatrixf),
    E(glPushMatrix), E(glPopMatrix), E(glRotatef), E(glTranslatef), E(glScalef), E(glRotated), E(glTranslated), E(glScaled), E(glOrtho), E(glOrthof), E(glFrustum), E(glGetFloatv), E(glTexEnvf),
    E(glTexEnvfv), E(glAlphaFunc), E(glShadeModel), E(glHint), E(glEnable), E(glDisable), E(glIsEnabled), E(glTexParameteri), E(glTexParameterf),
};
#undef E
#undef EF
