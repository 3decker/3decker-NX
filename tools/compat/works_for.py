#!/usr/bin/env python3
"""3DECKER-NX: what worked for other players, per game and kind of phone, as works.json: the game page's "It works for others" (WorksFor.java).

From the "It works well" reports of 4 or 5 stars that the app sends (3decker/3decker-NX-reports): how many players, their stars and speed, the GPU driver
most of them used and the settings most of them share. Two levels: the exact GPU, and phones alike (family(): the GPUs one driver build is made for, the same
in WorksFor.java). A device model counts once a game, with its last report, so one player's five reports are one.

Only what the app filled in: never the player's text, the author, a log, or a driver maker's handle (the words in brackets are cut).

  python -I tools/compat/works_for.py fetch OUT.json [ASSET]     gh api the reports, then write
  python -I tools/compat/works_for.py write OUT.json <issues.json>    from a file (gh api --paginate --slurp output)

{"format": 1, "made": day, "games": {title ID: {GPU or family: {"n", "stars", "fps"?, "app", "driver"?, "driver_n"?, "code"?, "set_n"?, "bad"?}}}}
code: a settings code (SettingsCode) of the values more than half of them share; absent when they play with the recommended ones. bad: the phones of the same
group that sent a problem of this game and never a good report. Python 3 standard library only; runs with python -I.
"""
import base64
import collections
import datetime
import json
import pathlib
import re
import statistics
import subprocess
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import community  # noqa: E402
import compat_table  # noqa: E402

CODE = re.compile(r'^3DNX1\.[A-Za-z0-9_-]{4,2000}$')
OPEN = {'crash', 'graphics', 'performance'}
FAMILY_LEAST = 2   # of phones alike, one report is too little to go by


def family(gpu):
    """The GPUs that share drivers and behave alike, '' when not known. WorksFor.family is the same"""
    a = re.search(r'Adreno\D*(\d{3})', gpu)
    if a:
        n = int(a[1])
        if n < 700:
            return '' if n < 600 else 'Adreno 610-630' if n < 640 else 'Adreno 640-690'
        if n < 800:
            return 'Adreno 710-720' if n <= 720 else 'Adreno 725-750'
        return 'Adreno 810-829' if n < 830 else 'Adreno 830-850'
    m = re.search(r'(?:Mali-|Immortalis-)G(\d+)', gpu)
    if m:
        n = int(m[1])
        return 'Mali-G57-G78' if n < 100 else 'Mali-G310-G715' if n < 720 else 'Mali-G720-G925'
    return 'Xclipse' if 'Xclipse' in gpu else ''


def driver(s):
    """'Turnip T31v2 (@name) (27.0.0)' -> 'Turnip T31v2'; '' for none said. WorksFor.driverName is the same"""
    s = re.sub(r'\([^()]*\)', ' ', re.sub(r'\([^()]*\)', ' ', s or ''))
    return ' '.join(re.sub(r'[()].*$', '', s).split())[:60]


def values(code, tid):
    """The settings of a code as {key: value text}; None for a code that is not this game's"""
    if not code:
        return {}
    if not CODE.match(code):
        return None
    try:
        body = base64.urlsafe_b64decode(code[6:] + '=' * (-len(code[6:]) % 4)).decode('utf-8')
    except (ValueError, UnicodeDecodeError):
        return None
    if not body.upper().startswith(tid + '|'):
        return None
    return dict(kv.split('=', 1) for kv in body[17:].split(';') if '=' in kv)


def encode(tid, vals):
    if not vals:
        return None
    s = tid + '|' + ';'.join(f'{k}={v}' for k, v in sorted(vals.items()))
    return '3DNX1.' + base64.urlsafe_b64encode(s.encode()).decode().rstrip('=')


def reports(issues):
    out = []
    for i in issues:
        labels = {l['name'] if isinstance(l, dict) else l for l in i.get('labels', [])}
        if 'pull_request' in i or labels & community.LEFT_OUT or i.get('state_reason') == 'not_planned':
            continue
        b = compat_table.app_box_lines(i.get('body'))
        g = community.GAME.match((b or {}).get('game', ''))
        if not g or re.fullmatch('0+', g['id']) or b.get('category') not in OPEN | {'works'}:
            continue
        tid = g['id'].upper()
        num = lambda k: float(b[k]) if re.fullmatch(r'\d+(\.\d+)?', b.get(k, '')) else 0.0
        m = community.APP.search(b.get('app', ''))
        out.append({'id': tid, 'n': i['number'], 'cat': b['category'], 'rating': int(num('rating')), 'fps': num('fps_avg'), 'app': m[1] if m else '',
                    'gpu': community.gpu_name(b.get('gpu', '')), 'device': b.get('device', ''), 'driver': driver(b.get('driver', '')),
                    'values': values(b.get('settings_code', ''), tid)})
    return out


def group(tid, good, bad):
    e = {'n': len(good), 'stars': round(sum(r['rating'] for r in good) / len(good), 1), 'app': max((r['app'] for r in good), key=community.vkey)}
    fps = [r['fps'] for r in good if r['fps'] >= 5]
    if fps:
        e['fps'] = round(statistics.median(fps))
    d = collections.Counter(r['driver'] for r in sorted(good, key=lambda r: -r['n']) if r['driver']).most_common(1)
    if d and (d[0][1] > 1 or len(good) == 1):   # one of several, each with another driver: no driver to name
        e['driver'], e['driver_n'] = d[0]
    # the settings of those who used that driver: what goes together is taken together
    same = [r for r in good if r['values'] is not None and r['driver'] == e.get('driver', r['driver'])]
    if same:
        keep = {}
        for k in {k for r in same for k in r['values']}:
            v, n = collections.Counter(r['values'].get(k) for r in same).most_common(1)[0]
            if v is not None and 2 * n > len(same):
                keep[k] = v
        code = encode(tid, keep)
        if code:
            e['code'] = code
        e['set_n'] = len(same)
    if bad:
        e['bad'] = bad
    return e


def build(reps):
    last, trouble = {}, collections.defaultdict(set)
    for r in sorted(reps, key=lambda r: r['n']):
        if not r['gpu']:
            continue
        key = (r['id'], r['gpu'], r['device'])
        if r['cat'] == 'works' and r['rating'] >= 4:
            last[key] = r
        else:
            trouble[r['id']].add(key)
    games = collections.defaultdict(lambda: collections.defaultdict(list))
    for (tid, gpu, _), r in last.items():
        games[tid][gpu].append(r)
        f = family(gpu)
        if f:
            games[tid][f].append(r)
    out = {}
    for tid in sorted(games):
        for name, good in sorted(games[tid].items()):
            fam = not any(r['gpu'] == name for r in good)
            if fam and len(good) < FAMILY_LEAST:
                continue
            bad = len([k for k in trouble[tid] if k not in last and (family(k[1]) == name if fam else k[1] == name)])
            out.setdefault(tid, {})[name] = group(tid, good, bad)
    return out


def main(argv):
    if len(argv) < 2 or argv[0] not in ('fetch', 'write'):
        sys.exit(__doc__)
    if argv[0] == 'fetch':
        p = subprocess.run(['gh', 'api', '--paginate', '--slurp', community.SOURCES[0]], capture_output=True, text=True, encoding='utf-8')
        if p.returncode:
            sys.exit('works_for: gh api: ' + p.stderr.strip())
        issues, outs = [i for page in json.loads(p.stdout) for i in page], argv[1:]
    else:
        d = json.loads(pathlib.Path(argv[2]).read_text('utf-8'))
        issues, outs = [i for p in d for i in p] if d and isinstance(d[0], list) else d, argv[1:2]
    games = build(reports(issues))
    if argv[0] == 'fetch' and len(games) < 20:
        sys.exit(f'works_for: only {len(games)} games: the reports were not read whole, nothing written')
    text = json.dumps({'format': 1, 'made': datetime.date.today().isoformat(), 'games': games}, ensure_ascii=False, separators=(',', ':'), sort_keys=True)
    for o in outs:
        pathlib.Path(o).write_text(text.replace('},"0', '},\n"0') + '\n', 'utf-8', newline='\n')
    print(f'{", ".join(outs)}: {len(games)} games, {sum(map(len, games.values()))} groups, {len(text) // 1024} KB')


if __name__ == '__main__':
    main(sys.argv[1:])
