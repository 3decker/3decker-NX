#!/usr/bin/env python3
"""3DECKER-NX: the in-app list of compatible games (Settings › Help › Does my game work?, GameFinder.java), made from what the APK ships, never by hand.

Every game an APK carries a profile of is one row of android/app/src/main/assets/3decker-nx/games.tsv:

  Switch 1  android/app/gradle.properties nxGames (the profiles with a readiness status row), each dm/games/<title ID>/
  Switch 2  s2/android/app/gradle.properties nxGames, each s2/dm/games/<title ID>/

Columns: id, console, name, versions (the game versions the profile is made for, ' ' between them: a game.tsv build row's display version, or its
"v<number>" when it has none; android_builds keeps only the ones the app builds), status, why, added (the version that added the game, "1.4.0-" for
1.4.0 or earlier: tools/compat/added.py; "?" when it has no row there, which check does not let through). Our own status, from the most sure to the least:

  tested        checked on a phone by the team: readiness.tsv "status playable", a game of tools/compat/team_tested.md, or a history entry
                (changes/, history.tsv) "arreglado" or "mejorado" or one a player confirmed (not the bulk "general no" rows). A newer change "en prueba" does not lower it:
                the app shows that change on its own line ("Change being tested in 1.6.4")
  experimental  readiness.tsv "status bring-up": it may stop or draw wrongly on any phone
  untested      the profile's README says it was never run on Android (the same words build.gradle's androidUntestedOf reads)
  profile       it has a profile and nothing more is known

What players report (works, crash...) is not here: tools/compat/community.py writes community.tsv beside it, the app shows the two apart. Each game's
"New in" / "Improved in" comes from history.tsv at run time (HistoryCard.badge), so a release's history shows in the list by itself.

  python -I tools/compat/games_list.py build    writes games.tsv
  python -I tools/compat/games_list.py check    exit 1 when games.tsv is missing a shipped game or is not what build writes (release.ps1 runs it)
"""
import pathlib
import re
import sys

REPO = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))   # python -I leaves the script's folder out
import added as added_in  # noqa: E402

ASSETS = REPO / 'android/app/src/main/assets/3decker-nx'
OUT = ASSETS / 'games.tsv'
HISTORY = ASSETS / 'history.tsv'
TEAM = REPO / 'tools/compat/team_tested.md'
CONSOLES = (('Switch 1', 'android/app/gradle.properties', 'dm/games'), ('Switch 2', 's2/android/app/gradle.properties', 's2/dm/games'))
UNTESTED = re.compile(r'(?i)never been run on Android|Current: not run on Android|Android: not run on a phone yet|not yet tested in 3decker-NX|untested here, so players')
STATUSES = ['tested', 'experimental', 'untested', 'profile']
HEADER = ('# 3decker-NX: the compatible games list (GameFinder), written by tools/compat/games_list.py build from the shipped profiles. '
          'Change the profiles and build, not this file.')
COLUMNS = ['id', 'console', 'name', 'versions', 'status', 'why', 'added']


def shipped(repo, props):
    """The nxGames of a gradle.properties, in its order"""
    f = repo / props
    if not f.is_file():
        return []
    for line in f.read_text(encoding='utf-8').splitlines():
        if line.startswith('nxGames='):
            return [g.strip().upper() for g in line.split('=', 1)[1].split(',') if g.strip()]
    return []


def rows_of(path, key):
    if not path.is_file():
        return []
    return [l.split('\t') for l in path.read_text(encoding='utf-8').splitlines() if l.startswith(key + '\t')]


def versions(game_tsv):
    """The versions a profile is made for: each build row's display version (or its v<number>), only android_builds' ones when it names some"""
    only = {v for r in rows_of(game_tsv, 'android_builds') for c in r[1:] for v in c.split()}
    out = []
    for r in rows_of(game_tsv, 'build'):
        if len(r) < 2 or (only and r[1].strip() not in only):
            continue
        shown = r[2].strip() if len(r) > 2 and re.fullmatch(r'\d+(\.\d+)+', r[2].strip()) else r[1].strip()
        if shown and shown not in out:
            out.append(shown)
    return out


def readiness_status(d):
    for r in rows_of(d / 'readiness.tsv', 'status'):
        if len(r) > 1:
            return r[1].strip()
    return ''


def fold(s):
    return re.sub(r'[^a-z0-9]+', ' ', s.lower()).strip()


def team_names(path=TEAM):
    """The folded game names of team_tested.md's table (a cell of several games: ', ' between them)"""
    out = set()
    if not path.is_file():
        return out
    for line in path.read_text(encoding='utf-8').splitlines():
        if not line.startswith('| ') or line.startswith('| Game') or line.startswith('|---'):
            continue
        cell = line.split('|')[1]
        for name in cell.split(', '):
            out.add(fold(re.sub(r'\(.*?\)', '', name)))
    return out


def bulk(changes=REPO / 'changes'):
    """The history ids ("<version>-<slug>") of the fragments with "general no": the bulk rows ("included since"), which say nothing of a phone run"""
    out = set()
    for f in sorted(changes.glob('*/*.tsv')):
        if f.parent.name == 'next' or not re.fullmatch(r'\d+(\.\d+)+', f.parent.name):
            continue
        if any(l.strip() == 'general\tno' for l in f.read_text(encoding='utf-8').splitlines()):
            out.add(f'{f.parent.name}-{f.stem}')
    for f in sorted((changes / 'next').glob('*.tsv')) if (changes / 'next').is_dir() else []:
        if any(l.strip() == 'general\tno' for l in f.read_text(encoding='utf-8').splitlines()):
            out.add(f.stem)   # matched by its end below
    return out


def history(path=HISTORY, skip=None):
    """{title ID: [(version, kind, status, confirmed)], file order (newest first)}, the bulk rows (skip) left out"""
    out = {}
    skip = bulk() if skip is None else skip
    if not path.is_file():
        return out
    cols = None
    for line in path.read_text(encoding='utf-8').splitlines():
        if not line or line.startswith('#'):
            continue
        c = line.split('\t')
        if cols is None:
            cols = c
            continue
        r = dict(zip(cols, c))
        rid = r.get('id', '')
        if rid in skip or any(rid.endswith('-' + k) for k in skip if '.' not in k.split('-', 1)[0]):
            continue
        out.setdefault(r.get('game', '').upper(), []).append((r.get('version', ''), r.get('kind', ''), r.get('status', ''), r.get('confirmed', '-')))
    return out


def status(d, team, hist):
    """(status, why) of one profile folder"""
    rs = readiness_status(d)
    name = ''
    for r in rows_of(d / 'game.tsv', 'name'):
        name = r[1].strip()
        break
    h = hist.get(d.name.upper(), [])
    if rs == 'playable':
        return 'tested', 'playable'
    if fold(name) in team:
        return 'tested', 'team'
    if any(s in ('arreglado', 'mejorado') or (conf and conf != '-') for _, _, s, conf in h):
        return 'tested', 'history'   # a change run on a phone; a newer "en prueba" change shows as its own line in the app, not as the game's status
    if rs == 'bring-up':
        return 'experimental', 'bring-up'
    readme = d / 'README.md'
    if readme.is_file() and UNTESTED.search(readme.read_text(encoding='utf-8', errors='replace')):
        return 'untested', 'readme'
    return 'profile', ''


def cell(s):
    return ' '.join(str(s).replace('\t', ' ').split())


def games(repo=REPO, team_path=None, history_path=None, added=None):
    """Every shipped game's row (dicts of COLUMNS), Switch 1 then Switch 2, each by name"""
    team = team_names(team_path or repo / 'tools/compat/team_tested.md')
    hist = history(history_path or repo / 'android/app/src/main/assets/3decker-nx/history.tsv')
    added = added_in.load(repo / added_in.FILE) if added is None else added
    out = []
    for console, props, root in CONSOLES:
        part = []
        for g in shipped(repo, props):
            d = repo / root / g
            if not (d / 'game.tsv').is_file():
                continue
            name = next((r[1].strip() for r in rows_of(d / 'game.tsv', 'name') if len(r) > 1), g)
            st, why = status(d, team, hist)
            part.append({'id': g, 'console': 'Switch 2' if g.startswith('04') else console,   # the game's own console: a Switch 2 game may ship with the Switch 1 engine (public issue 153)
                          'name': cell(name), 'versions': ' '.join(cell(v) for v in versions(d / 'game.tsv')),
                         'status': st, 'why': why, 'added': added.get(g, '?')})
        out += part
    return sorted(out, key=lambda r: (r['console'], r['name'].lower(), r['id']))


def render(rows):
    return '\n'.join([HEADER, '\t'.join(COLUMNS)] + ['\t'.join(r[c] for c in COLUMNS) for r in rows]) + '\n'


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if not argv or argv[0] not in ('build', 'check'):
        print(__doc__)
        return 2
    rows = games()
    text = render(rows)
    unknown = [r for r in rows if r['added'] == '?']
    if argv[0] == 'build':
        OUT.write_text(text, encoding='utf-8', newline='\n')
        counts = {s: sum(r['status'] == s for r in rows) for s in STATUSES}
        print(f'{OUT.relative_to(REPO)}: {len(rows)} games ' + ', '.join(f'{k} {v}' for k, v in counts.items()))
        if unknown:
            print(f'{len(unknown)} without the version that added them ({", ".join(r["name"] for r in unknown[:5])}): run python -I tools/compat/added.py next X.Y.Z, then this again')
            return 1
        return 0
    have = OUT.read_text(encoding='utf-8') if OUT.is_file() else ''
    if have != text:
        listed = {l.split('\t', 1)[0] for l in have.splitlines()}
        missing = [r['id'] for r in rows if r['id'] not in listed]
        print('games.tsv is not up to date' + (f' (missing {len(missing)}: {" ".join(missing[:10])})' if missing else '')
              + ': run python -I tools/compat/games_list.py build and commit it')
        return 1
    if unknown:
        print(f'{len(unknown)} games without the version that added them ({", ".join(r["name"] for r in unknown[:5])}): run python -I tools/compat/added.py next X.Y.Z, then games_list.py build')
        return 1
    print(f'games.tsv up to date: {len(rows)} games')
    return 0


if __name__ == '__main__':
    sys.exit(main())
