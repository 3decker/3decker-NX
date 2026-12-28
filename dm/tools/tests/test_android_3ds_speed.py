"""The 3DS emulator's Speed page (android/3dslib's patch): every switch reaches the core, the settings and the screen in the three languages, the ones being tried start
off, nothing reads Android's properties or a system folder, and save states keep their format. The choice of values (gammaos_tweak.cpp, taken out of the patch) is compiled
and run here when a C++ compiler is found."""
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

LIB = Path(__file__).resolve().parents[3] / 'android/3dslib'
SWITCHES = ('speed_tweaks', 'speed_tweaks_extra', 'speed_skip_draws', 'speed_gpu_thread', 'speed_fast_memory')
SETTINGS = 'src/android/app/src/main/java/org/citra/citra_emu/features/settings/'


def files():
    """The patch's files: name -> (its added lines, its removed lines)"""
    out, name = {}, None
    for line in next(LIB.glob('azahar-*-3decker.patch')).read_bytes().decode('utf-8', 'replace').split('\n'):
        if line.startswith('diff --git '):
            name = line.rstrip('\r').split(' b/')[-1]
            out[name] = ([], [])
        elif name and line.startswith('+') and not line.startswith('+++ '):
            out[name][0].append(line[1:].rstrip('\r'))
        elif name and line.startswith('-') and not line.startswith('--- '):
            out[name][1].append(line[1:].rstrip('\r'))
    return {k: ('\n'.join(a), '\n'.join(b)) for k, (a, b) in out.items()}


FILES = files()


def added(name):
    return FILES[name][0]


class Switches(unittest.TestCase):
    def test_each_one_everywhere(self):
        for k in SWITCHES:
            with self.subTest(k):
                self.assertIn(f'"{k}"', added('CMakeModules/GenerateSettingKeys.cmake'))
                self.assertIn(f'values.{k})', added('src/android/app/src/main/jni/config.cpp'))
                self.assertIn(f'DECLARE_KEY({k})', added('src/android/app/src/main/jni/default_ini.h'))
                self.assertIn(f'fun {k}()', added(SETTINGS + 'SettingKeys.kt'))
                self.assertIn(f'values.{k}.SetGlobal(true);', added('src/common/settings.cpp'))
                self.assertIn(f'BooleanSetting.{k.upper()},', added(SETTINGS + 'ui/SettingsFragmentPresenter.kt'))

    def test_only_the_drawing_one_starts_on(self):
        for k in SWITCHES:
            want = 'true' if k == 'speed_tweaks' else 'false'
            self.assertIn(f'{k}{{{want}, Keys::{k}}}', added('src/common/settings.h'))
            self.assertIn(f'{k.upper()}(SettingKeys.{k}(), CitraSettings.SECTION_RENDERER, {want})', added(SETTINGS + 'model/BooleanSetting.kt'))

    def test_the_page_has_the_two_hidden_ones(self):
        page = added(SETTINGS + 'ui/SettingsFragmentPresenter.kt')
        page = page[page.index('fun addSpeedSettings('):]
        for k in ('ASYNC_SHADERS', 'DISABLE_RIGHT_EYE_RENDER'):
            self.assertIn(f'BooleanSetting.{k},', page)

    def test_three_languages(self):
        used = set(re.findall(r'R\.string\.(tdx_speed\w*)', added(SETTINGS + 'ui/SettingsFragmentPresenter.kt')))
        self.assertGreaterEqual(len(used), 13)
        for d in ('values', 'values-es', 'values-b+es+419', 'values-b+pt+BR'):
            text = added(f'src/android/app/src/main/res/{d}/strings.xml')
            for k in used:
                self.assertIn(f'<string name="{k}">', text, (d, k))


class Safety(unittest.TestCase):
    def test_no_android_properties(self):
        for name, (a, _) in FILES.items():
            for line in a.split('\n'):
                self.assertFalse('system_properties.h' in line or re.search(r'(?<!As )__system_property_get\(', line), (name, line))

    def test_the_game_keeps_its_pacing(self):
        self.assertNotIn('simulate_3ds_gpu_timings{true', added('src/common/settings.h'))

    def test_a_state_is_written_before_the_player_is_told(self):
        a = added('src/core/savestate.cpp')
        self.assertNotIn('gamma_save_writer = std::thread', a)
        self.assertIn('throw std::runtime_error("Could not write to file " + path);', a)

    def test_what_a_state_holds_is_the_same(self):
        for name, (a, b) in FILES.items():
            # file_sys: the encrypted games' part, in every version since 1.3.7
            if name.startswith('src/') and name.endswith(('.cpp', '.h')) and '/file_sys/' not in name:
                both = [set(re.findall(r'^\s*(ar\s*(?:&|<<|>>)[^;]*;)', t, re.M)) for t in (a, b)]
                self.assertEqual(both[0], both[1], name)


MAIN = r'''
#include <cstdio>
#include <cstring>
#include <initializer_list>
#include "common/gammaos_tweak.h"
#include "common/settings.h"
namespace Settings { Values values; }
using namespace Common::GammaOS;
static int bad = 0;
static void is(const char* key, const Choice& c, const char* want) {
    if (std::strcmp(ValueFor(key, c), want)) { std::printf("%s: %s, not %s\n", key, ValueFor(key, c), want); bad++; }
}
static int live() { return PerGame([] { char v[ValueMax] = {}; PropertyGet("sys.gammaos.azahar_nano.async_gpu", v); return v[0] - '0'; }); }
int main() {
    const Choice off{};
    for (const char* k : {"fastmem", "async_gpu", "hybrid", "bind_memo", "dead_work", "vtx_cache", "jit_far_code", "mali_eds"}) is(k, off, "0");
    is("tick_wait", off, "1");
    Choice on{}; on.drawing = true;
    is("bind_memo", on, ""); is("tick_wait", on, ""); is("jit_far_code", on, "0"); is("fastmem", on, "0");
    Choice extra{}; extra.extra = true;
    is("jit_far_code", extra, "1"); is("jit_superblock", extra, ""); is("bind_memo", extra, "0");
    is("nolight_test", Choice{true, true, true, true, true}, "");
    ApplySettings();
    if (live() != 0 || !Settings::values.gammaos_fold_clears || Settings::values.gammaos_hybrid_shaders) { std::puts("defaults"); bad++; }
    Settings::values.speed_gpu_thread.v = true;
    if (live() != 0) { std::puts("changed inside a game"); bad++; }
    ApplySettings();
    if (live() != 3) { std::puts("the next game did not see it"); bad++; }
    Settings::values.speed_tweaks.v = false;
    ApplySettings();
    if (Settings::values.gammaos_vertex_depth || Settings::values.gammaos_hw_scissor) { std::puts("drawing off"); bad++; }
    return bad;
}
'''
STUB = '''#pragma once
namespace Settings { struct B { bool v; bool GetValue() const { return v; } };
struct Values { B speed_tweaks{true}, speed_tweaks_extra{false}, speed_skip_draws{false}, speed_gpu_thread{false}, speed_fast_memory{false};
bool gammaos_vertex_depth = false, gammaos_renderpass_clears = false, gammaos_fold_clears = false, gammaos_hw_scissor = false, gammaos_preload_wait = false,
gammaos_hybrid_shaders = false, gammaos_hybrid_uber = false, gammaos_jit_warmup = false; };
extern Values values; }
'''
CXX = next((c for c in map(shutil.which, ('clang++', 'g++')) if c), None)


@unittest.skipUnless(CXX, 'no C++ compiler')
class Choices(unittest.TestCase):
    def test_values(self):
        with tempfile.TemporaryDirectory() as d:
            c = Path(d) / 'common'
            (c / 'logging').mkdir(parents=True)
            (c / 'logging/log.h').write_text('#pragma once\n#define LOG_INFO(...)\n')
            (c / 'settings.h').write_text(STUB)
            for n in ('gammaos_tweak.h', 'gammaos_tweak.cpp'):
                (c / n).write_text(added(f'src/common/{n}'), encoding='utf-8')
            (Path(d) / 'main.cpp').write_text(MAIN)
            exe = Path(d) / 't.exe'
            b = subprocess.run([CXX, '-std=c++20', '-static', '-I', d, str(Path(d) / 'main.cpp'), str(c / 'gammaos_tweak.cpp'), '-o', str(exe)], capture_output=True, text=True, timeout=180)
            self.assertEqual(b.returncode, 0, b.stderr[-3000:])
            r = subprocess.run([str(exe)], capture_output=True, text=True, timeout=30)
            self.assertEqual(r.returncode, 0, r.stdout)


if __name__ == '__main__':
    unittest.main()
