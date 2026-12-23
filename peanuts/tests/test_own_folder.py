"""The app's own games folder (3decker-NX/Games, dev.peanuts.folders.OwnFolder): its logic on the JVM (OwnFolderJvmTest; skipped without a JDK), and against the
sources: it is made only by a tap, with All files access, and nothing puts it back once the player takes it off the list."""
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.append(str(REPO / 'dm/tools/tests'))
import javarun  # noqa: E402  (UTF-8 javac/java and a timeout on every OS)

APP = REPO / 'android/app/src'
JAVA = APP / 'main/java'
PEANUTS = JAVA / 'dev/peanuts'


def src(rel):
    return (JAVA / rel).read_text(encoding='utf-8')


def between(text, start, end):
    i = text.index(start)
    return text[i:text.index(end, i)]


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class Jvm(unittest.TestCase):
    def test_jvm(self):
        with tempfile.TemporaryDirectory(prefix='ownfolder_') as t:
            out, work = Path(t) / 'out', Path(t) / 'work'
            out.mkdir()
            work.mkdir()
            javarun.run(['javac', '-encoding', 'UTF-8', '-Xlint:all', '-Werror', '-d', str(out), str(PEANUTS / 'folders/FolderList.java'),
                         str(PEANUTS / 'folders/OwnFolder.java'), str(APP / 'jvmtest/java/dev/peanuts/folders/OwnFolderJvmTest.java')], check=True)
            r = javarun.run(['java', '-cp', str(out), 'dev.peanuts.folders.OwnFolderJvmTest', str(work)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertRegex(r.stdout, r'^ok \d+')


class Wiring(unittest.TestCase):
    def test_only_by_a_tap(self):
        """Made in one place, called from the two buttons' listeners only: a start, a scan or a resume never brings it back"""
        uses = {}
        for f in JAVA.rglob('*.java'):
            text = f.read_text(encoding='utf-8')
            for what in ('OwnFolder.make(', 'OwnConsoles.add(', 'createOwn('):
                n = text.count(what)
                if n:
                    uses[(f.name, what)] = n
        self.assertEqual(uses, {('LibraryFolders.java', 'OwnFolder.make('): 1, ('LibraryFolders.java', 'OwnConsoles.add('): 1,
                                ('LibraryFolders.java', 'createOwn('): 2, ('SetupPage.java', 'createOwn('): 2})
        for rel in ('dev/peanuts/ui/LibraryFolders.java', 'dev/peanuts/ui/SetupPage.java'):
            text = src(rel)
            self.assertEqual(len(re.findall(r'v -> (?:LibraryFolders\.)?createOwn\(a\)', text)), text.count('createOwn(a)'), rel)

    def test_access(self):
        make = between(src('dev/peanuts/ui/LibraryFolders.java'), 'static void createOwn(Activity a) {', '\n    }\n')
        self.assertIn('Compat.allFiles()', make)
        self.assertIn('case NO_ACCESS:\n                LibrarySettings.askAccess(', make)
        games = between(src('dev/peanuts/ui/SetupPage.java'), 'private static void games(', '\n    }\n')
        self.assertIn('boolean own = dev.nxnative.android.Compat.allFiles() && LibraryFolders.ownOffered(a)', games, 'the setup asks for the access first')

    def test_nothing_is_moved_or_deleted(self):
        for rel in ('dev/peanuts/folders/OwnFolder.java', 'dev/nxnative/android/OwnConsoles.java'):
            self.assertNotRegex(src(rel), r'\.delete\(|renameTo\(|Files\.|nomedia', rel)


if __name__ == '__main__':
    unittest.main()
