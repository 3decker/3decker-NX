#!/usr/bin/env python3
# 3DECKER-NX: new file
"""The size of the list of releases that the installed apps read, before one more release goes in.

Every app reads GitHub's .../releases?per_page=30 (versions up to 2.0.4: per_page=10) and refuses an answer over 4 MB (Updater.MAX_LIST, the same in every version so far): past that
none of them would find an update again, and no update could mend it. A file of a release takes about 1.5 KB of that answer, its notes what they weigh.

  release_list.py --repo OWNER/NAME --notes FILE --files NAME...    the list as it will be with that release: exit 1 when it is over LIMIT
  release_list.py --repo OWNER/NAME --old                           the small updates (.patch) of the releases past the newest KEEP versions, one "TAG<tab>FILE" a line

An app is offered the newest release (or the newest that is no pre-release), so the small updates of older ones bring nobody up to date. At most they spare an app in pieces that is still
on that version some MB when it adds a console. The APKs and the .split files stay: such an app downloads the console from its own version's release. This script only reads; it deletes
nothing. Standard library only."""
import argparse, json, os, re, sys, urllib.request
from pathlib import Path

LIMIT = 2 << 20   # half of what the apps read
KEEP = 3          # versions whose small updates stay: the newest, and the newest full release while the last ones are pre-releases
VERSION = re.compile(r'v\d+\.\d+\.\d+(\.\d+)?(-\d+)?')
ENTRY = 1700      # a file's entry, without its name (it is there twice): 1,484 bytes on average on 2027-01-01, with some room
RELEASE = 2500    # a release's own fields


def added(files, notes): return RELEASE + len(json.dumps(notes).encode()) + sum(ENTRY + 2 * len(f) for f in files)


def after(pages, files, notes):
    """{per_page: bytes} once the new release is in: the oldest of a full page leaves it, which is not counted on"""
    return {n: size + added(files, notes) for n, size in pages.items()}


def old(releases, keep=KEEP):
    """(tag, file) of the small updates past the newest keep versions. The newest full release keeps its own however old it is: apps without beta updates are offered that one"""
    l = sorted((r for r in releases if not r.get('draft') and VERSION.fullmatch(r['tag_name'])), key=lambda r: [int(x) for x in re.findall(r'\d+', r['tag_name'])], reverse=True)
    full = next((r['tag_name'] for r in l if not r.get('prerelease')), None)
    return [(r['tag_name'], a['name']) for r in l[keep:] if r['tag_name'] != full for a in r['assets'] if a['name'].endswith('.patch')]


def ask(repo, n):
    """The answer as an app gets it, without a key: drafts are not in it"""
    q = urllib.request.Request(f'https://api.github.com/repos/{repo}/releases?per_page={n}&t={os.urandom(6).hex()}', headers={'Accept': 'application/vnd.github+json', 'User-Agent': 'release-list', 'Cache-Control': 'no-cache'})
    with urllib.request.urlopen(q, timeout=60) as r: return r.read()


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--repo', required=True); p.add_argument('--notes', type=Path); p.add_argument('--files', nargs='*', default=[]); p.add_argument('--old', action='store_true')
    a = p.parse_args(argv)
    got = {n: ask(a.repo, n) for n in (30, 10)}
    releases = json.loads(got[30])
    if not isinstance(releases, list) or not releases: raise SystemExit('the answer is not a list of releases')
    o = old(releases)
    if a.old:
        for t, f in o: print(f'{t}\t{f}')
        return 0
    sizes = after({n: len(b) for n, b in got.items()}, [Path(f).name for f in a.files], a.notes.read_text(encoding='utf-8-sig') if a.notes else '')
    for n, s in sizes.items(): print(f'  the list of {n} releases: {len(got[n]):,} bytes now, about {s:,} with this one (limit {LIMIT:,}; the apps stop reading at {4 << 20:,})')
    if max(sizes.values()) <= LIMIT: return 0
    print(f'  TOO LARGE: every installed app would be near the size at which it finds no more updates. {len(o)} small updates of older releases bring nobody up to date any more (release_list.py --repo {a.repo} --old lists them)')
    return 1


if __name__ == '__main__': sys.exit(main())
