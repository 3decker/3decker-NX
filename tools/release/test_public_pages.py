#!/usr/bin/env python3
"""3DECKER-NX: tools/release/public_pages.py on a small made-up repository, and its publish step against a bare repository in a temporary folder (no network)."""
import contextlib
import io
import pathlib
import subprocess
import sys
import tempfile
import unittest

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import public_pages as pp  # noqa: E402

PAGE = '<html>\n<p>por mano</p>\n<!-- news:begin -->\n<!-- news:end -->\n<footer>pie</footer>\n</html>\n'
README = ('# App\n| <!-- games:switch1 -->9<!-- /games --> games, <!-- games:switch2 -->9<!-- /games --> of Switch 2 |\nby hand\n'
          '<!-- news:begin -->\nold\n<!-- news:end -->\n<!-- versions:begin -->\n<!-- versions:end -->\nthe end\n')
ISSUE = {'number': 7, 'html_url': 'https://example.invalid/7', 'created_at': '2026-12-24T00:00:00Z', 'labels': [{'name': 'works'}],
         'body': '```text\nformat: 1\ncategory: works\nrating: 5\ngame: Some Game (0100000000010000)\nfps_avg: 60\n```\n'}


def git(*args, cwd):
    return subprocess.run(['git', *args], cwd=cwd, check=True, capture_output=True, text=True, encoding='utf-8').stdout.strip()


class PublicPages(unittest.TestCase):
    def test_stars_one_vote_each(self):
        """The last opinion of an installation counts (voter mark); the older app's have none and count one each; by chip, by version and by problem"""
        op = lambda s, gpu, app, voter='', why='': (f'```text\nformat: 1\ncategory: opinion\nstars: {s}\n{why and "problem: " + why + chr(10)}app: 3decker-NX {app} standard\ngpu: {gpu}\n```\n\n'
                                                    f'<!-- opinion 0a1b 2c3d -->\n{voter and f"<!-- voter {voter} -->"}\n')
        st = pp.player_stars
        n = st.count([op(1, 'Mali-G68', '1.8.6', 'aa', 'slow'), op(5, 'Mali-G68', '1.8.7', 'aa'), op(3, 'Adreno 810', '1.8.6', 'bb', 'crash'), op(4, 'Adreno 830', '1.8.5'), op(4, 'Adreno 830', '1.8.5')])
        self.assertEqual([n[k] for k in '54321'], [1, 2, 1, 0, 0])
        self.assertEqual((n['gpu mali 5'], n['gpu adreno 3'], n['gpu fast 4'], n['why crash'], 'why slow' in n, 'gpu mali 1' in n), (1, 1, 2, 1, False, False))
        self.assertEqual([st.kind(g) for g in ('Adreno 750', 'Adreno 825', 'Adreno 735', 'Mali-G720-Immortalis MC12', 'PowerVR D-Series', 'ANGLE ((Samsung Xclipse 960) on Vulkan 1.4)')],
                         ['fast', 'fast', 'adreno', 'mali', 'mali', 'other'])
        n = st.count([op(4, 'Adreno 750', '1.8.6', f'{i:02x}') for i in range(20)] + [op(1, 'Mali-G68', '1.8.10', 'ff', 'start')])
        st.write(self.repo / 'docs/stars.tsv', n, '2026-12-28')
        r = st.read(self.repo)
        self.assertEqual((r['newest'], r['kinds'], r['problems'], r['total']), (('1.8.6', '4.0', 20), [('fast', '4.0', 20), ('mali', '1.0', 1)], [('start', 1)], 21))
        text = pp.readme_stars(r)
        for want in ('Version 1.8.6 alone: **4.0 out of 5**, from 20', '| Mali and PowerVR | 1.0 | 1 |', '| A game does not open | 1 |'):
            self.assertIn(want, text)
        self.assertIn('Solo de la versión 1.8.6: 4.0 de 5, con 20 opiniones.', pp.site_stars(r))

    def test_stars(self):
        op = lambda s, r='': f'### x\n\nwords\n\n```text\nformat: 1\ncategory: opinion\nstars: {s}\n{r}app: a\n```\n\n<!-- opinion 0a1b 2c3d -->\n'
        n = pp.player_stars.count([op(5, 'recommend: yes\n'), op(5), op(4, 'recommend: maybe\n'), op(1, 'recommend: no\n'), op(9), 'a comment by hand, stars: 5', op(5).split('<!--')[0]])
        self.assertEqual({'5': 2, '4': 1, '3': 0, '2': 0, '1': 1, 'yes': 1, 'maybe': 1, 'no': 1}, n)
        marks = '\n<!-- stars:begin -->\nold\n<!-- stars:end -->\n'
        self.assertIn('old', pp.site(self.repo, '2.0.0', PAGE + marks))   # no figures yet: as it was
        (self.repo / 'docs').mkdir(exist_ok=True)
        pp.player_stars.write(self.repo / 'docs/stars.tsv', n, '2026-12-25')
        self.put('README.md', README + marks)
        text = pp.readme(self.repo, '2.0.0')
        self.assertIn('**★ 3.8 out of 5**, from 4 opinions sent from the app up to 2026-12-25. **1 of the 3 people**', text)
        self.assertIn('| ★☆☆☆☆ | 1 |', text)
        page = pp.site(self.repo, '2.0.0', PAGE + marks)
        for want in ('3.8 de 5 estrellas', '3.8 out of 5 stars', '3,8 de 5 estrelas', 'hasta el 25/12/2026'):
            self.assertIn(want, page)
        self.assertEqual(PAGE.count('stars'), pp.site(self.repo, '2.0.0', PAGE).count('stars'))   # a page without the marks

    def setUp(self):
        t = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(t.cleanup)
        self.repo = pathlib.Path(t.name) / 'work'
        self.bare = pathlib.Path(t.name) / 'github.git'
        self.put('changes/versions.tsv', '# version\tdate\n2.1.0\t-\n' + ''.join(f'{v}\t2026-12-{d}\n' for v, d in
                 (('2.0.0', 24), ('1.6.0', 23), ('1.5.0', 22), ('1.4.0', 21), ('1.3.0', 20), ('1.2.0', 19), ('1.1.0', 18))))
        self.put('docs/whats-new.tsv', '# c\n2.0.0\tes\tNuevo <b> y **más**\n2.0.0\ten\tNew & more\n2.0.0\tpt\tNovo\n'
                 + ''.join(f'{v}\ten\tText {v}\n' for v in ('1.6.0', '1.5.0', '1.4.0', '1.3.0', '1.2.0', '1.1.0')))
        self.put('android/app/src/main/assets/3decker-nx/games.tsv', '# h\nid\tconsole\tname\na\tSwitch 1\tA\nb\tSwitch 1\tB\nc\tSwitch 2\tC\n')
        self.put('tools/compat/team_tested.md', '## Tested\n\n| Game | What | App |\n|---|---|---|\n| A | 60 fps | 2.0.0 |\n')
        self.put('README.md', README)

    def put(self, name, text):
        f = self.repo / name
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(text, encoding='utf-8', newline='\n')

    def remote(self, page=PAGE):
        """A bare 'GitHub' with the two branches, the site with another file"""
        git('init', '-q', '--bare', str(self.bare), cwd=self.repo)
        git('init', '-q', '-b', 'main', cwd=self.repo)
        for k, v in (('user.name', 't'), ('user.email', 't@example.invalid'), ('core.autocrlf', 'true'), ('core.hooksPath', 'none')):
            git('config', k, v, cwd=self.repo)
        git('remote', 'add', 'origin', str(self.bare), cwd=self.repo)
        for branch, files in (('gh-pages', {'index.html': page, 'icon.png': 'png'}), ('compatibility', {'COMPATIBILITY.md': 'old\n'})):
            seed = self.repo.parent / branch
            seed.mkdir()
            git('init', '-q', '-b', branch, cwd=seed)
            for k, v in files.items():
                (seed / k).write_text(v, encoding='utf-8', newline='\n')
            git('add', '-A', cwd=seed)
            git('-c', 'user.name=t', '-c', 'user.email=t@example.invalid', 'commit', '-q', '-m', 'seed', cwd=seed)
            git('push', '-q', str(self.bare), branch, cwd=seed)

    def publish(self, push, **k):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            bad = pp.publish(self.repo, '2.0.0', push, issues=k.pop('issues', [ISSUE]), **k)
        return bad, out.getvalue()

    def tip(self, branch):
        return git('rev-parse', branch, cwd=self.bare)

    def test_readme(self):
        t = pp.readme(self.repo, '2.0.0')
        self.assertIn('-->2<!-- /games --> games, <!-- games:switch2 -->1<!-- /games -->', t)
        self.assertIn('**2.0.0** (2026-12-24): New & more', t)
        self.assertNotIn('old', t)
        self.assertIn('by hand\n', t)
        self.assertTrue(t.endswith('the end\n'))
        self.assertIn('Older versions (2)', t)
        self.assertLess(t.index('Text 1.3.0'), t.index('<details>'))
        self.assertGreater(t.index('Text 1.2.0'), t.index('<details>'))
        self.put('README.md', t)
        self.assertEqual(t, pp.readme(self.repo, '2.0.0'), 'a second run changes nothing')

    def test_missing_mark_or_text_stops(self):
        with self.assertRaisesRegex(pp.Stop, 'no date for 2.1.0'):
            pp.readme(self.repo, '2.1.0')
        with self.assertRaisesRegex(pp.Stop, 'no es, pt text for 1.6.0'):
            pp.readme(self.repo, '1.6.0')
        self.put('README.md', README.replace('<!-- versions:end -->', ''))
        with self.assertRaisesRegex(pp.Stop, 'versions:begin'):
            pp.readme(self.repo, '2.0.0')

    def test_site(self):
        t = pp.site(self.repo, '2.0.0', PAGE)
        self.assertIn('Nuevo &lt;b&gt; y <b>más</b>', t)
        self.assertIn('<div data-only="en" lang="en" hidden>', t)
        self.assertIn('<div data-only="es" lang="es">', t)
        self.assertIn('<p>por mano</p>', t)
        self.assertEqual(t, pp.site(self.repo, '2.0.0', t))

    def test_check(self):
        self.remote()
        self.assertEqual(1, len(pp.check(self.repo, '2.0.0')), 'only README.md')
        self.put('README.md', pp.readme(self.repo, '2.0.0'))
        self.assertEqual([], pp.check(self.repo, '2.0.0'))
        self.put('tools/compat/team_tested.md', '| A | 60 fps | 1.6.0 |\n')
        self.assertIn('no run of 2.0.0', pp.check(self.repo, '2.0.0')[0])
        self.put('tools/compat/team_tested.md', '<!-- 2.0.0: no runs -->\n')
        self.assertEqual([], pp.check(self.repo, '2.0.0'))

    def test_check_site_without_marks(self):
        self.remote(page='<html></html>\n')
        self.put('README.md', pp.readme(self.repo, '2.0.0'))
        self.assertIn('index.html', pp.check(self.repo, '2.0.0')[0])

    def test_publish(self):
        self.remote()
        before = {b: self.tip(b) for b in ('gh-pages', 'compatibility')}
        bad, out = self.publish(False)
        self.assertEqual([], bad)
        self.assertIn('add --push', out)
        self.assertEqual(before, {b: self.tip(b) for b in before}, 'a dry run pushes nothing')
        self.assertEqual([], self.publish(True)[0])
        self.assertEqual('icon.png\nindex.html', git('ls-tree', '--name-only', 'gh-pages', cwd=self.bare))
        self.assertIn('New &amp; more', git('show', 'gh-pages:index.html', cwd=self.bare))
        self.assertIn('Some Game', git('show', 'compatibility:COMPATIBILITY.md', cwd=self.bare))
        for b, old in before.items():
            self.assertEqual(old, git('rev-parse', f'{b}~1', cwd=self.bare), 'one commit on top')
        after = {b: self.tip(b) for b in before}
        bad, out = self.publish(True)
        self.assertEqual(([], 2), (bad, out.count('is up to date')))
        self.assertEqual(after, {b: self.tip(b) for b in before})

    def test_one_failure_leaves_the_other(self):
        self.remote(page='<html></html>\n')
        bad, out = self.publish(True)
        self.assertEqual(['site'], bad)
        self.assertIn('run again: python -I tools/release/public_pages.py publish --version 2.0.0 --only site --push', out)
        self.assertIn('Some Game', git('show', 'compatibility:COMPATIBILITY.md', cwd=self.bare))

    def test_no_reports_keeps_the_list(self):
        self.remote()
        old = self.tip('compatibility')
        self.assertEqual(['list'], self.publish(True, issues=[])[0])
        self.assertEqual(old, self.tip('compatibility'))

    def test_hand_made_page(self):
        self.remote(page='<html></html>\n')
        f = self.repo / 'new.html'
        f.write_text(PAGE.replace('por mano', 'otra'), encoding='utf-8')
        self.assertEqual([], self.publish(True, only='site', page=str(f))[0])
        self.assertIn('otra', git('show', 'gh-pages:index.html', cwd=self.bare))


if __name__ == '__main__':
    unittest.main()
