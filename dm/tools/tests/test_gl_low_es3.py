"""DM_GL_LOW_ES3: what t_android_glattr checks (a desktop context below 3 becomes OpenGL ES 3) can be turned off, in both engines."""  # 3DECKER-NX
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest

GFX = Path(__file__).resolve().parents[2] / 'gfx'
HARNESS = r'''
#include <assert.h>
#include <stdint.h>
#include <string.h>
#include "vka_glattr.h"
static int g_on = -1, g_desktop_api = 1;
static int VKA_ENV(const char *k, int d) { assert(!strcmp(k, "DM_GL_LOW_ES3")); return g_on < 0 ? d : g_on; }
typedef int32_t EGLint;
SWITCH
static int asked(const EGLint *attr, EGLint *a) { return CALL }
int main(void) {
    const EGLint gl21[] = {VKG_CONTEXT_MAJOR_VERSION, 2, VKG_CONTEXT_MINOR_VERSION, 1, VKG_NONE}; EGLint a[64];
    assert(asked(NULL, a) == 1 && a[1] == 3 && asked(gl21, a) == 2 && a[1] == 3 && a[3] == 0);   // as it comes
    g_on = 0; assert(asked(NULL, a) == 0 && asked(gl21, a) == 2 && a[1] == 2 && a[3] == 1);      // the game's own request
    return 0;
}
'''


class LowEs3(unittest.TestCase):
    @unittest.skipUnless(shutil.which('cc'), 'C compiler required')
    def test_both_engines(self):
        for engine in ('vk_android', 'vk_android_mali'):
            with self.subTest(engine=engine), tempfile.TemporaryDirectory() as tmp:
                src = (GFX / engine / 'vka_gl.c').read_text(encoding='utf-8')
                switch = re.search(r'^static int gl_low_es3\(void\).*$', src, re.M)[0]
                call = re.search(r'vkg_context_attrs\(attr, a, 64, .*?\);', src)[0]
                c = Path(tmp) / 't.c'; c.write_text(HARNESS.replace('SWITCH', switch).replace('CALL', call), encoding='utf-8')
                subprocess.run(['cc', '-Wall', '-Wno-unused-function', '-I', str(GFX / engine), str(c), '-o', str(c.with_suffix(''))], check=True)
                subprocess.run([str(c.with_suffix(''))], check=True)
        self.assertIn('(maj >= 4 || gl_low_es3()) && vkg_desktop_text(', (GFX / 'vk_android/vka_glwin.inc').read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
