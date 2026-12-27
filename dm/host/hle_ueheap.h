// Save states: Unreal's heap at a fixed address (hle_ueheap.c), used by hle_uemalloc.c on Android
#ifndef HLE_UEHEAP_H
#define HLE_UEHEAP_H
#include <stddef.h>
#include <stdint.h>
int ueh_open(void); int ueh_owns(const void *p);
void *ueh_alloc(size_t n, uint32_t align); void *ueh_realloc(void *p, size_t n); void ueh_free(void *p); size_t ueh_size(const void *p), ueh_good(size_t n);
#endif
