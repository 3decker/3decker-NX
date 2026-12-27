"""The earlier rewriter files of dm/tools/rewriter_equiv (scripts/pack_android.py EQUIV, the launcher's RewriteKey): proof and cap.

A pack's code key counts as current when it was made with the current REWRITER files or with any of them replaced by a kept copy. The key of a pack
some commit's tools made is one of those only when every REWRITER file of that commit is the current file or a kept copy (a covered tool set).

Proof: each covered tool set of the history (below), and each copy alone in the current file's place, rewrites the synthetic modules here byte for byte as
the current files do (every output file but build_src.sha256, which names the files). A copy whose tool set rewrites them differently is not an equivalent:
its packs must rewrite. The modules cover each rule a rewriter change has moved since (a poll with the short lock form, which no copy gives a pause and the current files only where a profile names the rule; a Unity 2018 module for the ThreadedStreamBuffer rule, which
runs on every such module since that change: the copies of patch_nso.py from before it went then, with the companions and copies no tool set used after;
a module with both halves of the task ring for the ue3_task_ring rule, with which the copy of patch_nso.py from before it went;
a main with Unreal Engine 3's GMalloc setup for the ue3_gmalloc rule)

Cap: a copy stays only while it completes a covered tool set of the history: the tools of any commit of HEAD's history or of any tag. A copy no
such tool set uses completes the key of no pack any build of this tree made (every other file of each tool set it was part of is gone): it only makes the
launcher and the packer hash each module once more per variant (RewriteKey.keys hashes the module into every combination of copies): delete it.
Age is no measure: a pack keeps the key it was made with until the packer runs on it again (upgrade_keys, a Prepare); the launcher only reads keys
(PackCheck). Packs are made by every build players and testers ran, releases of this fork (v<x>.<y>.<z>), of the apps it comes from (v<x>.<y>.<z>-<n>)
and builds of commits between tags (the Android test builds "based on dev c9cc92eab05b"), and a phone keeps them through many updates: a window of
the newest releases dropped the copies of c9cc92eab's tool set (71147e3e1) and a Super Mario Galaxy 2 pack made with it asked for a Quick update
(reverted in de8cd36a1). What bounds the folder is MAX_PER_FILE copies of one file and MAX_VARIANTS combinations: past them, delete the copy whose tools
are the oldest (its packs rewrite). Needs the git history; skipped in a shallow clone.

Companion: sdk_patches.tsv.<commit> is no REWRITER file but the data of sdk_patches.py.<commit>, the same commit's whole file from the time the SDK rows were in
it (pack_android.py sdk_legacy): the pair is one copy. It is counted once, kept and deleted together, and its key counts only with the tool sets its `with`
rows name, so those rows follow the history too: each names a covered tool set of the history that has the copy, and each such tool set has its row."""
import hashlib
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import oscaps
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
TOOLS = REPO / 'dm/tools'
EQUIV = TOOLS / 'rewriter_equiv'
sys.path.insert(0, str(REPO / 'scripts'))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import pack_android  # noqa: E402

MAX_PER_FILE = 8    # copies of one REWRITER file
MAX_VARIANTS = 256  # combinations of copies: RewriteKey.keys and rewrite_keys hash each module once per combination

try:
    import capstone
    HAVE_REWRITER = capstone.cs_version()[0] == 5
except ImportError: HAVE_REWRITER = False


def git(*a, inp=None, repo=None):   # bytes in and out: a text-mode pipe on Windows sends '\r\n', and git reads each name with a '\r'
    r = subprocess.run(['git', '-C', str(repo or REPO), *a], input=None if inp is None else inp.encode('utf-8'), capture_output=True)
    return r.stdout.decode('utf-8').replace('\r\n', '\n') if r.returncode == 0 else None


def copies():
    """{blob id: copy name} of the folder's <REWRITER file>.<commit> files (a companion's code copy among them, not the companion)"""
    out = {}
    for p in sorted(EQUIV.iterdir()) if EQUIV.is_dir() else []:
        if p.name.rsplit('.', 1)[0] in pack_android.REWRITER:
            out[hashlib.sha1(b'blob %d\0' % p.stat().st_size + p.read_bytes()).hexdigest()] = p.name
    return out


def companion(name):
    """The data companion's name of copy name (sdk_patches.py.<commit>: sdk_patches.tsv.<commit>), None for a copy without one"""
    f, _, c = name.rpartition('.')
    if f != pack_android.SDK_CODE: return None
    d = f'{pack_android.SDK_DATA}.{c}'
    return d if (EQUIV / d).is_file() else None


def code_of(name):
    """The code copy a companion's name belongs to (sdk_patches.tsv.<commit>: sdk_patches.py.<commit>), None for any other name"""
    f, _, c = name.rpartition('.')
    return f'{pack_android.SDK_CODE}.{c}' if f == pack_android.SDK_DATA else None


def with_rows(name):
    """[{REWRITER file: SHA-256}] of the `with` rows of a code copy's companion"""
    out = []
    for row in (EQUIV / companion(name)).read_bytes().split(b'\n'):
        c = row.split(b'\t')
        if c[0] == b'with': out.append(dict(x.decode('latin-1').partition('=')[::2] for x in c[1:]))
    return out


def variants(names):
    """How many tool sets the copies names (folder names) make the key hash: every combination of the plain copies, and one per `with` row of a companion
    pair (pack_android.py rewrite_keys)"""
    per, extra = {}, 0
    for n in names:
        if code_of(n): continue
        if companion(n): extra += len(with_rows(n)); continue
        per[n.rsplit('.', 1)[0]] = per.get(n.rsplit('.', 1)[0], 0) + 1
    out = 1
    for k in per.values(): out *= 1 + k
    return out + extra


_HISTORY = []
def history_sets(repo=None, kept=None):
    """[(tool set as {file: copy name or None for the current file}, the commits that have it)] of the covered tool sets of the history (each commit of
    HEAD's history and each tag's commit), or a reason to skip. repo and kept ({blob id: copy name}, copies()) for another tree (test_history_rule)"""
    if repo is None and _HISTORY: return _HISTORY[0]
    g = lambda *a, inp=None: git(*a, inp=inp, repo=repo)
    if g('rev-parse', '--is-shallow-repository') != 'false\n':
        out = 'no full git history'
    else:
        commits = (g('rev-list', 'HEAD') or '').split()
        commits += (g('for-each-ref', '--format=%(*objectname) %(objectname)', 'refs/tags') or '').split()   # a tag's commit (an annotated tag's first)
        commits = [c for c in dict.fromkeys(commits) if c]
        names = pack_android.REWRITER
        asked = ''.join(f'{c}:dm/tools/{f}\n' for c in commits for f in names)
        got = (g('cat-file', '--batch-check=%(objectname) %(objecttype)', inp=asked) or '').splitlines()
        cur = {f: (g('rev-parse', f'HEAD:dm/tools/{f}') or '').strip() for f in names}
        kept, sets = copies() if kept is None else kept, {}
        for i, c in enumerate(commits):
            blobs = [b.split()[0] for b in got[i * len(names):(i + 1) * len(names)]]
            rows = got[i * len(names):(i + 1) * len(names)]
            if len(rows) != len(names) or any(not r.endswith(' blob') for r in rows): continue   # no commit (a tag of a tree, a blob) or a file missing
            if all(b == cur[f] or b in kept for f, b in zip(names, blobs)):
                sets.setdefault(tuple(None if b == cur[f] else kept[b] for f, b in zip(names, blobs)), []).append(c)
        out = [(dict(zip(names, s)), cs) for s, cs in sets.items()]
    if repo is None: _HISTORY.append(out)
    return out


def stale_copies(sets, names):
    """The copies of names (copy names) that complete no tool set of sets (history_sets), each companion after them"""
    used = {n for s, _ in sets for n in s.values() if n}
    stale = sorted(set(names) - used)
    return stale + sorted(d for d in map(companion, stale) if d)   # a companion goes with its code copy


class Cap(unittest.TestCase):
    def test_count(self):
        per = {}
        for name in copies().values(): per[name.rsplit('.', 1)[0]] = per.get(name.rsplit('.', 1)[0], 0) + 1   # a companion pair once, as its code copy
        for f, n in per.items(): self.assertLessEqual(n, MAX_PER_FILE, f'{n} copies of {f}: delete the one whose tools are the oldest (its packs rewrite)')
        v = variants(p.name for p in EQUIV.iterdir()) if EQUIV.is_dir() else 1
        self.assertLessEqual(v, MAX_VARIANTS, f'{v} combinations of copies: every module is hashed once per combination')

    def test_every_copy_completes_a_tool_set(self):
        sets = history_sets()
        if isinstance(sets, str): self.skipTest(sets)
        self.assertEqual(stale_copies(sets, copies().values()), [], 'kept copies that complete the tools of no commit and no tag: delete them'
                                                                     ' (the other files they were current with are neither current nor kept, so no pack has a key they make count)')

    def test_history_rule(self):   # the rule on a scratch repository: a copy counts while some commit's whole tool set is current or kept, however old
        d = Path(tempfile.mkdtemp(prefix='rwequiv_hist_'))
        try:
            run = lambda *a: subprocess.run(['git', '-C', str(d), *a], capture_output=True, check=True)
            run('init', '-q'); run('config', 'user.email', 't@t'); run('config', 'user.name', 't'); run('config', 'commit.gpgsign', 'false')
            run('config', 'core.hooksPath', str(d / '.git/no-hooks'))   # a scratch repository: none of the user's global hooks
            (d / 'dm/tools').mkdir(parents=True)
            blob = lambda b: hashlib.sha1(b'blob %d\0' % len(b) + b).hexdigest()
            def commit(msg, **files):
                for f in pack_android.REWRITER: (d / 'dm/tools' / f).write_bytes(files.get(f.split('.')[0], b'same ' + f.encode() + b'\n'))
                run('add', '-A'); run('commit', '-q', '-m', msg)
            commit('one', patch_nso=b'a\n', nso=b'x\n')
            run('tag', 'v0.1.0-1')
            commit('two', patch_nso=b'b\n', nso=b'x\n')
            commit('three', patch_nso=b'c\n', nso=b'y\n')   # current: patch_nso c, nso y
            kept = {blob(b'a\n'): 'patch_nso.py.aaaaaaaaaaaa', blob(b'b\n'): 'patch_nso.py.bbbbbbbbbbbb', blob(b'z\n'): 'patch_nso.py.cccccccccccc'}
            sets = history_sets(d, kept)
            self.assertIsInstance(sets, list, sets)
            # nso.py x is neither current nor kept: the first two commits' tools are no covered set, their patch_nso.py copies complete nothing; a copy of
            # bytes no commit had never does
            self.assertEqual(stale_copies(sets, kept.values()), sorted(kept.values()))
            kept[blob(b'x\n')] = 'nso.py.dddddddddddd'
            sets = history_sets(d, kept)
            self.assertEqual(stale_copies(sets, kept.values()), ['patch_nso.py.cccccccccccc'])   # the oldest commit's set counts as much as the newest's
            self.assertIn(({**{f: None for f in pack_android.REWRITER}, 'patch_nso.py': 'patch_nso.py.aaaaaaaaaaaa', 'nso.py': 'nso.py.dddddddddddd'},),
                          [(s,) for s, _ in sets])
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def test_companion_with_rows_are_the_history(self):
        sets = history_sets()
        if isinstance(sets, str): self.skipTest(sets)
        for name in filter(companion, copies().values()):
            sha = {f: {hashlib.sha256((TOOLS / f).read_bytes()).hexdigest(): None} for f in pack_android.REWRITER}
            for n in copies().values():
                if n != name and not companion(n): sha[n.rsplit('.', 1)[0]][hashlib.sha256((EQUIV / n).read_bytes()).hexdigest()] = n
            rows = [tuple(sha[f].get(r.get(f, ''), '?') if f != pack_android.SDK_CODE else name for f in pack_android.REWRITER) for r in with_rows(name)]
            want = {tuple(s[f] for f in pack_android.REWRITER) for s, _ in sets if s[pack_android.SDK_CODE] == name}
            self.assertEqual(sorted(set(rows) - want, key=str), [], f'{companion(name)}: `with` rows of no covered tool set of the history (a copy they'
                                                                    ' name is gone): delete them')
            self.assertEqual(sorted(want - set(rows), key=str), [], f'{companion(name)}: covered tool sets of the history with {name} and no `with` row:'
                                                                    ' the keys their packs carry do not count; add the rows')
            self.assertEqual(len(rows), len(set(rows)), f'{companion(name)}: a `with` row twice')

    def test_folder_names(self):
        for p in EQUIV.iterdir() if EQUIV.is_dir() else []:
            self.assertRegex(p.name, r'^(.+)\.[0-9a-f]{12}$')
            if code_of(p.name):   # a companion: only beside its code copy, which is a copy of a REWRITER file
                self.assertTrue((EQUIV / code_of(p.name)).is_file(), f'{p.name} without {code_of(p.name)}: delete it with its code copy, never alone')
                self.assertIn(pack_android.SDK_CODE, pack_android.REWRITER, p.name)
            else: self.assertIn(p.name.rsplit('.', 1)[0], pack_android.REWRITER, p.name)

    def test_companion_rule(self):   # the pairing on a scratch folder: one copy, counted once, its rows add tool sets, never multiply them
        global EQUIV
        saved, d = EQUIV, Path(tempfile.mkdtemp(prefix='rwequiv_cmp_'))
        try:
            EQUIV = d
            (d / 'patch_nso.py.aaaaaaaaaaaa').write_text('a\n', encoding='utf-8', newline='')
            (d / 'patch_nso.py.bbbbbbbbbbbb').write_text('b\n', encoding='utf-8', newline='')
            (d / 'sdk_patches.py.cccccccccccc').write_text('c\n', encoding='utf-8', newline='')
            self.assertIsNone(companion('sdk_patches.py.cccccccccccc'))   # alone: a plain copy of sdk_patches.py
            self.assertEqual(variants(p.name for p in d.iterdir()), 3 * 2)
            (d / 'sdk_patches.tsv.cccccccccccc').write_text('format\t1\nwith\tpatch_nso.py=1\nwith\tpatch_nso.py=2\n', encoding='utf-8', newline='')
            self.assertEqual(companion('sdk_patches.py.cccccccccccc'), 'sdk_patches.tsv.cccccccccccc')
            self.assertEqual(code_of('sdk_patches.tsv.cccccccccccc'), 'sdk_patches.py.cccccccccccc')
            self.assertIsNone(companion('patch_nso.py.aaaaaaaaaaaa'))
            self.assertNotIn('sdk_patches.tsv.cccccccccccc', copies().values())   # no copy of its own: no per-file count, no history entry
            self.assertEqual(len(with_rows('sdk_patches.py.cccccccccccc')), 2)
            self.assertEqual(variants(p.name for p in d.iterdir()), 3 + 2)
        finally:
            EQUIV = saved
            shutil.rmtree(d, ignore_errors=True)


# ---- the synthetic modules: each rewritten by the current files and by each covered tool set of the history ----
NOP, RET = 0xd503201f, 0xd65f03c0


def corpus():
    from test_nso import make_nso
    from test_nso_match import image, caller
    from test_exclusive_window import WORDS as EXCLUSIVE
    x18 = [0xaa0003f2, 0xf9400641, 0x91000652, 0xf9000252, RET]   # mov x18, x0; ldr x1, [x18, #8]; add x18, x18, #1; str x18, [x18]; ret
    tls = [0xd53bd060, 0xf9400000, 0xd4000a01, RET]               # mrs x0, tpidrro_el0; ldr x0, [x0]; svc #0x50; ret
    from test_unity_tsb import unity_2018_module
    from test_spin_waits import SHORT
    mods = {'spin_short': {0x100: SHORT, 0x200: list(EXCLUSIVE)}, 'exclusive': {0x100: list(EXCLUSIVE)}, 'x18': {0x100: x18, 0x200: caller(0x200, 0x100)}, 'tls': {0x100: tls, 0x300: [NOP, 0xd53bd040, RET]}}
    raws = {name: image(fns) for name, fns in mods.items()}
    raws['unity2018'] = unity_2018_module()[0]   # the ThreadedStreamBuffer rule on a Unity 2018 module with no profile row (test_unity_tsb.py)
    from test_ue3_task_ring import ring_module
    raws['ue3_ring'] = ring_module()   # the task ring rule on a module with both halves of the ring, no profile row (test_ue3_task_ring.py)
    from test_ue3_gmalloc import gmalloc_module
    raws['ue3_gmalloc'] = gmalloc_module()   # the GMalloc setup rule on a main with UE3's setup, no profile row (test_ue3_gmalloc.py)
    return {name: make_nso((raw[:0x1000], raw[0x1000:0x3000], raw[0x3000:])) for name, raw in raws.items()}


def rewrite(tools, name, nso, work):
    """{output file: bytes} of patch_nso.py in tools on the module (build_src.sha256 left out: it names the files), or the error"""
    src = work / f'{name}.nso'; src.write_bytes(nso)
    out = work / name; out.mkdir()
    r = subprocess.run([sys.executable, str(tools / 'patch_nso.py'), str(src), str(out), 'main', '--target', 'android'],
                       env=dict(os.environ, DM_GAME='', DM_REWRITE_J='1'), capture_output=True, text=True, timeout=300)
    if r.returncode: return f'exit {r.returncode}: {(r.stdout + r.stderr)[-400:]}'
    return {p.name: p.read_bytes() for p in sorted(out.iterdir()) if p.name != 'build_src.sha256'}


@unittest.skipUnless(HAVE_REWRITER, 'the rewriter needs Capstone 5')
class Proof(unittest.TestCase):
    def setUp(self):
        self.t = Path(tempfile.mkdtemp(prefix='rwequiv_'))
        self.mods = corpus()

    def tearDown(self): shutil.rmtree(self.t, ignore_errors=True)

    def current(self):
        w = self.t / 'current'; w.mkdir()
        return {n: rewrite(TOOLS, n, b, w) for n, b in self.mods.items()}

    def test_the_modules_are_rewritten(self):
        for n, got in self.current().items():
            self.assertIsInstance(got, dict, f'{n}: {got}')
            self.assertNotEqual(got['main.patched.bin'], got['main.orig.bin'], f'{n}: nothing rewritten, the module proves nothing')
            rows = [l for l in got['main.changed.tsv'].splitlines() if l and not l.startswith(b'#')]   # a word changed in place (unity2018's ldar) has no site row
            self.assertTrue(got['main.sites.tsv'].strip() or rows, n)

    @unittest.skipUnless(oscaps.CAN_SYMLINK, 'makes symlinks (Windows: admin or Developer Mode)')
    def test_every_covered_tool_set_rewrites_the_same(self):
        sets = history_sets()
        sets = [] if isinstance(sets, str) else list(sets)
        # and each copy alone in the current file's place, a combination the key takes too (rewrite_keys hashes every combination of copies): a copy no
        # covered tool set uses (Cap names it) still fails here when it rewrites differently. Without history these are the only sets
        alone = {tuple(sorted((f, n) for f, n in s.items() if n)) for s, _ in sets}
        sets += [({n.rsplit('.', 1)[0]: n}, []) for n in copies().values() if ((n.rsplit('.', 1)[0], n),) not in alone]
        want = self.current()
        for i, (s, cs) in enumerate(sets):
            swap = {f: n for f, n in s.items() if n}
            if not swap: continue
            root = self.t / f'set{i}'
            shutil.copytree(TOOLS, root / 'dm/tools', ignore=shutil.ignore_patterns('tests', '__pycache__', 'rewriter_equiv'))
            os.symlink(REPO / 'dm/games', root / 'dm/games')
            for f, n in swap.items(): shutil.copyfile(EQUIV / n, root / 'dm/tools' / f)
            w = root / 'work'; w.mkdir()
            for name, nso in self.mods.items():
                with self.subTest(tools=sorted(swap.values()), module=name, commit=cs[0][:12] if cs else None):
                    self.assertEqual(rewrite(root / 'dm/tools', name, nso, w), want[name],
                                     'this tool set rewrites differently from the current files: it is no equivalent, delete its copy')


if __name__ == '__main__':
    unittest.main()
