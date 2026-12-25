// exit_over.h: which faults are held after the game has left its exit section, and which stay crashes
#include "exit_over.h"
#include <stdio.h>
static int checks, fails;
#define CHECK(c, s) do { checks++; int ok = !!(c); fails += !ok; printf("%s %s\n", ok ? "ok  " : "FAIL", s); } while (0)
int main(void) {
    static const int faults[] = {SIGSEGV, SIGBUS, SIGILL, SIGTRAP};
    for (int i = 0; i < 4; i++) {
        CHECK(exit_over_holds(1, faults[i], 1, 1), "after the exit, a fault in the game's code on its thread is held (#1110)");
        CHECK(!exit_over_holds(0, faults[i], 1, 1), "before the game left the section (it may be writing its save) it stays a crash");
        CHECK(!exit_over_holds(1, faults[i], 0, 1), "a fault in the host or a driver stays a crash");
        CHECK(!exit_over_holds(1, faults[i], 1, 0), "a host thread running game code stays a crash");
    }
    CHECK(!exit_over_holds(1, SIGABRT, 1, 1), "an abort stays a crash");
    CHECK(!exit_over_holds(1, 14, 1, 1), "SIGALRM (a watchdog) still ends the run");
    printf("t_exit_over: %d checks, %d failed\n", checks, fails);
    return fails != 0;
}
