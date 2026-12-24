// 3DECKER-NX: what a report shows of a game that waits (hle_note.c): the calls with the last one first, no line over a report's 500 characters, the game's last lines, once. Runs on the PC.
#include <stdint.h>
#include <stdio.h>
#include <string.h>
static char g_out[64][1024]; static int g_nout;
#define LOG(...) do { if (g_nout < 64) snprintf(g_out[g_nout++], sizeof g_out[0], __VA_ARGS__); } while (0)
#include "../hle_note.c"
static uint64_t g_now = 1000000000ull;
uint64_t now_ns(void) { return g_now; }
static int checks, fails;
#define CHECK(c) do { checks++; if (!(c)) { fails++; printf("FAIL line %d: %s\n", __LINE__, #c); } } while (0)
static void old_call(void) { HLE_NOTE("asked once"); }
static void polled(void) { HLE_NOTE("asked each frame"); }
static hle_note_t many[40]; static char names[40][64];
static void *racer(void *a) { (void)a; for (int i = 0; i < 20000; i++) polled(); return NULL; }
int main(void) {
    old_call();
    pthread_t t[4];
    for (int i = 0; i < 4; i++) pthread_create(&t[i], NULL, racer, NULL);
    for (int i = 0; i < 4; i++) pthread_join(t[i], NULL);
    for (int i = 0; i < 40; i++) { snprintf(names[i], sizeof names[i], "a service with a rather long name number %d", i); many[i].name = names[i]; g_now += 1000000; hle_note_hit(&many[i]); }
    g_now += 60000000000ull; polled(); g_now += 500000000ull;
    char lng[600]; memset(lng, 'x', sizeof lng); memcpy(lng + 198, "\xc3\xb1", 2);   // a two-byte character across the cut
    for (int i = 0; i < 30; i++) { char l[64]; int n = snprintf(l, sizeof l, "line %d\nend", i); hle_note_game_line(l, (size_t)n); }
    hle_note_game_line(lng, sizeof lng);
    hle_note_report();
    int n = g_nout, lines = 0, calls = 0, nmany = 0; const char *last = NULL;
    for (int i = 0; i < n; i++) {
        CHECK(strlen(g_out[i]) < 480);
        if (strstr(g_out[i], "the game's line")) { if (!lines++) CHECK(strstr(g_out[i], ": line 7 end")); last = g_out[i]; }
        else { calls++; for (const char *p = g_out[i]; (p = strstr(p, "rather long name")); p++) nmany++; }
    }
    CHECK(!strncmp(g_out[0], "[asked] asked each frame 80001 (0.5 s ago); ", 44));
    CHECK(calls > 1 && nmany == 40 && strstr(g_out[calls - 1], "asked once 1 (60.5 s ago)"));
    CHECK(lines == 24 && last && strlen(strstr(last, ": ") + 2) == 198);   // the half character went too
    hle_note_report(); CHECK(g_nout == n);   // once
    printf("t_hle_note: %d checks, %d failed\n", checks, fails);
    return fails != 0;
}
