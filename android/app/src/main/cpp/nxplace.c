// Save states: loads libnxhost.so at the same address in every launch, before System.loadLibrary("nxhost") (Native.load). A save state holds addresses of the host's own code and data
// (the game's import tables, its NVN function pointers): with the library where it was, they stand as they are (peanuts-docs/reference/savestates.md). Where the address is taken, or the
// system refuses, nothing is loaded here and the library goes wherever the system puts it: everything works but loading a state of an earlier launch, which is refused
#include <android/dlext.h>
#include <android/log.h>
#include <dlfcn.h>
#include <jni.h>
#include <sys/mman.h>
#include <stdint.h>
#define AT 0x3e00000000ull
#define ROOM (256ull << 20)
#ifndef MAP_FIXED_NOREPLACE
#define MAP_FIXED_NOREPLACE 0x100000
#endif
JNIEXPORT jint JNI_OnLoad(JavaVM *vm, void *r) {
    (void)vm; (void)r;
    void *p = mmap((void *)(uintptr_t)AT, ROOM, PROT_NONE, MAP_PRIVATE | MAP_ANONYMOUS | MAP_NORESERVE | MAP_FIXED_NOREPLACE, -1, 0);
    if (p == MAP_FAILED) { __android_log_print(ANDROID_LOG_WARN, "nxplace", "the host's fixed address is taken"); return JNI_VERSION_1_6; }
    if (p != (void *)(uintptr_t)AT) { munmap(p, ROOM); __android_log_print(ANDROID_LOG_WARN, "nxplace", "the host's fixed address is taken"); return JNI_VERSION_1_6; }
    android_dlextinfo x = {.flags = ANDROID_DLEXT_RESERVED_ADDRESS, .reserved_addr = p, .reserved_size = ROOM};
    if (!android_dlopen_ext("libnxhost.so", RTLD_NOW, &x)) { __android_log_print(ANDROID_LOG_WARN, "nxplace", "libnxhost.so at its fixed address: %s", dlerror()); munmap(p, ROOM); }
    return JNI_VERSION_1_6;
}
