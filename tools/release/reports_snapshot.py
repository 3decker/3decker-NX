"""3DECKER-NX: the reports Worker's snapshot of the older reports (worker/snapshot.js in 3decker/3decker-NX-reports), made anew, with an alarm.

/compat and /community.tsv count the reports in the snapshot and, from GitHub, the newest ones (at most reports.js PAGES pages of 100). When more reports than
that arrive after the snapshot, both pages say they are incomplete. So at each version:

  python -I tools/release/reports_snapshot.py refresh [--repo <clone>]    reads every report (gh api), writes snapshot.js in the clone and runs its tests
  python -I tools/release/reports_snapshot.py check [--repo <clone>]      only the alarm: how many reports still fit, in the clone's snapshot and in the live Worker

The clone of 3decker-NX-reports: --repo, else the environment's NX_REPORTS_REPO, else the folder 3decker-NX-reports beside this repository. This never commits,
pushes or deploys: it prints what is left to do. Needs gh signed in, and Node.js (or VS Code, whose own Node it uses).

Exit code: 0 done, 1 an error (the snapshot stays as it was), 3 the alarm: fewer than ALARM reports still fit, so deploy the Worker with a new snapshot now.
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


def gh(*args):
    p = subprocess.run(['gh', 'api', *args], capture_output=True, encoding='utf-8')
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


def refresh(w):
    """The clone's snapshot.js made anew and tested; put back as it was when a step fails. Returns the newest report's number"""
    exe, env = node()
    out, old = w / 'snapshot.js', (w / 'snapshot.js').read_bytes()
    pages = json.loads(gh('--paginate', '--slurp', REPORTS + '&per_page=100'))
    with tempfile.TemporaryDirectory(prefix='nxsnap_') as t:
        Path(t, 'issues.json').write_text(json.dumps(pages), encoding='utf-8')
        try:
            for a in ([str(w / 'snapshot-make.mjs'), str(out), str(Path(t, 'issues.json'))], [str(w / 'snapshot.test.mjs')]):
                p = subprocess.run([exe, *a], env=env, capture_output=True, encoding='utf-8')
                if p.returncode:
                    raise Stop(f'{Path(a[0]).name} failed:\n{p.stdout[-3000:]}{p.stderr[-1500:]}')
                if 'make' in a[0]:
                    print(p.stdout.strip())
        except BaseException:
            out.write_bytes(old)
            raise
    return max(i['number'] for page in pages for i in page)


def main(argv=None):
    sys.stdout.reconfigure(encoding='utf-8')
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('what', choices=('refresh', 'check'))
    ap.add_argument('--repo')
    a = ap.parse_args(argv)
    try:
        w = clone(a.repo)
        read = lambda f: (w / f).read_text(encoding='utf-8')
        before = read('snapshot.js')
        newest = refresh(w) if a.what == 'refresh' else json.loads(gh(REPORTS + '&per_page=1'))[0]['number']
        now, to = left(read('snapshot.js'), read('reports.js'), newest)
    except (Stop, OSError, ValueError, LookupError) as e:
        print(f'reports_snapshot: {e}', file=sys.stderr)
        return 1
    print(f'newest report #{newest}, the clone\'s snapshot covers up to #{to}')
    lines = [alarm('the clone\'s snapshot', now), alarm('the live Worker', live_left())]
    for text, _ in lines:
        print(text)
    if a.what == 'refresh' and read('snapshot.js') != before:
        print('left to do: commit and push worker/snapshot.js in the clone, and deploy the Worker with it')
    return 3 if any(bad for _, bad in lines) else 0


if __name__ == '__main__':
    sys.exit(main())
