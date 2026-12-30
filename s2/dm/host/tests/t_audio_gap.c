// audio_gap.h (DM_AUDIO_GAPS=1), in virtual time, 5 ms a block: steady sound gives summaries only; a hole of 95 ms every 1.5 s gives a line each with its length, the time since the
// last one and the counts from around it only; a rest under 20 ms, a soft passage and the sound's end give none; an output that ran dry is told apart; lines stay under one in 0.4 s;
// nothing is counted with the switch off.
#include "../audio_gap.h"
static int g_fail;
static void check(int ok, const char *what) { printf("%s %s\n", ok ? "ok  " : "FAIL", what); g_fail += !ok; }
static ag_t g; static uint64_t t; static char line[768], last[768]; static int gaps, dry, sums;
static void start(void) { memset(&g, 0, sizeof g); gaps = dry = sums = 0; last[0] = 0; t += 1000000000ull; }
static void blocks(int n, int peak, uint64_t lock) {
    for (int i = 0; i < n; i++) {
        t += 5000000;
        if (!ag_block(&g, t, peak, 61, lock, 0.93, line, sizeof line)) continue;
        if (strstr(line, "audio gaps:")) { sums++; continue; }
        if (strstr(line, "sound fell")) gaps++; else if (strstr(line, "ran dry")) dry++;
        strcpy(last, line);
    }
}
int main(void) {
    unsetenv("DM_AUDIO_GAPS"); ag_hit(AG_UPDATE); check(!atomic_load(&ag_count[AG_UPDATE]), "off: nothing is counted");
    setenv("DM_AUDIO_GAPS", "1", 1); atomic_store(&ag_state, -1);
    start(); blocks(6000, 8000, 0); check(!gaps && !dry && sums == 2, "30 s of steady sound: two summaries, no hole");
    start(); blocks(300, 8000, 0); ag_add(AG_VSTOP, 7); blocks(300, 8000, 0);   // a stop long before the hole is not its own
    ag_add(AG_PAUSE, 8); blocks(19, 0, 0); ag_add(AG_RESTART, 8); blocks(281, 8000, 0);
    check(gaps == 1 && strstr(last, "for 95 ms") && strstr(last, "voices 8 paused 8 restarted") && strstr(last, " 0 stops") && strstr(last, "61 to 61 commands") && strstr(last, "pace 0.930"), "a hole of 95 ms with its own counts");
    blocks(19, 0, 0); blocks(281, 8000, 0); check(gaps == 2 && strstr(last, "1.50 s after") && strstr(last, "voices 0 paused"), "the next one, 1.5 s later");
    start(); blocks(400, 8000, 0); blocks(3, 0, 0); blocks(400, 8000, 0); blocks(100, 900, 0); blocks(400, 8000, 0); check(!gaps, "a 15 ms rest and a soft passage are not holes");
    blocks(600, 0, 0); blocks(100, 8000, 0); check(!gaps, "nor is a silence of 3 s");
    start(); blocks(300, 8000, 0); blocks(1, 8000, 45000000); ag_hit(AG_DRY); ag_add(AG_DRYFRAMES, 480); blocks(200, 8000, 0);
    check(dry == 1 && !gaps && strstr(last, "dry 1 times 10.0 ms") && strstr(last, "lock wait 45.0 ms"), "an output that ran dry, with the wait before it");
    start(); blocks(300, 8000, 0); for (int i = 0; i < 20; i++) { blocks(6, 0, 0); blocks(14, 8000, 0); }   // a hole every 0.1 s for 2 s
    check(gaps >= 4 && gaps <= 5 && strstr(last, "3 more not logged"), "at most a line every 0.4 s, the rest counted");
    return g_fail != 0;
}
