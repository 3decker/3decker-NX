"""Check Android full texture storage classes independently of the raw page class."""
import subprocess
import tempfile
import unittest
from pathlib import Path

DM = Path(__file__).resolve().parents[2]


class TextureStorage(unittest.TestCase):
    def test_device_mode_format_flags_and_reset(self):
        nvn = DM / 'gfx/nvn'
        source = (nvn / 'hle_nvn.c').read_text()

        def section(start, stop):
            pos = source.index(start)
            return source[pos:source.index(stop, pos)]

        code = r"""
#include <assert.h>
#include "nvn_obj.h"
#define NVN(name,ret,...) static ret name(__VA_ARGS__)
#define CTX(t) ((const tex_t *)(t))
static int ounce;
static int dm_sdk_ounce(void) { return ounce; }
"""
        code += section('#define TB(b)', 'NVN(nvnTextureBuilderGetDevice,')
        code += section('static NVNstorageClass texture_storage_class(', '\n#endif') + '\n'
        code += section('NVN(nvnTextureBuilderGetStorageClass,', 'NVN(nvnTextureGetSwizzle,')
        code += section('NVN(nvnTextureGetStorageClass,', 'NVN(nvnTextureBuilderGetSwizzle,')
        code += r"""
int main(void) {
    NVNdevice d = {0};
    NVNtextureBuilder b = {0};
    tex_t t = {0};
    const struct { NVNformat fmt; int normal, compressed, extended, ext_compressed; } cases[] = {
        {NVN_FORMAT_NONE,              0x100, 0x100, 0x300, 0x300},
        {NVN_FORMAT_RGBA8,             0x100, 0x108, 0x306, 0x308},
        {NVN_FORMAT_DEPTH32F,          0x100, 0x109, 0x306, 0x309},
        {NVN_FORMAT_STENCIL8,          0x102, 0x10a, 0x302, 0x30a},
        {NVN_FORMAT_DEPTH16,           0x101, 0x10b, 0x301, 0x30b},
        {NVN_FORMAT_DEPTH24_STENCIL8,  0x103, 0x10c, 0x303, 0x30c},
        {NVN_FORMAT_DEPTH32F_STENCIL8, 0x104, 0x10d, 0x304, 0x30d},
        {NVN_FORMAT_RGB_DXT1,          0x100, 0x100, 0x306, 0x306},
        {NVN_FORMAT_RGBA_ASTC_4x4,     0x100, 0x100, 0x306, 0x306},
    };
    for (int mode = 0; mode < 3; mode++) {
        ounce = mode != 0;
        int extended = mode == 1;
        ((dev_t_ *)&d)->flags = extended ? 0x10000 : 0x20000;
        nvnTextureBuilderSetDevice(&b, &d);
        for (size_t i = 0; i < sizeof cases / sizeof cases[0]; i++) {
            nvnTextureBuilderSetDefaults(&b);
            TB(&b)->d.format = cases[i].fmt;
            assert(nvnTextureBuilderGetStorageClass(&b) ==
                   (!ounce ? 0 : extended ? cases[i].extended : cases[i].normal));
            TB(&b)->d.flags = NVN_TEXTURE_FLAGS_COMPRESSIBLE;
            int want = !ounce ? 0 : extended ? cases[i].ext_compressed : cases[i].compressed;
            assert(nvnTextureBuilderGetStorageClass(&b) == want);
            t.storage_extended = TB(&b)->storage_extended;
            t.d = TB(&b)->d;
            TB(&b)->d.target = NVN_TEXTURE_TARGET_BUFFER;
            assert(nvnTextureBuilderGetStorageClass(&b) == (ounce ? 0x100 : 0));
            assert(nvnTextureGetStorageClass((const NVNtexture *)&t) == want);
            t.d.flags |= NVN_TEXTURE_FLAGS_LINEAR_RENDER_TARGET;
            assert(nvnTextureGetStorageClass((const NVNtexture *)&t) == (ounce ? 0x100 : 0));
        }
    }
}
"""
        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp) / 'storage'
            subprocess.run(['cc', '-std=gnu11', '-D__ANDROID__', '-I', nvn, '-I', nvn/'include',
                            '-I', DM/'third_party/vulkan-headers/include', '-x', 'c', '-', '-o', exe],
                           input=code, text=True, check=True)
            subprocess.run([exe], check=True)


if __name__ == '__main__':
    unittest.main()
