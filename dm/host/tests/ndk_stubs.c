// Link-only stand-ins for the Android (NDK) cross build of t_hid, run on a phone over adb (peanuts-docs/development/android/ROUTES.md): t_hid never calls the first and last; the sort is a plain stable insertion sort
#include <stdlib.h>
#include <stddef.h>
void dm_bigstack_enter(void) { abort(); }
#include <string.h>
int plat_sort_stable(void *b, size_t n, size_t s, int (*c)(const void *, const void *)) {   // insertion sort: stable
    char *a = b, *t = malloc(s); if (!t) return -1;
    for (size_t i = 1; i < n; i++) { size_t j = i; memcpy(t, a + i * s, s); while (j > 0 && c(a + (j - 1) * s, t) > 0) { memcpy(a + j * s, a + (j - 1) * s, s); j--; } memcpy(a + j * s, t, s); }
    free(t); return 0;
}
int touch_history(void *s, int N, int n, void (*r)(void *, int)) { (void)s; (void)N; (void)n; (void)r; abort(); }
