// dlopen for tests built on Windows (hostcc.py)
#pragma once
#define RTLD_LAZY 1
#define RTLD_NOW 2
#define RTLD_LOCAL 0
#define RTLD_GLOBAL 0x100
#define RTLD_NOLOAD 4
#define RTLD_DEFAULT ((void *)0)
__declspec(dllimport) void *__stdcall LoadLibraryA(const char *);
__declspec(dllimport) void *__stdcall GetProcAddress(void *, const char *);
static inline void *dlopen(const char *n, int f) { (void)f; return n ? LoadLibraryA(n) : 0; }
static inline void *dlsym(void *h, const char *n) { return h ? GetProcAddress(h, n) : 0; }
static inline int dlclose(void *h) { (void)h; return 0; }
static inline char *dlerror(void) { return (char *)"dlfcn.h of the tests: not found"; }
