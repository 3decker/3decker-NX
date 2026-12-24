// The input size of an NVN2 DLSS network for its output (hle_nvn.c nvnDlssNetworkBuilderGetOptimalSettings), with DM_DLSS_FACTOR. Pure, tested on the PC (dm/tools/tests/test_nvn_dlss.py)
#ifndef NVN_DLSS_H
#define NVN_DLSS_H
#include <stdlib.h>

// DM_DLSS_FACTOR=<f> or <f>,<most>: 1 to 4 each, a fraction allowed; the output is f times the input, and with a second, larger number the game may go down to 1/most of the
// output. f[0], f[1]: the two (f[1] = f[0] without a second one). 0: unset or not such a value, the game's method decides
static inline int nvn_dlss_factor_parse(const char *e, float f[2]) {
    if (!e || !*e) return 0;
    char *end; double a = strtod(e, &end), b = a;
    if (end == e || !(a >= 1 && a <= 4)) return 0;
    if (*end == ',') { const char *s = end + 1; b = strtod(s, &end); if (end == s || !(b >= a && b <= 4)) return 0; }
    if (*end) return 0;
    f[0] = (float)a; f[1] = (float)b;
    return 1;
}
// v / f rounded up (1080 / 3 = 360, 865 / 2 = 433), an error of the division under 1/64 of a pixel not counted
static inline int nvn_dlss_div(int v, float f) { double q = (double)v / f; int n = (int)q; return q - n > 1.0 / 64 ? n + 1 : n; }
#endif
