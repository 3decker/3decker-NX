"""The older consoles' three extra filters (android/gbalib/patches/libretrodroid-looks.patch): both LibretroDroid builds apply the patch, its numbers and names agree
from the app to the shader, each is one pass with one texture sample, and its GLSL keeps to what OpenGL ES 2 takes. NX_LRD_SRC (a pinned checkout with the earlier
patches applied) makes it a dry run of git apply too. How they look was checked by drawing them in a browser's WebGL, not here."""
import os
import re
import subprocess
import unittest
from pathlib import Path

ANDROID = Path(__file__).resolve().parents[3] / 'android'
PATCH = ANDROID / 'gbalib/patches/libretrodroid-looks.patch'
LOOKS = {'Grille': 'SHADER_GRILLE', 'Slot': 'SHADER_SLOT', 'ColorLCD': 'SHADER_COLOR_LCD'}
SHADERS = {'SHADER_GRILLE': 'grilleShaderFragment', 'SHADER_SLOT': 'slotShaderFragment', 'SHADER_COLOR_LCD': 'colorLcdShaderFragment'}


def read(p):
    return p.read_bytes().decode('utf-8').replace('\r\n', '\n')


def added():
    return '\n'.join(l[1:] for l in read(PATCH).split('\n') if l.startswith('+') and not l.startswith('+++'))


def shader(name):
    block = re.search(r'ShaderManager::%s =\n(.*?);\n\n' % name, added() + '\n\n', re.S).group(1)
    return '\n'.join(re.findall(r'^\s*"(.*)\\n"$', block, re.M))


class Looks(unittest.TestCase):
    def test_both_builds_apply_it(self):
        for script in ('gbalib/build_gba.ps1', 'n64lib/build_n64.ps1'):
            s = read(ANDROID / script)
            self.assertIn('libretrodroid-looks.patch', s, script)
            self.assertIn('(Get-FileHash $looks -Algorithm SHA256).Hash', s, script)   # an older checkout is patched again
            self.assertLess(s.index('apply --whitespace=nowarn $vfs'), s.index('apply --whitespace=nowarn $looks'), script)

    def test_numbers_and_names_agree(self):
        a, view = added(), read(ANDROID / 'app/src/gba/java/dev/nxnative/android/RetroView.java')
        for kotlin, native in LOOKS.items():
            self.assertIn(f'object {kotlin} : ShaderConfig', a)
            self.assertIn(f'is ShaderConfig.{kotlin} -> GLRetroShader(LibretroDroid.{native})', a)
            self.assertIn(f'ShaderConfig.{kotlin}.INSTANCE', view)
            java = re.search(r'int %s = (\d+);' % native, a).group(1)
            self.assertEqual(java, re.search(r'^ +%s = (\d+),' % native, a, re.M).group(1))
            self.assertRegex(a, r'case Type::%s: \{\n +return \{ \{ \{ maskShaderVertex, %s, true, 1\.0 \} \}, true \};' % (native, SHADERS[native]))

    def test_one_cheap_pass(self):
        vertex = shader('maskShaderVertex')
        for name in SHADERS.values():
            s = shader(name)
            self.assertEqual(s.count('texture2D('), 1, name)
            self.assertNotRegex(s, r'\b(for|while|pow|sin|cos|gl_FragCoord|texture2DLod)\b', name)
            self.assertEqual(s.count('{'), s.count('}'), name)
            for varying in re.findall(r'varying (.*);', s):
                self.assertIn(f'varying {varying};', vertex, name)   # same name and precision on both sides
        self.assertIn('glGetUniformLocation(shader.gProgram, "screenSize")', added())

    def test_a_refused_look_is_drawn_as_normal(self):
        """A driver that refuses a look's shader (any look's, the older ones too) gets the default one; it closed the game before. Checked with LibretroDroid's
        own video.cpp on a PC's OpenGL ES, each look's shader broken on purpose: not compiling and not linking"""
        a = added()
        update = a[a.index('auto programs = createPrograms(shaders);'):]
        self.assertRegex(update, r'if \(programs\.empty\(\)\) \{\n +LOGE\(.*\n +shaders = ShaderManager::getShader\(\{ ShaderManager::Type::SHADER_DEFAULT \}\);\n +programs = createPrograms\(shaders\);')
        self.assertRegex(a, r'if \(!program\) \{\n +for \(GLuint made : programs\) glDeleteProgram\(made\);\n +return \{\};')
        self.assertIn('-        shader.gProgram = createProgram(', read(PATCH))

    def test_off_by_default(self):
        self.assertIn('return new RetroLook(ORIGINAL, PLAIN, 0, 0);', read(ANDROID / 'app/src/main/java/dev/nxnative/android/RetroLook.java'))


class Pinned(unittest.TestCase):
    def test_applies(self):
        src = os.environ.get('NX_LRD_SRC')
        if not src:
            self.skipTest('NX_LRD_SRC not set')
        r = subprocess.run(['git', '-C', src, 'apply', '--check', str(PATCH)], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)


if __name__ == '__main__':
    unittest.main()
