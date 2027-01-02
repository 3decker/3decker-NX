"""Peanuts kits (.pnk), taken as unsigned build kits (BUILD-KITS.md "Peanuts kits"; dev.peanuts.build.PnkKit, KitRow).

The behaviour runs on the JVM (PnkKitJvmTest.java, with test_kits.py's stand-ins and made-up kits). The row of an added game is compared, on real games of
dm/games, with the one Gradle makes: build.gradle's own row code, run by Groovy (the jar of a Gradle already on this machine; skipped without one), and no
build. The made profile.bin comes from the packer's own tool."""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.append(str(HERE))
import test_kits  # noqa: E402  (its stand-ins)
import javarun  # noqa: E402

REPO, APP, BUILD = test_kits.REPO, test_kits.APP, test_kits.BUILD
JDK = shutil.which('javac') and shutil.which('java')
# Games of dm/games without a row of PnkKit.CODE_KEYS, between them most columns a data-only game can fill (presets, options, recommend, screen mode, readiness)
GAMES = 24


def groovy_jars():
    dists = Path(os.environ.get('GRADLE_USER_HOME') or Path.home() / '.gradle') / 'wrapper/dists'
    for lib in sorted(dists.glob('gradle-[78]*/*/*/lib'), reverse=True):
        jars = list(lib.glob('groovy-*.jar'))
        if jars:
            return os.pathsep.join(map(str, jars))
    return None


def code_keys():
    java = (BUILD / 'PnkKit.java').read_text(encoding='utf-8')
    return set(re.findall(r'"([a-z_0-9]+)"', re.search(r'CODE_KEYS = Arrays\.asList\(([^)]*)\)', java).group(1)))


def keys_of(folder):
    return {line.split('\t')[0].strip() for line in (folder / 'game.tsv').read_text(encoding='utf-8').splitlines() if line.strip() and not line.startswith('#')}


def data_only_games():
    """Real games a kit could add: no code rows, no patches, shader tables or not. Chosen to cover as many game.tsv keys as GAMES games can"""
    code = code_keys()
    games = [d for d in sorted((REPO / 'dm/games').iterdir())
             if (d / 'game.tsv').is_file() and not keys_of(d) & code and not (d / 'patches.py').exists() and not (d / 'patches.tsv').exists()
             and not (d / 'vk_delta.tsv').exists()]
    keys, picked, seen = {d: keys_of(d) for d in games}, [], set()
    for _ in range(GAMES):
        best = max((d for d in games if d not in picked), key=lambda d: (len(keys[d] - seen), (d / 'readiness.tsv').exists() and not any((p / 'readiness.tsv').exists() for p in picked), d.name))
        picked.append(best)
        seen |= keys[best]
    return [d.name for d in picked]


def compile_java(d, kits="remote"):
    for name, code in test_kits.STUBS.items():
        (d / 'src' / name).parent.mkdir(parents=True, exist_ok=True)
        code = code.replace('NX_KITS = "remote"', f'NX_KITS = "{kits}"').replace('NX_PROFILES = "", ', '').replace(
            'public final class BuildConfig { ', 'public final class BuildConfig { public static String NX_PROFILES = ""; ')   # an app update changes it
        (d / 'src' / name).write_text(code, encoding='utf-8', newline='')
    src = [d / 'src' / n for n in test_kits.STUBS]
    src += [BUILD / f'{n}.java' for n in ('Kits', 'ModKits', 'KitNotes', 'BuildListener', 'BuildLogBundle', 'BuildLog', 'ProfilePairs', 'PnkKit', 'KitRow')]
    src += [BUILD.parent / 'mods' / n for n in ('ModPort.java', 'PortInstall.java', 'ModStore.java', 'Bflan.java', 'Bflyt.java', 'Bntx.java', 'Msbt.java', 'Sarc.java')]
    src += [BUILD.parents[1] / 'nxnative/android' / n for n in ('CleanLog.java', 'Feedback.java', 'GpuStop.java', 'ExitNotice.java', 'NewLines.java', 'SendOnce.java', 'PackedTable.java', 'PackedPairs.java')]
    src += [APP / 'src/jvmtest/java/dev/peanuts/build' / n for n in ('PnkKitJvmTest.java', 'KitsJvmTest.java')]
    c = javarun.run(['javac', '-encoding', 'UTF-8', '-d', str(d / 'classes')] + [str(s) for s in src], capture_output=True, text=True)
    assert c.returncode == 0, c.stderr


@unittest.skipUnless(JDK, 'no JDK')
class PnkJvm(unittest.TestCase):
    def run_java(self, mode, bundled=False):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            compile_java(d, 'bundled' if bundled else 'remote')
            r = javarun.run(['java', '-cp', str(d / 'classes'), 'dev.peanuts.build.PnkKitJvmTest', mode, str(d)], capture_output=True, text=True, timeout=200)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(r.stdout.strip(), 'ok')

    def test_pnk_kits(self):
        self.run_java('remote')

    def test_an_app_that_brings_its_games(self):
        self.run_java('bundled', bundled=True)


@unittest.skipUnless(JDK and groovy_jars(), 'no JDK, or no Groovy of a Gradle on this machine')
class Row(unittest.TestCase):
    def test_as_gradle(self):
        """KitRow makes, byte for byte, the row build.gradle makes of the same game"""
        games = data_only_games()
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            compile_java(d)
            gradle = (APP / 'build.gradle').read_text(encoding='utf-8')
            part = gradle[gradle.index('def tsvRows ='):gradle.index('def lockOf =')]
            part = part[:part.index('def buildsOf')] + part[part.index('def buildsOf'):]
            # providers.exec is Gradle's: the same tool, run here
            part, n = re.subn(r"try \{ def r = providers\.exec \{.*?catch \(Exception e\) \{ 'unknown' \}", 'inputsOf(game)', part, flags=re.S)
            self.assertEqual(n, 1)
            script = d / 'rows.groovy'
            script.write_text(
                "class GradleException extends RuntimeException { GradleException(Object m) { super(m.toString()) } }\n"
                "def repo = new File(args[0])\n"
                f"def nxGames = [{', '.join(repr(g) for g in games)}]\n"
                "def python = args[2]\n"
                "def inputsOf = { String game -> def pb = new ProcessBuilder(python, new File(repo, 'dm/gfx/tools/dmsh_chain.py').path, '--inputs'); pb.environment().put('DM_GAME', game); pb.start().inputStream.text.trim() }\n"
                + part + "\nnew File(args[1]).setText(nxProfiles.replace('\\\\t', '\\t').replace('\\\\n', '\\n') + '\\n', 'UTF-8')\n", encoding='utf-8')
            r = javarun.run(['java', '-cp', groovy_jars(), 'groovy.ui.GroovyMain', '-c', 'UTF-8', str(script), str(REPO), str(d / 'gradle.tsv'), sys.executable],
                            capture_output=True, text=True, timeout=280)
            self.assertEqual(r.returncode, 0, r.stderr)
            r = javarun.run(['java', '-cp', str(d / 'classes'), 'dev.peanuts.build.PnkKitJvmTest', 'rows', str(d / 'java.tsv'), str(REPO / 'dm/games'), *games],
                            capture_output=True, text=True, timeout=200)
            self.assertEqual(r.returncode, 0, r.stderr)
            theirs = (d / 'gradle.tsv').read_text(encoding='utf-8').splitlines()
            ours = (d / 'java.tsv').read_text(encoding='utf-8').splitlines()
            self.assertEqual(len(ours), len(games))
            tested = (REPO / 'peanuts/speed-at-30.tsv').read_text(encoding='utf-8')
            for game, a, b in zip(games, ours, theirs):
                a, b = a.split('\t'), b.split('\t')
                self.assertEqual(len(a), len(b), game)
                for column, (x, y) in enumerate(zip(a, b)):
                    if column in (57, 58): continue   # from the README, which a kit does not bring
                    if column == 61 and game in tested: continue   # from peanuts/speed-at-30.tsv, the same
                    with self.subTest(game=game, column=column):
                        self.assertEqual(x, y)


class Profile(unittest.TestCase):
    def test_made_by_the_packers_tool(self):
        """An added game's profile.bin: the tool reads a game folder of data only"""
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / 'p.bin'
            r = subprocess.run([sys.executable, '-X', 'utf8', str(REPO / 'dm/peanuts/profile/gen_runtime_profile.py'), 'profile', data_only_games()[0], str(out)],
                               capture_output=True, text=True, timeout=120)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(out.read_bytes()[:4], b'RPNP')


class Wiring(unittest.TestCase):
    def test_wiring(self):
        sys.path.insert(0, str(REPO / 'dm/tools'))
        import env_switches
        java = (BUILD / 'PnkKit.java').read_text(encoding='utf-8')
        self.assertIn(f'static final int EPOCH = {env_switches.window()[1]};', java)
        service = (APP / 'src/ondevice/java/dev/nxnative/android/PackService.java').read_text(encoding='utf-8')
        self.assertLess(service.index('Kits.place(this'), service.index('PnkKit.makeProfile(this'))
        gradle = (APP / 'build.gradle').read_text(encoding='utf-8')
        for f in ('env_switches.tsv', 'env_gates_retired.tsv', 'gen_runtime_profile.py'):
            self.assertIn(f, gradle.split("tasks.register('nxPackTools'")[1].split('dm/games/$it')[0], f'tools.zip carries {f}')
        chain = (REPO / 'dm/gfx/tools/dmsh_chain.py').read_text(encoding='utf-8')
        row = (BUILD / 'KitRow.java').read_text(encoding='utf-8')
        names = lambda s: re.findall(r'[\w.]+\.tsv', s)
        self.assertEqual(names(re.search(r'INPUT_TABLES = \[([^\]]*)\]', chain).group(1)), names(re.search(r'INPUT_TABLES = \{([^}]*)\}', row).group(1)))


if __name__ == '__main__':
    unittest.main()
