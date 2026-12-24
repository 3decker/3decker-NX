/* 3DECKER-NX: liblzo1x, an LZO1X stream decoder in C, written for this app from the stream's layout as dm/gfx/tools/hvp.py reads it (no code of the LZO library).
 * dm/gfx/tools/lzo1x.py loads it through ctypes (DM_LZO_LIB, or liblzo1x.so on Android, where the APK's lib/ has it) and keeps the Python version for machines
 * without it. Assassin's Creed: The Rebel Collection keeps 18 GB of game data in LZO1X blocks, and every block is decoded to find the shaders.
 *
 * lzo1x_unpack decodes src[0..n) into dst[0..cap): the decoded length when the stream ends on its end marker, uses all of src and writes nothing outside dst;
 * else a negative value: -1 the stream ends early, -2 the output does not fit, -3 a match reaches before the output, -4 bytes are left after the end marker. */
#include <stddef.h>
#include <stdint.h>
#include <string.h>

#define NEED(k) do { if ((size_t)(k) > n - ip) return -1; } while (0)

static long run(const uint8_t *src, size_t n, size_t *ip, size_t base, size_t *len)   /* a length past its field: each 0 byte adds 255, then the last byte */
{
    size_t l = base;
    for (;;) {
        if (*ip >= n) return -1;
        uint8_t c = src[(*ip)++];
        if (c) { *len = l + c; return 0; }
        l += 255;   /* at most 255 * n: no overflow for a stream that fits in memory */
    }
}

__attribute__((visibility("default")))
long lzo1x_unpack(const uint8_t *src, size_t n, uint8_t *dst, size_t cap)
{
    size_t ip = 0, op = 0, len, dist;
    unsigned t, state = 0, next;
#define LIT(k) do { size_t k_ = (k); NEED(k_); if (k_ > cap - op) return -2; if (k_) memcpy(dst + op, src + ip, k_); ip += k_; op += k_; } while (0)
    NEED(1); t = src[ip++];
    if (t > 17) {   /* the stream opens with a literal run */
        LIT(t - 17); state = t - 17 >= 4 ? 4 : t - 17;
        NEED(1); t = src[ip++];
    }
    for (;;) {
        if (t >= 64) {
            NEED(1); dist = ((t >> 2) & 7) + ((size_t)src[ip++] << 3) + 1; len = (t >> 5) + 1; next = t & 3;
        } else if (t >= 32) {
            if ((len = t & 31) == 0 && run(src, n, &ip, 31, &len)) return -1;
            len += 2; NEED(2); unsigned v = src[ip] | (unsigned)src[ip + 1] << 8; ip += 2;
            dist = (v >> 2) + 1; next = v & 3;
        } else if (t >= 16) {
            if ((len = t & 7) == 0 && run(src, n, &ip, 7, &len)) return -1;
            len += 2; NEED(2); unsigned v = src[ip] | (unsigned)src[ip + 1] << 8; ip += 2;
            dist = ((size_t)(t & 8) << 11) + (v >> 2);
            if (dist == 0) return ip == n ? (long)op : -4;   /* the end marker */
            dist += 0x4000; next = v & 3;
        } else if (state == 0) {
            if ((len = t) == 0 && run(src, n, &ip, 15, &len)) return -1;
            LIT(len + 3); state = 4;
            NEED(1); t = src[ip++];
            continue;
        } else {
            NEED(1); dist = (t >> 2) + ((size_t)src[ip++] << 2) + (state < 4 ? 1 : 0x801); len = state < 4 ? 2 : 3; next = t & 3;
        }
        if (dist > op) return -3;
        if (len > cap - op) return -2;
        if (dist >= len) memcpy(dst + op, dst + op - dist, len);
        else for (size_t k = 0; k < len; k++) dst[op + k] = dst[op + k - dist];   /* the match overlaps what it writes */
        op += len;
        LIT(next); state = next;
        NEED(1); t = src[ip++];
    }
}
