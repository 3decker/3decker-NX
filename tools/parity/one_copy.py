#!/usr/bin/env python3
"""3DECKER-NX: commits that changed only one of the engine's copies, so a fix is not left out of the others.

The Vulkan renderer exists three times (dm/gfx/vk_android for Adreno, dm/gfx/vk_android_mali, s2/dm/gfx/vk_android for Switch 2) and the rest of the host
twice (dm/, s2/dm/). For each commit of a range, a changed file that also exists in another copy counts; the commit is listed with the copies it did not touch.

  python3 -I tools/parity/one_copy.py [--range v1.7.4..HEAD] [--all]      default range: the newest v* tag..HEAD; --all: the answered ones too

What was decided goes into tools/parity/decided.tsv: "commit<TAB>copy<TAB>ported|not needed|open<TAB>why" (copy: adreno, mali, s2 or host; the commit by at least 9 digits).
"ported" and "not needed" hide that copy; "open" keeps it listed with its reason. It is a reading aid: it always ends with 0 unless a row or the range is wrong.
"""
from __future__ import annotations

import argparse
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
DECIDED = ROOT / 'tools/parity/decided.tsv'
STATES = ('ported', 'not needed', 'open')
CODE = ('.c', '.h', '.cpp', '.inc', '.py')
VK = {'adreno': 'dm/gfx/vk_android/', 'mali': 'dm/gfx/vk_android_mali/', 's2': 's2/dm/gfx/vk_android/'}
HOST = {'host': 'dm/', 's2': 's2/dm/'}
SKIP = ('dm/games/', 'dm/third_party/', '/tests/')


def twins(path: str) -> tuple[str, dict[str, str]]:
    """(the copy the file is in, {another copy: the same file there}); ('', {}) for a file that has no copies"""
    if not path.endswith(CODE) or any(s in path for s in SKIP): return '', {}
    for group in (VK, HOST):
        for name, d in group.items():
            if path.startswith(d):
                return name, {n: o + path[len(d):] for n, o in group.items() if n != name}
    return '', {}


def missing(changed: list[str], tracked: set[str]) -> dict[str, list[str]]:
    """{copy the commit did not touch: [the files changed elsewhere that it has too]}"""
    done, out = set(changed), {}
    for p in changed:
        for name, other in twins(p)[1].items():
            if other in tracked and other not in done: out.setdefault(name, []).append(p)
    return out


def decided(text: str) -> dict[tuple[str, str], tuple[str, str]]:
    out = {}
    for n, line in enumerate(text.splitlines(), 1):
        if not line.strip() or line.startswith('#'): continue
        c = line.split('\t')
        if len(c) != 4 or len(c[0]) < 9 or c[1] not in {*VK, *HOST} or c[2] not in STATES:
            raise ValueError(f'decided.tsv:{n}: commit<TAB>copy<TAB>{"|".join(STATES)}<TAB>why')
        out[c[0][:9], c[1]] = (c[2], c[3])
    return out


def git(*a: str) -> str:
    return subprocess.run(['git', '-C', str(ROOT), *a], check=True, capture_output=True, encoding='utf-8').stdout


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    ap.add_argument('--range')
    ap.add_argument('--all', action='store_true', help='also what decided.tsv answers')
    a = ap.parse_args(argv)
    if hasattr(sys.stdout, 'reconfigure'): sys.stdout.reconfigure(encoding='utf-8')
    try:
        rng = a.range or git('describe', '--tags', '--abbrev=0', '--match', 'v*').strip() + '..HEAD'
        log = git('log', '--no-merges', '--name-only', '--format=%x01%H%x02%s', rng)
        tracked = set(git('ls-files', 'dm', 's2/dm').splitlines())
        known = decided(DECIDED.read_text(encoding='utf-8') if DECIDED.exists() else '')
    except (subprocess.CalledProcessError, ValueError) as e:
        print(getattr(e, 'stderr', None) or e, file=sys.stderr)
        return 1
    commits = 0
    for block in log.split('\x01')[1:]:
        head, *files = block.splitlines()
        sha, subject = head.split('\x02', 1)
        rows = []
        for name, paths in sorted(missing([f for f in files if f], tracked).items()):
            state, why = known.get((sha[:9], name), ('', ''))
            if state in ('ported', 'not needed') and not a.all: continue
            rows.append(f'    {name}: {state + ", " + why if state else "not answered"} ({", ".join(p.rsplit("/", 1)[-1] for p in paths)})')
        if rows:
            commits += 1
            print(f'{sha[:9]} {subject}', *rows, sep='\n')
    print(f'{commits} commits of {rng} changed one copy only')
    return 0


if __name__ == '__main__':
    sys.exit(main())
