// Recorded routes (pad_route.h): the file's lines into steps, and what the route holds at each time. Plain C with no host state, so it builds and runs anywhere
// (t_hid.c's t_route plays a route through hle_hid.c's fill and route_hook)
#include <stdio.h>
#include "../pad_route.h"

static int checks, fails;
#define CHECK(c, msg) do { checks++; if (!(c)) { fails++; fprintf(stderr, "FAIL: %s (line %d)\n", msg, __LINE__); } } while (0)
static pad_route r;   // 10 KB: not on the stack

static uint64_t btn_at(double t) { uint64_t b; int st; int32_t x = 0, y = 0; pad_route_at(&r, t, &b, &st, &x, &y); return b; }
static int stick_at(double t, int32_t *x, int32_t *y) { uint64_t b; int st; *x = *y = 0; pad_route_at(&r, t, &b, &st, x, y); return st; }

int main(void) {
    // A route of three steps: a timed press, a timed stick hold, a wait and an untimed hold
    CHECK(pad_route_parse("# 0100EA80032EA000 test\n\n20.0  press A\n24 hold up 2.0   # stick\r\nwait 1\nhold zr 0.5\n", &r) == 3 && !r.bad, "three steps, comments and blank lines skipped");
    CHECK(r.s[0].at == 20 && r.s[0].len == PAD_ROUTE_PRESS && r.s[0].btn == 1, "press A at 20 s for 0.1 s");
    CHECK(r.s[1].at == 24 && r.s[1].len == 2 && r.s[1].stick && r.s[1].ly == 32767 && r.s[1].lx == 0 && !r.s[1].btn, "hold up: the left stick up for 2 s");
    CHECK(r.s[2].at == 27 && r.s[2].len == 0.5 && r.s[2].btn == (1u << 9), "an untimed step starts after the previous one (26 s) and the wait (1 s); names in any case");
    CHECK(pad_route_end(&r) == 27.5, "the route ends at 27.5 s");
    int32_t x, y;
    CHECK(btn_at(0) == 0 && btn_at(19.99) == 0 && !stick_at(19.99, &x, &y), "nothing before the first step");
    CHECK(btn_at(20) == 1 && btn_at(20.05) == 1, "A from 20 s");
    CHECK(btn_at(20.1) == 0 && btn_at(23.9) == 0, "and only for the press's 0.1 s");
    CHECK(stick_at(24, &x, &y) && x == 0 && y == 32767 && btn_at(24) == 0, "the stick up at 24 s, no button");
    CHECK(stick_at(25.99, &x, &y) && !stick_at(26, &x, &y) && !stick_at(26.5, &x, &y), "up to 26 s, not after");
    CHECK(btn_at(26.5) == 0 && btn_at(27) == (1u << 9) && btn_at(27.49) == (1u << 9) && btn_at(27.5) == 0 && btn_at(1000) == 0, "ZR from 27 s to 27.5 s, then nothing");

    // Overlapping steps: buttons OR, the stick of the step listed last
    pad_route_parse("1 hold A 2\n1.5 hold B 1\n1 hold left 2\n1.5 hold right 0.5\n", &r);
    CHECK(btn_at(1.2) == 1 && btn_at(1.7) == 3 && btn_at(2.6) == 1, "A and B together while both last");
    CHECK(stick_at(1.2, &x, &y) && x == -32767 && stick_at(1.7, &x, &y) && x == 32767 && stick_at(2.2, &x, &y) && x == -32767, "the later stick step wins while it lasts");

    // Every button name, the stick directions
    pad_route_parse("press A\npress B\npress X\npress Y\npress L\npress R\npress ZL\npress ZR\npress PLUS\npress MINUS\nhold down 1\nhold right 1\n", &r);
    uint64_t all = 0; for (int i = 0; i < 10; i++) all |= r.s[i].btn;
    CHECK(r.n == 12 && !r.bad && all == 0xfcf, "the ten buttons on their NpadButton bits (A B X Y L R ZL ZR Plus Minus)");
    CHECK(r.s[10].ly == -32767 && r.s[11].lx == 32767 && r.s[11].at == 2, "down and right; untimed presses one after the other");

    // Lines it cannot read: counted and skipped, the rest kept
    pad_route_parse("press A\npress Q\nhold A\nhold up -1\njump A\n5 press A B\npress\n9 press B\n", &r);
    CHECK(r.n == 2 && r.bad == 6 && r.first_bad == 2, "six bad lines (unknown name, hold without time, negative time, unknown step, extra word, no name), the first on line 2");
    CHECK(r.s[1].at == 9 && r.s[1].btn == 2, "the good lines still play");
    CHECK(pad_route_parse("", &r) == 0 && !r.bad && pad_route_parse("# only a comment\n", &r) == 0, "an empty route has no steps");

    // More steps than the route holds: the rest is counted as bad, not written past the end
    static char big[PAD_ROUTE_STEPS * 12 + 64]; char *p = big;
    for (int i = 0; i < PAD_ROUTE_STEPS + 3; i++) p += sprintf(p, "press A\n");
    CHECK(pad_route_parse(big, &r) == PAD_ROUTE_STEPS && r.bad == 3, "at most PAD_ROUTE_STEPS steps");

    printf("pad route: %d checks, %d failed\n", checks, fails);
    return fails != 0;
}
