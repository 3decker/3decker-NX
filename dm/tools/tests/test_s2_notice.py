#!/usr/bin/env python3
"""3DECKER-NX: the Switch 2 engine's notice (s2/android/NOTICE.md, assets/licenses/switch2-engine-NOTICE.md) names only texts that the APK carries: the copy rules of
nxLegalAssets (android/app/build.gradle) are applied here to the repository's files. It describes this app: its version, its source, and only what it ships."""
import re
import subprocess
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
ROOT, NOT_HERE = 'assets/licenses/third_party/s2/', '### In the source, not in this app'


def ant(pattern):
    """a Gradle include pattern as a regular expression over a path with /"""
    out = ''
    for part in re.split(r'(\*\*/|\*)', pattern): out += {'**/': '(?:.*/)?', '*': '[^/]*'}.get(part, re.escape(part))
    return re.compile(out + r'\Z')


def carried(gradle, files):
    """{path in the APK: the repository's file} of nxLegalAssets"""
    task = gradle[gradle.index("tasks.register('nxLegalAssets', Sync)"):]
    task = task[:task.index('\n}\n')]
    out = {}
    for m in re.finditer(r"from\((repo|new File\(repo, '([^']+)'\))\) \{(.*?)(?:\n    \}|\}\n)", task, re.S):
        base, body = m[2] or '', m[3]
        into = re.search(r"into '([^']+)'", body)[1]
        names = dict((a[1:-1].replace('\\', ''), b) for a, b in re.findall(r"rename '([^']+)', '([^']+)'", body))
        one = re.search(r"rename \{ '([^']+)' \}", body)
        wants = [ant(p) for line in re.findall(r'include (.+)', body) for p in re.findall(r"'([^']+)'", line)]
        for f in files:
            if f == base: rel = f.rsplit('/', 1)[-1]
            elif not base: rel = f
            elif f.startswith(base + '/'): rel = f[len(base) + 1:]
            else: continue
            if wants and not any(w.match(rel) for w in wants): continue
            head, _, name = rel.rpartition('/')
            name = one[1] if one else names.get(name, name)
            out[f'assets/{into}/' + (head + '/' if head else '') + name] = f
    return out


def named(notice):
    """the files the notice names as a text in the APK: the last column of its index, and every path that starts with assets/"""
    here = notice[:notice.index(NOT_HERE)]
    out = set(re.findall(r'`(assets/[^`]+)`', here))
    for row in re.findall(r'^\| .* \|$', here[here.index('## File index'):], re.M):
        for p in re.findall(r'`([^`]+)`', row.rstrip('| ').rsplit(' | ', 1)[1]): out.add(p if p.startswith('assets/') else ROOT + p)
    return out


class Notice(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.notice = (REPO / 's2/android/NOTICE.md').read_text(encoding='utf-8')
        cls.gradle = (REPO / 'android/app/build.gradle').read_text(encoding='utf-8')
        r = subprocess.run(['git', '-C', str(REPO), 'ls-files', '-co', '--exclude-standard'], capture_output=True, text=True, encoding='utf-8')
        cls.files = [f for f in r.stdout.splitlines() if (REPO / f).is_file()] if not r.returncode else [f.relative_to(REPO).as_posix() for f in REPO.rglob('*') if f.is_file()]
        cls.apk = carried(cls.gradle, cls.files)

    def test_every_named_text_is_in_the_apk(self):
        # what the module brings (assets/s2/: import_s2.py copies the assets of the engine's own build there), by the file it is made from
        module = {'assets/s2/licenses/nxformat.txt': 's2/android/app/src/main/assets/licenses/nxformat.txt', 'assets/s2/fonts/OFL.txt': 's2/dm/third_party/fonts/OFL.txt',
                  'assets/s2/pack/python.zip': None, 'assets/pack/python.zip': None}
        for f in module.values(): self.assertTrue(f is None or (REPO / f).is_file(), f)
        names = named(self.notice)
        self.assertGreater(len(names), 40)
        self.assertEqual(sorted(n for n in names if n not in self.apk and n not in module and not n.endswith('/')), [])

    def test_every_text_of_the_notices_folder_is_carried(self):
        have = set(self.apk.values())
        self.assertEqual([f for f in self.files if f.startswith('s2/android/notices/') and f not in have], [])
        self.assertIn(ROOT + 'ndk/NOTICE', self.apk)

    def test_describes_this_app(self):
        n = self.notice
        self.assertIn('3decker-NX @NX_VERSION@', n)
        self.assertIn("replace('@NX_VERSION@', nxVersion)", self.gradle)
        self.assertIn('https://github.com/3decker/3decker-NX', n[:n.index('## File index')])
        here = n[:n.index(NOT_HERE)]
        for gone in ('assets/npu/helper.apk', 'assets/companions', 'assets/gl/', 'assets/notices', 'Asterwake 2.0.0', 'releases/tag/v2.0.0', '**What ships in 2.0.0.**'): self.assertNotIn(gone, here)

    def test_credits_stay(self):
        for who in ('Link-248', 'seedds', 'igawa6', 'daniel-h-0', 'michaelisomer-cyber', 'pellaaa93', 'A-XIANGQAQ', 'EddizEge', 'mamcjr', 'Qualcomm', 'Powzix', 'StevenMXZ', 'The412Banner',
                    'lsfg-hexagon', 'Halide', 'tinygrad', 'Barlow', 'Zink', 'NXFormat', 'steinpdh', 'zrprod9-cmyk', 'Advanced Micro Devices'): self.assertIn(who, self.notice)


if __name__ == '__main__': unittest.main()
