#!/usr/bin/env python3
"""3DECKER-NX: what players report, per game, as the app's community.tsv (GameFinder shows it apart from our own status, games_list.py).

Read from the reports the app sends (3decker/3decker-NX-reports: the app's "key: value" box, compat_table.app_box_lines) and the older "It works on my
device" issues of 3decker/3decker-NX (label compatibility, compat_table.rows). Reports labeled invalid, duplicate or spam, closed as not planned, or with
the test title ID 0 are left out. One row per game: a title ID when the report has one, else the console and the name (another console's game, or a
report from another emulator); a name without an ID that is a profile's name gets that profile's ID.

Only what the app itself filled in is kept: counts, stars, average fps, app version, GPU and phone model (the same the public compatibility table shows).
Never a driver's maker handle, settings, the player's text, a log or the issue's author.

Columns: id (title ID or -), console, name, works, problems (performance + graphics), fails (crash + build), stars (the works reports' average, one
decimal, or -), fps (their average fps, or -), last (the newest app version of a works report, else of any report), gpus and devices (of the works
reports, most reported first, at most 12 / 3, ', ' between them; a GPU by its short name, gpu_name), elsewhere_yes / elsewhere_no (players who said it does / does not run in another
emulator), other_works / other_fails (reports from another emulator: it ran there / it did not).

  python -I tools/compat/community.py fetch           gh api the two repositories, then write (release.ps1 runs it before the APKs)
  python -I tools/compat/community.py write <issues.json> [<more.json> ...]   from files (gh api --paginate --slurp output)

The app may replace it once a day with the reports Worker's GET /community.tsv (tools/reports/worker/community.js, not deployed yet), the same format.
"""
import collections
import datetime
import json
import pathlib
import re
import subprocess
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import compat_table  # noqa: E402
import games_list  # noqa: E402

REPO = games_list.REPO
OUT = games_list.ASSETS / 'community.tsv'
COLUMNS = ['id', 'console', 'name', 'works', 'problems', 'fails', 'stars', 'fps', 'last', 'gpus', 'devices', 'elsewhere_yes', 'elsewhere_no',
           'other_works', 'other_fails']
LEFT_OUT = {'invalid', 'duplicate', 'spam'}
GAME = re.compile(r'^(?P<name>.+?) \((?P<id>[0-9A-Fa-f]{16})\)$')
APP = re.compile(r'(\d+(?:\.\d+)+)')
SOURCES = ['repos/3decker/3decker-NX-reports/issues?state=all&per_page=100',
           'repos/3decker/3decker-NX/issues?labels=compatibility&state=all&per_page=100']


def vkey(v):
    return [int(x) for x in v.split('.')] if v else []


def elsewhere(v):
    s = (v or '').strip().lower()
    if not s or s.startswith('i did not try'):
        return ''
    return 'no' if re.match(r'no\b', s) else 'yes'


def gpu_name(s):
    """A GPU as players know it: "ANGLE ((Samsung Xclipse 960) on Vulkan 1.4.304)" -> "Xclipse 960", "Adreno (TM) 750" -> "Adreno 750" """
    t = ' '.join(re.sub(r'\((TM|R)\)|™|®', '', str(s or '')).split())
    m = re.search(r'(Adreno|Mali|Xclipse|Immortalis|PowerVR|Maleoon|Mali-G\d+)[^,()]*', t)
    if m:
        return ' '.join(m.group(0).split())[:40]
    return re.sub(r'^(ANGLE|Samsung|Qualcomm|ARM|Google)\s+', '', t).strip(' ()')[:40]


def cell(s, limit=60):
    t = ' '.join(str(s).replace('\t', ' ').split())
    return t[:limit]


def reports(issues):
    """Each kept report as a dict: id, console, name, cat, rating, fps, app, gpu, device, elsewhere, result"""
    out = []
    old = []
    for i in issues:
        if 'pull_request' in i:
            continue
        labels = {l['name'] if isinstance(l, dict) else l for l in i.get('labels', [])}
        if labels & LEFT_OUT or i.get('state_reason') == 'not_planned':
            continue
        b = compat_table.app_box_lines(i.get('body'))
        if b is None:
            if 'compatibility' in labels:
                old.append(i)
            continue
        cat = b.get('category', '')
        if cat not in ('works', 'performance', 'graphics', 'crash', 'build', 'other_emu'):
            continue
        g = GAME.match(b.get('game', ''))
        tid = g['id'].upper() if g else ''
        if tid and re.fullmatch(r'0+', tid):
            continue   # the app's test reports
        name = g['name'] if g else b.get('game', '').strip()
        if not name:
            continue
        console = b.get('console', '') or ('Switch 2' if tid.startswith('04') else 'Switch 1' if tid else '')
        try:
            rating = int(b.get('rating', ''))
        except ValueError:
            rating = 0
        try:
            fps = float(b.get('fps_avg', ''))
        except ValueError:
            fps = 0.0
        m = APP.search(b.get('app', ''))
        out.append({'id': tid, 'console': console, 'name': name, 'cat': cat, 'rating': rating, 'fps': fps, 'app': m.group(1) if m else '',
                    'gpu': b.get('gpu', ''), 'device': b.get('device', ''), 'elsewhere': elsewhere(b.get('works_elsewhere')),
                    'result': b.get('result', '')})
    for r in compat_table.rows(old):   # the older issue form: every one says the game runs
        m = APP.search(r['app'])
        gpu = re.search(r'\((Adreno[^)]*|Mali[^)]*|Xclipse[^)]*|Immortalis[^)]*)\)', r['chip'])
        out.append({'id': r['id'], 'console': 'Switch 2' if r['id'].startswith('04') else 'Switch 1', 'name': r['game'], 'cat': 'works',
                    'rating': {'🟢 Perfect': 5, '🟢 Great': 4, '🟡 Playable': 3, '🟠 Starts only': 2, '🔴 Does not start': 1}.get(r['rating'], 0),
                    'fps': 0.0, 'app': m.group(1) if m else '', 'gpu': gpu.group(1) if gpu else '', 'device': r['device'], 'elsewhere': '', 'result': ''})
    return out


def profile_names(repo=REPO):
    """{folded name: title ID} of every shipped profile"""
    return {games_list.fold(r['name']): r['id'] for r in games_list.games(repo)}


def table(reps, names=None):
    """The rows (dicts of COLUMNS), the games with a works report first, then by name"""
    names = names or {}
    games = collections.OrderedDict()
    for r in reps:
        tid = r['id'] or names.get(games_list.fold(r['name']), '')
        if not tid and not r['console']:
            continue   # no ID and no console: not a game the list can show ("any game")
        key = tid or (r['console'] + '|' + games_list.fold(r['name']))
        g = games.get(key)
        if g is None:
            g = games[key] = {'id': tid or '-', 'console': r['console'] or '-', 'name': cell(r['name'], 120), 'works': 0, 'problems': 0, 'fails': 0,
                              'stars': [], 'fps': [], 'last': '', 'any': '', 'gpus': collections.Counter(), 'devices': collections.Counter(),
                              'elsewhere_yes': 0, 'elsewhere_no': 0, 'other_works': 0, 'other_fails': 0}
        if r['id'] and g['name'] != r['name'] and not GAME.match(r['name']):
            g['name'] = cell(r['name'], 120)   # a report with the ID names the game as the profile does
        c = r['cat']
        if c == 'other_emu':
            if r['result'] in ('works', 'playable', 'perfect', 'great'):
                g['other_works'] += 1
            else:
                g['other_fails'] += 1
        elif c == 'works':
            g['works'] += 1
            if r['rating']:
                g['stars'].append(r['rating'])
            if r['fps'] > 0:
                g['fps'].append(r['fps'])
            if r['gpu']:
                g['gpus'][gpu_name(r['gpu'])] += 1
            if r['device']:
                g['devices'][cell(r['device'])] += 1
            if r['app'] and vkey(r['app']) > vkey(g['last']):
                g['last'] = r['app']
        elif c in ('performance', 'graphics'):
            g['problems'] += 1
        else:
            g['fails'] += 1
        if c != 'other_emu' and r['app'] and vkey(r['app']) > vkey(g['any']):
            g['any'] = r['app']
        if r['elsewhere'] == 'yes':
            g['elsewhere_yes'] += 1
        elif r['elsewhere'] == 'no':
            g['elsewhere_no'] += 1
    out = []
    for g in games.values():
        out.append({**g, 'stars': f'{sum(g["stars"]) / len(g["stars"]):.1f}' if g['stars'] else '-',
                    'fps': str(round(sum(g['fps']) / len(g['fps']))) if g['fps'] else '-',
                    'last': g['last'] or g['any'] or '-',
                    'gpus': ', '.join(k for k, _ in g['gpus'].most_common(12) if k) or '-',
                    'devices': ', '.join(k for k, _ in g['devices'].most_common(3)) or '-'})
    out.sort(key=lambda g: (g['works'] == 0, g['name'].lower(), g['id']))
    return out


def render(rows, when):
    head = [f'# 3decker-NX: what players report, per game (GameFinder), written by tools/compat/community.py from the reports. Snapshot {when}.',
            '\t'.join(COLUMNS)]
    return '\n'.join(head + ['\t'.join(str(r[c]) for c in COLUMNS) for r in rows]) + '\n'


def load(paths):
    data = []
    for p in paths:
        d = json.loads(pathlib.Path(p).read_text(encoding='utf-8'))
        if d and isinstance(d[0], list):   # --paginate --slurp: one array per page
            d = [i for page in d for i in page]
        data += d
    return data


def write(issues, out=OUT, when=None, repo=REPO):
    rows = table(reports(issues), profile_names(repo))
    out.write_text(render(rows, when or datetime.date.today().isoformat()), encoding='utf-8', newline='\n')
    return rows


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ['fetch']:
        issues = []
        for src in SOURCES:
            p = subprocess.run(['gh', 'api', '--paginate', '--slurp', src], capture_output=True, text=True, encoding='utf-8')
            if p.returncode != 0:
                print(f'gh api {src}: {p.stderr.strip()}')
                return 1
            d = json.loads(p.stdout)
            issues += [i for page in d for i in page] if d and isinstance(d[0], list) else d
    elif argv[:1] == ['write'] and len(argv) > 1:
        issues = load(argv[1:])
    else:
        print(__doc__)
        return 2
    rows = write(issues)
    print(f'{OUT.relative_to(REPO)}: {len(rows)} games, {sum(r["works"] for r in rows)} works reports, '
          f'{sum(1 for r in rows if r["id"] == "-")} without a profile ID')
    return 0


if __name__ == '__main__':
    sys.exit(main())
