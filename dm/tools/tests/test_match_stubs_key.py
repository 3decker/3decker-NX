"""The MATCH_STUBS change (Kirby's Dream Buffet) and Unravel Two's STUBS as a FRAME_STEP move the rewrite key of those two games only.

patch_nso.py and nso_match.py changed, and both are REWRITER files: every game's current key (pack_android.py rewrite_key) is new. Their bytes from before
(BEFORE, the a32 commit the change was made on) are kept in dm/tools/rewriter_equiv: for a game without MATCH_STUBS the rewrite is the same (nso_match.py
reads a trap word only for a stub, Image(traps=True)), so a pack made by BEFORE's tools still counts as current (rewrite_keys, the launcher's
RewriteKey.keys): no "quick update" on the phone. The two games' own patches.py changed, so their packs are not current and the fix goes in.

For every dm/games profile whose patch files and game.tsv build rows are BEFORE's: the key a pack made at BEFORE carries (BEFORE's tools, rewriter_equiv
and profile; made-up modules with the profile's build IDs) is one of the keys that count now, in pack_android.py and (a few profiles, with a JDK) in
RewriteKey.java. For the two games it is not. Needs the git history; skipped when BEFORE's copies have left rewriter_equiv (test_rewriter_equiv.py
Cap): then the packs of BEFORE's tools rewrite anyway."""
import io
import shutil
import subprocess
import sys
import tarfile
import tempfile
import types
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / 'scripts')); sys.path.insert(0, str(REPO / 'dm/games')); sys.path.insert(0, str(Path(__file__).resolve().parent))
import pack_android  # noqa: E402
import game  # noqa: E402

BEFORE = '57e8b22af5e0'
COPIES = ('patch_nso.py.a6a5bc20b798', 'nso_match.py.91ceb318e3d8')   # BEFORE's patch_nso.py and nso_match.py
MOVED = {'0100A8E016236000', '0100E5D00CC0C000'}   # Kirby's Dream Buffet (MATCH_STUBS), Unravel Two (STUBS → FRAME_STEP)
MODULES = ('main', 'sdk', 'subsdk0')
JVM_SAMPLE = ('0100A8E016236000', '0100E5D00CC0C000', '0100152000022000', '010049900F546000')   # the two, Mario Kart 8 Deluxe, Super Mario 3D All-Stars


def git(*a):
    r = subprocess.run(['git', '-C', str(REPO), *a], capture_output=True)
    return r.stdout if r.returncode == 0 else None


def nso(bid):   # a made-up module of this build ID: the key hashes its bytes, which are the same before and after
    b = bytearray(0x100); b[:4] = b'NSO0'; b[0x40:0x50] = bytes.fromhex(bid.ljust(32, '0')[:32]); return bytes(b)


def build_ids(g):
    out = {}
    for r in g.values('build'):
        for x in r[2:]:
            k, _, v = x.partition('=')
            if v: out.setdefault(k, v)
    return out


def profile_inputs(d):   # what of a profile the key reads
    rd = lambda n: (d / n).read_bytes() if (d / n).is_file() else None
    gt = rd('game.tsv')
    return rd('patches.py'), rd('patches.tsv'), pack_android.build_rows(gt) if gt is not None else None


class Scope(unittest.TestCase):
    BEFORE, COPIES, MOVED, JVM_SAMPLE = BEFORE, COPIES, MOVED, JVM_SAMPLE

    @classmethod
    def setUpClass(cls):
        if not all((pack_android.EQUIV / c).is_file() for c in cls.COPIES): raise unittest.SkipTest(f'{cls.COPIES} left rewriter_equiv: packs of {cls.BEFORE} rewrite anyway')
        tar = git('archive', '--format=tar', cls.BEFORE, 'dm/tools', 'dm/games')
        if tar is None: raise unittest.SkipTest(f'no commit {cls.BEFORE} (shallow clone?)')
        cls.t = Path(tempfile.mkdtemp(prefix='stubkey_'))
        cls.old = cls.t / 'before'
        with tarfile.open(fileobj=io.BytesIO(tar)) as f: f.extractall(cls.old, filter='data') if sys.version_info >= (3, 12) else f.extractall(cls.old)
        cls.mods = cls.t / 'mods'; cls.mods.mkdir()

    @classmethod
    def tearDownClass(cls): shutil.rmtree(cls.t, ignore_errors=True)

    def old_key(self, gid, m, src):   # the key a pack made at BEFORE carries: BEFORE's tools and profile, the formula of now (pack_android.py's, unchanged by this change)
        saved = pack_android.REPO, pack_android.EQUIV
        pack_android.REPO, pack_android.EQUIV = self.old, self.old / 'dm/tools/rewriter_equiv'
        try: return pack_android.rewrite_key(src, types.SimpleNamespace(dir=self.old / 'dm/games' / gid))
        finally: pack_android.REPO, pack_android.EQUIV = saved

    def cases(self):
        """(profile, module, module file, key at BEFORE, keys that count now) of each profile both trees have with the same inputs (the two games always)"""
        for d in sorted((REPO / 'dm/games').iterdir()):
            od = self.old / 'dm/games' / d.name
            if not (d / 'game.tsv').is_file() or not (od / 'game.tsv').is_file(): continue
            if d.name not in self.MOVED and profile_inputs(d) != profile_inputs(od): continue   # its own change since BEFORE: not this one's
            bids = build_ids(game.Game(d))
            for m in MODULES:
                if not bids.get(m): continue
                src = self.mods / m; src.write_bytes(nso(bids[m]))
                yield d.name, m, src, self.old_key(d.name, m, src), pack_android.rewrite_keys(src, types.SimpleNamespace(dir=d))

    def test_only_the_two_games_move(self):
        moved, kept, profiles = set(), 0, set()
        for gid, m, _, old, now in self.cases():
            profiles.add(gid)
            if old in now: kept += 1
            else: moved.add(gid)
        self.assertEqual(moved, self.MOVED, 'a profile whose pack of the earlier tools no longer counts as current, or one of the two that still does')
        self.assertGreater(len(profiles), 300, 'too few profiles compared')
        self.assertGreater(kept, 600)

    def test_the_launcher_agrees(self):
        try: import javarun
        except ImportError: self.skipTest('no javarun')
        if shutil.which('javac') is None: self.skipTest('no JDK')
        tree = self.t / 'apk'   # the APK's tools.zip as RewriteKey reads it: dm/tools/*.py and rewriter_equiv, the profiles' files
        shutil.copytree(REPO / 'dm/tools', tree / 'dm/tools', ignore=shutil.ignore_patterns('tests', '__pycache__'))
        for gid in self.JVM_SAMPLE: shutil.copytree(REPO / 'dm/games' / gid, tree / 'dm/games' / gid)
        classes = self.t / 'classes'
        if not classes.is_dir():
            src = REPO / 'android/app/src'
            javarun.run(['javac', '-d', str(classes), str(src / 'main/java/dev/nxnative/android/RewriteKey.java'), str(src / 'main/java/dev/nxnative/android/KeyCache.java'),
                         str(src / 'jvmtest/java/dev/nxnative/android/RewriteKeyJvmTest.java')], check=True, capture_output=True, text=True)
        seen = set()
        for gid, m, src, old, now in self.cases():
            if gid not in self.JVM_SAMPLE: continue
            r = javarun.run(['java', '-cp', str(classes), 'dev.nxnative.android.RewriteKeyJvmTest', str(tree), str(src), f'dm/games/{gid}/', m, *pack_android.REWRITER],
                            capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            java = r.stdout.split('\n')[:-1]
            self.assertEqual(java, now, f'{gid} {m}: RewriteKey.keys is not pack_android.py rewrite_keys')
            self.assertEqual(old in java, gid not in self.MOVED, f'{gid} {m}')
            seen.add(gid)
        self.assertEqual(seen, set(self.JVM_SAMPLE))


class Fixes180(Scope):
    """3DECKER-NX 1.8.0's code fixes (test_code_fixes_180.py): nso_match.py learnt to place a stub by a search (`locate`), which no other profile uses, so its bytes from before are
    kept too, and only the games with a fix are written again"""
    BEFORE, COPIES = '1336cdae2303', ('nso_match.py.744396a3ee34',)
    MOVED = {'0100000000010000', '01001F5010DFA000', '0100E95004038000', '0100F2C0115B6000', '0100FF500E34A000', '01007EF00011E000'}   # Odyssey, Legends: Arceus, Xenoblade 2, Tears of the Kingdom, Xenoblade DE, Breath of the Wild
    JVM_SAMPLE = ('0100000000010000', '0100F2C0115B6000', '0100152000022000', '0100A8E016236000')


class Fixes181(Scope):
    """3DECKER-NX 1.8.1's code fixes (test_code_fixes_181.py): patch_nso.py gives a matched stub that asks a zeroed page (stub.scratch), which only the two Kirby games use, so its
    bytes from before are kept too, and only the games with a fix are written again"""
    BEFORE, COPIES = 'e1d48e938', ('patch_nso.py.7ec58fbe24d8',)
    MOVED = {'01003D100E9C6000', '0100317013770000', '01004A600EC0A000', '01004D300C5AE000', '01006B601380E000'}   # The Witcher 3, Sparks of Hope, Fenyx Rising, Forgotten Land, Return to Dream Land Deluxe
    JVM_SAMPLE = ('01003D100E9C6000', '01004D300C5AE000', '0100152000022000', '0100A8E016236000')


class SpinShortLock190(Scope):
    """3DECKER-NX 1.9.0's pause for polls behind the short lock form (test_spin_short_lock.py): patch_nso.py and rwspin.c changed for every game, but the rule runs only where a profile
    names it, so patch_nso.py's bytes from before are kept too, and only Breath of the Wild is written again. The same for the rule acquire_exclusives of FIFA 23 and FIFA 18"""
    BEFORE, COPIES = '46cf9c178', ('patch_nso.py.64b37d2bf310',)   # 1.8.6
    MOVED = {'01007EF00011E000', '01001C8016B4E000', '0100F7B002340000'}
    JVM_SAMPLE = ('01007EF00011E000', '01001C8016B4E000', '0100152000022000', '0100F2C0115B6000', '0100A8E016236000')


class OddSpFrames204(Scope):
    """3DECKER-NX 2.0.4's stack frames of an odd size (test_sp_frame.py): patch_nso.py changed for every game, but the rule runs only where a profile names it, so its bytes from before
    are kept too, and only Civilization VII is written again"""
    BEFORE, COPIES = 'v2.0.3', ('patch_nso.py.bb78fc03d924',)
    MOVED = {'0100C3601518C000'}
    JVM_SAMPLE = ('0100C3601518C000', '0100152000022000', '01007EF00011E000', '0100A8E016236000')


if __name__ == '__main__':
    unittest.main()
