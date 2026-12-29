#!/usr/bin/env python3
"""3DECKER-NX: the project's public pages, kept up with each release: README.md (the front page), the download page (branch gh-pages, index.html) and the
compatibility list (branch compatibility, COMPATIBILITY.md). release.ps1 runs it; by hand it does the same.

Written by hand, never by this tool: docs/whats-new.tsv (what a version brought, es/en/pt), the "How we differ" texts of README.md and index.html, and the
team's own runs (tools/compat/team_tested.md). The tool only puts them, and the figures it can count, between their marks:

  README.md    <!-- games:switch1 -->N<!-- /games -->, <!-- games:switch2 -->N<!-- /games -->   games.tsv's rows (tools/compat/games_list.py)
               <!-- news:begin --> ... <!-- news:end -->            the version's text
               <!-- versions:begin --> ... <!-- versions:end -->    every version, the older ones folded
  both         <!-- stars:begin --> ... <!-- stars:end -->          the players' opinions of the app (docs/stars.tsv, tools/release/stars.py)
  index.html   <!-- news:begin --> ... <!-- news:end -->            the version's text in the three languages, and the figures

  python -I tools/release/public_pages.py update  [--version X.Y.Z]    writes README.md's marked parts (the newest dated version of changes/versions.tsv)
  python -I tools/release/public_pages.py check   [--version X.Y.Z]    exit 1, saying what is missing: README, texts, a team row, the download page's marks
  python -I tools/release/public_pages.py pages   [--version X.Y.Z] --out <folder>    makes COMPATIBILITY.md and index.html there, to look at
  python -I tools/release/public_pages.py publish [--version X.Y.Z] [--push] [--only site|list] [--page <index.html>]
               makes both and, only with --push, commits each on its branch of origin. Without --push it says what it would do. A branch that already has the
               page is left alone, so it can be run again after a failure. --page: publish this index.html (hand-made changes) instead of the live one.

It never touches the work tree or the current branch when it publishes: it makes the commit from the branch as GitHub has it, and never forces a push.
Python 3 standard library only.
"""
import argparse
import html
import json
import os
import pathlib
import re
import subprocess
import sys

REPO = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / 'tools/compat'))
import compat_table  # noqa: E402
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import stars as player_stars  # noqa: E402  (python -I leaves the script's folder out)

LANGS = ('es', 'en', 'pt')
SHOWN = 5   # versions of README's list that stay unfolded
TEXT_MAX = 420
WAIT = 300   # seconds for one git or gh call: a release never hangs on a page
REPORTS = ('repos/3decker/3decker-NX-reports/issues?labels=works&state=all&per_page=100', 'repos/3decker/3decker-NX/issues?labels=compatibility&state=all&per_page=100')
SITE_TITLE = {'es': 'Novedades de la versión {}', 'en': 'New in version {}', 'pt': 'Novidades da versão {}'}
SITE_GAMES = {'es': 'Tiene perfiles para {} juegos de Switch 1 y {} de Switch 2. No todos están probados: mira la {}.',
              'en': 'It has profiles for {} Switch 1 games and {} Switch 2 games. Not all of them are tested: see the {}.',
              'pt': 'Tem perfis para {} jogos de Switch 1 e {} de Switch 2. Nem todos foram testados: veja a {}.'}
SITE_LIST = {'es': 'lista de compatibilidad', 'en': 'compatibility list', 'pt': 'lista de compatibilidade'}
SITE_STARS = {'es': ('{} de 5 estrellas', '{} opiniones enviadas desde la app hasta el {}.', '{} de las {} personas que contestaron la recomendarían.', 'Léelas todas'),
              'en': ('{} out of 5 stars', '{} opinions sent from the app up to {}.', '{} of the {} people who answered would recommend it.', 'Read them all'),
              'pt': ('{} de 5 estrelas', '{} opiniões enviadas pelo app até {}.', '{} das {} pessoas que responderam a recomendariam.', 'Leia todas')}
STARS_KIND = {'fast': 'Fast Snapdragon (Adreno 740 and up)', 'adreno': 'Other Snapdragon (Adreno)', 'mali': 'Mali and PowerVR', 'other': 'Others (Samsung Xclipse)'}
STARS_WHY = {'start': 'A game does not open', 'slow': 'It runs slowly', 'crash': 'It closes by itself', 'picture': 'Picture or sound', 'hard': 'Hard to use', 'other': 'Something else'}
SITE_NEWEST = {'es': 'Solo de la versión {}: {} de 5, con {} opiniones.', 'en': 'Version {} alone: {} out of 5, from {} opinions.', 'pt': 'Só da versão {}: {} de 5, com {} opiniões.'}
STARS_URL = 'https://github.com/3decker/3decker-NX-reports/issues?q=label%3Aopinion'
LIST_URL = 'https://github.com/3decker/3decker-NX/blob/compatibility/COMPATIBILITY.md'


class Stop(Exception):
    """Something the person who releases has to do; its text says what"""


def read(path):
    return path.read_text(encoding='utf-8')


def dates(repo):
    """{version: date} of the published versions, newest first (changes/versions.tsv)"""
    out = {}
    for line in read(repo / 'changes/versions.tsv').splitlines():
        c = line.split('\t')
        if not line.startswith('#') and len(c) > 1 and re.fullmatch(r'\d{4}-\d\d-\d\d', c[1].strip()):
            out[c[0].strip()] = c[1].strip()
    return out


def news(repo):
    """{version: {language: text}} (docs/whats-new.tsv)"""
    out = {}
    for n, line in enumerate(read(repo / 'docs/whats-new.tsv').splitlines(), 1):
        if not line.strip() or line.startswith('#'):
            continue
        c = line.split('\t')
        if len(c) != 3 or c[1] not in LANGS or not c[2].strip():
            raise Stop(f'docs/whats-new.tsv line {n}: a row is version<TAB>es|en|pt<TAB>text')
        if c[1] in out.setdefault(c[0], {}):
            raise Stop(f'docs/whats-new.tsv line {n}: {c[0]} has two {c[1]} rows')
        out[c[0]][c[1]] = c[2].strip()
    return out


def figures(repo):
    """{'switch1': N, 'switch2': N}: the games the APK lists"""
    rows = [l.split('\t') for l in read(repo / 'android/app/src/main/assets/3decker-nx/games.tsv').splitlines() if l and not l.startswith('#')]
    return {k: sum(len(r) > 1 and r[1] == name for r in rows) for k, name in (('switch1', 'Switch 1'), ('switch2', 'Switch 2'))}


def text_of(repo, version):
    """The version's text in the three languages, or Stop"""
    t = news(repo).get(version, {})
    missing = [l for l in LANGS if l not in t]
    if missing:
        raise Stop(f'docs/whats-new.tsv has no {", ".join(missing)} text for {version}: write what it brings, in a sentence or two for players')
    for l in LANGS:
        if len(t[l]) > TEXT_MAX:
            raise Stop(f'docs/whats-new.tsv: the {l} text of {version} has {len(t[l])} characters, {TEXT_MAX} at most')
    return t


def between(text, name, body, where):
    """text with what is between <!-- name:begin --> and <!-- name:end --> replaced by body"""
    a, b = f'<!-- {name}:begin -->', f'<!-- {name}:end -->'
    if text.count(a) != 1 or text.count(b) != 1 or text.index(a) > text.index(b):
        raise Stop(f'{where} must have {a} and {b} once each, in that order')
    return text[:text.index(a) + len(a)] + '\n' + body.strip('\n') + '\n' + text[text.index(b):]


def with_stars(repo, text, body, where):
    """text with the players' opinions between its stars marks: body(counts) makes them. Nothing without docs/stars.tsv or without the marks"""
    n = player_stars.read(repo)
    return between(text, 'stars', body(n), where) if n and '<!-- stars:begin -->' in text else text


def readme_stars(n):
    bars = '\n'.join(f'| {"★" * i}{"☆" * (5 - i)} | {n[str(i)]} |' for i in range(5, 0, -1))
    newest = f'\n\nVersion {n["newest"][0]} alone: **{n["newest"][1]} out of 5**, from {n["newest"][2]} opinions.' if n['newest'] else ''
    kinds = '\n\n| Graphics chip | Average | Opinions |\n|---|---|---|\n' + '\n'.join(f'| {STARS_KIND[k]} | {a} | {c} |' for k, a, c in n['kinds']) if n['kinds'] else ''
    why = '\n\n| Main problem, from those who gave 1 to 3 stars | Opinions |\n|---|---|\n' + '\n'.join(f'| {STARS_WHY[k]} | {c} |' for k, c in n['problems']) if n['problems'] else ''
    would = f' **{n["yes"]} of the {n["answered"]} people** who answered would recommend it to a friend, {n["maybe"]} said maybe and {n["no"]} said no.' if n['answered'] else ''
    return (f'## What players say\n\n**★ {n["average"]} out of 5**, from {n["total"]} opinions sent from the app up to {n["day"]}.{would} The bad ones count too, and each installation counts once from version 1.8.6 on: '
            f'[read them all]({STARS_URL}).{newest}\n\n<details>\n<summary>By stars and by phone</summary>\n\n| Stars | Opinions |\n|---|---|\n{bars}{kinds}{why}\n\n</details>')


# ---- README.md
def readme(repo, version):
    """README.md as it must be for version"""
    day, texts = dates(repo), news(repo)
    if version not in day:
        raise Stop(f'changes/versions.tsv has no date for {version}')
    text = read(repo / 'README.md')
    for key, n in figures(repo).items():
        text, found = re.subn(rf'(<!-- games:{key} -->)[^<]*(<!-- /games -->)', rf'\g<1>{n}\g<2>', text)
        if not found:
            raise Stop(f'README.md has no <!-- games:{key} -->N<!-- /games --> mark')
    text = with_stars(repo, text, readme_stars, 'README.md')
    text = between(text, 'news', f'**{version}** ({day[version]}): {text_of(repo, version)["en"]}', 'README.md')
    order = list(day)
    rows = [f'- **{v}** ({day[v]}): {texts[v]["en"]}' for v in order[order.index(version):] if 'en' in texts.get(v, {})]
    body = '\n'.join(rows[:SHOWN])
    if rows[SHOWN:]:
        body += f'\n\n<details>\n<summary><b>Older versions ({len(rows) - SHOWN})</b></summary>\n\n' + '\n'.join(rows[SHOWN:]) + '\n\n</details>'
    return between(text, 'versions', body, 'README.md')


# ---- The download page
def bold(text):
    return re.sub(r'\*\*(.+?)\*\*', r'<b>\1</b>', html.escape(text, quote=False))


def site_stars(n):
    out = []
    for l in LANGS:
        head, many, would, link = SITE_STARS[l]
        day = '/'.join(reversed(n['day'].split('-'))) if l != 'en' else n['day']
        average = n['average'] if l == 'en' else n['average'].replace('.', ',') if l == 'pt' else n['average']
        newest = ' ' + SITE_NEWEST[l].format(n['newest'][0], n['newest'][1].replace('.', ',') if l == 'pt' else n['newest'][1], n['newest'][2]) if n['newest'] else ''
        out += [f'      <div data-only="{l}" lang="{l}"{"" if l == "es" else " hidden"}>',
                f'        <h2><span aria-hidden="true">★</span> {head.format(average)}</h2>',
                f'        <p>{many.format(n["total"], day)}{" " + would.format(n["yes"], n["answered"]) if n["answered"] else ""}{newest} <a href="{STARS_URL}">{link}</a>.</p>',
                '      </div>']
    return '\n'.join(out)


def site(repo, version, page):
    """index.html with the version's news. Spanish shows without JavaScript; the page's script shows the reader's language ([data-only])"""
    t, n = text_of(repo, version), figures(repo)
    out = []
    for l in LANGS:
        link = f'<a href="{LIST_URL}">{SITE_LIST[l]}</a>'
        out += [f'      <div data-only="{l}" lang="{l}"{"" if l == "es" else " hidden"}>',
                f'        <h2>{SITE_TITLE[l].format(version)}</h2>',
                f'        <p>{bold(t[l])}</p>',
                f'        <p class="after">{SITE_GAMES[l].format(n["switch1"], n["switch2"], link)}</p>',
                '      </div>']
    page = with_stars(repo, page.replace('\r\n', '\n'), site_stars, 'index.html (branch gh-pages)')
    return between(page, 'news', '\n'.join(out), 'index.html (branch gh-pages)')


# ---- The compatibility list
def team_has(repo, version):
    """Whether the team's table has a run of version, or the note that there was none (<!-- X.Y.Z: no runs -->)"""
    text = read(repo / 'tools/compat/team_tested.md')
    last = [l.strip().strip('|').split('|')[-1].strip() for l in text.splitlines() if l.startswith('| ')]
    return version in last or f'<!-- {version}: no runs -->' in text


def reports():
    out = []
    for src in REPORTS:
        p = subprocess.run(['gh', 'api', '--paginate', '--slurp', src], capture_output=True, encoding='utf-8', timeout=WAIT)
        if p.returncode:
            raise Stop(f'gh api could not list the reports: {p.stderr.strip()[-200:]}')
        out += [i for part in json.loads(p.stdout) for i in part]
    return out


def compat(repo, issues):
    rows = compat_table.rows(issues)
    if not rows:
        raise Stop('no report came from GitHub: the list is left as it is')
    return compat_table.markdown(rows, read(repo / 'tools/compat/team_tested.md'), compat_table.listed(repo))


# ---- Git: a page's commit on its branch, without touching the work tree
def git(repo, *args, data=None):
    p = subprocess.run(['git', '-C', str(repo), *args], input=data, capture_output=True, timeout=WAIT, env={**os.environ, 'GIT_TERMINAL_PROMPT': '0'})
    if p.returncode:
        raise Stop(f'git {args[0]} failed: {p.stderr.decode("utf-8", "replace").strip()[-300:]}')
    return p.stdout


def live(repo, branch, name, remote='origin'):
    """(commit, page's text) of the branch as GitHub has it now"""
    git(repo, 'fetch', '-q', '--no-tags', remote, f'+refs/heads/{branch}:refs/remotes/{remote}/{branch}')
    head = git(repo, 'rev-parse', f'refs/remotes/{remote}/{branch}').decode().strip()
    return head, git(repo, 'show', f'{head}:{name}').decode('utf-8')


def commit_page(repo, branch, name, make, message, push, remote='origin'):
    """Puts make(live page) in the branch. The branch's other files stay. Returns what happened, for the screen"""
    head, old = live(repo, branch, name, remote)
    new = make(old)
    if new == old.replace('\r\n', '\n'):
        return f'{branch}: {name} is up to date'
    if not push:
        return f'{branch}: {name} would change ({len(old.splitlines())} to {len(new.splitlines())} lines); add --push to publish it'
    blob = git(repo, 'hash-object', '-w', '--stdin', data=new.encode('utf-8')).decode().strip()
    tree = git(repo, 'ls-tree', '-z', head).split(b'\0')
    tree = [f'100644 blob {blob}\t{name}'.encode() if e.split(b'\t', 1)[-1] == name.encode() else e for e in tree if e]
    made = git(repo, 'mktree', '-z', data=b'\0'.join(tree) + b'\0').decode().strip()
    commit = git(repo, 'commit-tree', made, '-p', head, '-m', message).decode().strip()
    git(repo, 'push', '-q', remote, f'{commit}:refs/heads/{branch}')
    return f'{branch}: {name} published ({commit[:9]})'


def publish(repo, version, push, only='', page='', issues=None, remote='origin'):
    """Both pages, each on its own: one that fails does not stop the other. Returns the failures"""
    def the_site():
        hand = read(pathlib.Path(page)) if page else ''
        return commit_page(repo, 'gh-pages', 'index.html', lambda old: site(repo, version, hand or old), f'Download page: 3decker-NX {version}', push, remote)

    def the_list():
        text = compat(repo, reports() if issues is None else issues)
        return commit_page(repo, 'compatibility', 'COMPATIBILITY.md', lambda _: text, f"Compatibility: the reports and the team's runs up to {version}", push, remote)

    bad = []
    for key, job in (('site', the_site), ('list', the_list)):
        if only and only != key:
            continue
        try:
            print('  ' + job())
        except Exception as e:  # whatever it is, the other page still goes out and the person reads what to run
            bad.append(key)
            print(f'  {key}: NOT published: {e}')
            print(f'    run again: python -I tools/release/public_pages.py publish --version {version} --only {key} --push')
    return bad


def check(repo, version, remote='origin'):
    """What is missing before version may go out"""
    bad = []

    def look(job):
        try:
            why = job()
        except (Stop, OSError, ValueError) as e:
            why = str(e)
        if why and why not in bad:
            bad.append(why)

    look(lambda: '' if readme(repo, version) == read(repo / 'README.md') else
         f'README.md is not up to date for {version}: run python -I tools/release/public_pages.py update --version {version} and commit it')
    look(lambda: '' if team_has(repo, version) else
         f"tools/compat/team_tested.md has no run of {version}: add a row for what was tested on a phone (or <!-- {version}: no runs -->)")
    look(lambda: site(repo, version, live(repo, 'gh-pages', 'index.html', remote)[1]) and '')
    return bad


def main(argv=None):
    for s in (sys.stdout, sys.stderr):
        s.reconfigure(encoding='utf-8', errors='replace')
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('what', choices=('update', 'check', 'pages', 'publish'))
    p.add_argument('--version')
    p.add_argument('--out')
    p.add_argument('--push', action='store_true')
    p.add_argument('--only', choices=('site', 'list'), default='')
    p.add_argument('--page', default='')
    a = p.parse_args(argv)
    version = a.version or next(iter(dates(REPO)))
    try:
        if a.what == 'update':
            new = readme(REPO, version)
            same = new == read(REPO / 'README.md')
            (REPO / 'README.md').write_text(new, encoding='utf-8', newline='\n')
            print('README.md: ' + ('already up to date' if same else f'updated for {version}'))
            return 0
        if a.what == 'check':
            bad = check(REPO, version)
            print('\n'.join('MISSING  ' + b for b in bad) or f'README, download page and team table are ready for {version}')
            return 1 if bad else 0
        if a.what == 'pages':
            if not a.out:
                raise Stop('pages needs --out <folder>')
            out = pathlib.Path(a.out)
            out.mkdir(parents=True, exist_ok=True)
            page = read(pathlib.Path(a.page)) if a.page else live(REPO, 'gh-pages', 'index.html')[1]
            (out / 'index.html').write_text(site(REPO, version, page), encoding='utf-8', newline='\n')
            (out / 'COMPATIBILITY.md').write_text(compat(REPO, reports()), encoding='utf-8', newline='\n')
            print(f'index.html and COMPATIBILITY.md of {version} are in {out}')
            return 0
        return 1 if publish(REPO, version, a.push, a.only, a.page) else 0
    except (Stop, OSError) as e:
        print(f'STOP: {e}')
        return 1


if __name__ == '__main__':
    sys.exit(main())
