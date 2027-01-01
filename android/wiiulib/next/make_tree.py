#!/usr/bin/env python3
"""The source of the newer Cemu for the Wii U library: make_tree.py <a clone of SSimco/Cemu> <a new folder>

Joins Cemu f1e764ea to its Android port (SSimco/Cemu 8759323e, the commit after tag 0.5) in a worktree of the clone, takes Cemu's side of the files of merge-files.txt, and applies
00-merge.patch and then every numbered patch here, each in a commit of its own. The result is compared with SRC_TREE: the same source every time, whatever Git joined. It fetches from
github.com and builds nothing. --no-submodules leaves dependencies/ out, with the two patches of libadrenotools (02, 20)."""
import argparse
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
CEMU, PORT = 'f1e764eabd1c14e367659ba1fae3b03383105ed2', '8759323e5b72594665b55e02f99db3c1e1e7de8a'
CEMU_URL, PORT_URL = 'https://github.com/cemu-project/Cemu', 'https://github.com/SSimco/Cemu'
SRC_TREE = '0359597f293676cebacace3897d8dc9efa1c935c'   # git's hash of src/ after the last patch
IN_SUBMODULE = ('02-loader-hooks', '20-loader-names')


def patches(): return sorted(p for p in HERE.glob('*.patch') if p.stem != '00-merge')


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('clone'); ap.add_argument('out'); ap.add_argument('--no-submodules', action='store_true')
    a = ap.parse_args()
    out = Path(a.out).resolve()
    if out.exists(): sys.exit(f'{out} is there already')

    def git(*args, at=out, ok=(0,)):
        r = subprocess.run(['git', '-C', str(at), '-c', 'core.autocrlf=false', '-c', 'user.name=3decker', '-c', 'user.email=326749426+3decker@users.noreply.github.com', *args],
                           capture_output=True, text=True, encoding='utf-8')
        if r.returncode not in ok: sys.exit(f'git {" ".join(args[:3])}: {r.stderr.strip()[-600:]}')
        return r.stdout.strip()

    for url, sha in ((CEMU_URL, CEMU), (PORT_URL, PORT)):
        if subprocess.run(['git', '-C', a.clone, 'cat-file', '-e', sha + '^{commit}'], capture_output=True).returncode: git('fetch', url, sha, at=a.clone)
    git('worktree', 'add', '--detach', str(out), PORT, at=a.clone)
    git('merge', '--no-commit', '--no-ff', CEMU, ok=(0, 1))
    files = (HERE / 'merge-files.txt').read_text(encoding='utf-8').split()
    git('checkout', CEMU, '--', '.github', 'README.md', *files)
    git('update-index', '--cacheinfo', '160000,' + git('rev-parse', CEMU + ':dependencies/vcpkg') + ',dependencies/vcpkg')
    left = git('diff', '--name-only', '--diff-filter=U')
    if left: sys.exit('Git left more files to join than it did before: ' + left)
    git('apply', '--index', str(HERE / '00-merge.patch'))
    git('commit', '-qm', 'Cemu f1e764ea with the Android port')
    if not a.no_submodules: git('submodule', 'update', '--init', '--recursive', '--depth', '1')
    for p in patches():
        if p.stem in IN_SUBMODULE:
            if not a.no_submodules: git('apply', str(p))   # files of a submodule: they stay uncommitted there
            continue
        git('apply', '--index', str(p)); git('commit', '-qm', p.stem)
        print(p.stem)
    have = git('rev-parse', 'HEAD:src')
    if have != SRC_TREE: sys.exit(f'src/ is {have}, not {SRC_TREE}: these patches or Git joined something else')
    print('src/ is as it should be')


if __name__ == '__main__': main()
