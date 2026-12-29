// Buffer textures read through 2D slots as rows of 16384 texels made texel buffers (vka_spv_rows), from GLSL through glslangValidator when it is there: which slots are taken, that
// the result is valid (spirv-val, when there) and has nothing left to take, and that a module cut short is refused without a bad read. No game data.
#include "../../gfx/vk_android/vka_spvpatch.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

static int fails;
#define ROW(t, x, y) "texelFetch(" t ", ivec2((" x ") & 0x3FFF, int(uint(" y ") >> 14)), 0)"
static const struct { const char *name; int want; const char *body; } C[] = {   // want: a bit for each of the slots a (combined), b (combined), t (a texture alone), n (uint)
    {"one read", 1, "r = " ROW("a", "i", "i") ";"},
    {"two reads and another slot sampled", 1, "r = " ROW("a", "i", "i") " + " ROW("a", "i * 3 + 1", "i * 3 + 1") " + textureLod(b, vec2(0.5), 0);"},
    {"two slots, one a texture alone", 5, "r = " ROW("a", "i", "i") " + " ROW("t", "i + 9", "i + 9") ";"},
    {"an unsigned texture", 8, "r = vec4(" ROW("n", "i", "i") ");"},
    {"three types at once", 9, "r = " ROW("a", "i", "i") " + vec4(" ROW("n", "i", "i") ") + vec4(texelFetch(kept, i));"},
    {"halves of two values", 1, "r = " ROW("a", "i", "j") ";"},
    {"a constant half beside a real read", 1, "r = texelFetch(a, ivec2(5, int(uint(i) >> 14)), 0) + " ROW("a", "i", "i") ";"},
    {"constants alone", 0, "r = texelFetch(a, ivec2(5, 0), 0);"},
    {"a constant pair beside a real read", 1, "r = texelFetch(a, ivec2(1, 0), 0) + " ROW("a", "i", "i") ";"},
    {"also asked its size", 0, "r = " ROW("a", "i", "i") " + vec4(textureSize(a, 0), 0, 0);"},
    {"also sampled", 0, "r = " ROW("a", "i", "i") " + textureLod(a, vec2(0.5), 0);"},
    {"a plain 2D read", 0, "r = texelFetch(a, ivec2(i, j), 0);"},
    {"another row length", 0, "r = texelFetch(a, ivec2(i & 0x1FFF, int(uint(i) >> 13)), 0);"},
    {"one slot of an array of layers", 0, "r = texelFetch(l, ivec3(i & 0x3FFF, int(uint(i) >> 14), 0), 0);"},
};
static uint32_t *slurp(const char *p, size_t *nw) {
    static uint32_t w[32768]; FILE *f = fopen(p, "rb"); if (!f) return NULL;
    *nw = fread(w, 4, sizeof w / 4, f); fclose(f); return w;
}
int main(void) {
    size_t n = sizeof C / sizeof *C; int val = !system("command -v spirv-val >/dev/null 2>&1");
    if (system("command -v glslangValidator >/dev/null 2>&1")) { printf("buffer texture rows: no GLSL compiler, not run\n"); return 0; }
    char dir[] = "/tmp/rows.XXXXXX", src[64], spv[64], cmd[256]; if (!mkdtemp(dir)) { perror("mkdtemp"); return 1; }
    snprintf(src, sizeof src, "%s/a.comp", dir); snprintf(spv, sizeof spv, "%s/a.spv", dir);
    for (size_t i = 0; i < n; i++) {
        FILE *f = fopen(src, "w"); if (!f) { perror(src); return 1; }
        fprintf(f, "#version 450\n#extension GL_EXT_samplerless_texture_functions : require\nlayout(local_size_x = 1) in;\nlayout(binding = 0, std430) buffer B { vec4 v[]; } o;\nlayout(binding = 1) uniform U { int i, j; } u;\n"
                   "layout(binding = 10) uniform sampler2D a;\nlayout(binding = 11) uniform sampler2D b;\nlayout(binding = 12) uniform texture2D t;\nlayout(binding = 13) uniform usampler2D n;\n"
                   "layout(binding = 14) uniform sampler2DArray l;\nlayout(binding = 15) uniform utextureBuffer kept;\nvoid main() { int i = u.i, j = u.j; vec4 r = vec4(0); %s o.v[0] = r; }\n", C[i].body);
        fclose(f); snprintf(cmd, sizeof cmd, "glslangValidator --target-env vulkan1.1 -V %s -o %s >/dev/null", src, spv);
        size_t nw = 0, on = 0, on2; uint32_t *w; uint16_t got[8]; int k = 0, k2, mask = 0;
        if (system(cmd) || !(w = slurp(spv, &nw))) { fails++; printf("FAIL %s: does not compile\n", C[i].name); continue; }
        uint32_t *o = vka_spv_rows(w, nw, NULL, 0, got, 8, &k, &on);
        for (int q = 0; q < k; q++) mask |= 1 << (got[q] - 10);
        if (mask != C[i].want || !o != !C[i].want) { fails++; printf("FAIL %s: slots %#x, expected %#x\n", C[i].name, mask, C[i].want); }
        if (o) {
            uint32_t *again = vka_spv_rows(o, on, NULL, 0, got, 8, &k2, &on2);
            if (again) { fails++; printf("FAIL %s: a second run takes a slot again\n", C[i].name); free(again); }
            f = fopen(spv, "wb"); if (!f || fwrite(o, 4, on, f) != on || fclose(f)) return 1;
            snprintf(cmd, sizeof cmd, "spirv-val --target-env vulkan1.1 %s", spv);
            if (val && system(cmd)) { fails++; printf("FAIL %s: not valid\n", C[i].name); }
            uint16_t none[] = {11}; uint32_t *p = vka_spv_rows(w, nw, none, 1, got, 8, &k2, &on2);
            if (p) { fails++; printf("FAIL %s: a slot was taken that was not allowed\n", C[i].name); free(p); }
        }
        for (size_t cut = 1; cut < nw; cut++) {
            uint32_t *c = malloc(cut * 4); if (!c) return 1;
            memcpy(c, w, cut * 4); free(vka_spv_rows(c, cut, NULL, 0, got, 8, &k2, &on2)); free(c);
        }
        free(o);
    }
    unlink(src); unlink(spv); rmdir(dir);
    printf("buffer texture rows: %s (%zu shaders%s)\n", fails ? "FAILED" : "ok", n, val ? ", validated" : "");
    return fails != 0;
}
