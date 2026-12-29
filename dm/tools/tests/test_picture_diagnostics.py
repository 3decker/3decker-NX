"""3DECKER-NX: the log's lines for a picture fault, in both Switch 1 engines: which copies between images a Vulkan game makes and where each stands (Super Mario Galaxy's missing
text), and which shader or program the phone's OpenGL ES refuses in a game that uses NVN too (NARUTO X BORUTO CONNECTIONS' interface). The C is built for this computer."""
import re
import shutil
import tempfile
import unittest
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
import hostcc

ROOT = Path(__file__).resolve().parents[3]
TESTS = ROOT / 'dm/host/tests'
ENGINES = [ROOT / 'dm/gfx/vk_android', ROOT / 'dm/gfx/vk_android_mali']


@unittest.skipUnless(shutil.which('cc'), 'no C compiler')
class Lines(unittest.TestCase):
    def build(self, name, *flags):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as t:
            exe = Path(t) / 't.exe'
            r = hostcc.run(['cc', '-O1', '-Wall', '-Werror', '-Wno-unused-function', '-Wno-unused-variable', '-I', str(ROOT / 'dm/third_party/vulkan-headers/include'), *flags,
                            '-o', str(exe), str(TESTS / f'{name}.c')], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            r = hostcc.subprocess.run([str(exe)], capture_output=True, encoding='utf-8', timeout=60)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_copies_through_the_guests_wrappers(self):
        for e in ENGINES:
            with self.subTest(e.name): self.build('t_vk_guest_copies', f'-DGX_FIX="{(e / "vka_guest_fix.h").as_posix()}"', '-pthread')

    def test_refused_shaders(self): self.build('t_android_glcheck')


class Wired(unittest.TestCase):
    def test_both_engines(self):
        for f in ('vka_guest_fix.h', 'vka_guest_pass.h', 'vka_glcheck.h', 'vka_gl.c'):
            self.assertEqual(*((e / f).read_bytes() for e in ENGINES), f)
        for e in ENGINES:   # a secondary command buffer is told apart where the game allocates it
            self.assertIn('gx_cbs_made(ai->commandPool, ai->level == VK_COMMAND_BUFFER_LEVEL_SECONDARY, ', (e / 'vka_guest.c').read_text(encoding='utf-8'))

    def test_opengl_checked_only_beside_nvn(self):
        gl = (ENGINES[0] / 'vka_gl.c').read_text(encoding='utf-8')
        for f, made in (('glCompileShader', 0), ('glLinkProgram', 1)):   # vka_glwin.inc tells the refusals of the games that draw everything with OpenGL: never twice
            body = re.search(rf'^HOOK\({f}, .*', gl, re.M).group(0)
            self.assertIn(f'if (!gl_game()) vkgc_made(&g_check, {made}, ', body)
            self.assertNotIn('STATUS', body)   # nothing asked right after a compile or a link
        for f in ('glCompileShader', 'glLinkProgram', 'glUseProgram', 'glGetShaderiv', 'glGetProgramiv'):
            self.assertEqual(len(re.findall(rf'\b(?:HOOK|FWDV)\({f},', gl)), 1, f)


if __name__ == '__main__':
    unittest.main()
