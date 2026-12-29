"""3DECKER-NX: the reports Worker's snapshot of the older reports (worker/snapshot.js in 3decker/3decker-NX-reports), made anew, with an alarm.

/compat and /community.tsv count the reports in the snapshot, those the Worker's timer keeps after it (grow.js, once an hour) and, from GitHub, the newest ones (at
most reports.js PAGES pages of 100). No daily deploy is needed: the snapshot is made anew at each version, which also empties what the timer kept. If the timer stops,
both pages end up incomplete, and the alarm says it before. So at each version:

  python -I tools/release/reports_snapshot.py refresh [--repo <clone>]    reads every report (gh api), writes snapshot.js in the clone and runs its tests
  python -I tools/release/reports_snapshot.py check [--repo <clone>]      only the alarm: how many reports still fit in the live Worker

The clone of 3decker-NX-reports: --repo, else the environment's NX_REPORTS_REPO, else the folder 3decker-NX-reports beside this repository. This never commits,
pushes or deploys: it prints what is left to do. Needs gh signed in, and Node.js (or VS Code, whose own Node it uses).

Exit code: 0 done, 1 an error (the snapshot stays as it was), 3 the alarm: fewer than ALARM reports still fit in the live Worker (its timer
is not keeping up), so deploy it with a new snapshot now,
4 the live Worker did not say how many still fit, so the alarm is not known for it (the clone's work is done).
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REPORTS = 'repos/3decker/3decker-NX-reports/issues?state=all'
LIVE = 'https://3decker-nx-reports.3deckertool.workers.dev/community.tsv'
ALARM = 300
WAIT = 600   # seconds for one command: a stuck network call must not hang a release


class Stop(Exception):
    pass


def left(snapshot_js, reports_js, newest):
    """How many more reports fit before the pages miss some: (left, the snapshot's highest number)"""
    to, pages = re.search(r'SNAPSHOT = \{ to: (\d+)', snapshot_js), re.search(r'PAGES = (\d+)', reports_js)
    if not to or not pages:
        raise Stop('the clone has no snapshot.js / reports.js of the kind this reads')
    return int(to[1]) + int(pages[1]) * 100 - newest, int(to[1])


def alarm(where, n):
    """The line for n reports left, and whether it is the alarm"""
    if n is None:
        return f'{where}: does not say (it has no snapshot yet, or could not be read)', False
    if n < 0:
        return f'ALARM: {where}: {-n} reports are missing from /compat and /community.tsv. Deploy the Worker with a new snapshot now', True
    if n < ALARM:
        return f'ALARM: {where}: only {n} more reports fit. Deploy the Worker with a new snapshot now', True
    return f'{where}: {n} more reports fit', False


def node():
    """Node.js, or VS Code's: (program, environment)"""
    n = shutil.which('node')
    if n:
        return n, dict(os.environ)
    code = Path(os.environ.get('LOCALAPPDATA', ''), 'Programs/Microsoft VS Code/Code.exe')
    if code.is_file():
        return str(code), dict(os.environ, ELECTRON_RUN_AS_NODE='1')
    raise Stop('needs Node.js (or VS Code)')


def run(cmd, **more):
    try:
        return subprocess.run(cmd, capture_output=True, encoding='utf-8', timeout=WAIT, **more)
    except subprocess.TimeoutExpired:
        raise Stop(f'{Path(cmd[0]).name} did not end in {WAIT} s') from None


def gh(*args):
    p = run(['gh', 'api', *args])
    if p.returncode:
        raise Stop('gh api: ' + p.stderr.strip())
    return p.stdout


def live_left():
    try:
        q = urllib.request.Request(LIVE, headers={'User-Agent': '3decker-NX-release'})
        with urllib.request.urlopen(q, timeout=30) as r:
            v = r.headers.get('X-Reports-Left')
        return None if v is None else int(v)
    except (OSError, ValueError):
        return None


def clone(arg):
    p = Path(arg or os.environ.get('NX_REPORTS_REPO') or ROOT.parent / '3decker-NX-reports').resolve()
    if not (p / 'worker/snapshot-make.mjs').is_file():
        raise Stop(f'{p} is not an up-to-date clone of 3decker-NX-reports (no worker/snapshot-make.mjs): pass --repo <clone>')
    return p / 'worker'


def texts(w):
    """snapshot.js and reports.js"""
    return [(w / f).read_text(encoding='utf-8') for f in ('snapshot.js', 'reports.js')]


def refresh(w):
    """The clone's snapshot.js made anew and tested; put back as it was when a step fails. Returns (the newest report's number, left()'s answer)"""
    exe, env = node()
    out, old = w / 'snapshot.js', (w / 'snapshot.js').read_bytes()
    pages = json.loads(gh('--paginate', '--slurp', REPORTS + '&per_page=100'))
    with tempfile.TemporaryDirectory(prefix='nxsnap_') as t:
        Path(t, 'issues.json').write_text(json.dumps(pages), encoding='utf-8')
        try:
            for a in ([str(w / 'snapshot-make.mjs'), str(out), str(Path(t, 'issues.json'))], [str(w / 'snapshot.test.mjs')]):
                p = run([exe, *a], env=env)
                if p.returncode:
                    raise Stop(f'{Path(a[0]).name} failed:\n{p.stdout[-3000:]}{p.stderr[-1500:]}')
                if 'make' in a[0]:
                    print(p.stdout.strip())
            newest = max(i['number'] for page in pages for i in page)
            return newest, left(*texts(w), newest)
        except BaseException:
            out.write_bytes(old)
            raise


def main(argv=None):
    sys.stdout.reconfigure(encoding='utf-8')
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('what', choices=('refresh', 'check'))
    ap.add_argument('--repo')
    a = ap.parse_args(argv)
    try:
        w = clone(a.repo)
        before = texts(w)[0]
        if a.what == 'refresh':
            newest, (now, to) = refresh(w)
        else:
            newest = json.loads(gh(REPORTS + '&per_page=1'))[0]['number']
            now, to = left(*texts(w), newest)
    except (Stop, OSError, ValueError, LookupError) as e:
        print(f'reports_snapshot: {e}', file=sys.stderr)
        return 1
    print(f'newest report #{newest}, the clone\'s snapshot covers up to #{to}')
    live = live_left()
    print(f'the clone\'s snapshot alone: {now} more reports fit (between versions the Worker\'s timer keeps the newer ones)')
    text, bad = alarm('the live Worker', live)
    print(text)
    if a.what == 'refresh' and texts(w)[0] != before:
        print('left to do: commit and push worker/snapshot.js in the clone, and deploy the Worker with it')
    return 3 if bad else 4 if live is None else 0


if __name__ == '__main__':
    sys.exit(main())
