// 3DECKER-NX: the log line of Android 16's CPU and GPU headroom (vka_headroom.h): the asking thread never waits, and a device that gives none is left alone
#define _GNU_SOURCE
#include <errno.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <unistd.h>
#include "../../gfx/vk_android/vka_headroom.h"
static int fails; static _Atomic int lines, calls, slow_ms, rc_cpu; static char last[200]; static pthread_t asker; static _Atomic int on_asker;
#define CHECK(c, ...) do { if (!(c)) { fails++; printf("FAIL %d: ", __LINE__); printf(__VA_ARGS__); puts(""); } } while (0)
static void say(const char *t) { snprintf(last, sizeof last, "%s", t); atomic_fetch_add(&lines, 1); }
static int cpu(const void *p, float *o) { if (p) abort(); if (pthread_equal(pthread_self(), asker)) on_asker = 1; atomic_fetch_add(&calls, 1); usleep(slow_ms * 1000); *o = 34.4f; return rc_cpu; }
static int gpu(const void *p, float *o) { (void)p; *o = __builtin_nanf(""); return 0; }
static int gpu_no(const void *p, float *o) { (void)p; (void)o; return ENOTSUP; }
static int wait_lines(int n) { for (int i = 0; i < 2000 && lines < n; i++) usleep(1000); usleep(2000); return lines; }
static double now(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return t.tv_sec * 1e3 + t.tv_nsec / 1e6; }
int main(void) {
    asker = pthread_self();
    static vkhr a = {.cpu = cpu, .gpu = gpu}; slow_ms = 200; double t = now();
    vkhr_ask(&a, 300, say); vkhr_ask(&a, 600, say); vkhr_ask(&a, 900, say);
    CHECK(now() - t < 100, "asking waited %.0f ms for the answer", now() - t);
    CHECK(wait_lines(1) == 1 && calls == 1, "asked while an answer is due: %d calls", calls);
    CHECK(!strcmp(last, "headroom up to frame 300: CPU 34 %, GPU not known now"), "%s", last);
    slow_ms = 0; vkhr_ask(&a, 1200, say); CHECK(wait_lines(2) == 2 && strstr(last, "1200"), "the next one: %s", last);
    CHECK(!on_asker, "the asking thread made the call itself");
    static vkhr b = {.cpu = cpu, .gpu = gpu_no}; rc_cpu = ENOTSUP; calls = 0;
    for (int i = 0; i < 6; i++) { vkhr_ask(&b, i, say); wait_lines(3 + i < 5 ? 3 + i : 5); }
    CHECK(calls == VKHR_TRIES && lines == 2 + VKHR_TRIES, "a device without them is asked %d times, %d lines", calls, lines - 2);
    CHECK(strstr(last, "not asked any more"), "%s", last);
    static vkhr c; vkhr_ask(&c, 1, say); vkhr_ask(&c, 2, say); CHECK(c.up == -1 && lines == 2 + VKHR_TRIES, "no such functions: no thread, no line");
    puts(fails ? "t_android_headroom: FAILED" : "t_android_headroom: ok"); return fails != 0;
}
