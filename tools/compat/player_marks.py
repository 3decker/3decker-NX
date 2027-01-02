#!/usr/bin/env python3
"""3DECKER-NX: the games that say "not tested" while players' reports say they work.

A profile we never ran is marked untested in four places: its own README.md, README.md, dm/games/README.md and the app's list (games.tsv, and
build.gradle, which read the profile's README.md). When players report it working (3decker/3decker-NX-reports), all four say what the reports say, and
never that we ran it. player_marks.tsv holds the counts; the texts are made from it, so they stay equal. Which words (verdict()):
  works at least twice as many reports that it works as reports of a problem: "players report it working"
  fails at least twice as many reports of a problem as that it works: "most reports say it closes" (the problem most of the reports tell, if one does)
  mixed the rest: "players' reports are mixed"; the last two always with both counts

  python -I tools/compat/player_marks.py count <issues.json>   the counts of the games marked untested (and of those already in player_marks.tsv)
  python -I tools/compat/player_marks.py write                 the texts; then run tools/compat/games_list.py build
  python -I tools/compat/player_marks.py check                 that the four places agree with player_marks.tsv

<issues.json>: gh api --paginate --slurp 'repos/3decker/3decker-NX-reports/issues?state=all&per_page=100'

What counts: an "It works" report of 4 or 5 stars whose log holds a run of at least a minute. A device model counts once. Nothing a player wrote is
taken, only what the app filled in. A page whose section was written by hand is not in player_marks.tsv and is left alone.
Python 3 standard library only.
"""
import collections
import datetime
import json
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import community  # noqa: E402
import compat_table  # noqa: E402
import games_list  # noqa: E402

REPO = games_list.REPO
TABLE = REPO / 'tools/compat/player_marks.tsv'
COLUMNS = ['id', 'works', 'models', 'minutes', 'app_first', 'app_last', 'low', 'crash', 'graphics', 'performance', 'build', 'other_models', 'counted', 'gpus', 'reports']
OURS = 'we have not run it on a phone of ours'   # import_profile.OURS: the words its check looks for
LINE = re.compile(r"\*\*(?:Players report it working in this app|Players' reports are mixed \([^()]*\)|Most reports [^()*]*\([^()]*\)); " + OURS + r'\*\*(?:, and more of them report problems)?')
ROW = re.compile(r"not tested by us; (?:players report it working(?:, and more of them report problems)?|players' reports are mixed \([^()]*\)|most reports [^();|]*\([^()]*\))")
GAMES_ROW = re.compile(r"; (?:players report it working|players' reports are mixed|most reports [^,;|]*), not run by us")
TITLE = '## What players report (3decker-NX)'
MADE = '<!-- made by tools/compat/player_marks.py -->'
SAYS = {'crash': 'say it closes', 'graphics': 'are of wrong graphics', 'performance': 'say it is slow', 'build': 'say it cannot be prepared'}
PROBLEMS = {'crash': 'that it closed or got stuck', 'graphics': 'of wrong graphics', 'performance': 'that it is slow', 'build': 'that it could not be prepared'}


def number(s):
    return float(s) if re.fullmatch(r'\d+(\.\d+)?', s or '') else 0.0


def plural(n, one):
    return f'{n} {one}' + ('' if n == 1 else 's')


def count(issues, wanted, day):
    """{title ID: row} of the games in `wanted` with a report that counts"""
    seen = collections.defaultdict(list)
    for i in issues:
        labels = {l['name'] if isinstance(l, dict) else l for l in i.get('labels', [])}
        if 'pull_request' in i or labels & community.LEFT_OUT or i.get('state_reason') == 'not_planned':
            continue
        b = compat_table.app_box_lines(i.get('body')) or {}
        g = community.GAME.match(b.get('game', ''))
        if not g or g['id'].upper() not in wanted or b.get('category') not in {'works', *PROBLEMS}:
            continue
        m = community.APP.search(b.get('app', ''))
        seen[g['id'].upper()].append({'n': i['number'], 'cat': b['category'], 'stars': number(b.get('rating')), 'min': number(b.get('session_min')), 'app': m[1] if m else '',
                                      'gpu': community.gpu_name(b.get('gpu', '')), 'device': b.get('device', '')})
    out = {}
    for tid, reps in seen.items():
        good = sorted((r for r in reps if r['cat'] == 'works' and r['stars'] >= 4 and r['min'] >= 1), key=lambda r: r['n'])
        if not good:
            continue
        devices = {r['device'] for r in good}
        apps = sorted((r['app'] for r in good if r['app']), key=community.vkey) or ['']
        gpus = collections.Counter(r['gpu'] for r in good if r['gpu'])
        out[tid] = {'id': tid, 'works': len(good), 'models': len(devices), 'minutes': int(max(r['min'] for r in good)), 'app_first': apps[0], 'app_last': apps[-1],
                    'low': sum(r['cat'] == 'works' and 0 < r['stars'] < 4 for r in reps), **{c: sum(r['cat'] == c for r in reps) for c in PROBLEMS},
                    'other_models': len({r['device'] for r in reps if r['cat'] != 'works'} - devices), 'counted': day,
                    'gpus': ', '.join(g for g, _ in sorted(gpus.items(), key=lambda x: (-x[1], x[0]))[:6]) + (' and others' if len(gpus) > 6 else ''),
                    'reports': ' '.join(f"#{r['n']}" for r in good[-8:])}
    return out


def rows():
    if not TABLE.is_file():
        return {}
    lines = [l.split('\t') for l in TABLE.read_text(encoding='utf-8').splitlines() if l and l[0] != '#']
    return {l[0]: dict(zip(COLUMNS, l)) for l in lines}


def verdict(r):
    """(what the reports say, the counts to say with it: '' when they say that it works)"""
    good, bad = int(r['works']), sum(int(r[c]) for c in PROBLEMS)
    if good >= 2 * bad:
        return 'players report it working', ''
    counts = f' ({good} that it works, {bad} of problems)'
    if bad < 2 * good:
        return "players' reports are mixed", counts
    top = max(PROBLEMS, key=lambda c: int(r[c]))
    return 'most reports ' + (SAYS[top] if 2 * int(r[top]) > good + bad else 'are of problems'), counts


def short(r):
    """The words of README.md's row"""
    return 'not tested by us; ' + ''.join(verdict(r))


def section(r):
    n, models = int(r['works']), int(r['models'])
    app = f"app {r['app_first']}" + (f" to {r['app_last']}" if r['app_last'] != r['app_first'] else '')
    tail = f" The last {len(r['reports'].split())}:" if n > len(r['reports'].split()) else ''
    out = [TITLE, MADE, '', f"Counted on {r['counted']}. **None of these runs is ours.**", '',
           f"- **It works: {plural(n, 'report')} of 4 or 5 stars from {plural(models, 'device model')}** ({r['gpus']}), {app}. The longest run is of {plural(int(r['minutes']), 'minute')}.{tail} {r['reports'].replace(' ', ', ')}."]
    if int(r['low']):
        out.append(f"- It runs, with 1 to 3 stars: {plural(int(r['low']), 'report')}.")
    bad = [f'{r[c]} {t}' for c, t in PROBLEMS.items() if int(r[c])]
    if bad:
        o = int(r['other_models'])
        out.append(f"- **Problems: {plural(sum(int(r[c]) for c in PROBLEMS), 'report')}**: {', '.join(bad)}. " + (f"{plural(o, 'device model')} sent only problems." if o else 'All from device models where it also works.'))
    else:
        out.append('- No report of a problem.')
    return '\n'.join(out) + '\n'


def page(text, r):
    """The profile's README.md with the players' line and section"""
    says, counts = verdict(r)
    line = f"**{says[0].upper()}{says[1:]}{counts or ' in this app'}; {OURS}** ([What players report](#what-players-report-3decker-nx))"
    text = re.sub(re.escape(TITLE) + r'\n' + re.escape(MADE) + r'\n.*?(?=^(?:## |<!-- )|\Z)', '', text, flags=re.M | re.S)
    if LINE.search(text):
        text = re.sub(LINE.pattern + re.escape(' ([What players report](#what-players-report-3decker-nx))'), lambda m: line, text)
    else:
        text = text.replace(' Never been run on Android.', '')
        text = text.replace(', never run on Android and not yet tested in 3decker-NX (sin probar)', ', never run on Android by its author. ' + line)
        text = re.sub(r', not yet tested in 3decker-NX \(sin probar\)', lambda m: '. ' + line, text)
        text = text.replace('not yet tested in 3decker-NX (sin probar)', line)
        text = text.replace('**It has never run on Android, in any app:**', '**Its author never ran it on Android:**')
        text = text.replace('**Nobody says they ran the game with it, on any device:**', '**No run by its author is known:**')
        text = text.replace('ot run in this app', 'ot run by us')   # of one version or option: players may have
        text = text.replace('**Android: not run on a phone yet.**', f'Android: {line}.')
        text = text.replace('3decker-NX ships it on the release list untested here, so players can test and report it', f'3decker-NX ships it. {line}')
    at = re.search(r'(?:^<!--[^\n]*-->\n+)?^## ', text, re.M)
    if at:
        return text[:at.start()] + section(r) + '\n' + text[at.start():]
    return text.rstrip('\n') + '\n\n' + section(r)


def readme_row(line, r):
    line = ROW.sub(lambda m: short(r), line)
    line = line.replace('not tested yet in this app and never run on Android', short(r)).replace('not tested yet in this app', short(r))
    return line.replace('| Not tested yet in this app', '| ' + short(r)[0].upper() + short(r)[1:])


def games_row(line, r):
    says = f'; {verdict(r)[0]}, not run by us'
    return re.sub(r', untested(?: here)?(?= \|)', says, GAMES_ROW.sub(lambda m: says, line))


def tables(which, have):
    """README.md or dm/games/README.md with the rows of these games"""
    out = []
    for line in (REPO / which).read_text(encoding='utf-8').split('\n'):
        m = re.match(r'\| .*? \| `([0-9A-F]{16})` \|', line)
        if m and m[1] in have:
            line = readme_row(line, have[m[1]]) if which == 'README.md' else games_row(line, have[m[1]])
        out.append(line)
    return '\n'.join(out)


def texts(have):
    """{path: text} of all that is made from player_marks.tsv"""
    out = {w: tables(w, have) for w in ('README.md', 'dm/games/README.md')}
    for tid, r in have.items():
        p = f'dm/games/{tid}/README.md'
        out[p] = page((REPO / p).read_text(encoding='utf-8'), r)
    return out


def check(have):
    bad = [f'{p}: not as player_marks.tsv says (player_marks.py write)' for p, t in texts(have).items() if (REPO / p).read_text(encoding='utf-8') != t]
    listed = {l.split('\t')[0]: l.split('\t')[4] for l in (games_list.ASSETS / 'games.tsv').read_text(encoding='utf-8').splitlines() if re.match(r'[0-9A-F]{16}\t', l)}
    for tid in have:
        t = (REPO / f'dm/games/{tid}/README.md').read_text(encoding='utf-8')
        if games_list.UNTESTED.search(t) or len(LINE.findall(t)) != 1 or t.count(TITLE) != 1:
            bad.append(f'{tid}: its README.md still says it is untested, or does not say once what players report')
        if listed.get(tid) == 'untested':
            bad.append(f'{tid}: the app\'s list says untested (games_list.py build)')
    return bad


def main(argv):
    if argv[:1] == ['count'] and len(argv) == 2:
        d = json.loads(pathlib.Path(argv[1]).read_text('utf-8'))
        issues = [i for p in d for i in p] if d and isinstance(d[0], list) else d
        wanted = {g['id'] for g in games_list.games(REPO) if g['status'] == 'untested' and g['id'].startswith('01')}
        have = {**rows(), **count(issues, wanted | set(rows()), datetime.date.today().isoformat())}
        TABLE.write_text('# 3DECKER-NX: games we never ran that players report working; made by tools/compat/player_marks.py count\n# ' + '\t'.join(COLUMNS) + '\n'
                         + ''.join('\t'.join(str(have[t][c]) for c in COLUMNS) + '\n' for t in sorted(have)), 'utf-8', newline='\n')
        print(f'{len(have)} games of {len(wanted)} marked untested')
    elif argv == ['write']:
        n = 0
        for p, t in texts(rows()).items():
            if (REPO / p).read_text(encoding='utf-8') != t:
                (REPO / p).write_text(t, 'utf-8', newline='\n')
                n += 1
        print(f'{n} files written')
    elif argv == ['check']:
        bad = check(rows())
        print('\n'.join(bad) or f'player_marks: {len(rows())} games agree in the four places')
        return bool(bad)
    else:
        sys.exit(__doc__)


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
