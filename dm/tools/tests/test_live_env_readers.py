"""Live control's "env KEY=VALUE" lines and their readers, in the three engines (vka_ctl.c, vka_ctlenv.h; Switch 1's Adreno and Mali folders, Switch 2's).
A line sets the switch only in the replay's override table: the process environment is never changed while the game runs (bionic's setenv frees the environ array other
threads walk in getenv). So a switch the launcher or a control line sets live must be read through the table (VKA_ENV, VKA_ENV_STR, vka_env_str, live_env.h), never with
getenv, except by a reader that runs once at start. dm/host/tests/t_android_ctlenv.c tests the table itself.
3DECKER-NX: after Peanuts Native #3572 (igawa6, GPL-3.0)"""
import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

import hostcc

ROOT = Path(__file__).resolve().parents[3]
ENGINES = {'dm/gfx/vk_android': 'dm', 'dm/gfx/vk_android_mali': 'dm', 's2/dm/gfx/vk_android': 's2/dm'}   # the engine's folder: its host's
# getenv readers of a live switch that run once, at start (the switch is not live there, and never was)
START_ONLY = {
    ('dm/host/android/ol2_wide.c', 'DM_VK_PICTURE_ASPECT'),
    ('dm/host/android/unravel_wide.c', 'DM_VK_PICTURE_ASPECT'),
    ('dm/host/android/ysx_wide.c', 'DM_VK_PICTURE_ASPECT'),
    ('dm/host/android/wide_shape.h', 'DM_VK_PICTURE_ASPECT'),
    ('dm/host/loader.c', 'DM_VK_PICTURE_ASPECT'),
    ('dm/host/probe.c', 'DM_DRS'),
    ('dm/gfx/vk_android/vka_framegen.c', 'DM_LSFG'),
    ('dm/gfx/vk_android/vka_framegen.c', 'DM_LSFG_MULT'),
    ('dm/gfx/vk_android/vka_framegen.c', 'DM_LSFG_TARGET'),
    ('dm/gfx/vk_android/vka_framegen.c', 'DM_LSFG_FLOW'),
    ('dm/gfx/vk_android_mali/vka_framegen.c', 'DM_LSFG'),
    ('dm/gfx/vk_android_mali/vka_framegen.c', 'DM_LSFG_MULT'),
    ('dm/gfx/vk_android_mali/vka_framegen.c', 'DM_LSFG_TARGET'),
    ('dm/gfx/vk_android_mali/vka_framegen.c', 'DM_LSFG_FLOW'),
    ('s2/dm/gfx/vk_android/vka_framegen.c', 'DM_LSFG'),
    ('s2/dm/gfx/vk_android/vka_framegen.c', 'DM_LSFG_MULT'),
    ('s2/dm/gfx/vk_android/vka_framegen.c', 'DM_LSFG_TARGET'),
    ('s2/dm/gfx/vk_android/vka_framegen.c', 'DM_LSFG_FLOW'),
    ('dm/gfx/vk_android/vka_resscale.inc', 'DM_RES_SCALE'),
    ('dm/gfx/vk_android_mali/vka_resscale.inc', 'DM_RES_SCALE'),
    ('s2/dm/gfx/vk_android/vka_framegen.c', 'DM_LSFG_QUALITY'),
    ('s2/dm/gfx/vk_android/vka_mem.c', 'DM_VK_RAM_SAVER'),
    ('s2/dm/host/hle_svc.c', 'DM_VK_RAM_SAVER'),
    ('s2/dm/gfx/vk_android/vka_pso.c', 'DM_VK_PSO_SLOTS'),
    ('s2/dm/host/android/pkp_aspect.c', 'DM_VK_PICTURE_ASPECT'),
    ('s2/dm/host/android/wide_shape.h', 'DM_VK_PICTURE_ASPECT'),
    ('s2/dm/host/hle_movie.c', 'DM_VK_PICTURE_ASPECT'),
    ('s2/dm/host/loader.c', 'DM_VK_PICTURE_ASPECT'),
    ('s2/dm/host/dm.h', 'DM_LOG'),
    ('s2/dm/host/hle_codec_video.c', 'DM_CODEC_PICTURE_TRACE'),
}


def code(text):
    """The text without // comments (enough for these files: no // inside the strings looked at)"""
    return '\n'.join(line.split('//', 1)[0] for line in text.splitlines())


def functions(text):
    """(name, body) of each top-level function definition"""
    for m in re.finditer(r'(?m)^[A-Za-z_][^;\n{}]*?\b([A-Za-z_]\w*)\s*\([^;{}]*\)\s*(?:__attribute__\s*\(\([^;{}]*\)\)\s*)?\{', text):
        depth, i = 0, m.end() - 1
        while i < len(text):
            if text[i] == '{': depth += 1
            elif text[i] == '}':
                depth -= 1
                if not depth: break
            i += 1
        yield m.group(1), text[m.end():i]


def table(src, name):
    body = src[src.index(name + '[] = {'):]
    return set(re.findall(r'"([A-Z0-9_]+)"', body[:body.index('NULL}')]))


def live(vk):
    if (ROOT / vk / 'vka_switches.h').is_file():
        return set(re.findall(r'X\((\w+),\s*[^\n]*?, live, ', (ROOT / vk / 'vka_switches.h').read_text(encoding='utf-8')))
    return table((ROOT / vk / 'vka_ctl.c').read_text(encoding='utf-8'), 'g_live')


# What the launcher sends while a game runs (Native.ctlEnv and the in-game settings): live in every engine that reads it
APP = {'DM_VK_GUEST_VIEW_W', 'DM_VK_GUEST_VIEW_H', 'DM_VK_ZOOM', 'DM_VK_STRETCH', 'DM_VK_FINISH', 'DM_RES_SCALE', 'DM_VK_GPU_FLOOR', 'DM_LSFG_AUTO_BELOW'}

HARNESS = r'''
#include "vka_ctlenv.h"
#include <stdatomic.h>
#include <assert.h>
#define LOG(...) ((void)0)
#define VLOG(...) ((void)0)
#define VRED(...) ((void)0)
static vka_ctlenv_tab g_env = VKA_CTLENV_INIT; static _Atomic unsigned vka_env_gen = 1;
static unsigned long long vka_frame(void) { return 0; }
static int str_get(const char *key, char *out, size_t n) { return vka_ctlenv_get(&g_env, key, out, n); }
static const char *const g_restart[] = {NULL}, *const g_live[] = {NULL};
static int in(const char *const *t, const char *k) { for (; *t; t++) if (!strcmp(*t, k)) return 1; return 0; }
static int sw_find(const char *k) { (void)k; return -1; }
static const char *sw_kind(int s) { (void)s; return ""; }
static int calls, set[4], quality = -1;
void nxhost_framegen_set(int on, int m, int t, int f) { calls++; set[0] = on; set[1] = m; set[2] = t; set[3] = f; }
void nxhost_framegen_quality(int q) { quality = q; }
@CODE@
static void line(const char *k, const char *v) { assert(vka_ctlenv_queue(&g_env, k, v) == 1); }
#define IS(a, b, c, d) (set[0] == (a) && set[1] == (b) && set[2] == (c) && set[3] == (d))
int main(void) {   // DM_LSFG=1, DM_LSFG_MULT=3, DM_LSFG_FLOW=50 at the start
    (void)in; (void)g_restart; (void)g_live; (void)sw_find; (void)sw_kind;
    line("DM_LSFG_AUTO_BELOW", "50"); apply(); assert(calls == 0);           // AutoTune's line is none of the panel's settings
    line("DM_LSFG_MULT", "4"); apply(); assert(calls == 1 && IS(1, 4, 0, 50));   // the start's for the others
    nxhost_framegen_request(1, 2, 90, 100); assert(calls == 2 && IS(1, 2, 90, 100));   // the player, in the panel
    line("DM_LSFG_AUTO_BELOW", "0"); line("DM_VK_ZOOM", "1.1"); apply(); assert(calls == 2);
    line("DM_LSFG_TARGET", "60"); apply(); assert(calls == 3 && IS(1, 2, 60, 100));   // the panel's for the others, not the start's
    line("DM_LSFG_FLOW", ""); line("DM_LSFG", "0"); apply(); assert(calls == 4 && IS(0, 2, 60, 75));
    assert(vka_env_gen == 6); (void)quality;
    puts("ok"); return 0;
}
'''


class LiveEnvReaders(unittest.TestCase):
    def test_the_three_engines_have_one_table(self):
        self.assertEqual(len({(ROOT / vk / 'vka_ctlenv.h').read_bytes() for vk in ENGINES}), 1, 'vka_ctlenv.h differs between the engines')
        self.assertEqual((ROOT / 'dm/host/live_env.h').read_bytes(), (ROOT / 's2/dm/host/live_env.h').read_bytes())

    def test_apply_never_changes_the_environment(self):
        for vk in ENGINES:
            for f in ('vka_ctl.c', 'vka_ctlenv.h'):
                with self.subTest(file=f'{vk}/{f}'):
                    self.assertIsNone(re.search(r'\b(setenv|unsetenv|putenv)\s*\(', code((ROOT / vk / f).read_text(encoding='utf-8'))))

    def sources(self, vk):
        host = ENGINES[vk]
        for p in sorted((ROOT / host).rglob('*')):
            rel = p.relative_to(ROOT).as_posix()
            if p.suffix not in ('.c', '.h', '.inc', '.cpp') or '/test' in rel or 'third_party' in rel or 'gfx/vk_android' in rel and not rel.startswith(vk + '/'): continue
            yield rel, code(p.read_text(encoding='utf-8', errors='replace'))

    def test_live_switches_are_not_read_with_getenv(self):
        for vk in ENGINES:
            names, found = live(vk) | APP, set()
            self.assertGreater(len(names), 60, vk)
            for rel, text in self.sources(vk):
                for m in re.finditer(r'\bgetenv\(\s*"([A-Z0-9_]+)"', text):
                    if m.group(1) in names: found.add((rel, m.group(1)))
            with self.subTest(engine=vk):
                self.assertEqual(sorted(found - START_ONLY), [], 'a live switch read with getenv: live control does not change the environment, read it with VKA_ENV / VKA_ENV_STR / dm_live_env')

    def test_no_getenv_where_the_generation_is_checked(self):
        # A function that looks at the live control's generation to read a switch again must read it from the table: with getenv it sees only the start's value
        found = set()
        for vk in ENGINES:
            for rel, text in self.sources(vk):
                if 'env_gen' not in text: continue
                for name, body in functions(text):
                    if re.search(r'\b(vka_|nx_)?env_gen\b', body) and re.search(r'\bgetenv\s*\(', body): found.add(f'{rel}: {name}')
        self.assertEqual(sorted(found - {'s2/dm/host/probe.c: drs_clamp'}), [])   # drs_clamp: DM_DRS_SLACK, a tuning number read once; DM_DRS itself comes from the table

    def test_a_line_changes_only_the_frame_generation_setting_it_names(self):
        for vk in ENGINES:
            src = (ROOT / vk / 'vka_ctl.c').read_text(encoding='utf-8')
            a = src.index('static struct { int init, on, mult, target, flow; } g_fg;'); b = src.index('\n}\n', src.index('static void apply(void) {')) + 3
            with self.subTest(engine=vk), tempfile.TemporaryDirectory() as d:
                c, exe = Path(d) / 't.c', Path(d) / 't.exe'
                c.write_text(HARNESS.replace('@CODE@', src[a:b]), encoding='utf-8')
                r = hostcc.run(['cc', '-std=gnu11', '-I', str(ROOT / vk), '-o', str(exe), str(c), '-pthread'], capture_output=True, text=True)
                self.assertEqual(r.returncode, 0, r.stderr)
                r = subprocess.run([str(exe)], capture_output=True, text=True, env={**os.environ, 'DM_LSFG': '1', 'DM_LSFG_MULT': '3', 'DM_LSFG_FLOW': '50'})
                self.assertEqual((r.returncode, r.stdout.strip()), (0, 'ok'), r.stderr)

    def test_the_panel_goes_through_live_control(self):
        for f in ('android/app/src/main/cpp/nxlaunch.c', 's2/android/app/src/main/cpp/nxlaunch.c'):
            launch = (ROOT / f).read_text(encoding='utf-8')
            jni = launch[launch.index('Native_frameGenSet('):]
            self.assertIn('nxhost_framegen_request', jni[:jni.index('\n}')], f)


if __name__ == '__main__':
    unittest.main()
