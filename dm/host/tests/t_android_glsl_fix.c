// PEANUTS: the GLSL changes the Android GL layer makes before the system's OpenGL ES compiler gets a desktop GL game's shader (vka_glsl_fix.h; vka_gl.c glShaderSource)
#include "../../gfx/vk_android/vka_glsl_fix.h"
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
    printf("GLSL fixes: %d/%d checks %s\n", checks - fails, checks, fails ? "FAIL" : "ok");
    return fails != 0;
}
