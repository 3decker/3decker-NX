"""The profiles' options that are words of a game's code, written at the start (dm/host/game_opts.h): the table against the profiles that offer them, the rewriter's own places
in those games, and the C part (dm/host/tests/t_game_opts.c). On an arm64 computer, or with qemu-aarch64 and a compiler for it, the stubs run too."""
import re
import runpy
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import hostcc

DM = Path(__file__).resolve().parents[2]
S2 = DM.parent
I18N = S2.parent / 'android/app/src/main/assets/3decker-nx/i18n'
HEADER = (DM / 'host/game_opts.h').read_text(encoding='utf-8')
TEST = DM / 'host/tests/t_game_opts.c'


def macros():
    out = {}
    for name, args, body in re.findall(r'(?m)^#define (\w+)(\([^)]*\))? +((?:.*\\\n)*.*)$', HEADER):
        out[name] = ([a.strip() for a in args.strip('()').split(',')] if args else None, body.replace('\\\n', ' ').split('//')[0].strip())
    return out


def edits(body, m):
    """[(offset, the game's word, kind)] of a row's GO_E(...), its macros expanded"""
    for _ in range(4):
        for name, (args, text) in m.items():
            if name in ('GO_E', 'W', 'B', 'S', 'C') or args is None or name + '(' not in body: continue
            body = re.sub(rf'\b{name}\(([^()]*)\)', lambda x: re.sub(r'\b(' + '|'.join(args) + r')\b', lambda a: dict(zip(args, (v.strip() for v in x[1].split(','))))[a[1]], text), body)
    return [(int(off, 16), int(was, 16), k) for k, off, was in re.findall(r'\b([WBSC])\((0x[0-9a-f]+), (0x[0-9a-f]+),', body)]


def table():
    """[(option, build, module, edits)]"""
    m, out = macros(), []
    rows = HEADER[HEADER.index('static const go_row go_rows[] = {'):]; rows = rows[:rows.index('\n};')]
    for env, game, body in re.findall(r'(?m)^    \{"(DM_\w+)", (\w+), (.*)\},$', rows):
        build, module = re.findall(r'"([^"]+)"', m[game][1])
        out.append((env, build, module, edits(body, m)))
    return out


def profiles():
    """{title: [the cells of each row]} of the profiles that offer an option of the table"""
    envs = {r[0] for r in table()}; out = {}
    for p in sorted((DM / 'games').glob('*/game.tsv')):
        rows = [l.split('\t') for l in p.read_text(encoding='utf-8').splitlines() if l and not l.startswith('#')]
        if any(r[0] == 'option' and r[1] in envs for r in rows): out[p.parent.name] = rows
    return out


class Table(unittest.TestCase):
    def test_every_row_was_read(self):
        rows = table()
        self.assertEqual(len(rows), len(re.findall(r'(?m)^    \{"DM_', HEADER)))
        for env, build, _, e in rows:
            self.assertRegex(build, r'^[0-9a-f]{32}$')
            self.assertTrue(e, env)

    def test_each_option_is_offered_by_its_game_and_off(self):
        offered, envs = {}, {r[0] for r in table()}
        for title, rows in profiles().items():
            builds = {w.split('=', 1)[1] for r in rows if r[0] in ('build', 'nro_build', 'also_build') for w in r if re.fullmatch(r'\w+=[0-9a-f]{32}', w)}
            text = '\n'.join('\t'.join(r) for r in rows if r[0] == 'recommend')
            for r in rows:
                if r[0] != 'option' or r[1] not in envs: continue
                offered[r[1]] = builds
                self.assertNotIn(r[1], text)   # no recommendation turns it on
        for env, build, _, _ in table():
            self.assertIn(env, offered); self.assertIn(build, offered[env], env)

    def test_they_apply_at_the_next_start_without_prepare_again(self):
        envs = {r[0] for r in table()}
        for rows in profiles().values():
            for r in rows:
                if r[0] == 'option' and r[1] in envs:
                    self.assertEqual(r[4].split()[0], 'settings')
                    self.assertNotIn('needs=', r[4])
        for tool in ('patch_nso.py', 'nso_match.py', 'sdk_patches.py'):   # the pack is made without them
            self.assertNotIn('game_opts', (DM / 'tools' / tool).read_text(encoding='utf-8'))

    def test_the_rewriter_leaves_their_words(self):
        """No option's word is one that the profile's own patches change or watch (a watched word moves to the patch area)"""
        rows = table()
        for title in profiles():
            p = DM / 'games' / title / 'patches.py'
            if not p.is_file(): continue
            g = runpy.run_path(str(p)); taken = {}
            for key in ('CUTS', 'OBS'):
                for build, cuts in g.get(key, {}).items():
                    for c in cuts: taken.setdefault(build, set()).update(range(c[0], c[0] + (len(c[1]) // 2 if key == 'CUTS' else 4), 4))
            for by_build in g.get('VARIANT_CUTS', {}).values():
                for build, cuts in by_build.items():
                    for c in cuts: taken.setdefault(build, set()).update(range(c[0], c[0] + len(c[1]) // 2, 4))
            for env, build, _, e in rows:
                for off, _, _ in e: self.assertNotIn(off, taken.get(build, ()), f'{env} {off:#x}')

    def test_the_host_loads_them_before_the_code_is_sealed(self):
        c = (DM / 'host/loader.c').read_text(encoding='utf-8')
        body = c[c.index('static void map_image(module_t *m, const char *dir) {\n    if (m->is_arm32)'):]; body = body[:body.index('\n}\n')]
        self.assertEqual(body.count('game_opts_apply(m, cave)'), 2)
        self.assertEqual(body.count('seal_text(m);'), 2)
        for part in body.split('game_opts_apply(m, cave)')[:2]: self.assertNotIn('seal_text(m);', part.rsplit('fpslocker_install', 1)[1])

    def test_words_in_every_language(self):
        langs = sorted(I18N.glob('*.tsv')); self.assertGreaterEqual(len(langs), 7)
        tables = {p.stem: {l.split('\t')[0] for l in p.read_text(encoding='utf-8').split('\n')} for p in langs}
        envs = {r[0] for r in table()}
        for title, rows in profiles().items():
            groups = {t.split('=')[1] for r in rows if r[0] == 'option' and r[1] in envs for t in r[4].split() if t.startswith('group=')}
            for r in rows:
                if r[0] == 'option_group' and r[1] in groups: texts = r[2:]
                elif r[0] == 'option' and r[1] in envs: texts = [r[3]] if r[1].startswith('DM_PKP_EVENT_') else r[2:4]   # an event's name is the game's own
                else: continue
                for t in texts:
                    self.assertNotRegex(t, r'[;|"\\]')   # build.gradle writes these as others, and the text would lose its translation
                    for lang, have in tables.items(): self.assertIn(t, have, f'{lang}: {title}')


class Code(unittest.TestCase):
    def build(self, cc, exe, *more):
        r = (hostcc.run if cc == 'cc' else subprocess.run)([cc, '-O1', '-Wall', '-Wextra', *more, '-o', str(exe), str(TEST)], capture_output=True, text=True, **({} if cc == 'cc' else {'encoding': 'utf-8'}))
        self.assertEqual(r.returncode, 0, r.stderr)

    @unittest.skipUnless(shutil.which('cc'), 'no C compiler')
    def test_here(self):
        with tempfile.TemporaryDirectory() as d:
            exe = Path(d) / ('t.exe' if sys.platform == 'win32' else 't'); self.build('cc', exe)
            r = subprocess.run([str(exe)], capture_output=True, encoding='utf-8', errors='replace', timeout=300)
            self.assertEqual((r.returncode, r.stdout.split(' (')[0]), (0, 't_game_opts: OK'), r.stderr)

    @unittest.skipUnless(shutil.which('aarch64-linux-gnu-gcc') and shutil.which('qemu-aarch64'), 'no arm64 compiler or qemu')
    def test_the_stubs_on_arm64(self):
        with tempfile.TemporaryDirectory() as d:
            exe = Path(d) / 't'; self.build('aarch64-linux-gnu-gcc', exe, '-static')
            for cpu in ('max', 'cortex-a76'):   # with and without pointer authentication
                r = subprocess.run(['qemu-aarch64', '-cpu', cpu, str(exe)], capture_output=True, encoding='utf-8', errors='replace', timeout=300)
                self.assertEqual((r.returncode, r.stdout.strip()), (0, 't_game_opts: OK (stubs run)'), f'{cpu}: {r.stderr}')


if __name__ == '__main__':
    unittest.main()
