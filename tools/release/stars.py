#!/usr/bin/env python3
"""3decker-NX: what players say of the app, 1 to 5 stars, for the front page and the download page.

    stars.py fetch     # reads the opinions sent from the app (issues labeled opinion in the reports repository, one a week; gh) into docs/stars.tsv

public_pages.py writes docs/stars.tsv's figures between the pages' stars marks. Every opinion counts, the bad ones too; no words, phones or names are kept.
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
WAIT = 120


def count(bodies):
    """{'1'..'5', 'yes', 'maybe', 'no': N} of the opinions among the comments' texts"""
    n = dict.fromkeys(['5', '4', '3', '2', '1', 'yes', 'maybe', 'no'], 0)
    for b in bodies:
        box = re.search(r'```text\n(.*?)\n```', b, re.S)
        if not MARK.search(b) or not box:   # someone's own comment on the issue
            continue
        d = dict(l.split(': ', 1) for l in box[1].splitlines() if ': ' in l)
        if d.get('category') != 'opinion' or d.get('stars') not in ('1', '2', '3', '4', '5'):
            continue
        n[d['stars']] += 1
        if d.get('recommend') in ('yes', 'maybe', 'no'):
            n[d['recommend']] += 1
    return n


def write(path, n, day):
    path.write_text(f'# The opinions players sent from the app up to {day}, by stars and by "Would you recommend it to a friend?" (tools/release/stars.py)\n'
                    + ''.join(f'{k}\t{v}\n' for k, v in n.items()), encoding='utf-8', newline='\n')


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
    n['answered'] = n['yes'] + n['maybe'] + n['no']
    n['day'] = re.search(r'up to (\d{4}-\d\d-\d\d)', text)[1]
    return n


def gh(path):
    p = subprocess.run(['gh', 'api', '--paginate', '--slurp', path], capture_output=True, timeout=WAIT)
    if p.returncode:
        raise SystemExit('gh failed: ' + p.stderr.decode('utf-8', 'replace')[-300:])
    return [x for page in json.loads(p.stdout.decode('utf-8')) for x in page]


def main():
    if sys.argv[1:] != ['fetch']:
        raise SystemExit(__doc__)
    bodies = [c['body'] or '' for i in gh(f'repos/{REPORTS}/issues?labels=opinion&state=all&per_page=100') if i['comments']
              for c in gh(f'repos/{REPORTS}/issues/{i["number"]}/comments?per_page=100')]
    write(REPO / FILE, count(bodies), datetime.date.today().isoformat())
    n = read(REPO)
    print(f'{FILE}: ' + (f"{n['average']} of 5, {n['total']} opinions" if n else 'no opinions'))


if __name__ == '__main__':
    main()
