// 3DECKER-NX: DM_A32_WHERE: the shares of the main thread's time (a32/a32_where.h), then the sampler itself as a32/a32_host_app.c has it (the Makefile takes its lines out):
// a thread that runs "the game's code", sits in a "host function" that computes, waits in an svc and is called back by the host, half and half; and nothing at all when it is off
#define _GNU_SOURCE
#include <fcntl.h>
#include <pthread.h>
#include <signal.h>
#include <stdarg.h>
#include <stdatomic.h>
#include <stdlib.h>
#include <sys/syscall.h>
#include <time.h>
#include <ucontext.h>
#include <unistd.h>
#include "../a32/a32_where.h"
static int fails;
#define CHECK(c) do { if (!(c)) { fails++; printf("FAIL %d: %s\n", __LINE__, #c); } } while (0)
static char lines[8][400]; static _Atomic int n_lines;
static void LOG(const char *f, ...) { va_list a; va_start(a, f); int i = n_lines; if (i < 8) { vsnprintf(lines[i], sizeof lines[i], f, a); n_lines = i + 1; } va_end(a); }
#define PLAT_UC_PC(u) ((u)->uc_link)
#define PLAT_UC_X(u, i) (0)
typedef struct { const char *name; uint32_t base, code_lo, table_n; } a32_module;
static int g_rt;
static uint32_t a32_guest_pc_of(int *rt, const void *pc, a32_module **m) { (void)rt; (void)pc; (void)m; return 0; }
static a32_module *a32_module_of(int *rt, uint32_t a) { (void)rt; (void)a; return NULL; }
static int plat_mem_read(uint32_t a, void *o, size_t n) { (void)a; (void)o; (void)n; return -1; }
#include "a32_where_body.h"
static double now(void) { return where_ms(CLOCK_MONOTONIC); }
static void spin(double ms) { for (double e = now() + ms; now() < e;) ; }
static volatile int stop;
static void *game(void *p) {
    (void)p; where_main();
    while (!stop) {
        spin(30);                                             // the game's code: 30
        where_enter("nvnQueueSubmitCommands", 7, 1, 2); spin(20);   // a host function: 20, with a call back into the game's code: 20, which makes an svc: 0
        where_was w = where_guest(); spin(10); where_enter("svc", 0x1c, 3, 4); where_leave(); spin(10); where_host(w);
        spin(10); where_leave();                              // and 10 more
        where_enter("svc", 0x18, 1, 2); usleep(20000); where_leave();   // waiting: 20
    }
    return NULL;
}
int main(void) {
    CHECK(where_running("12 (main) R 1 2 3") == 1 && where_running("12 (main) S 1") == 0 && where_running("12 (a) R b) D 1") == 0 && where_running("") == -1 && where_running("12 (main)") == -1);
    where_count w = {0}; char out[320];
    CHECK(!where_line(out, sizeof out, &w, 5000, 0)); where_look(&w, 0, NULL, 0, -1); CHECK(w.lost == 1 && !w.n && !where_line(out, sizeof out, &w, 5000, 0));
    for (int i = 0; i < 500; i++) where_look(&w, i >= 300, i < 350 ? "memcpy" : i < 420 ? "svc" : "svc", i < 350 ? 9 : i < 420 ? 0x21 : 0x18, i < 420);
    CHECK(where_line(out, sizeof out, &w, 5000, 4200));
    CHECK(!strcmp(out, "main thread, last 5 s: the game's translated code 60 %, host functions 24 % (most: svc 0x21, 14 %), waiting 16 %; its CPU time 84 %; 500 looks"));
    memset(&w, 0, sizeof w); for (int i = 0; i < 100; i++) { char *s = malloc(8); snprintf(s, 8, "f%d", i); where_look(&w, 1, s, (uint32_t)i, 1); }   // more functions than the list holds
    CHECK(w.host == 100 && where_line(out, sizeof out, &w, 1000, 1000) && strstr(out, "most: f0, 1 %"));
    where_look(&w, 1, NULL, 0, 1); CHECK(w.host == 101);

    // off: no thread, no place noted, no line
    unsetenv("DM_A32_WHERE"); where_start(); where_main(); where_enter("svc", 1, 2, 3); where_host(where_guest()); where_leave();
    CHECK(!g_where_on && t_where == -1 && !g_nwhere && g_where_main == -1 && !n_lines);
    setenv("DM_A32_WHERE", "0", 1); where_start(); CHECK(!g_where_on);

    setenv("DM_A32_WHERE", "2", 1); where_start(); CHECK(g_where_on && !g_where_threads);
    pthread_t t; pthread_create(&t, NULL, game, NULL);
    for (int i = 0; i < 100 && n_lines < 2; i++) usleep(100000);
    stop = 1; pthread_join(t, NULL);
    CHECK(n_lines >= 2);
    for (int i = 0; i < n_lines; i++) puts(lines[i]);
    int g = 0, h = 0, wt = 0, cpu = 0; const char *p = lines[1];   // 50, 30, 20 and 80 on an idle PC; a busy one moves them
    CHECK(strstr(p, "translated code ") && sscanf(strstr(p, "translated code "), "translated code %d", &g) == 1 && sscanf(strstr(p, "host functions "), "host functions %d", &h) == 1);
    CHECK(sscanf(strstr(p, "waiting "), "waiting %d", &wt) == 1 && sscanf(strstr(p, "CPU time "), "CPU time %d", &cpu) == 1);
    CHECK(strstr(p, "most: nvnQueueSubmitCommands") && g > 35 && g < 65 && h > 15 && h < 45 && wt > 8 && wt < 35 && g + h + wt >= 98 && g + h + wt <= 102 && cpu > 40);
    printf("a32_where: %d failures\n", fails); return fails != 0;
}
