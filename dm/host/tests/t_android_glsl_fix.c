// PEANUTS: the GLSL changes the Android GL layer makes before the system's OpenGL ES compiler gets a desktop GL game's shader (vka_glsl_fix.h; vka_gl.c glShaderSource)
#include "../../gfx/vk_android/vka_glsl_fix.h"
#include "../../gfx/vk_android/vka_glbc.h"
#include <stdio.h>

static int checks, fails;
#define CHECK(c, msg) do { checks++; if (!(c)) { fails++; fprintf(stderr, "FAIL: %s\n", msg); } } while (0)

static char *fix(const char *s, int *n) { return vkgs_fix(s, strlen(s), n); }

int main(void) {
    int n;
    // Digimon's built-in sprite shader: gl_Position declared through a macro
    const char *sprite = "#version 320 es\n#define float4 vec4\n#define vPosition gl_Position\nin float4 aPos;\nout float4 vPosition;\nvoid main() { vPosition = aPos; }\n";
    char *o = fix(sprite, &n);
    CHECK(o && n == 1 && !strstr(o, "out float4 vPosition;") && strstr(o, "in float4 aPos;\n\nvoid main()"), "the macro's output declaration goes, its line kept empty");
    free(o);
    o = fix("#version 320 es\nout highp vec4 gl_Position;\nvoid main(){}\n", &n);
    CHECK(o && n == 1 && !strstr(o, "gl_Position"), "a plain declaration of gl_Position goes");
    free(o);
    CHECK(!fix("#version 320 es\nout vec4 vPos;\nvoid main(){ gl_Position = vPos; }\n", &n) && n == 0, "other outputs and uses stay: nothing changes");

    // ES 1.0 texture functions in ES 3 code
    o = fix("#version 320 es\nvoid main(){ c = textureCube(s, d) + texture2D (t, uv) + texture2DLod(t, uv, 0.0) + mytexture2D(x); }\n", &n);
    CHECK(o && n == 3 && strstr(o, "texture(s, d)") && strstr(o, "texture (t, uv)") && strstr(o, "textureLod(t, uv, 0.0)") && strstr(o, "mytexture2D(x)"), "renamed, other names untouched");
    free(o);
    CHECK(!fix("#version 100\nvoid main(){ gl_FragColor = texture2D(t, uv); }\n", &n), "GLSL ES 1.00 keeps texture2D");
    CHECK(!fix("void main(){ gl_FragColor = texture2D(t, uv); }\n", &n), "no version (1.00) keeps it too");
    CHECK(!fix("#version 320 es\nuniform sampler2D texture2DMap;\n", &n), "a name that only starts like one stays");
    // textureOffset with a variable offset (FXAA): a plain sample at P + offset / level 0 size; a constant offset stays
    o = fix("#version 320 es\nvoid main(){ a = textureOffset(tex, uv, ivec2(dx, 0)); b = textureOffset(tex, uv, ivec2(1, -1)); c = textureOffset(t, f(uv, 1), o); }\n", &n);
    CHECK(o && n == 2 && strstr(o, "a = texture(tex, (uv) + vec2(ivec2(dx, 0)) / vec2(textureSize(tex, 0)));") && strstr(o, "b = textureOffset(tex, uv, ivec2(1, -1));")
          && strstr(o, "c = texture(t, (f(uv, 1)) + vec2(o) / vec2(textureSize(t, 0)));"), "variable offsets rewritten, a constant one kept");
    free(o);
    CHECK(vkgs_es3("  #version 300 es\n", 17) && !vkgs_es3("#version 330\n", 13) && !vkgs_es3("#version 450 core\n", 18), "the ES 3 version test");

    // 3DECKER-NX: whole desktop sources (vkgs_desktop)
    #define DESK(s, frag) vkgs_desktop((s), strlen(s), (frag))
    char *d = DESK("#version 150\n#extension GL_ARB_x : enable\nvarying vec2 uv;\nuniform sampler2D t;\nvoid main() { gl_FragColor = texture2D(t, uv); }\n", 1);
    CHECK(d && !strncmp(d, "#version 320 es\n", 16), "desktop 1.50 becomes GLSL ES 3.20");
    CHECK(d && strstr(d, "GL_ARB_x") < strstr(d, "precision highp float") && strstr(d, "precision highp float") < strstr(d, "varying vec2"), "precisions after the extensions, before the code");
    CHECK(d && strstr(d, "#define varying in\n") && strstr(d, "out vec4 vkgs_FragColor;"), "the old names of a fragment shader");
    int c2 = 0; char *d2 = d ? vkgs_fix(d, strlen(d), &c2) : NULL;
    CHECK(d2 && c2 == 1 && strstr(d2, "texture(t, uv)"), "then the texture functions");
    free(d); free(d2);
    d = DESK("// head\n#version 330 core\nlayout(location = 0) in vec4 p;\nvoid main() { gl_Position = p; }", 0);
    CHECK(d && !strstr(d, "330") && !strstr(d, "#define") && strstr(d, "void main() { gl_Position = p; }"), "3.30 core: only the head");
    free(d);
    CHECK(!DESK("#version 300 es\nvoid main() {}\n", 0) && !DESK("#version 100\nvoid main() {}\n", 0) && !DESK("attribute vec4 p;\nvoid main() {}\n", 0), "OpenGL ES sources stay");
    d = DESK("#version 120\nattribute vec4 p;\nvarying vec2 v;\nvoid main() { gl_Position = p; }\n", 0);
    CHECK(d && strstr(d, "#define attribute in\n") && strstr(d, "#define varying out\n"), "desktop 1.20 too");
    free(d);
    // ES 3 sources with what only the console's compiler takes (vkgs_es3_odd)
    #define ODD(s, frag) vkgs_es3_odd((s), strlen(s), (frag))
    d = ODD("#version 300 es\n#extension GL_X : enable\nprecision highp float;\nvoid main() { gl_FragColor = vec4(0.0.xxx, 1.0) * 2.0 + v1.0.x; }\n", 1);
    CHECK(d && strstr(d, "GL_X") < strstr(d, "out highp vec4 vkgs_FragColor;") && strstr(d, "vec4(vec3(0.0), 1.0) * 2.0"), "gl_FragColor and a number's swizzle");
    free(d);
    d = ODD("#version 320 es\nprecision highp sampler2D;\nprecision highp sampler2DRect;\nvoid main() {}\n", 1);
    CHECK(d && strstr(d, "sampler2D;") && !strstr(d, "Rect"), "the precision of sampler2DRect goes");
    free(d);
    // a source that defines gl_FragColor itself keeps its own, and only that (reports #6910, #6924)
    #define OWN "#version 300 es\n  # define gl_FragColor own_color\nout highp vec4 own_color;\n"
    CHECK(!ODD(OWN "void main() { gl_FragColor = vec4(1.0); }\n", 1), "its own gl_FragColor: nothing to change");
    d = ODD(OWN "void main() { gl_FragColor = vec4(0.0.xxx, 1.0); }\n", 1);
    CHECK(d && !strstr(d, "vkgs_FragColor") && strstr(d, "vec4(vec3(0.0), 1.0)"), "its own gl_FragColor, and a number's swizzle");
    free(d);
    d = ODD("#version 300 es\n#define gl_FragColorful 1\nvoid main() { gl_FragColor = vec4(1.0); }\n", 1);
    CHECK(d && strstr(d, "#define gl_FragColor vkgs_FragColor\n"), "another name that starts the same is not it");
    free(d);
    d = DESK("#version 150\n#define gl_FragColor own_color\nout vec4 own_color;\nvoid main() { gl_FragColor = vec4(1.0); }\n", 1);
    CHECK(d && !strstr(d, "vkgs_FragColor"), "desktop: its own gl_FragColor");
    free(d);
    CHECK(!ODD("#version 320 es\nprecision highp float;\nout vec4 c;\nvoid main() { c = vec4(1.0, 2., 3, a.xxx); }\n", 1) && !ODD("#version 100\nvoid main() { gl_FragColor = vec4(1.0); }\n", 1), "any other source stays");
    d = vkgs_mix_bool("#version 320 es\nprecision highp float;\nin vec4 a;\nvoid main() { c = mix(a, b, t > 0.0); }\n", 88);
    CHECK(d && strstr(d, "precision highp float;\nhighp float vkgs_mix(") && strstr(d, "#define mix vkgs_mix\nin vec4 a;"), "mix by a bool");
    free(d);
    CHECK(!vkgs_mix_bool("#version 320 es\nvoid main() { mixer(); }\n", 40), "no mix, no change");
    d = vkgs_body_semi("#version 310 es\nstruct S { float a; };\n// f() {};\nvoid main() { if (x) { y(); }; }\n;\n", 85);
    CHECK(d && strstr(d, "struct S { float a; };") && strstr(d, "{ y(); }; }\n \n"), "a ; after a function's body goes, a struct's and a block's stay");
    free(d);
    // BC blocks (vka_glbc.h)
    { vkgb_fmt f; uint8_t t[64];
      const uint8_t c1[8] = {0x00, 0xf8, 0x1f, 0x00, 0xe4, 0, 0, 0}, three[8] = {0, 0, 0xff, 0xff, 0xff, 0, 0, 0};
      CHECK(vkgb_of(0x83F1, &f) && vkgb_size(&f, 5, 4) == 16, "DXT1's size: whole blocks");
      vkgb_decode(&f, c1, 4, 4, t);
      CHECK(t[0] == 255 && !t[2] && t[4] == 0 && t[6] == 255 && t[8] == 170 && t[10] == 85 && t[12] == 85 && t[14] == 170 && t[15] == 255, "DXT1: red, blue and the two between");
      vkgb_decode(&f, three, 4, 4, t); CHECK(!t[0] && !t[3] && t[16 + 0] == 0 && t[16 + 3] == 255, "DXT1: the transparent index");
      vkgb_of(0x83F0, &f); vkgb_decode(&f, three, 4, 4, t); CHECK(t[3] == 255, "DXT1 RGB: opaque");
      const uint8_t c5[16] = {200, 60, 0x88, 0, 0, 0, 0, 0, 0xff, 0xff, 0, 0, 0, 0, 0, 0}; vkgb_of(0x83F3, &f); vkgb_decode(&f, c5, 3, 2, t);
      CHECK(f.block == 16 && t[3] == 200 && t[7] == 60 && t[11] == 180 && t[12] == 255, "DXT5: alpha ramp, a cut block tightly packed");
      const uint8_t c4[8] = {10, 20, 0x3e, 0, 0, 0, 0, 0}; vkgb_of(0x8DBB, &f); vkgb_decode(&f, c4, 4, 1, t); CHECK(f.bpp == 1 && !t[0] && t[1] == 255 && t[2] == 10, "BC4: 0 and 255 of the short ramp");
      CHECK(!vkgb_of(0x9278, &f) && !vkgb_of(0x8058, &f), "ETC2 and plain formats are not BC"); }
    printf("GLSL fixes: %d/%d checks %s\n", checks - fails, checks, fails ? "FAIL" : "ok");
    return fails != 0;
}
