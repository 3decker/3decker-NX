#!/usr/bin/env python3
"""tools/pc-app (3decker-NX for Windows): the texts of every language; and, on Windows, the steps with stand-ins for the importer, the packer and the phone (no game, no
key, no phone): what each makes, what it says when it fails, that a cancel ends its programs and leaves nothing that looks finished, that the player's files stay as
they were, and that nothing but the app's own folders is written on the phone"""
import hashlib, json, os, re, sys, tempfile, threading, time, unittest
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parents[2]
APP = REPO / 'tools' / 'pc-app'
sys.path.insert(0, str(APP))
import i18n, steps   # pyright: ignore[reportMissingImports]
TITLE = '0100AAAA0000C000'
WINDOWS = os.name == 'nt'

IMPORTER = r'''
import os, sys, time
from pathlib import Path
a = sys.argv[1:]
keys = os.devnull
if a[0] == '--keys': keys, a = a[1], a[2:]
wrong = {'BAD': f'keys: {keys} has no header_key', 'OTHER': 'g.nsp: x.cnmt.nca does not read as an NCA, nor do any of the file\'s other NCAs (wrong header key, or not a dump?)',
         'OLD': 'g.nsp: x.cnmt.nca: prod.keys has no key_area_key_application_15'}.get(Path(keys).read_text().strip())
if wrong and a[0] == 'probe': print(wrong, file=sys.stderr); sys.exit('header_key' in wrong)
def facts(f): return dict(l.split('=', 1) for l in Path(f).read_text(encoding='utf-8').splitlines() if '=' in l)
if a[0] == 'probe':
    for f in a[1:]:
        d = facts(f)
        if d.get('bad'): print(f'{f}: the header does not decrypt', file=sys.stderr); continue
        print(f'{f}  (1 title, 0.01s)')
        print(f'  title {d["title"]}  app {d["app"]}  kind {d["kind"]}  version {d["version"]}  name "{d["name"]}"  publisher "x"')
        print(f'  size {d["title"]}  {d.get("size", 1000)}  unpack 0  check 0')
elif a[0] == 'nup':
    out = Path(a[1]); out.write_bytes(b'half')
    for i in range(int(os.environ.get('FAKE_STEPS', 2))):
        sys.stderr.write(f'\r  [   {i}.0s] data/a.bin   {i} / 100 MiB'); sys.stderr.flush(); time.sleep(0.1)
    if os.environ.get('FAKE_FAIL'): print('nup: the RomFS is damaged', file=sys.stderr); sys.exit(1)
    out.write_bytes(b'whole ' + '|'.join(Path(f).name for f in a[3:]).encode())
elif a[0] == 'verify': print(f'{a[1]}: ok, 3 files, 0.00 GiB')
elif a[0] == 'icon': Path(a[3]).write_bytes(b'PNG')
'''
# prep.ps1's stand-in: the same words, a pack in -Out, and a program of its own that goes on (a cancel must end it too)
PREP = r'''
param([string]$Game, [string]$Apk, [switch]$FromPhone, [string]$Root, [string]$Out, [string]$J, [string]$RewriteJ, [string]$Shards, [switch]$CodeOnly, [switch]$PushOnly, [string]$Python, [string]$Adb, [string]$Dotnet, [string]$Translators, [string]$SpirvVal)
[Console]::OutputEncoding = New-Object Text.UTF8Encoding $false
if ($PushOnly) {
    # prep.ps1's own copy to the phone, as it is in the program
    function Say([string]$text) { Write-Host $text }
    function Stop-Prep([string]$text) { Say "[RED] $text"; exit 1 }
    $AppId = 'dev.threedecker.nx.test'; $title = '@TITLE@'; $side = $(if ($env:FAKE_SIDE) { $env:FAKE_SIDE } else { 's1' }); $facts = @{ version = '2.0.3' }; $DryRun = $env:FAKE_DRY -eq '1'
    . '@PHONE@'
    if ($env:FAKE_RED) { Stop-Prep $env:FAKE_RED }
    Push-Pack
    exit 0
}
Write-Host "APK dev.threedecker.nx.test 2.0.3 ($Apk)"
if ($env:FAKE_RED) { Write-Host "[RED] $env:FAKE_RED"; exit 1 }
New-Item -ItemType Directory -Force $Out | Out-Null
Set-Content -LiteralPath "$Out\main.patched.bin" 'code'
if ($env:FAKE_WAIT) { & $Python -c "import os, time; open(os.environ['FAKE_WAIT'], 'w').write(str(os.getpid())); time.sleep(60)" }
[IO.File]::WriteAllText("$Out\pack.tsv", "format`t1`ntitle_id`t@TITLE@`n")
'''.replace('@TITLE@', TITLE).replace('@PHONE@', str(REPO / 'tools/pc-prep/phone.ps1').replace("'", "''"))


class Texts(unittest.TestCase):
    def test_languages(self):
        """Every language has every text, with the same {names}, and no line is broken"""
        all_ = i18n.languages(); en = all_['en']
        self.assertIn('es', all_)
        for code, t in all_.items():
            self.assertEqual(set(t), set(en), code)
            for k, v in t.items():
                self.assertTrue(v.strip(), f'{code} {k}')
                self.assertEqual(set(re.findall(r'\{(\w+)\}', v)), set(re.findall(r'\{(\w+)\}', en[k])), f'{code} {k}')

    def test_used(self):
        """Every text the window asks for is there, and every error a step raises has its words"""
        en = i18n.languages()['en']; w = (APP / 'window.pyw').read_text(encoding='utf-8'); s = (APP / 'steps.py').read_text(encoding='utf-8'); m = (APP / 'make_nup.py').read_text(encoding='utf-8')
        for k in re.findall(r"""(?:\bt|self\.t|self\.tell)\('(\w+)'[,)]""", w): self.assertIn(k, en)
        for k in re.findall(r"self\.at\('(\w+)'", s): self.assertIn('stage_' + k, en)
        codes = set(re.findall(r"Failed\('(\w+)'", s)) | set(re.findall(r"Stop\('(\w+)'", m)) | set(re.findall(r"step\('(\w+)'", m)) | {c for _, c in steps.Prepare.CODE} | {c for _, c in steps.Nup.KEYS} | {c for _, c in (*steps.Send.WHY, *steps.Send.SAID)} | {'lost', 'send', 'unauthorized'}
        for c in codes: self.assertIn('error_' + c, en)

    def test_runtime_shaders(self):
        """A game whose shaders only a phone can save is known by its profile, before the PC works on it for nothing"""
        sys.path.insert(0, str(REPO / 'tools/pc-prep')); import pc_tools
        rows = lambda t: dict.fromkeys(l.split('\t')[0] for l in (REPO / 'dm/games' / t / 'game.tsv').read_text(encoding='utf-8').splitlines() if '\t' in l and l[0] != '#')
        ask = lambda t: pc_tools.runtime_shaders(REPO / 'dm/games' / t, rows(t))
        self.assertTrue(ask('0100CAC01C2E4000')); self.assertTrue(ask('010055D009F78000')); self.assertFalse(ask('010015100B514000'))   # all of them, some, none
        with tempfile.TemporaryDirectory() as t:
            d = Path(t); (d / 'shader_map.tsv').write_text('package\tindex\tstage\tkey\tsource\nps_a.bin\t0\tpixel\tk1\t/glslc_capture/x.glslc#0\n')
            self.assertTrue(pc_tools.runtime_shaders(d, {})); self.assertFalse(pc_tools.runtime_shaders(d, {'guest_vulkan': 1}))
            (d / 'shader_optional.tsv').write_text('k1\n'); self.assertFalse(pc_tools.runtime_shaders(d, {})); self.assertTrue(pc_tools.runtime_shaders(d, {'glslc_outputs': '9'}))

    def test_spread(self):
        self.assertEqual(steps.spread(64 * steps.GB, 32), (6, 28, 'auto'))
        self.assertEqual(steps.spread(3 * steps.GB, 4), (1, 2, '3'))


def exe(folder, name, source):
    """<folder>/<name>.exe that runs source with this Python (pip's script maker), or None where pip has none"""
    try: from pip._vendor.distlib.scripts import ScriptMaker   # pyright: ignore[reportMissingImports]
    except ImportError: return None
    src = Path(folder, 'src'); src.mkdir(exist_ok=True)
    (src / f'{name}.py').write_text('#!python\n' + source, encoding='utf-8')
    m = ScriptMaker(str(src), str(folder)); m.executable = f'"{sys.executable}"' if ' ' in sys.executable else sys.executable; m.clobber = True; m.variants = {''}
    m.make(f'{name}.py'); (Path(folder) / f'{name}.py.exe').rename(Path(folder) / f'{name}.exe') if (Path(folder) / f'{name}.py.exe').exists() else None
    out = Path(folder) / f'{name}.exe'
    return out if out.is_file() else None


@unittest.skipUnless(WINDOWS, 'the program is for Windows')
class Steps(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bin = tempfile.TemporaryDirectory(prefix='pc app ñ '); b = Path(cls.bin.name)
        cls.importer = exe(b, 'nximport_cli', IMPORTER); cls.adb = exe(b, 'adb', (APP / 'tests' / 'fake_adb.py').read_text(encoding='utf-8'))
        if not cls.importer or not cls.adb: cls.bin.cleanup(); raise unittest.SkipTest('no script maker in this pip')
        (b / 'prep.ps1').write_text(PREP, encoding='utf-8')

    @classmethod
    def tearDownClass(cls): cls.bin.cleanup()

    def setUp(self):
        t = tempfile.TemporaryDirectory(prefix='juegos de Ñandú '); self.addCleanup(t.cleanup); self.d = Path(t.name)
        self.phone = self.d / 'phone'; self.phone.mkdir()
        for p in (mock.patch.object(steps, 'importer', lambda: self.importer), mock.patch.object(steps, 'PREP', Path(self.bin.name) / 'prep.ps1'), mock.patch.object(steps, 'prepare_space', lambda *a: 1),
                  mock.patch.dict(os.environ, {'NX_PC_ADB': str(self.adb), 'NX_FAKE_PHONE': str(self.phone)})): p.start(); self.addCleanup(p.stop)
        self.keys = self.d / 'prod.keys'; self.keys.write_text('header_key = SECRET\n')
        self.said, self.stages = [], []

    def step(self, cls): return cls(self.said.append, lambda *a: self.stages.append(a))

    def game(self, name, kind='base', app=TITLE, **k):
        f = self.d / name; title = {'base': app, 'update': app[:-3] + '800', 'dlc': app[:-4] + 'D001'}[kind]
        f.write_text('\n'.join(f'{a}={b}' for a, b in {'title': title, 'app': app, 'kind': kind, 'version': 0 if kind == 'base' else 131072, 'name': 'Pokémon: Ñ', **k}.items()), encoding='utf-8')
        return str(f)

    def nup(self, *files): return self.step(steps.Nup).run(list(files), str(self.keys), self.d / 'salida ñ')
    def left(self, d='salida ñ'): return sorted(p.name for p in (self.d / d).iterdir()) if (self.d / d).is_dir() else []

    def cancel_when(self, s, ready, run):
        r = []
        def go():
            try: r.append(run())
            except BaseException as e: r.append(e)
        t = threading.Thread(target=go); t.start(); end = time.time() + 40
        while not ready() and time.time() < end and t.is_alive(): time.sleep(0.05)
        self.assertTrue(ready(), r); s.cancel(); t.join(40); self.assertFalse(t.is_alive()); self.assertIsInstance(r[0], (steps.Cancelled, steps.Failed)); self.assertTrue(s.stopped)

    def test_nup(self):
        files = [self.game('juego [é].nsp'), self.game('update.nsp', 'update'), self.game('dlc.nsp', 'dlc')]
        before = [hashlib.sha256(Path(f).read_bytes()).digest() for f in files]
        out = Path(self.nup(*files))
        self.assertEqual(out.name, f'Pokémon - Ñ [{TITLE}][v131072].nup'); self.assertEqual(out.read_bytes(), 'whole juego [é].nsp|update.nsp|dlc.nsp'.encode())
        self.assertEqual(self.left(), sorted([out.with_suffix('.png').name, out.name]))
        self.assertIn(('nup', 1, 100), self.stages)
        self.assertEqual(before, [hashlib.sha256(Path(f).read_bytes()).digest() for f in files])
        text = '\n'.join(self.said); self.assertNotIn('SECRET', text); self.assertNotIn(str(self.keys), text); self.assertIn('<prod.keys>', text)
        again = Path(self.nup(*files)); self.assertEqual(again.name, f'Pokémon - Ñ [{TITLE}][v131072] (2).nup'); self.assertTrue(out.is_file())   # the first is never replaced

    def test_nup_errors(self):
        base = self.game('a.nsp')
        for code, files in (('no_base', [self.game('u.nsp', 'update')]), ('several_games', [base, self.game('b.nsp', app='0100BBBB0000C000')]), ('unreadable', [base, self.game('x.nsp', bad=1)]),
                            ('disk', [self.game('big.nsp', size=1 << 60)]), ('files', [str(self.d / 'gone.nsp')])):
            with self.subTest(code), self.assertRaises(steps.Failed) as c: self.nup(*files)
            self.assertEqual(c.exception.code, code); self.assertEqual(self.left(), [])
        with mock.patch.dict(os.environ, FAKE_FAIL='1'), self.assertRaises(steps.Failed) as c: self.nup(base)
        self.assertEqual(c.exception.code, 'import'); self.assertEqual(self.left(), [])
        self.keys.unlink()
        with self.assertRaises(steps.Failed) as c: self.nup(base)
        self.assertEqual(c.exception.code, 'no_keys')

    def test_wrong_keys(self):
        """Each kind of wrong keys file has its own words, and its path is not in the lines a player may copy"""
        f = self.game('a.nsp')
        for text, code in (('BAD', 'keys_bad'), ('OTHER', 'keys_other'), ('OLD', 'keys_old')):
            self.keys.write_text(text); self.said.clear()
            with self.subTest(code), self.assertRaises(steps.Failed) as c: self.nup(f)
            self.assertEqual(c.exception.code, code); self.assertNotIn(str(self.keys), '\n'.join(self.said) + c.exception.detail); self.assertEqual(self.left(), [])
        nca = (REPO / 'dm/peanuts/import/nx_nca.c').read_text(encoding='utf-8')   # the words are the importer's own
        for w, _ in steps.Nup.KEYS: self.assertIn(w, nca)

    def test_nup_cancel(self):
        s = self.step(steps.Nup); f = [self.game('a.nsp')]
        with mock.patch.dict(os.environ, FAKE_STEPS='400'): self.cancel_when(s, lambda: any(a[0] == 'nup' and a[2] for a in self.stages if len(a) > 2), lambda: s.run(f, str(self.keys), self.d / 'salida ñ'))
        self.assertEqual(self.left(), [])

    def prepare(self, s=None, **k): return (s or self.step(steps.Prepare)).run(str(self.d / 'j.nup'), str(self.d / 'app ñ.apk'), self.d / 'raíz', **k)

    def test_prepare(self):
        (self.d / 'j.nup').write_bytes(b'x' * 10)
        r = self.prepare(); self.assertEqual(Path(r['pack']), self.d / 'raíz' / 'packs' / TITLE); self.assertEqual(r['apk'], str(self.d / 'app ñ.apk'))
        self.prepare(); self.assertEqual(self.left('raíz/packs'), [TITLE])   # again: the new one in the old one's place
        for red, code in (("the game's shaders are Oodle-compressed", 'oodle'), ('X makes shaders with its own compiler while it runs, and only the phone can save them', 'oodle'), ('This app version (2.0.3) has no profile for X', 'no_profile'), ('no translator for this app version here', 'old_program'), ('odd', 'prepare')):
            with self.subTest(code), mock.patch.dict(os.environ, FAKE_RED=red), self.assertRaises(steps.Failed) as c: self.prepare()
            self.assertEqual(c.exception.code, code); self.assertEqual(self.left('raíz/packs'), [TITLE])
        with mock.patch.object(steps, 'prepare_space', lambda *a: 1 << 60), self.assertRaises(steps.Failed) as c: self.prepare()
        self.assertEqual(c.exception.code, 'disk')

    def test_prepare_cancel(self):
        """A cancel ends the programs the packer started and leaves the pack made before as it was"""
        (self.d / 'j.nup').write_bytes(b'x'); self.prepare(); keep = self.d / 'raíz/packs' / TITLE / 'mine'; keep.write_text('1')
        pid = self.d / 'pid'; s = self.step(steps.Prepare)
        with mock.patch.dict(os.environ, FAKE_WAIT=str(pid)): self.cancel_when(s, lambda: pid.is_file() and pid.read_text(), lambda: self.prepare(s))
        self.assertEqual(self.left('raíz/packs'), [TITLE]); self.assertTrue(keep.is_file())
        import subprocess
        time.sleep(0.5); self.assertNotIn(f'"{pid.read_text()}"', subprocess.run(['tasklist', '/FI', f'PID eq {pid.read_text()}', '/FO', 'CSV', '/NH'], capture_output=True, text=True, errors='replace').stdout)

    def ready(self, mb=1, **state):
        (self.phone / 'state.json').write_text(json.dumps(state), encoding='utf-8')
        (self.d / 'Juego ñ [x].nup').write_bytes(b'g' * (mb << 20)); p = self.d / 'pack'; p.mkdir(exist_ok=True); (p / 'pack.tsv').write_text(f'title_id\t{TITLE}\n'); (p / 'main.bin').write_bytes(b'm')
    def send(self, s=None): return (s or self.step(steps.Send)).run(str(self.d / 'Juego ñ [x].nup'), str(self.d / 'pack'), 'a.apk', str(self.d))
    def on_phone(self): r = self.phone / 'files'; return sorted(p.relative_to(r).as_posix() for p in r.rglob('*') if p.is_file())

    GAME, PACK = 'sdcard/3decker-NX/Games/Switch/Juego ñ [x].nup', f'sdcard/Android/data/dev.threedecker.nx.test/files/packs/{TITLE}'

    def test_send(self):
        self.ready(); self.send(); want = sorted([self.GAME, self.PACK + '/main.bin', self.PACK + '/pack.tsv'])
        self.assertEqual(self.on_phone(), want)
        self.send(); self.assertEqual(self.on_phone(), want); self.assertEqual(len(re.findall(r'(?m)^.*push .*\.nup\.tmp', (self.phone / 'log.txt').read_text(encoding='utf-8'))), 1)   # the game is copied once
        (self.phone / 'files' / self.GAME).write_bytes(b'other')
        with self.assertRaises(steps.Failed) as c: self.send()
        self.assertEqual(c.exception.code, 'other_file'); self.assertEqual((self.phone / 'files' / self.GAME).read_bytes(), b'other')
        log = (self.phone / 'log.txt').read_text(encoding='utf-8'); self.assertNotRegex(log, r'(?m)^(root|install|uninstall|reboot)|\bsu\b')

    def test_phone_errors(self):
        for code, state in (('no_phone', {'devices': []}), ('no_phone', {'devices': ['P\toffline']}), ('unauthorized', {'devices': ['P\tunauthorized']}), ('phones', {'devices': ['P\tdevice', 'Q\tdevice']}),
                            ('phone_full', {'free_kb': 1000}), ('lost', {'cut': 'lost'}), ('lost', {'cut': 'back'}), ('phone_space', {'cut': 'space'}), ('phone_denied', {'cut': 'denied'}), ('send', {'cut': 'odd'}),
                            ('no_app', {'app': 'another.app'}), ('version', {'version': '2.0.9'}), ('open_app', {'opened': False})):
            self.ready(2, **state); (self.phone / 'lost').unlink(missing_ok=True)
            with self.subTest(code=code), self.assertRaises(steps.Failed) as c: self.send()
            self.assertEqual(c.exception.code, code)
            if state.get('cut') != 'lost': self.assertEqual([p for p in self.on_phone() if p.endswith('.tmp') or '/packs/' in p], [])   # (a lost phone keeps its half copy; the next one clears it)
            for p in (self.phone / 'files').rglob('*'): p.unlink() if p.is_file() else None

    MODES = property(lambda s: json.loads((s.phone / 'modes.json').read_text(encoding='utf-8')))
    LEFT = property(lambda s: sorted(p.name for p in (s.phone / 'files' / s.PACK).parent.iterdir()))

    def old_pack(self, locked='', name=''):
        """A pack that is on the phone already, the app's own; locked: a folder in it that adb may not empty"""
        d = self.phone / 'files' / (self.PACK + name); (d / 'shaders').mkdir(parents=True); (d / 'old.bin').write_text('old'); (d / 'pack.tsv').write_text('old')
        if locked: (d / locked / '.locked').write_text('')
        return d

    def test_send_open(self):
        """What was copied can be read by the app: its folders keep the setgid bit, nothing else on the phone gets another mode, and a phone that makes owners up is fine as it is"""
        self.ready(); (self.d / 'pack' / 'shaders' / 'v-1').mkdir(parents=True); (self.d / 'pack' / 'shaders' / 'v-1' / 'a.lib').write_bytes(b'l')
        other = '/' + self.PACK[:-16] + '0100BBBB0000C000'; (self.phone / 'files' / other[1:]).mkdir(parents=True); (self.phone / 'modes.json').write_text(json.dumps({other: ['2000', 'drwxrws---']}))
        self.assertEqual(self.send(), {'game': '/' + self.GAME, 'left': False}); m = self.MODES; top = '/' + self.PACK
        self.assertEqual({p[len(top):]: v[1] for p, v in m.items() if p.startswith(top)}, {'': 'drwxrwsrwx', '/shaders': 'drwxrwsrwx', '/shaders/v-1': 'drwxrwsrwx', '/shaders/v-1/a.lib': '-rw-rw-rw-', '/pack.tsv': '-rw-rw-rw-', '/main.bin': '-rw-rw-rw-'})
        self.assertEqual(m[other], ['2000', 'drwxrws---']); self.assertIn('checked: the app can read all', '\n'.join(self.said))
        for fs, words in (('made_up', 'checked: the app can read all'), ('mute', 'was not checked')):
            self.said.clear(); self.ready(fs=fs)
            with self.subTest(fs): self.send(); self.assertIn(words, '\n'.join(self.said)); self.assertEqual(self.LEFT, [TITLE, '0100BBBB0000C000'])

    def test_send_folders(self):
        """The packs folder, when this program is the one that makes it (or made it before, shut), is opened to the app too; the app's own folder never is"""
        for side, parts in (('s1', ['packs']), ('s2', ['s2', 's2/packs'])):
            with self.subTest(side), mock.patch.dict(os.environ, FAKE_SIDE=side):
                self.ready(); self.send(); files = '/sdcard/Android/data/dev.threedecker.nx.test/files'
                for p in parts: self.assertEqual(self.MODES[f'{files}/{p}'], ['2000', 'drwxrwsrwx'])
                m = self.MODES; m[f'{files}/{parts[-1]}'][1] = 'drwxrws---'; (self.phone / 'modes.json').write_text(json.dumps(m)); self.send()
                for p in parts: self.assertEqual(self.MODES[f'{files}/{p}'], ['2000', 'drwxrwsrwx'])
                self.assertNotRegex((self.phone / 'log.txt').read_text(encoding='utf-8'), r"chmod [^ ]+ '" + files + "'")

    def test_send_shut(self):
        """A phone where the copy stays shut to the app: said so, and the pack that worked is still there"""
        old = self.old_pack(); self.ready(fs='stuck')
        with self.assertRaises(steps.Failed) as c: self.send()
        self.assertEqual(c.exception.code, 'no_access'); self.assertIn('Import pack', c.exception.detail); self.assertTrue((old / 'old.bin').is_file()); self.assertEqual(self.LEFT, [TITLE])

    def test_send_app_folder_shut(self):
        """The app's own folder made by something else than the app (the shell user's, shut): not taken for the app's user"""
        self.old_pack(); self.ready(); f = '/sdcard/Android/data/dev.threedecker.nx.test/files'; (self.phone / 'modes.json').write_text(json.dumps({f: ['2000', 'drwxrws---']}))
        with self.assertRaises(steps.Failed) as c: self.send()
        self.assertEqual(c.exception.code, 'no_access'); self.assertEqual(self.MODES[f], ['2000', 'drwxrws---']); self.assertEqual(self.LEFT, [TITLE])

    def test_send_old_pack(self):
        """An old pack that adb cannot delete whole stops neither this copy nor the later ones, and its rest is ours alone"""
        self.old_pack('shaders'); mine = self.phone / 'files' / (self.PACK + '.mine'); mine.mkdir(); self.ready()
        self.assertTrue(self.send()['left']); self.assertIn('== left: ', '\n'.join(self.said)); new = self.phone / 'files' / self.PACK
        self.assertEqual((new / 'main.bin').read_bytes(), b'm'); self.assertFalse((new / 'old.bin').exists()); self.assertEqual(self.LEFT, [TITLE, TITLE + '.mine', TITLE + '.replaced'])
        self.assertTrue(self.send()['left']); self.assertEqual(self.LEFT, [TITLE, TITLE + '.1.replaced', TITLE + '.mine'])   # the rest was put aside, this copy's own old pack went
        (new / 'shaders').mkdir(); (new / 'shaders' / '.locked').write_text(''); self.assertTrue(self.send()['left']); self.assertTrue(self.send()['left'])
        self.assertEqual(self.LEFT, [TITLE, TITLE + '.1.replaced', TITLE + '.2.replaced', TITLE + '.mine'])
        for p in (self.phone / 'files' / self.PACK).parent.rglob('.locked'): p.unlink()
        self.assertFalse(self.send()['left']); self.assertEqual(self.LEFT, [TITLE, TITLE + '.mine'])   # once it can go, it goes
        self.old_pack('shaders', '.partial'); self.assertTrue(self.send()['left']); self.assertEqual(self.LEFT, [TITLE, TITLE + '.1.replaced', TITLE + '.mine'])   # a half copy too

    def test_send_nine_left(self):
        """No free name left: that is what is said, and the pack stays"""
        for n in ('', '.replaced', *(f'.{i}.replaced' for i in range(1, 10))): self.old_pack('shaders', n)
        self.ready()
        with self.assertRaises(steps.Failed) as c: self.send()
        self.assertEqual(c.exception.code, 'cannot_delete'); self.assertTrue((self.phone / 'files' / self.PACK / 'old.bin').is_file()); self.assertNotIn(TITLE + '.partial', self.LEFT)

    def test_send_only_old(self):
        """A swap that stopped half way before (only .replaced is there): it is kept until the new pack is in place"""
        old = self.old_pack(name='.replaced'); self.ready(cut_pack='lost')
        with self.assertRaises(steps.Failed) as c: self.send()
        self.assertEqual(c.exception.code, 'lost'); self.assertTrue((old / 'old.bin').is_file())
        (self.phone / 'lost').unlink(); self.ready(); self.assertFalse(self.send()['left']); self.assertEqual(self.LEFT, [TITLE])

    def test_send_pack_errors(self):
        """Each cause has its own words while the pack is copied, and the pack from before stays; "check the cable" only when the phone went away"""
        old = self.old_pack()
        for code, state in (('lost', {'cut_pack': 'lost'}), ('lost', {'cut_pack': 'back'}), ('phone_space', {'cut_pack': 'space'}), ('phone_denied', {'cut_pack': 'denied'}), ('send', {'cut_pack': 'odd'}), ('phone_denied', {'noname': 1})):
            self.ready(**state); (self.phone / 'refused').unlink(missing_ok=True)
            with self.subTest(state=state), self.assertRaises(steps.Failed) as c: self.send()
            self.assertEqual(c.exception.code, code); self.assertTrue((old / 'old.bin').is_file()); (self.phone / 'lost').unlink(missing_ok=True); self.assertNotIn(TITLE + '.replaced', self.LEFT)
        for t in i18n.languages().values(): self.assertEqual([k for k in t if k.startswith('error_') and re.search('(?i)cable', t[k])], ['error_no_phone', 'error_lost', 'error_lost_swap'])
        with mock.patch.dict(os.environ, FAKE_RED='Cannot find the game'): self.ready(); self.assertRaises(steps.Failed, self.send)

    def stops(self, code, **state):
        """The copy stops with that code, and the pack from before is as it was"""
        old = self.old_pack(); self.ready(**state)
        with self.assertRaises(steps.Failed) as c: self.send()
        self.assertEqual(c.exception.code, code, c.exception.detail); self.assertEqual(sorted(p.name for p in old.iterdir()), ['old.bin', 'pack.tsv', 'shaders']); self.assertEqual(self.LEFT, [TITLE])
        return '\n'.join(self.said)

    def test_cut_at_the_check(self):
        """The connection drops for a moment while the copy is opened to the app and checked: no answer is not "this phone cannot tell", nothing is swapped"""
        self.assertNotIn('note: this phone does not say', self.stops('lost', flick='perm'))
    def test_cut_at_the_chmod(self): self.assertNotIn('did not take the change of permissions', self.stops('lost', flick='chmod'))   # only there: the connection, not the phone's permissions

    def test_copy_not_whole(self): self.stops('incomplete', clean='chmod')   # a file of the copy goes before the swap
    def test_copy_not_whole_late(self): self.assertIn('The one from before was put back', self.stops('incomplete', clean='late'))   # and right before it
    def test_copy_other_size(self):
        real = steps.Send.program
        def cut_file(s, cmd, line, **k):
            def seen(l):
                line(l)
                if '-type d' in l: (self.phone / 'files' / (self.PACK + '.partial') / 'main.bin').write_bytes(b'')
            return real(s, cmd, seen, **k)
        self.ready(); (self.d / 'pack' / 'main.bin').write_bytes(b'whole')
        with mock.patch.object(steps.Send, 'program', cut_file), self.assertRaises(steps.Failed) as c: self.send()
        self.assertEqual(c.exception.code, 'incomplete'); self.assertEqual(self.LEFT, [])

    def test_cut_at_the_swap(self):
        """The phone did the swap and the answer was lost: asked again, it is in place, and that is what is said"""
        self.old_pack(); self.ready(flick='swap'); self.assertFalse(self.send()['left']); self.assertEqual(self.LEFT, [TITLE]); self.assertTrue((self.phone / 'files' / self.PACK / 'main.bin').is_file())

    def test_cut_at_the_swap_for_good(self):
        self.old_pack(); self.ready(flick='swap_gone')
        with self.assertRaises(steps.Failed) as c: self.send()
        self.assertEqual(c.exception.code, 'lost_swap'); self.assertEqual(self.LEFT, [TITLE, TITLE + '.replaced'])   # what is sure is not known, so it is not said

    def test_cut_after(self):
        """The connection drops with the new pack in place: it is done, and the old one may have stayed"""
        self.old_pack(); self.ready(flick='after'); self.assertTrue(self.send()['left']); self.assertTrue((self.phone / 'files' / self.PACK / 'main.bin').is_file())

    def test_not_put_back(self):
        """The swap failed and the old pack could not get its name back: not said that it did"""
        old = self.old_pack(); self.ready(noname=2)
        with self.assertRaises(steps.Failed): self.send()
        text = '\n'.join(self.said); self.assertNotIn('was put back', text); self.assertIn('.replaced, and the app puts it back', text); self.assertFalse(old.exists()); self.assertEqual(self.LEFT, [TITLE + '.replaced'])

    def test_second_phone(self):
        """Another phone is plugged in once the copy began: it goes on with the one it began with"""
        self.ready(second=True); self.send(); self.assertEqual(self.LEFT, [TITLE])

    def test_hidden_data(self): self.ready(nodata=True); self.assertRaisesRegex(steps.Failed, '^no_access$', self.send)   # not "open the app once"

    def test_profile_on_another_drive(self):
        """The real rewriter, on a made-up module, with a derived profile that brings its own patches and is on another drive than the tools"""
        import shutil, subprocess
        if REPO.drive.lower() == self.d.resolve().drive.lower(): self.skipTest('needs the repository and the temporary folder on two drives')
        here = tempfile.TemporaryDirectory(prefix='.pc app ñ ', dir=REPO); self.addCleanup(here.cleanup); title = '0100FAFAFAFA0000'
        for tools, games in ((self.d / 'root ñ/tools/v1', Path(here.name) / 'a/games'), (Path(here.name) / 'b/tools/v1', self.d / 'games ñ')):
            with self.subTest(tools=tools.drive, profile=games.drive):
                shutil.copytree(REPO / 'dm/tools', tools / 'dm/tools', ignore=lambda d, n: [x for x in n if not x.endswith(('.py', '.tsv')) and not os.path.isdir(os.path.join(d, x)) or x in ('tests', '__pycache__')])
                (tools / 'dm/games').mkdir(); shutil.copy2(REPO / 'dm/games/game.py', tools / 'dm/games'); (tools / 'scripts').mkdir()
                (tools / 'scripts/pack_android.py').write_text('import os, subprocess, sys\nsys.exit(subprocess.run([sys.executable, *sys.argv[1:]], env=dict(os.environ, DM_GAME="' + title + '")).returncode)\n')
                (games / title).mkdir(parents=True); (games / 'other').mkdir(); (games / title / 'game.tsv').write_text(f'id\t{title}\nname\tx\n'); (games / title / 'patches.py').write_text('CUTS = {}\n')
                out = tools.parent / 'out'; out.mkdir(); nso = out / 'main'
                subprocess.run([sys.executable, str(APP / 'tests/fake_main.py'), str(nso)], check=True)
                env = {**os.environ, 'DM_GAMES_DIR': str(games), 'NX_PC_PROFILES': str(tools.parent.parent / 'profiles'), 'PYTHONUTF8': '1'}
                r = subprocess.run([sys.executable, str(REPO / 'tools/pc-prep/pack_fast.py'), str(tools), '0', '1', str(tools / 'dm/tools/patch_nso.py'), str(nso), str(out), 'main', '--target', 'android'], env=env,
                                   stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding='utf-8', errors='replace')
                self.assertEqual(r.returncode, 0, r.stdout[-1500:]); src = (out / 'build_src.sha256').read_text(encoding='utf-8')
                self.assertRegex(src, rf'(?m)^{hashlib.sha256((games / title / "patches.py").read_bytes()).hexdigest()}  \.\./.*/{title}/patches\.py$'); self.assertEqual(sorted(p.name for p in games.iterdir()), [title, 'other'])

    def test_send_dry(self):
        self.old_pack(); before = self.on_phone(); self.ready()
        with mock.patch.dict(os.environ, FAKE_DRY='1'), mock.patch.object(steps.Path, 'suffix', '.nsp'): self.send()
        self.assertEqual(self.on_phone(), before); self.assertIn('== dry run: nothing was copied', self.said)

    def test_send_cancel(self):
        self.ready(60, slow=0.1); s = self.step(steps.Send); half = self.phone / 'files' / (self.GAME + '.tmp')
        self.cancel_when(s, lambda: half.is_file() and half.stat().st_size, lambda: self.send(s))
        self.assertEqual(self.on_phone(), [])


@unittest.skipUnless(WINDOWS, 'the program is for Windows')
class Window(unittest.TestCase):
    """The window itself, hidden: what it says for a .nup, and a game prepared another day"""
    def setUp(self):
        import importlib.machinery, importlib.util, tkinter
        t = tempfile.TemporaryDirectory(prefix='ventana ñ '); self.addCleanup(t.cleanup); self.d = Path(t.name)
        l = importlib.machinery.SourceFileLoader('pc_window', str(APP / 'window.pyw')); self.m = importlib.util.module_from_spec(importlib.util.spec_from_loader('pc_window', l))
        with mock.patch.dict(os.environ, NX_PC_SETTINGS=str(self.d / 'settings.json')): l.exec_module(self.m)
        try: tkinter.Tk().destroy()
        except tkinter.TclError as e: self.skipTest(f'no screen: {e}')
        self.nup, self.apk, self.pack = self.d / 'Juego ñ.nup', self.d / 'app.apk', self.d / 'packs' / TITLE
        self.nup.write_bytes(b'game'); self.apk.write_bytes(b'apk'); self.pack.mkdir(parents=True); (self.pack / 'pack.tsv').write_text('x')

    def window(self):
        import tkinter
        r = tkinter.Tk(); r.withdraw(); self.addCleanup(lambda: r.destroy()); w = self.m.Window(r); w.t.set('en'); w.build(); return w

    def test_prepared_before(self):
        w = self.window(); w.set_files([str(self.nup)]); self.assertIsNone(w.pack)
        w.apk, w.pack = str(self.apk), str(self.pack); w.remember(); w.save()
        w = self.window(); w.set_files([str(self.nup)]); self.assertEqual(w.pack, str(self.pack)); self.assertFalse(w.buttons['send'].instate(['disabled']))
        w.apk = str(self.d / 'other.apk'); w.set_files([str(self.nup)]); self.assertIsNone(w.pack)   # made with another version of the app
        w.apk = str(self.apk); self.nup.write_bytes(b'another game'); w.set_files([str(self.nup)]); self.assertIsNone(w.pack)
        self.nup.write_bytes(b'game'); (self.pack / 'pack.tsv').unlink(); w.set_files([str(self.nup)]); self.assertIsNone(w.pack)
        (self.d / 'settings.json').write_text('{"made": 5}', encoding='utf-8'); self.assertEqual(self.window().made, {})

    def test_words(self):
        w = self.window(); self.assertIn('Choose your prod.keys', w.l_keys['text']) if not w.keys else None
        w.set_files([str(self.nup)]); self.assertIn('no keys are needed', w.l_keys['text']); self.assertTrue(w.buttons['choose_keys'].instate(['disabled']))


if __name__ == '__main__': unittest.main()
