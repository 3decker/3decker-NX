#!/usr/bin/env python3
"""3DECKER: the compatibility table (COMPATIBILITY.md) from the "It works on my device" reports: the issues labeled compatibility, as GitHub's API lists them
(a JSON array of issues), each one's body the issue form's sections ("### <label>" then the answer). One table per game, one row per report, newest first,
so a player finds the driver and settings that ran the game on a chip like theirs. Reports closed as not planned (rejected) and the ones labeled invalid,
duplicate or spam are left out.

Since 1.5.x the app sends its reports to 3decker/3decker-NX-reports (the Reports Worker): their body holds the app's "key: value" box in a text block
(format: 1, category works, rating 1-5, game "Name (title ID)", device, gpu, soc, driver, settings, fps_avg, fps_low1, ...). Those with category works are read
too (app_report), so the table can be made from both repositories' issues at once.

Above the tables go the games by the version that added them, with a mark on the ones nobody is known to have tried, so whoever wants to test a version sees
what is new in it (listed, from games.tsv and community.tsv of this repository). The same list, with a search, is the reports Worker's /compat page.

Usage: compat_table.py [--team team_tested.md] <issues.json> [<more issues.json> ...] <COMPATIBILITY.md>
"""
import collections
import json
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))   # python -I leaves the script's folder out
import added  # noqa: E402

ASSETS = 'android/app/src/main/assets/3decker-nx'
PAGE = 'https://3decker-nx-reports.3deckertool.workers.dev/compat'

LEFT_OUT = {'invalid', 'duplicate', 'spam'}
RATING = [('Perfect', '🟢 Perfect'), ('Great', '🟢 Great'), ('Playable', '🟡 Playable'), ('Starts', '🟠 Starts only'), ('Does not start', '🔴 Does not start')]
FPS = [('Steady', 'steady'), ('Mostly', 'mostly steady'), ('Often below', 'often below'), ("I don't know", '')]
GAME_LINE = re.compile(r'^(?P<name>.+?) (?P<version>\S+(?: v\d+)?) \((?P<id>[0-9A-Fa-f]{16})\)$')
NO_ANSWER = '_No response_'


def sections(body):
    """{label: answer} of an issue form's body"""
    out, label, lines = {}, None, []
    for line in (body or '').replace('\r\n', '\n').split('\n'):
        if line.startswith('### '):
            if label is not None:
                out[label] = '\n'.join(lines).strip()
            label, lines = line[4:].strip(), []
        elif label is not None:
            lines.append(line)
    if label is not None:
        out[label] = '\n'.join(lines).strip()
    return {k: ('' if v == NO_ANSWER else v) for k, v in out.items()}


def pick(s, *starts):
    """The answer of the first label that starts with one of starts"""
    for k, v in s.items():
        if any(k.startswith(x) for x in starts):
            return v
    return ''


def short(answer, table):
    for start, name in table:
        if answer.startswith(start):
            return name
    return answer


def cell(text, limit=160):
    """A table cell: one line, pipes escaped, long text cut"""
    t = ' '.join(text.split()).replace('|', '\\|')
    return t if len(t) <= limit else t[:limit - 1].rstrip() + '…'


def app_box(s):
    """The box "Report this game" filled in the older reports: {key: value} of its "<key>: <value>" lines, and the settings below "Settings:" as 'Settings'"""
    box = pick(s, 'Filled by the app')
    out, rest = {}, None
    for line in box.splitlines():
        if rest is not None:
            if line.strip():
                rest.append(line.strip())
        elif line.strip() == 'Settings:':
            rest = []
        elif ': ' in line:
            k, v = line.split(': ', 1)
            out[k.strip()] = v.strip()
    if rest is not None:
        out['Settings'] = '; '.join(x for x in rest if x != 'all as they came') or 'all as they came'
    return out


def game_of(s):
    """(game name, version, title ID) from the Game and version pick, or from the line for one not in the list"""
    g = pick(s, 'Game and version') or app_box(s).get('Game', '')
    m = GAME_LINE.match(g)
    if m:
        return m['name'], m['version'], m['id'].upper()
    other = pick(s, 'Game and version, if not') or g.replace(' (', ', ').replace(')', ',')
    ids = re.findall(r'\b(0[14][0-9A-Fa-f]{14})\b', other)
    name = other.split(',')[0].strip() if other else 'Other games'
    return name or 'Other games', '', ids[0].upper() if ids else ''


def settings_of(s):
    changed = pick(s, 'Settings you changed')
    values = pick(s, 'The values of those settings')
    if values:
        lines = [l.strip() for l in values.splitlines() if l.strip() and not l.lower().startswith(('3decker-nx', 'driver:'))]
        return '; '.join(lines)
    return changed


STARS = {5: '🟢 Perfect', 4: '🟢 Great', 3: '🟡 Playable', 2: '🟠 Poor', 1: '🔴 Unplayable'}
APP_GAME = re.compile(r'^(?P<name>.+?) \((?P<id>[0-9A-Fa-f]{16})\)$')


def app_box_lines(body):
    """{key: value} of the app's report box (the first text block whose first line is "format: 1"), or None for another body"""
    m = re.search(r'```text\n(format: \d+\n.*?)```', (body or '').replace('\r\n', '\n'), re.S)
    if not m:
        return None
    out = {}
    for line in m.group(1).splitlines():
        if ': ' in line:
            k, v = line.split(': ', 1)
            out[k.strip()] = v.strip()
    return out


def app_report(i, b):
    """A row from an app report (3decker-NX-reports), None unless it says the game works"""
    if b.get('category') != 'works':
        return None
    g = APP_GAME.match(b.get('game', ''))
    name, tid = (g['name'], g['id'].upper()) if g else (b.get('game', '') or 'Other games', '')
    try:
        stars = int(b.get('rating', ''))
    except ValueError:
        stars = 0
    fps = b.get('fps_avg', '')
    if fps and b.get('fps_low1'):
        fps += f' (1% low {b["fps_low1"]})'
    chip = ' · '.join(x for x in (b.get('gpu', ''), b.get('soc', '')) if x)
    if b.get('console'):
        name += f' ({b["console"]})'
        chip = chip or ''
    return {
        'game': name, 'version': b.get('game_version', ''), 'id': tid,
        'rating': STARS.get(stars, ''), 'fps': fps,
        'device': b.get('device', ''), 'chip': chip,
        'android': b.get('android', '').split(' (')[0],
        'driver': b.get('driver', '') or b.get('core', ''),
        'settings': b.get('settings', ''),
        'app': b.get('app', '').replace('3decker-NX ', ''),
        'number': i['number'], 'url': i['html_url'], 'date': (i.get('created_at') or '')[:10],
    }


def rows(issues):
    out = []
    for i in issues:
        if 'pull_request' in i:
            continue
        labels = {l['name'] if isinstance(l, dict) else l for l in i.get('labels', [])}
        if labels & LEFT_OUT or i.get('state_reason') == 'not_planned':
            continue
        b = app_box_lines(i.get('body'))
        if b is not None:
            r = app_report(i, b)
            if r:
                out.append(r)
            continue
        s = sections(i.get('body'))
        box = app_box(s)
        name, version, tid = game_of(s)
        driver = pick(s, 'Driver name and version') or pick(s, 'GPU driver') or box.get('Driver', '')
        out.append({
            'game': name, 'version': version, 'id': tid,
            'rating': short(pick(s, 'How it runs'), RATING),
            'fps': short(pick(s, 'Frame rate'), FPS),
            'device': pick(s, 'Model') or pick(s, 'Device') or box.get('Device', ''),
            'chip': pick(s, 'Chip') or box.get('Chip', '').split(' — ')[0],
            'android': (pick(s, 'Android version') or box.get('Android', '').split(' (')[0]).replace('Android ', ''),
            'driver': driver,
            'settings': settings_of(s) or box.get('Settings', ''),
            'app': pick(s, '3decker-NX version').replace(' (the newest)', '') or box.get('App', '').replace('3decker-NX ', '').split(',')[0],
            'number': i['number'], 'url': i['html_url'], 'date': (i.get('created_at') or '')[:10],
        })
    return out


def table(path):
    """The rows of a TSV of the app as {column: value}; none without the file"""
    if not path.is_file():
        return []
    lines = [l.split('\t') for l in path.read_text(encoding='utf-8').splitlines() if l and not l.startswith('#')]
    return [dict(zip(lines[0], l + [''] * len(lines[0]))) for l in lines[1:]]


def listed(repo=added.REPO):
    """(the games the app lists, the title IDs players have reported playing in 3decker-NX, well or badly; None when that is not known)"""
    said = table(repo / ASSETS / 'community.tsv')
    players = {r['id'] for r in said if any(int(r[k] or 0) for k in ('works', 'problems', 'fails'))}
    return table(repo / ASSETS / 'games.tsv'), players if said else None


def words(version):
    return '1.4.0 or earlier' if version == added.FIRST else version


def by_version(games, reported):
    """The markdown of the games by the version that added them, newest first, each version folded"""
    new, versions = set() if reported is None else {g['id'] for g in added.untested(games, reported)}, {}
    for g in games:
        if g.get('added', '?') != '?':
            versions.setdefault(g['added'], []).append(g)
    if not versions:
        return []
    names = collections.Counter(g['name'] for g in games)   # two editions with the same name: their title IDs tell them apart
    out = ['## New games by version', '',
           'The version that added each game. ' + (f'🆕 marks the {plural(len(new), "game")} **not tested yet**: we have not run them on a phone and no player has reported on them. '
                                                   'Try one and tell us from the app (**Report this game**). ' if new else '') + f'[The same list, with a search]({PAGE}?lang=en#new).', '']
    for v in sorted(versions, key=added.key, reverse=True):
        gs = sorted(versions[v], key=lambda g: (g['id'] not in new, g['name'].lower(), g['id']))
        n = sum(g['id'] in new for g in gs)
        out += [f'<details><summary><b>{words(v)}</b>: {plural(len(gs), "game")}' + (f', {n} not tested yet' if n else '') + '</summary>', '']
        out += [f'- {"🆕 " if g["id"] in new else ""}{cell(g["name"])}' + (' (Switch 2)' if g['console'] == 'Switch 2' else '')
                + (f' ({g["id"]})' if names[g['name']] > 1 else '') for g in gs]
        out += ['', '</details>', '']
    return out


def markdown(reports, team='', games=None):
    """games: listed()'s answer, for the versions; without it only the reports"""
    ours, reported = games or ([], None)
    since = {g['id']: g['added'] for g in ours if g.get('added', '?') != '?'}
    games = {}
    for r in reports:
        games.setdefault((r['game'].lower(), r['id']), []).append(r)
    # rows of both repositories: newest first by date, then number
    head = ['# 3decker-NX compatibility', '',
            'What players report runs, on which device, with which driver and settings. Made automatically from the '
            '"It works" reports players send from the app (**Report this game** › **It works well**, kept in '
            '[3decker-NX-reports](https://github.com/3decker/3decker-NX-reports/issues?q=label%3Aworks)) and the older '
            '[It works on my device](https://github.com/3decker/3decker-NX/issues?q=label%3Acompatibility) issues.', '',
            f'{plural(len(reports), "report")} of {plural(len(games), "game")}.', '']
    if team:   # the team's own runs (tools/compat/team_tested.md), above the players' reports
        head += [team.rstrip(), '']
    head += by_version(ours, None if reported is None else reported | {r['id'] for r in reports})
    if not reports:
        return '\n'.join(head + ['No reports yet.', ''])
    body = ['## Games', '']
    for key in sorted(games):
        rs = games[key]
        body.append(f'- [{rs[0]["game"]}](#{anchor(rs[0])}) ({len(rs)})')
    body.append('')
    for key in sorted(games):
        rs = sorted(games[key], key=lambda r: (r['date'], r['number']), reverse=True)
        r0 = rs[0]
        body += [f'<a id="{anchor(r0)}"></a>', f'## {r0["game"]}' + (f' ({r0["id"]})' if r0['id'] else ''), '',
                 *([f'In 3decker-NX since {words(since[r0["id"]])}.', ''] if r0['id'] in since else []),
                 '| How it runs | FPS | Device | Chip | Android | Driver | Settings | Version | App | Report |',
                 '|---|---|---|---|---|---|---|---|---|---|']
        for r in rs:
            body.append('| ' + ' | '.join(cell(x) for x in (r['rating'], r['fps'], r['device'], r['chip'], r['android'], r['driver'], r['settings'],
                                                              r['version'], r['app'])) + f' | [#{r["number"]}]({r["url"]}) {r["date"]} |')
        body.append('')
    return '\n'.join(head + body)


def plural(n, word):
    return f'{n} {word}' + ('' if n == 1 else 's')


def anchor(r):
    return re.sub(r'[^a-z0-9]+', '-', (r['game'] + ' ' + r['id']).lower()).strip('-')


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 2
    team = ''
    if argv[0] == '--team':
        with open(argv[1], encoding='utf-8') as f:
            team = f.read()
        argv = argv[2:]
    data = []
    for name in argv[:-1]:
        with open(name, encoding='utf-8') as f:
            d = json.load(f)
        if d and isinstance(d[0], list):   # gh api --paginate --slurp: one array per page
            d = [i for page in d for i in page]
        data += d
    text = markdown(rows(data), team, listed())
    with open(argv[-1], 'w', encoding='utf-8', newline='\n') as f:
        f.write(text)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
