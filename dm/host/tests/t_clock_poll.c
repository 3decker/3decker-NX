// 3DECKER-NX: DM_CLOCK_POLLS names the threads that only read the clock, from the real gate dispatch of hle.c with a clock the test holds (clock_poll.h). No game files
#define CKP_WIN_S 1
#include "../hle.h"
#include <assert.h>
#include <unistd.h>

static const void *test_section(const char *sect, unsigned long *size) { (void)sect; *size = 0; return NULL; }
#define plat_table test_section
#include "../hle.c"
#include "../loader.c"
#undef plat_table

struct dm_flags g_flag;
uint64_t unimpl_stubs[MAX_STUB];
static uint64_t g_now = 1000;
uint64_t now_ns(void) { return 0; }
uint64_t guest_ns(void) { return 0; }
uint64_t guest_ticks(void) { return g_now; }
void guest_clock_read_wait(void) {}
void hlecount_seal(void) {}
int svc_nro_deactivate(module_t *m) { m->loaded = 0; return 1; }
void thr_svc_enter(uint64_t *r, uint64_t a) { (void)r; (void)a; }
void thr_svc_leave(void) {}
void dm_spin_wait(uint64_t r, uint64_t a) { (void)r; (void)a; }
uint64_t svc_dispatch(int n, uint64_t *r, uint64_t a) { (void)n; (void)r; (void)a; return 0; }
void *hlecount_wrap(const char *kind, const char *name, void *fn) { (void)kind; (void)name; return fn; }

enum { US = 19, S = 19200000 };   // ticks (19.2 MHz)
static uint8_t g_code[4096];
static uint64_t g_regs[100], g_pair[2];
#define AT(o) ((uint64_t)(uintptr_t)g_code + (o))
static void rd(unsigned o, unsigned us) { g_now += us * US; uint64_t t = gate_dispatch(AT(o), g_regs); assert(t == g_now && g_regs[3] == g_now); }   // a read us after the last
static void loop(unsigned o, uint64_t ticks) { for (uint64_t e = g_now + ticks; g_now < e;) rd(o, 1); }
static FILE *g_log; static char g_txt[65536];
static int lines(const char *want) {   // the lines with want since the last call
    fflush(stderr); fseek(g_log, 0, SEEK_SET); size_t k = fread(g_txt, 1, sizeof g_txt - 1, g_log); g_txt[k] = 0;
    int c = 0; for (char *p = g_txt; (p = strstr(p, want)); p++) c++;
    fseek(g_log, 0, SEEK_SET); assert(!ftruncate(fileno(g_log), 0)); return c;
}

int main(int argc, char **argv) {
    int off = argc > 1 && !strcmp(argv[1], "off");
    g_log = tmpfile(); assert(g_log); int out = dup(1); dup2(fileno(g_log), 2);   // (one file offset: the lines are appended)
    static module_t sdk; g_mod = &sdk; g_nmod = 1; sdk = (module_t){.name = "sdk", .base = g_code, .size = sizeof g_code};
    gate_register(AT(0x100), "cntpct", 3, 0x5514); gate_register(AT(0x200), "cntpct", 3, 0x77); gate_register(AT(0x300), "svc", 1, 0x88); gate_register(AT(0x400), "spin", 0, 0x99);
    g_regs[99] = (uint64_t)(uintptr_t)g_pair; g_pair[1] = AT(0x888);

    loop(0x100, S + S / 30);   // a thread that only waits by the clock: one line a window
    assert(lines("clock polls:") == !off);
    if (off) { dprintf(out, "t_clock_poll off: ok\n"); return 0; }
    assert(strstr(g_txt, "loop for 100% of the last 1 s, at sdk+0x5514 (called from sdk+0x888)"));

    // 40 % of the time: no line
    for (uint64_t e = g_now + S + S / 30; g_now < e;) { loop(0x100, S * 4 / 1000); rd(0x100, 6000); }
    lines("x"); loop(0x200, S / 1000);   // (the window of the mix has ended)
    assert(!strstr(g_txt, "clock polls:"));
    // 70 %: a line, with its share
    for (uint64_t e = g_now + S + S / 30; g_now < e;) { loop(0x200, S * 7 / 1000); rd(0x200, 3000); }
    lines("x"); assert(strstr(g_txt, "at sdk+0x77 ")); { int p = atoi(strstr(g_txt, "loop for ") + 9); assert(p >= 60 && p <= 71); }
    // short waits (under 500 us), reads from two places in turn, and loops with an SVC or a sleeping spin wait in them: none
    for (uint64_t e = g_now + 2ull * S + S / 30; g_now < e;) { loop(0x100, 400 * US); rd(0x100, 10); }
    for (uint64_t e = g_now + 2ull * S + S / 30; g_now < e;) { rd(0x100, 1); rd(0x200, 1); }
    lines("x");   // (the first of these windows still holds the end of the 70 % one)
    for (uint64_t e = g_now + 2ull * S + S / 30; g_now < e;) { rd(0x100, 1); gate_dispatch(AT(0x300), g_regs); rd(0x100, 1); gate_dispatch(AT(0x400), g_regs); }
    assert(!lines("clock polls:"));
    // a clock that goes back (a loaded save state) and a long stop: no line, no stuck window
    g_now = 5000; rd(0x100, 1); g_now += 600ull * S; rd(0x100, 1); rd(0x100, 1);
    assert(!lines("clock polls:"));
    // 40 windows of it: the thread's first four windows were two above, so two more and then every tenth
    loop(0x100, 40ull * S); int k = lines("clock polls:"); assert(k >= 5 && k <= 7);
    dprintf(out, "t_clock_poll: ok (%d lines in 40 windows)\n", k);
    return 0;
}
