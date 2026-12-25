// 3DECKER-NX: what a fault means once the game has left its exit section after the player's stop (hle_oe.c oe_exit_section, input_android.c exit_left).
// Horizon ends the program there. The host cannot at once: the launcher saves the pipeline cache and ends the process up to a few seconds later, and until then the game
// runs on into code a console never runs. The Witcher 3 (Switch 2) read through null there (main+0x19cdfac, report #1110), and the player got a crash notice for a normal stop.
// Such a thread is held where it is until the process ends. The game's other threads go on, so a save one of them still writes is not cut short, as the crash's end cut it.
// Only a fault in the game's own code on one of its threads: a fault in the host or a driver stays a crash, and so does every fault before the game has left the section
#pragma once
#include <signal.h>
#ifndef SIGBUS
#define SIGBUS 7      // (a Windows host building the unit test)
#endif
#ifndef SIGTRAP
#define SIGTRAP 5
#endif
static inline int exit_over_holds(int over, int sig, int in_game_code, int guest_thread) {
    return over && in_game_code && guest_thread && (sig == SIGSEGV || sig == SIGBUS || sig == SIGILL || sig == SIGTRAP);
}
