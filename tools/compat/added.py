#!/usr/bin/env python3
"""3DECKER-NX: the version that added each game, kept in tools/compat/added.tsv (id, version), for whoever wants to know what is new to try.

Read by games_list.py (the "added" column of games.tsv: the app's "Does my game work?" and the Worker's /compat page take it from there) and by
compat_table.py (COMPATIBILITY.md). A game's version is the first public release (never a beta) that offers it, by the same rule as the release notes' list
(tools/release/added_games.py): nxGames names it (each side's gradle.properties) and its profile's folder is there. One that only
moved between the two sides keeps its first version, and one that was taken out and came back has the version it came back in. "1.4.0-" is "1.4.0 or
earlier": the versions before 1.4.1 are not told apart. Nothing here is a guess: a game without a row stops games_list.py check, and so the release.

  python -I tools/compat/added.py next X.Y.Z    gives X.Y.Z to the shipped games that have no row yet (the version that is being made)
  python -I tools/compat/added.py check         exit 1 when a shipped game has no row, or a row is wrong
  python -I tools/compat/added.py build         makes the released versions' rows again from their git tags (all of them must be here)

After next or build: python -I tools/compat/games_list.py build. Python 3 standard library only.
"""
import pathlib
import re
import subprocess
import sys

REPO = pathlib.Path(__file__).resolve().parents[2]
FILE = 'tools/compat/added.tsv'
FIRST = '1.4.0-'   # 1.4.0 or earlier
BASE = '1.4.0'
HEADER = '# 3decker-NX: the version that added each game (tools/compat/added.py). 1.4.0- is 1.4.0 or earlier.'
SIDES = (('android/app/gradle.properties', 'dm/games'), ('s2/android/app/gradle.properties', 's2/dm/games'))
COLUMNS = 'id\tversion'
VERSION = re.compile(r'\d+\.\d+\.\d+')


def key(version):
    """Sorts versions, 1.4.0- first"""
    return (0,) if version == FIRST else tuple(int(x) for x in version.split('.'))


def load(path=None):
    """{id: version}; ValueError names a line that is wrong"""
    path = pathlib.Path(path or REPO / FILE)
    out = {}
    for n, line in enumerate(path.read_text(encoding='utf-8').splitlines() if path.is_file() else [], 1):
        if not line or line.startswith('#') or line == COLUMNS:
            continue
        c = line.split('\t')
        if len(c) != 2 or not re.fullmatch(r'[0-9A-F]{16}', c[0]) or not (c[1] == FIRST or VERSION.fullmatch(c[1])):
            raise ValueError(f'{FILE} line {n}: a row is id<TAB>X.Y.Z or {FIRST}')
        if c[0] in out:
            raise ValueError(f'{FILE} line {n}: {c[0]} is there twice')
        out[c[0]] = c[1]
    return out


def render(rows):
    order = sorted(rows.items(), key=lambda r: (key(r[1]), r[0]))
    return '\n'.join([HEADER, COLUMNS] + [f'{i}\t{v}' for i, v in order]) + '\n'


def first_seen(releases):
    """{id: version} from [(version, ids)], oldest first: the version each game of the last one is in the list since, without a break"""
    since = {}
    for version, ids in releases:
        since = {i: since.get(i) or (FIRST if key(version) <= key(BASE) else version) for i in ids}
    return since


def git(repo, *args):
    p = subprocess.run(['git', '-C', str(repo), *args], capture_output=True)
    if p.returncode:
        raise ValueError(f'git {" ".join(args[:3])} failed: {p.stderr.decode("utf-8", "replace").strip()[-300:]}')
    return p.stdout.decode('utf-8', 'replace')


def at(repo, ref):
    """The ids of the games the version at ref offers: each side's nxGames that have their profile there (games_list.games' rule)"""
    out = set()
    for props, root in SIDES:
        if not git(repo, 'ls-tree', '--full-tree', ref, props).strip():
            continue   # a version without this side
        names = re.search(r'(?m)^nxGames=(.*)$', git(repo, 'show', f'{ref}:{props}'))
        folders = {l.rsplit('/', 1)[1] for l in git(repo, 'ls-tree', '-d', '--name-only', '--full-tree', ref, root + '/').splitlines()}
        out |= {g.strip().upper() for g in names[1].split(',')} & folders if names else set()
    return out


def released(repo):
    """The versions changes/versions.tsv gives a date, oldest first"""
    rows = [l.split('\t') for l in (repo / 'changes/versions.tsv').read_text(encoding='utf-8').splitlines() if l and not l.startswith('#')]
    return sorted((r[0].strip() for r in rows if len(r) > 1 and re.match(r'\d{4}-', r[1]) and VERSION.fullmatch(r[0].strip())), key=key)


def from_tags(repo, have):
    """The rows made again: what each version's tag lists, and have's rows of the versions that have no tag yet (newer than the last one)"""
    tags = set(git(repo, 'tag', '--list', 'v*').split())
    versions = [v for v in released(repo) if 'v' + v in tags]
    if BASE not in versions:
        raise ValueError(f'the tag v{BASE} is not here: git fetch --tags, then again')
    rows = first_seen([(v, at(repo, 'v' + v)) for v in versions])
    rows.update({i: v for i, v in have.items() if i not in rows and key(v) > key(versions[-1])})
    return rows


def missing(rows, games):
    """The shipped games (games_list.games' rows) without a version"""
    return [g for g in games if g['id'] not in rows]


def untested(games, reported):
    """The games nobody is known to have tried: not tested by the team (games.tsv's status) and no player's report of 3decker-NX (reported: their title IDs)"""
    return [g for g in games if g['status'] != 'tested' and g['id'] not in reported]


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if not argv or argv[0] not in ('next', 'check', 'build') or (argv[0] == 'next') != (len(argv) == 2) or (argv[0] == 'next' and not VERSION.fullmatch(argv[1])):
        print(__doc__)
        return 2
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
    import games_list
    games = games_list.games(added={})
    try:
        rows = load()
        if argv[0] == 'build':
            now = {g['id'] for g in games}
            rows = {k: v for k, v in from_tags(REPO, rows).items() if k in now}   # a game taken out needs no version
        if argv[0] == 'next':
            new = missing(rows, games)
            rows.update({g['id']: argv[1] for g in new})
            print('\n'.join(f'  {argv[1]}  {g["console"]}  {g["name"]}' for g in new) or '  every shipped game already has its version')
    except ValueError as e:
        print(e)
        return 1
    if argv[0] != 'check':
        (REPO / FILE).write_text(render(rows), encoding='utf-8', newline='\n')
        print(f'{FILE}: {len(rows)} games. Now: python -I tools/compat/games_list.py build')
    lack = missing(rows, games)
    if lack:
        print(f'{FILE} has no version for {len(lack)} games: ' + ', '.join(f'{g["name"]} ({g["id"]})' for g in lack[:10])
              + ('…' if len(lack) > 10 else '') + ': run python -I tools/compat/added.py next X.Y.Z with the version that adds them')
        return 1
    if argv[0] == 'check':
        print(f'{FILE}: the {len(games)} shipped games have their version')
    return 0


if __name__ == '__main__':
    sys.exit(main())
