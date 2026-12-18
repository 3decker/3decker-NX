#!/usr/bin/env python3
"""3DECKER: the compatibility table (COMPATIBILITY.md) from the "It works on my device" reports: the issues labeled compatibility, as GitHub's API lists them
(a JSON array of issues), each one's body the issue form's sections ("### <label>" then the answer). One table per game, one row per report, newest first,
so a player finds the driver and settings that ran the game on a chip like theirs. Reports closed as not planned (rejected) and the ones labeled invalid,
duplicate or spam are left out.

Usage: compat_table.py <issues.json> <COMPATIBILITY.md>
"""
import json
import re
import sys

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
    """The box "Report this game" fills (ReportForm.details): {key: value} of its "<key>: <value>" lines, and the settings below "Settings:" as 'Settings'"""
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


def rows(issues):
    out = []
    for i in issues:
        if 'pull_request' in i:
            continue
        labels = {l['name'] if isinstance(l, dict) else l for l in i.get('labels', [])}
        if labels & LEFT_OUT or i.get('state_reason') == 'not_planned':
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


def markdown(reports):
    games = {}
    for r in reports:
        games.setdefault((r['game'].lower(), r['id']), []).append(r)
    head = ['# 3decker-NX compatibility', '',
            'What players report runs, on which device, with which driver and settings. Made automatically from the '
            '[It works on my device](https://github.com/3decker/3decker-NX/issues/new?template=8_works_report.yml) reports; '
            'open one from a game\'s page in the app (**Report this game**) to add yours.', '',
            f'{plural(len(reports), "report")} of {plural(len(games), "game")}.', '']
    if not reports:
        return '\n'.join(head + ['No reports yet.', ''])
    body = ['## Games', '']
    for key in sorted(games):
        rs = games[key]
        body.append(f'- [{rs[0]["game"]}](#{anchor(rs[0])}) ({len(rs)})')
    body.append('')
    for key in sorted(games):
        rs = sorted(games[key], key=lambda r: r['number'], reverse=True)
        r0 = rs[0]
        body += [f'<a id="{anchor(r0)}"></a>', f'## {r0["game"]}' + (f' ({r0["id"]})' if r0['id'] else ''), '',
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
    if len(argv) != 2:
        print(__doc__)
        return 2
    with open(argv[0], encoding='utf-8') as f:
        data = json.load(f)
    if data and isinstance(data[0], list):   # gh api --paginate --slurp: one array per page
        data = [i for page in data for i in page]
    text = markdown(rows(data))
    with open(argv[1], 'w', encoding='utf-8', newline='\n') as f:
        f.write(text)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
