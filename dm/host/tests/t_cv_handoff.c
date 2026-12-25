// 3DECKER-NX: DM_CV_HANDOFF's text and its end (cv_handoff.h). No guest and no POSIX: any host
#include "../cv_handoff.h"
#include <stdio.h>
static int fails;
#define CHECK(c, m) do { if (!(c)) { fails++; printf("FAIL %d: %s\n", __LINE__, m); } } while (0)
int main(void) {
    cv_handoff c;
    CHECK(cv_handoff_parse("0x76ca98", &c) && c.off == 0x76ca98 && c.cap_ns == 2000000, "an offset alone: 2 ms");
    CHECK(cv_handoff_parse("0x76ca98,500", &c) && c.off == 0x76ca98 && c.cap_ns == 500000, "with its time");
    CHECK(cv_handoff_parse("0x76ca98,9999999", &c) && c.cap_ns == 20000000, "a long time is cut");
    static const char *const bad[] = {"", "0", "1", "-4", "0x76ca99", "main+0x76ca98", "0x76ca98,", "0x76ca98,0", "0x76ca98,-1", "0x76ca98,5x", "0x76ca98 5"};
    for (unsigned i = 0; i < sizeof bad / sizeof *bad; i++) CHECK(!cv_handoff_parse(bad[i], &c) && !c.off, bad[i]);
    CHECK(!cv_handoff_parse(NULL, &c) && !c.off, "unset: off");
    cv_handoff_parse("0x76ca98", &c);
    CHECK(cv_handoff_hold(&c, 1, 0) && cv_handoff_hold(&c, 1, 1999999), "stands while the woken thread runs");
    CHECK(!cv_handoff_hold(&c, 0, 0), "ends when it blocks");
    CHECK(!cv_handoff_hold(&c, 1, 2000000), "ends when the time is up");
    printf(fails ? "t_cv_handoff: %d FAILED\n" : "t_cv_handoff: OK\n", fails);
    return fails != 0;
}
