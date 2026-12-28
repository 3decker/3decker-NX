// 3DECKER-NX: Unreal's fatal text on the stack (../stack_text.h): found where it lies, across a block's edge, cut at the cap, and no read past an unreadable page
#include "../stack_text.h"
#include <stdio.h>
static int fails;
#define CHECK(c, m) do { if (!(c)) { fails++; printf("FAIL %d: %s\n", __LINE__, m); } } while (0)
#define BASE 0x5010220d70ull
static uint8_t mem[STACK_TEXT_SCAN + 4096]; static size_t readable;
static int rd(uint64_t a, void *o, size_t n) { if (a < BASE || a - BASE + n > readable) return -1; memcpy(o, mem + (a - BASE), n); return 0; }
static void put(size_t at, const char *s) { for (size_t i = 0;; i++) { mem[at + i * 2] = (uint8_t)s[i]; mem[at + i * 2 + 1] = 0; if (!s[i]) break; } }
int main(void) {
    char t[401]; const char *m = "LowLevelFatalError [File:Unknown] [Line: 12] \nno memory";
    readable = sizeof mem; memset(mem, 0xa5, sizeof mem);
    CHECK(!stack_text_find(BASE, rd, t, sizeof t) && !t[0], "nothing there");
    static const size_t at[] = {0, 0x258, 0x1f0, 0x1fe, 0x8000, STACK_TEXT_SCAN - 2};
    for (size_t i = 0; i < sizeof at / sizeof *at; i++) {
        memset(mem, 0xa5, sizeof mem); put(at[i], m);
        CHECK(stack_text_find(BASE, rd, t, sizeof t) == strlen(m) && !strcmp(t, "LowLevelFatalError [File:Unknown] [Line: 12]  no memory"), "the text, whole");
    }
    put(0x100, m); CHECK(stack_text_find(BASE, rd, t, 21) == 20 && !strcmp(t, "LowLevelFatalError ["), "cut at the cap");
    readable = 0x120; CHECK(!stack_text_find(BASE, rd, t, sizeof t), "an unreadable first block");
    readable = 0x200; CHECK(stack_text_find(BASE, rd, t, sizeof t) == strlen(m), "the last readable block");
    readable = 0x140; memset(mem, 0xa5, sizeof mem); put(0x100, "LowLevel"); readable = sizeof mem; CHECK(!stack_text_find(BASE, rd, t, sizeof t), "a part of it is not it");
    printf(fails ? "%d FAILED\n" : "t_stack_text: ok\n", fails); return fails != 0;
}
