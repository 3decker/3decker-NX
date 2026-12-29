#!/usr/bin/env python3
"""3decker-NX: the full list of the games a version adds, for the end of its GitHub notes (English and Spanish, folded).

    added_games.py show  --version X.Y.Z                 # prints the block (nothing when no game was added or updated)
    added_games.py write <notes file> --version X.Y.Z    # puts it at the end of the notes, or replaces the one that is there
    added_games.py check <notes file> --version X.Y.Z    # exit 1 when the notes lack it, or hold another one (release.ps1 runs this)
    --since vA.B.C   the version to compare with (default: the newest public release before X.Y.Z, asked with gh; betas do not count)
    --ref REF        the commit that is released (default: HEAD; what is not committed does not count)
    --repo DIR       the repository (default: this one)

Two folded lists between <!-- added-games --> and <!-- /added-games -->: the games that are new, and the games already there whose profile knows a newer
game version than before (name, old and new version). A game counts when the app offers it: nxGames names it
(android/app/gradle.properties for Switch 1, s2/android/app/gradle.properties for Switch 2) and its folder is in dm/games or s2/dm/games. A folder alone is a
profile the app does not offer. A game that only moved between the two is not new. lint_notes.py leaves the block out: a game's name is no other app's.

Python 3 standard library only; runs with python -I.
"""
import argparse
import json
import re
import subprocess
import sys
import unicodedata
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
PUBLIC = '3decker/3decker-NX'
BEGIN, END = '<!-- added-games -->', '<!-- /added-games -->'
BLOCK = re.compile(re.escape(BEGIN) + r'.*?' + re.escape(END), re.S)
FOLDER = re.compile(r'(?:s2/)?dm/games/([0-9A-F]{16})/game\.tsv')
CONSOLES = (('1', 'Nintendo Switch'), ('2', 'Nintendo Switch 2'))
ROOTS = {'1': '', '2': 's2/'}
OFFERED = 'android/app/gradle.properties'   # under each root: its nxGames row is what the app offers


class Problem(Exception):
    """Something that stops the tool, in words"""


def git(repo, *args, data=None):
    r = subprocess.run(['git', '-C', str(repo), *args], input=data, capture_output=True)
    if r.returncode:
        raise Problem(f"git {' '.join(args[:3])} failed: {r.stderr.decode('utf-8', 'replace').strip()}")
    return r.stdout


def number(version):
    return tuple(int(x) for x in version.lstrip('v').split('.'))


def previous(version):
    """The newest public release before version (not a beta: whoever stays on the stable versions never got it)"""
    try:
        r = subprocess.run(['gh', 'release', 'list', '-R', PUBLIC, '--limit', '500', '--exclude-drafts', '--exclude-pre-releases', '--json', 'tagName'],
                           capture_output=True, text=True, encoding='utf-8')
        why = (r.stderr.strip() or 'gh failed') if r.returncode else ''
    except OSError as e:
        r, why = None, str(e)
    if why:
        raise Problem(f'GitHub could not be asked for the version before {version} ({why}): try again, or give --since vA.B.C')
    tags = [t['tagName'] for t in json.loads(r.stdout) if re.fullmatch(r'v\d+\.\d+\.\d+', t['tagName'])]
    older = [t for t in tags if number(t) < number(version)]
    if not older:
        raise Problem(f'no public release before {version}: give --since')
    return max(older, key=number)


def parse(text):
    """A game.tsv -> (name, {version number: version in words})"""
    name = re.search(r'^name\t([^\t\r\n]+)', text, re.M)
    builds = {}
    for num, words in re.findall(r'^build\tv(\d+)\t([^\t\r\n]+)', text, re.M):
        builds[int(num)] = words.strip()
    return name and name.group(1).strip(), builds


def games(repo, ref):
    """-> {title id: (console, blob of its game.tsv)} of the games the version at ref lists"""
    found = {'1': {}, '2': {}}
    for line in git(repo, 'ls-tree', '-r', '--full-tree', ref, '--', 'dm/games', 's2/dm/games').decode('utf-8', 'replace').splitlines():
        meta, _, path = line.partition('\t')
        m = FOLDER.fullmatch(path)
        if m:
            found['2' if path.startswith('s2/') else '1'][m.group(1)] = meta.split()[2]
    out = {}
    for console, folders in found.items():
        if not folders:
            continue
        path, text = ROOTS[console] + OFFERED, ''
        if git(repo, 'ls-tree', '--full-tree', ref, '--', path).strip():
            text = git(repo, 'show', f'{ref}:{path}').decode('utf-8', 'replace')
        row = re.search(r'^nxGames=(.*)$', text, re.M)
        offered = {x.strip().upper() for x in row.group(1).split(',')} if row else set()
        if not offered & set(folders):
            raise Problem(f'{path} at {ref} does not say which games the app offers (nxGames)')
        out.update({i: (console, b) for i, b in folders.items() if i in offered})
    return out


def read_blobs(repo, blobs):
    blobs = sorted(set(blobs))
    if not blobs:
        return {}
    raw, at, out = git(repo, 'cat-file', '--batch', data=''.join(b + '\n' for b in blobs).encode()), 0, {}
    for b in blobs:
        end = raw.index(b'\n', at)
        size = int(raw[at:end].split()[2])
        out[b] = parse(raw[end + 1:end + 1 + size].decode('utf-8', 'replace'))
        at = end + 1 + size + 1
    return out


def changes(repo, since, ref):
    """-> (added [(console, id, name, [version words])], updated [(console, id, name, old, new)])"""
    old, new = games(repo, since), games(repo, ref)
    if not old or not new:
        raise Problem(f'no games found at {since if not old else ref}')
    fresh = [i for i in new if i not in old]
    changed = [i for i in new if i in old and new[i][1] != old[i][1]]
    texts = read_blobs(repo, [new[i][1] for i in fresh + changed] + [old[i][1] for i in changed])
    unnamed = [i for i in fresh + changed if not texts[new[i][1]][0]]
    if unnamed:
        raise Problem('game.tsv without a name row: ' + ', '.join(sorted(unnamed)))
    added = [(new[i][0], i, texts[new[i][1]][0], list(texts[new[i][1]][1].values())) for i in fresh]
    updated = []
    for i in changed:
        name, now = texts[new[i][1]]
        before = texts[old[i][1]][1]
        if before and now and max(now) > max(before):
            updated.append((new[i][0], i, name, before[max(before)], now[max(now)]))
    return sorted(added), sorted(updated)


# ---- The words ----

def sort_key(name):
    s = unicodedata.normalize('NFKD', re.sub('[™®]', '', name)).replace('’', "'").replace('–', '-').replace('—', '-')
    return re.sub(r'[^\w]+', ' ', ''.join(c for c in s if not unicodedata.combining(c))).strip().casefold()


def shown(name):
    name = re.sub(r'\s+', ' ', re.sub('[™®]', '', re.sub(r'[™®](?=\w)', ' ', name))).strip()
    return re.sub(r'([*_\[\]<>|`])', r'\\\1', name)


def digits(words):
    return [int(x) for x in re.findall(r'\d+', words)]


def dotted(words):
    return words[1:] if re.match(r'v\d+\.\d', words) else words


def editions(n):
    return f' · {n} editions / ediciones' if n > 1 else ''


def added_lines(rows):
    by = {}
    for _, _, name, versions in rows:
        e = by.setdefault(sort_key(name), [name, 0, set()])
        e[1] += 1
        e[2].update(dotted(v) for v in versions if re.match(r'v?\d+\.\d', v))
    out = []
    for _, (name, n, versions) in sorted(by.items()):
        v = sorted(versions, key=lambda x: (digits(x), x))
        words = ', '.join(v) if len(v) <= 3 else f'{v[0]} … {v[-1]}'
        out.append('- ' + shown(name) + (f' ({words})' if words else '') + editions(n))
    return out


def updated_lines(rows):
    by = {}
    for _, _, name, old, new in rows:
        e = by.setdefault((sort_key(name), dotted(old), dotted(new)), [name, 0])
        e[1] += 1
    return [f'- {shown(name)} ({old} → {new})' + editions(n) for (_, old, new), (name, n) in sorted(by.items())]


def folded(title, paragraphs, rows, lines):
    out = ['<details>', f'<summary><b>{title}</b></summary>']
    for p in paragraphs:
        out += ['', p]
    for console, words in CONSOLES:
        mine = [r for r in rows if r[0] == console]
        if mine:
            out += ['', f'**{words}**', ''] + lines(mine)
    return out + ['', '</details>']


def block(version, added, updated):
    """The block's text, or '' when the version adds and updates no game"""
    parts = []
    if added:
        n = len(added)
        parts.append(folded(f'Games added in {version}: the full list ({n}) / Juegos añadidos en la {version}: la lista completa ({n})', [
            f'{n} games and editions added to the list in this version, with the game version it supported then. Being here does not mean we tested it: '
            'most we do not own. If you try one, tell us with **Report this game**.',
            f'{n} juegos y ediciones añadidos a la lista en esta versión, con la versión del juego que admitía entonces. Estar aquí no significa que lo '
            'hayamos probado: la mayoría no los tenemos. Si pruebas uno, cuéntanos con **Reportar este juego**.'] if n > 1 else [
            'Added to the list in this version, with the game version it supported then. Being here does not mean we tested it. If you try it, tell us with '
            '**Report this game**.',
            'Añadido a la lista en esta versión, con la versión del juego que admitía entonces. Estar aquí no significa que lo hayamos probado. Si lo '
            'pruebas, cuéntanos con **Reportar este juego**.'], added, added_lines))
    if updated:
        n = len(updated)
        parts.append(folded(f'Newer game versions in {version} ({n}) / Versiones más nuevas de juegos en la {version} ({n})', [
            'Games that were in the list already: the newest game version the app knew before, and the one it knows now. Being here does not mean we tested it.',
            'Juegos que ya estaban en la lista: la versión más nueva del juego que la app conocía antes y la que conoce ahora. Estar aquí no significa que lo '
            'hayamos probado.'], updated, updated_lines))
    if not parts:
        return ''
    return BEGIN + '\n' + '\n\n'.join('\n'.join(p) for p in parts) + '\n' + END + '\n'


# ---- The notes file ----

def held(notes):
    """The blocks a notes text holds"""
    return BLOCK.findall(notes.replace('\r\n', '\n'))


def without(notes):
    """The notes without the block, each other line in its place (lint_notes.py's line numbers stay right)"""
    return BLOCK.sub(lambda m: '\n' * m.group(0).count('\n'), notes)


def put(notes, text):
    base = re.sub(r'\n*' + BLOCK.pattern + r'\n*', '\n\n', notes.replace('\r\n', '\n'), flags=re.S).rstrip()
    return base + '\n' + ('\n' + text if text else '')


def problem(notes, text):
    """What is wrong with the notes' block, or None"""
    have, want = held(notes), text.strip()
    if notes.count(BEGIN) != len(have) or notes.count(END) != len(have):
        return 'a mark of the games list has no partner'
    if not want:
        return 'the notes list games, and this version adds and updates none' if have else None
    if not have:
        return 'the notes lack the list of the games this version adds'
    if len(have) > 1:
        return 'the notes hold the games list more than once'
    return None if have[0] == want else 'the list of games in the notes is not the one of this commit'


def main(argv=None):
    ap = argparse.ArgumentParser(description='The list of the games a version adds, at the end of its notes.')
    ap.add_argument('what', choices=('show', 'write', 'check'))
    ap.add_argument('notes', nargs='?')
    ap.add_argument('--version', required=True)
    ap.add_argument('--since')
    ap.add_argument('--ref', default='HEAD')
    ap.add_argument('--repo', default=str(REPO))
    a = ap.parse_args(argv)
    if not re.fullmatch(r'\d+\.\d+\.\d+', a.version):
        ap.error('--version takes X.Y.Z')
    if (a.what == 'show') != (a.notes is None):
        ap.error('write and check take the notes file, show does not')
    try:
        since = a.since or previous(a.version)
        added, updated = changes(a.repo, since, a.ref)
        text = block(a.version, added, updated)
        said = f'{len(added)} added, {len(updated)} with a newer game version, since {since}'
        if a.what == 'show':
            sys.stdout.write(text)
            print(f'added_games: {said}', file=sys.stderr)
            return 0
        path = Path(a.notes)
        notes = path.read_bytes().decode('utf-8')
        if a.what == 'write':
            path.write_bytes(put(notes, text).encode('utf-8'))
            print(f'added_games: {path.name}: written ({said})')
            return 0
        bad = problem(notes, text)
        if bad:
            print(f'FAIL {path.name}: {bad} ({said}). Run: python -I tools/release/added_games.py write "{a.notes}" --version {a.version}')
            return 1
        print(f'added_games: {path.name}: the games list is right ({said})')
        return 0
    except (Problem, OSError, UnicodeDecodeError) as e:
        print(f'added_games: {e}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8', errors='replace', newline='\n')
    sys.stderr.reconfigure(encoding='utf-8', errors='replace')
    sys.exit(main())
