// 3DECKER-NX: the cheat engine in a 32-bit game (hle_cheats.c with cheats_low.h), built as for Android: dm_cheats_init as main.c calls it on that path, with the
// modules and regions a32_host_app.c registers and loader.c's and hle_svc.c's own empty of the game (any use of them ends the test). The memory lies below 4 GB:
// main (code, data), a heap that opens later and shrinks, a stack region and an alias region with one page mapped. Values and widths are written by hand
#include <errno.h>
#include <sys/mman.h>
#include "../hle_cheats.c"
#include <sys/stat.h>

static module_t mods[1]; module_t *g_mod = mods; int g_nmod = 1;   // a 64-bit "main" of another build: must never be looked at
uint64_t now_ns(void) { static _Atomic uint64_t t; return atomic_fetch_add(&t, 1000) + 1000; }   // (t_cheats.c: the idle thread stands down)
static int prepared; void dm_guest_write_prepare(void *addr, size_t len) { (void)addr; (void)len; prepared++; }
static void wrong(const char *f) { printf("✗ %s: the 64-bit game's memory asked in a 32-bit game\n", f); exit(1); }
void dm_guest_heap_range(uint64_t *base, size_t *open_len) { (void)base; (void)open_len; wrong(__func__); }
int dm_guest_heap_read(uint64_t a, void *out, size_t n) { (void)a; (void)out; (void)n; wrong(__func__); return -1; }
int dm_guest_heap_write(uint64_t a, const void *src, size_t n) { (void)a; (void)src; (void)n; wrong(__func__); return -1; }
int dm_guest_as_contains(uintptr_t a) { (void)a; wrong(__func__); return 0; }
void svc_guest_range(uint8_t **base, size_t *size) { (void)base; (void)size; wrong(__func__); }
void dm_guest_alias_range(uint64_t *base, size_t *cap) { (void)base; (void)cap; wrong(__func__); }
static uint64_t held; uint64_t dm_cheats_keys(void) { return held; }
const char *dm_module_dir(void) { return "/nowhere"; }
const char *dm_main_dir(void) { return "/nowhere"; }   // a 32-bit pack has no main.changed.tsv
static int stops; int dm_guest_stop_all(uint64_t t) { (void)t; stops++; return 0; }
void dm_guest_resume_all(void) {}
int dm_guest_stopped_in(uint64_t lo, uint64_t hi) { (void)lo; (void)hi; return 0; }

static int checks, fails;
#define CHECK(c, s) do { checks++; int ok_ = !!(c); fails += !ok_; printf("%s %s\n", ok_ ? "✓" : "✗", s); } while (0)
#define MAIN 0x20000000u
#define SDK 0x24000000u
#define HEAP 0x30000000u
#define STACK 0x50000000u
#define ALIAS 0x58000000u
static void low(uint32_t at, size_t n, int prot) {
    if (mmap((void *)(uintptr_t)at, n, prot, MAP_PRIVATE | MAP_ANONYMOUS | MAP_FIXED_NOREPLACE, -1, 0) != (void *)(uintptr_t)at) { perror("low memory"); exit(1); }
}
static uint32_t rd(uint32_t a) { return *(volatile uint32_t *)(uintptr_t)a; }
static void wr(uint32_t a, uint32_t v) { *(volatile uint32_t *)(uintptr_t)a = v; }
static int at(const char *name) { for (int i = 0; i < g_ncheat; i++) if (!strcmp(g_cheat[i].name, name)) return i; printf("✗ no cheat %s\n", name); exit(1); }
static void pass(const char *name) { dm_cheat_toggle(at(name)); cheats_pass(); }
static char st[8192];
static const char *row(const char *name) {   // the cheat's line of the status text the app reads
    static char out[300]; char key[80]; snprintf(key, sizeof key, "\n%s\t", name);
    st[0] = '\n'; nxhost_cheat_status(st + 1, sizeof st - 1);
    const char *p = strstr(st, key); if (!p) return "";
    snprintf(out, sizeof out, "%.*s", (int)strcspn(p + 1, "\n"), p + 1); return out;
}

int main(void) {
    char dir[1024]; const char *tmp = getenv("TMPDIR"); snprintf(dir, sizeof dir, "%s/t_cheats_low.XXXXXX", tmp && *tmp ? tmp : "/tmp");
    if (!mkdtemp(dir)) { perror("mkdtemp"); return 1; }
    snprintf(mods[0].name, sizeof mods[0].name, "main"); snprintf(mods[0].build_id, sizeof mods[0].build_id, "2222222222222222bbbbbbbbbbbbbbbb");
    low(MAIN, 0x10000, PROT_READ | PROT_WRITE); low(SDK, 0x8000, PROT_READ | PROT_WRITE);
    low(HEAP, 0x400000, PROT_NONE); low(STACK, 0x100000, PROT_NONE); low(ALIAS, 0x100000, PROT_NONE);
    static uint32_t heap_lo = HEAP, heap_size;
    dm_cheats_low l = {.nmod = 2, .heap_lo = &heap_lo, .heap_size = &heap_size, .alias_lo = ALIAS, .alias_size = 0x100000, .stack_lo = STACK, .stack_size = 0x100000};
    l.mod[0] = (dm_cheats_low_mod){"main", "1111111111111111aaaaaaaaaaaaaaaa", MAIN, 0x10000, 0x4010};
    l.mod[1] = (dm_cheats_low_mod){"sdk", "3333333333333333cccccccccccccccc", SDK, 0x8000, 0x1000};
    dm_cheats_set_low(&l);
    char p[1200]; snprintf(p, sizeof p, "%s/1111111111111111.txt", dir); FILE *f = fopen(p, "w"); if (!f) { perror(p); return 1; }
    fputs("[Data]\n04000000 00006100 000F423F\n"
          "[Byte]\n01000000 00006111 000000AB\n"
          "[Half]\n02000000 00006122 0000BEEF\n"
          "[Bss end]\n04000000 0000FFFC 00000007\n"
          "[Heap]\n04100000 00000100 00000063\n"
          "[Pointer]\n54010000 00006000\n54011000 00000010\n64010000 00000000 0098967F\n"      // r1 = [main+0x6000], r1 = [r1+0x10], [r1] = 9999999: 32-bit pointers
          "[When]\n14050000 00006200 00000005\n04000000 00006204 00000001\n20000000\n"
          "[Button]\n80000001\n04000000 00006300 00000009\n20000000\n"
          "[Alias]\n04200000 00000040 00000011\n"
          "[Alias unmapped]\n04200000 00010040 00000011\n"
          "[Stack]\n40010000 00000000 50000020\n64010000 00000000 00000022\n"
          "[Aslr]\n04300000 2FE00200 00000033\n"                                                 // 0x200000 + 0x2FE00200 = the heap's 0x30000200
          "[Sdk data]\n40010000 00000000 24002000\n64010000 00000000 00000044\n"
          "[Sdk code]\n40010000 00000000 24000100\n64010000 00000000 00000044\n"
          "[Above 4 GB]\n40010000 00000001 00000100\n64010000 00000000 00000055\n"
          "[Code]\n04000000 00000400 E3A00063\n"
          "[Cave]\n04000000 00004F00 E12FFF1E\n"
          "[Leaves r1]\n400F0000 00000000 00006000\n"
          "[Code r1]\n040F0000 00000408 E3A00063\n"
          "[Own r1]\n400F0000 00000000 00006000\n040F0000 00000500 00000005\n"
          "[Data r1]\n040F0000 00006600 00000006\n"
          "[Mixed]\n04000000 00006400 00000001\n04000000 00000404 E1A00000\n", f); fclose(f);
    wr(MAIN + 0x400, 0xE1A01000); wr(MAIN + 0x404, 0xE1A02000); wr(MAIN + 0x408, 0xE1A03000);
    setenv("DM_CHEATS", dir, 1);
    dm_cheats_init();
    CHECK(g_ncheat == 22 && !strcmp(g_build, "1111111111111111") && g_main_mod && g_main_mod->base == (void *)(uintptr_t)MAIN, "the file of the 32-bit main's build is loaded");
    CHECK(!strcmp(row("Data"), "Data\toff\t\t"), "the app's status has the cheats: no \"Next start\"");
    CHECK(!g_alias && g_changed_state == 0, "no alias and no rewriter's list asked");

    wr(MAIN + 0x6110, 0x11223344); wr(MAIN + 0x6120, 0x55667788);
    pass("Data"); pass("Byte"); pass("Half"); pass("Bss end");
    CHECK(rd(MAIN + 0x6100) == 999999 && rd(MAIN + 0x6104) == 0, "main's data: 4 bytes, no more");
    CHECK(rd(MAIN + 0x6110) == 0x1122AB44 && rd(MAIN + 0x6120) == 0xBEEF7788, "1 and 2 bytes, the neighbours as they were");
    CHECK(rd(MAIN + 0xFFFC) == 7 && prepared > 0 && !strcmp(row("Data"), "Data\ton\t\t"), "the last word of the bss; the graphics told of the write; the status says on");

    pass("Heap");
    CHECK(!strcmp(row("Heap"), "Heap\ton\t\t"), "before the game sets its heap: the cheat waits");
    if (mprotect((void *)(uintptr_t)HEAP, 0x200000, PROT_READ | PROT_WRITE)) return 1;
    heap_size = 0x200000; wr(HEAP + 0x1010, HEAP + 0x2000); wr(HEAP + 0x1014, 0xFFFFFFFF); wr(MAIN + 0x6000, HEAP + 0x1000); wr(MAIN + 0x6004, 0xFFFFFFFF);
    cheats_pass();
    CHECK(rd(HEAP + 0x100) == 99, "the heap opened: written on the next pass");
    pass("Pointer");
    CHECK(rd(HEAP + 0x2000) == 9999999 && rd(HEAP + 0x2004) == 0, "a chain of 32-bit pointers, with garbage in the word after each");
    pass("When"); CHECK(rd(MAIN + 0x6204) == 0, "a condition not met");
    wr(MAIN + 0x6200, 5); cheats_pass(); CHECK(rd(MAIN + 0x6204) == 1, "and met");
    pass("Button"); CHECK(rd(MAIN + 0x6300) == 0, "a button not held");
    held = 1; cheats_pass(); CHECK(rd(MAIN + 0x6300) == 9, "and held"); held = 0;
    if (mprotect((void *)(uintptr_t)ALIAS, 0x10000, PROT_READ | PROT_WRITE) || mprotect((void *)(uintptr_t)STACK, 0x10000, PROT_READ | PROT_WRITE)) return 1;
    pass("Alias"); pass("Stack"); pass("Aslr"); pass("Sdk data");
    CHECK(rd(ALIAS + 0x40) == 0x11 && rd(STACK + 0x20) == 0x22 && rd(HEAP + 0x200) == 0x33 && rd(SDK + 0x2000) == 0x44, "alias, stack, aslr and another module's data");
    pass("Alias unmapped"); pass("Sdk code"); pass("Above 4 GB");
    CHECK(strstr(row("Alias unmapped"), "\ton\t\taccess:") && strstr(row("Above 4 GB"), "\ton\t\taccess:"), "memory without a page and an address above 4 GB: refused without a crash, the cheat goes on");
    CHECK(rd(SDK + 0x100) == 0, "another module's code is not written");

    // the heap shrinks: the page is gone; a size read a moment before (still the old one) does not crash either
    if (mprotect((void *)(uintptr_t)HEAP, 0x200000, PROT_NONE)) return 1;
    cheats_pass(); CHECK(strstr(row("Heap"), "access:"), "a heap page that went away between the look and the copy: a failed access");
    heap_size = 0; cheats_pass();

    // code: refused with a reason of its own, nothing written, no stop of the game
    pass("Code"); pass("Cave"); pass("Mixed");
    CHECK(rd(MAIN + 0x400) == 0xE1A01000 && rd(MAIN + 0x404) == 0xE1A02000 && rd(MAIN + 0x4F00) == 0 && !stops, "the game's code stays as it was");
    CHECK(strstr(row("Code"), "\trefused\t\tcode32:") && strstr(row("Cave"), "\trefused\t\tcode32:") && strstr(row("Mixed"), "\trefused\t\tcode32:"), "the status says why");
    wr(MAIN + 0x6100, 0); cheats_pass(); CHECK(rd(MAIN + 0x6100) == 999999, "the other cheats go on");
    // a register another cheat of the pass left behind: a code cheat is refused all the same; one that sets the register itself, or that writes data, is not
    pass("Leaves r1"); pass("Code r1"); pass("Own r1"); pass("Data r1");
    CHECK(strstr(row("Code r1"), "\trefused\t\tcode32:") && rd(MAIN + 0x408) == 0xE1A03000, "a code cheat after a data cheat that used its register: refused with the reason");
    CHECK(!strstr(row("Own r1"), "refused") && rd(MAIN + 0x6500) == 5, "a cheat that sets the register itself reaches its place");
    CHECK(!strstr(row("Data r1"), "refused"), "a data address with a register left behind is not taken for code");
    char out[1024]; dm_cheat_preview(at("Data"), out, sizeof out); CHECK(strstr(out, "main+0x6100 (4 bytes): 999999"), "the preview names the place");
    CHECK(nxhost_cheats_reload() == 22 && !strcmp(row("Data"), "Data\ton\t\t"), "read again while the game runs: the switches stay");

    dm_cheats_exit(); files_drain();
    snprintf(p, sizeof p, "rm -rf '%s'", dir); if (system(p)) return 1;   // NOLINT(bugprone-command-processor): the folder mkdtemp made above
    printf("%d / %d checks passed\n", checks - fails, checks);
    return fails != 0;
}
