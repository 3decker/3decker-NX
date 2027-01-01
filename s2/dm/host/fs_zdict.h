// SPDX-License-Identifier: GPL-3.0-or-later
// The dictionary a game's zstd files name, in the archive it keeps them in (Pack/ZsDic.pack.zs, unpacked: a SARC of dictionaries): the one whose own number is id, or NULL. After Alpine
// 2.0.1021's hle_fs.c (android/NOTICE.md), with every offset checked. Free of the host for its unit test (tests/t_android_ootmap.c)
#ifndef FS_ZDICT_H
#define FS_ZDICT_H
#include <stddef.h>
#include <stdint.h>
#include <string.h>
static inline const uint8_t *fs_zdict(const uint8_t *d, size_t sz, uint32_t id, size_t *n) {
    static const uint8_t magic[4] = {0x37, 0xa4, 0x30, 0xec};
    #define W2(at) ((uint32_t)d[at] | (uint32_t)d[(at) + 1] << 8)
    #define W4(at) (W2(at) | W2((at) + 2) << 16)
    if (sz < 0x20 || memcmp(d, "SARC", 4) || !id) return NULL;
    size_t at = W2(4), data = W4(0xc); if (at + 12 > sz || data > sz || memcmp(d + at, "SFAT", 4)) return NULL;
    size_t cnt = W2(at + 6); if (at + 12 + 16 * cnt > sz) return NULL;
    for (size_t i = 0; i < cnt; i++) {
        size_t e = at + 12 + 16 * i, s = W4(e + 8), z = W4(e + 12); if (z < s || z - s < 8 || z > sz - data) continue;
        if (memcmp(d + data + s, magic, 4) || W4(data + s + 4) != id) continue;
        *n = z - s; return d + data + s;
    }
    return NULL;
    #undef W4
    #undef W2
}
#endif
