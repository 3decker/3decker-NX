// 3DECKER-NX: which shader or program the phone's OpenGL ES refuses in a game that draws with OpenGL beside NVN (vka_glcheck.h; vka_gl.c), against a made-up OpenGL
#include "../../gfx/vk_android/vka_glcheck.h"
#include <string.h>

static int checks, fails;
#define CHECK(c, msg) do { checks++; if (!(c)) { fails++; fprintf(stderr, "FAIL: %s\n", msg); } } while (0)
static int32_t good[2][70000]; static int calls, lines; static char last[2][1024]; static const char *message = "ERROR: 0:3: 'foo' : undeclared identifier\r\nERROR: 1 compilation error\n\n";
static void shader_iv(uint32_t n, uint32_t q, int32_t *v) { calls++; *v = q == VKGC_COMPILE_STATUS ? good[0][n] : n == 7 ? 0x8B31 : 0x8B30; }
static void program_iv(uint32_t n, uint32_t q, int32_t *v) { calls++; *v = q == VKGC_LINK_STATUS ? good[1][n] : 0; }
static void a_log(uint32_t n, int32_t size, int32_t *len, char *o) { (void)n; (void)len; calls++; snprintf(o, (size_t)size, "%s", message); }
static void attached(uint32_t p, int32_t max, int32_t *n, uint32_t *o) { (void)p; (void)max; calls++; o[0] = 7; o[1] = 8; *n = 2; }
static uint8_t is_program(uint32_t p) { calls++; return p != 99; }
static void say(const char *l) { strcpy(last[0], last[1]); snprintf(last[1], sizeof last[1], "%s", l); lines++; }
static const vkgc_gl gl = {shader_iv, program_iv, a_log, a_log, attached, is_program, say};

int main(void) {
    static vkgc_state t, u, v;
    for (int i = 0; i < 70000; i++) good[0][i] = good[1][i] = 1;
    // all well: nothing said; one question for each program, at its first use, and none for its shaders
    vkgc_made(&t, 0, 1); vkgc_made(&t, 0, 2); vkgc_made(&t, 1, 3);
    CHECK(!calls, "nothing asked at the compile or the link");
    vkgc_used(&t, &gl, 3); CHECK(calls == 2 && !lines, "a program's first use: is it one, did it link");
    for (int i = 0; i < 100; i++) { vkgc_used(&t, &gl, 3); vkgc_used(&t, &gl, 0); }
    CHECK(calls == 2 && !lines, "not asked again");
    vkgc_made(&t, 1, 4); vkgc_asked(&t, &gl, 1, 4, VKGC_LINK_STATUS, 1); vkgc_used(&t, &gl, 4);
    CHECK(calls == 2 && !lines, "a program the game asked about itself: no question of ours");
    // the game asks and gets a refusal
    vkgc_made(&t, 0, 7); vkgc_asked(&t, &gl, 0, 7, VKGC_SHADER_TYPE, 0); CHECK(!lines, "another question is not the status");
    vkgc_asked(&t, &gl, 0, 7, VKGC_COMPILE_STATUS, 0);
    CHECK(lines == 1 && !strcmp(last[1], "beside NVN: vertex shader 7 does not compile in the system's OpenGL ES: ERROR: 0:3: 'foo' : undeclared identifier / ERROR: 1 compilation error"), "which shader, and the driver's words on one line");
    vkgc_asked(&t, &gl, 0, 7, VKGC_COMPILE_STATUS, 0); CHECK(lines == 1, "told once");
    vkgc_asked(&t, &gl, 0, 20, VKGC_COMPILE_STATUS, 0); vkgc_asked(&t, &gl, 1, 20, VKGC_LINK_STATUS, 0);
    CHECK(lines == 1, "a shader never compiled, or a program from a refused binary, is not a refusal");
    // nobody asks: seen at the first use, the shader first
    good[0][8] = good[1][5] = 0; message = "";
    vkgc_made(&t, 0, 8); vkgc_made(&t, 1, 5); vkgc_used(&t, &gl, 5);
    CHECK(lines == 3 && strstr(last[0], "fragment shader 8 does not compile") && strstr(last[1], "program 5 does not link"), "the program's shader that did not compile, then the program");
    CHECK(strstr(last[1], "(the driver gives no message)") != NULL, "no message said so");
    // a name that is no program, and a name past the table
    int was = calls; vkgc_made(&t, 1, 99); vkgc_used(&t, &gl, 99); CHECK(calls == was + 1 && lines == 3, "no question that would leave the game an error");
    good[1][69999] = 0; vkgc_made(&t, 1, 69999); vkgc_used(&t, &gl, 69999); CHECK(lines == 4 && strstr(last[1], "program 69999"), "a large name");
    CHECK(!atomic_load(&t.links), "every link accounted for");
    // few lines, each of a bounded length
    static char big[4000]; for (int i = 0; i < 3999; i++) big[i] = i % 2 ? '\n' : 'x'; message = big;
    lines = 0; for (uint32_t i = 100; i < 200; i++) { vkgc_made(&u, 0, i); vkgc_asked(&u, &gl, 0, i, VKGC_COMPILE_STATUS, 0); }
    CHECK(lines == VKGC_MAX && strlen(last[1]) < 520 && !strchr(last[1], '\n'), "six lines at most, none long");
    // an OpenGL without the functions
    vkgc_gl none = {.say = say}; lines = 0; vkgc_made(&v, 1, 5); vkgc_used(&v, &none, 5); vkgc_made(&v, 0, 5); vkgc_asked(&v, &none, 0, 5, VKGC_COMPILE_STATUS, 0);
    CHECK(lines == 1 && strstr(last[1], "shader 5 does not compile"), "missing functions are left out");
    printf("t_android_glcheck: %d checks, %d failed\n", checks, fails);
    return fails != 0;
}
