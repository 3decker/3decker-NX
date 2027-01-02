#!/usr/bin/env python3
"""3decker-NX: what players say of the app, 1 to 5 stars, for the front page and the download page.

    stars.py fetch     # reads the opinions sent from the app (issues labeled opinion in the reports repository, one a week; gh) into docs/stars.tsv

public_pages.py writes docs/stars.tsv's figures between the pages' stars marks. Every opinion counts, the bad ones too; no words, phone models or names are kept.
From app 1.8.6 on an opinion carries a mark of its installation (a hash of a random number, opinion.js): of each installation only the last opinion counts. The older
ones have no mark and count one each. Also kept: the stars by kind of graphics chip and by version of the app, and the main problems given with 1 to 3 stars.
release.ps1 runs it once a day at most, as community.py. Python 3 standard library only; runs with python -I.
"""
import datetime
import json
import pathlib
import re
import subprocess
import sys

REPO = pathlib.Path(__file__).resolve().parents[2]
FILE = 'docs/stars.tsv'
REPORTS = '3decker/3decker-NX-reports'
MARK = re.compile(r'<!-- opinion [0-9a-f]+ [0-9a-f]+ -->')
SURVEY = re.compile(r'^\\?\[survey \d+\\?\] likes: ', re.M)   # Opinion.surveyText, as the Worker writes it (survey.py counts its answers)
VOTER = re.compile(r'<!-- voter ([0-9a-f]+) -->')
WAIT = 120
KINDS = ('fast', 'adreno', 'mali', 'other')   # Adreno 740 and up without the 81x, the other Adreno, Mali and PowerVR, the rest (Xclipse)
WHY = ('start', 'slow', 'crash', 'picture', 'hard', 'other')   # Opinion.java's
ENOUGH = 20   # opinions of a version before its own average is shown


def kind(gpu):
    a = re.search(r'Adreno\D*(\d{3})', gpu)
    if a:
        return 'fast' if int(a[1]) >= 740 and not 800 <= int(a[1]) < 820 else 'adreno'
    return 'mali' if re.search('Mali|Immortalis|PowerVR', gpu) else 'other'


def count(bodies):
    """{'1'..'5', 'yes', 'maybe', 'no': N} of the opinions among the comments' texts (oldest first), and 'gpu <kind> <stars>', 'app <X.Y.Z> <stars>', 'why <problem>'"""
    last = {}
    for i, b in enumerate(bodies):
        v = VOTER.search(b)
        k = v[1] if v else i
        if k in last and SURVEY.search(b):   # the survey asks neither: what the installation said before stays, and its new stars count
            for l in re.findall(r'^(?:recommend|problem): \w+$', last[k], re.M):
                if l.split(':')[0] + ': ' not in b and (l.startswith('recommend') or re.search(r'^stars: [1-3]$', b, re.M)):
                    b = b.replace('category: opinion\n', f'category: opinion\n{l}\n', 1)
        last[k] = b
    bodies = last.values()
    n = dict.fromkeys(['5', '4', '3', '2', '1', 'yes', 'maybe', 'no'], 0)
    for b in bodies:
        box = re.search(r'```text\n(.*?)\n```', b, re.S)
        if not MARK.search(b) or not box:   # someone's own comment on the issue
            continue
        d = dict(l.split(': ', 1) for l in box[1].splitlines() if ': ' in l)
        if d.get('category') != 'opinion' or d.get('stars') not in ('1', '2', '3', '4', '5'):
            continue
        n[d['stars']] += 1
        app = re.search(r'\b(\d+\.\d+\.\d+)\b', d.get('app', ''))
        for k in (f"gpu {kind(d['gpu'])} {d['stars']}" if d.get('gpu') else '', f"app {app[1]} {d['stars']}" if app else '', f"why {d['problem']}" if d.get('problem') in WHY else ''):
            if k:
                n[k] = n.get(k, 0) + 1
        if d.get('recommend') in ('yes', 'maybe', 'no'):
            n[d['recommend']] += 1
    return n


def write(path, n, day):
    path.write_text(f'# The opinions players sent from the app up to {day}, by stars and by "Would you recommend it to a friend?" (tools/release/stars.py)\n'
                    + ''.join(f'{k}\t{v}\n' for k, v in n.items()), encoding='utf-8', newline='\n')


def mean(n, prefix=''):
    """(average with one decimal, how many) of the stars under prefix"""
    s = [n.get(f'{prefix}{i}', 0) for i in range(1, 6)]
    return (f'{sum(i * k for i, k in enumerate(s, 1)) / sum(s):.1f}' if sum(s) else None), sum(s)


def read(repo):
    """docs/stars.tsv: its counts, with total, average (one decimal) and the day; None without opinions"""
    try:
        text = (repo / FILE).read_text(encoding='utf-8')
    except FileNotFoundError:
        return None
    n = {k: int(v) for k, v in (l.split('\t') for l in text.splitlines() if l and not l.startswith('#'))}
    n['total'] = sum(n[str(i)] for i in range(1, 6))
    if not n['total']:
        return None
    n['average'] = f"{sum(i * n[str(i)] for i in range(1, 6)) / n['total']:.1f}"
    n['kinds'] = [(k, *mean(n, f'gpu {k} ')) for k in KINDS if mean(n, f'gpu {k} ')[1]]
    apps = sorted({k.split(' ')[1] for k in n if k.startswith('app ')}, key=lambda v: [int(x) for x in v.split('.')], reverse=True)
    n['newest'] = next(((v, *mean(n, f'app {v} ')) for v in apps if mean(n, f'app {v} ')[1] >= ENOUGH), None)   # the newest version with enough opinions
    n['problems'] = sorted(((k, n[f'why {k}']) for k in WHY if n.get(f'why {k}')), key=lambda x: -x[1])
    n['answered'] = n['yes'] + n['maybe'] + n['no']
    n['day'] = re.search(r'up to (\d{4}-\d\d-\d\d)', text)[1]
    return n


def gh(path):
    p = subprocess.run(['gh', 'api', '--paginate', '--slurp', path], capture_output=True, timeout=WAIT)
    if p.returncode:
        raise SystemExit('gh failed: ' + p.stderr.decode('utf-8', 'replace')[-300:])
    return [x for page in json.loads(p.stdout.decode('utf-8')) for x in page]


def opinions():
    """The text of every comment on the weeks' issues, the oldest first"""
    got = [c for i in gh(f'repos/{REPORTS}/issues?labels=opinion&state=all&per_page=100') if i['comments']
              for c in gh(f'repos/{REPORTS}/issues/{i["number"]}/comments?per_page=100')]
    return [c['body'] or '' for c in sorted(got, key=lambda c: c['created_at'])]


def main():
    if sys.argv[1:] != ['fetch']:
        raise SystemExit(__doc__)
    write(REPO / FILE, count(opinions()), datetime.date.today().isoformat())
    n = read(REPO)
    print(f'{FILE}: ' + (f"{n['average']} of 5, {n['total']} opinions" if n else 'no opinions'))


if __name__ == '__main__':
    main()
