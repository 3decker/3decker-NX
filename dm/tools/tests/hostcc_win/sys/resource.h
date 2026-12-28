// Thread priorities and limits as the host asks for them, for tests built on Windows (hostcc.py): accepted, and read back, without an effect
#pragma once
#include <errno.h>
#define PRIO_PROCESS 0
#define RLIMIT_NOFILE 7
#define RLIM_INFINITY (~0ull)
typedef unsigned long long rlim_t;
struct rlimit { rlim_t rlim_cur, rlim_max; };
static _Thread_local int resource_nice;
static inline int setpriority(int which, unsigned who, int nice) { (void)which; (void)who; resource_nice = nice; return 0; }
static inline int getpriority(int which, unsigned who) { (void)which; (void)who; return resource_nice; }
static inline int getrlimit(int what, struct rlimit *r) { (void)what; r->rlim_cur = r->rlim_max = RLIM_INFINITY; return 0; }
static inline int setrlimit(int what, const struct rlimit *r) { (void)what; (void)r; return 0; }
#include <time.h>
#include <sys/time.h>
#define RUSAGE_SELF 0
#define RUSAGE_THREAD 1
struct rusage { struct timeval ru_utime, ru_stime; long ru_maxrss, ru_minflt, ru_majflt, ru_nvcsw, ru_nivcsw; };
static inline int getrusage(int who, struct rusage *r) { (void)who; memset(r, 0, sizeof *r); clock_t c = clock(); r->ru_utime.tv_sec = c / CLOCKS_PER_SEC; r->ru_utime.tv_usec = c % CLOCKS_PER_SEC * (1000000 / CLOCKS_PER_SEC); return 0; }   // (the process's time, as its own)
