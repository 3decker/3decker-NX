#!/usr/bin/env python3
"""The programs players recorded in nxnative (dm/games/<id>/pso_manifest.tsv.gz there, MIT), as P rows of our Switch 1 profiles' pso_manifest.tsv.

  recorded_programs.py <nxnative clone> [--rev HEAD] [--cap 3000] [--write] [<title ID> ...]     without --write only the report

A row is P<TAB>vertex key<TAB>pixel key or -[<TAB>samples[<TAB>1 = alpha to coverage]]: what the phone's preparing step takes from a render pipeline key (ProfileManifest.java),
in 40 bytes instead of 880 and more. The rows stay in nxnative's order (first use). One is taken only when:
  - both shaders are in our shader_map.tsv with their stages. The keys are the SHA-256 of the shader's code, so a match is the same shader whatever update it was recorded with;
  - a profile with a selected set (shader_seen.tsv) has them in the set: no other is in its library, and no game is prepared again for these rows;
  - our own R rows and the pairs the step already walks do not name it. A list over LARGE pairs may end before its last program (vka_psoguard.h), and there the recorded
    programs go first (vkpg_recorded_first), so those keep the ones the pairs name too.
A profile without tables (Prepare takes the dump's) gets the list of the same build alone: nothing here says which shaders match.
A game recorded with another build is left out when less than half of its programs match. --cap: programs a game at most; the rest are compiled when drawn, as before.
No shader or rewrite key reads pso_manifest.tsv (dmsh_chain.py INPUT_TABLES, pack_android.py rewrite_key; test_recorded_selection.py)."""
import argparse
import gzip
import re
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
GAMES = REPO / 'dm/games'
MARK = '# Recorded programs (P rows) from nxnative '
LARGE = 30000   # vka_psoguard.h VKPG_RECORDED_FIRST
CAP = 3000
KEY = re.compile(r'[0-9a-f]{16}')
SIZES = (432, 440, 504, 512)   # pso_skey's layouts (ProfileManifest.java)


def program(b):
    """(vertex, pixel or '-', samples, a2c) of a pso_skey, None for a row that names no program of the game"""
    if len(b) not in SIZES or b[51] or len(b) == 512 and b[511] or b[48]: return None

    def name(at):
        n = b[at:at + 24].rstrip(b'\0').decode('latin-1')
        return n[:16] if len(n) == 18 and n.endswith('_b') and KEY.fullmatch(n[:16]) else None
    vs, fs = name(0), '-' if b[24] == 0 else name(24)
    if not vs or not fs or fs != '-' and b[49] != 1: return None
    s = int.from_bytes(b[144:148], 'little')
    return vs, fs, s if 0 < s < 256 else 1, int(any(b[156:160]))


def recorded(text):
    """The distinct programs of the R rows, in file order"""
    out = {}
    for l in text.splitlines():
        if not l.startswith('R\t'): continue
        try: p = program(bytes.fromhex(l.split()[1]))
        except (ValueError, IndexError): continue
        if p: out.setdefault(p)
    return list(out)


def row(p):
    return '\t'.join(['P', p[0], p[1]] + ([str(p[2])] if p[2] != 1 or p[3] else []) + (['1'] if p[3] else []))


def own_text(path):
    """Our file without the block an earlier run wrote (it is the file's end)"""
    t = path.read_text(encoding='utf-8') if path.is_file() else ''
    return t[:t.index(MARK)] if MARK in t else t


def table(path):
    with open(path, encoding='utf-8') as f: return [l.rstrip('\n').split('\t') for l in f if not l.startswith('#')]


def keys(path): return {c[0] for c in table(path) if KEY.fullmatch(c[0])}


def pairs(d):
    out = set()
    for t in ('shader_pairs.tsv', 'pso_pairs.tsv'):
        if (d / t).is_file():
            out |= {(c[0], c[1].strip()) for c in table(d / t) if len(c) > 1 and KEY.fullmatch(c[0])}
    return out


def select(d, theirs, same_build, cap=CAP):
    """(the programs to write, how many match, why none)"""
    if not (d / 'shader_map.tsv').is_file():
        known = set(recorded(own_text(d / 'pso_manifest.tsv')))
        return [p for p in theirs if p not in known][:cap], 0, 'no tables: the same build'
    stage = {c[3]: c[2] for c in table(d / 'shader_map.tsv') if len(c) > 3}
    if (d / 'shader_seen.tsv').is_file():
        seen = keys(d / 'shader_seen.tsv'); stage = {k: s for k, s in stage.items() if k in seen}
    ok = [p for p in theirs if stage.get(p[0]) == 'vertex' and (p[1] == '-' or stage.get(p[1]) == 'pixel')]
    if not same_build and 2 * len(ok) < len(theirs): return [], len(ok), 'another build'
    known, listed = set(recorded(own_text(d / 'pso_manifest.tsv'))), pairs(d)
    return [p for p in ok if p not in known and (len(listed) > LARGE or p[2:] != (1, 0) or p[:2] not in listed)][:cap], len(ok), ''


class Clone:
    def __init__(self, path, rev):
        def git(*a): return subprocess.run(['git', '-C', str(path), *a], capture_output=True, check=True).stdout
        self.rev = git('rev-parse', rev).decode().strip()[:8]
        self.blobs = {l.split('\t')[1]: l.split()[2] for l in git('ls-tree', '-r', self.rev, 'dm/games').decode().splitlines()}
        self.cat = subprocess.Popen(['git', '-C', str(path), 'cat-file', '--batch'], stdin=subprocess.PIPE, stdout=subprocess.PIPE)

    def read(self, name):
        if name not in self.blobs: return None
        self.cat.stdin.write(self.blobs[name].encode() + b'\n'); self.cat.stdin.flush()
        n = int(self.cat.stdout.readline().split()[2]); b = self.cat.stdout.read(n); self.cat.stdout.read(1)
        return b


def builds(text): return set(re.findall(r'\bmain=([0-9a-f]{16,})', text))


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument('clone', type=Path); a.add_argument('--rev', default='HEAD'); a.add_argument('--cap', type=int, default=CAP)
    a.add_argument('--write', action='store_true'); a.add_argument('games', nargs='*')
    o = a.parse_args(); c = Clone(o.clone, o.rev); games = total = 0
    print('title\trecorded\tmatch\twritten\tnote')
    for d in sorted(GAMES.iterdir()):
        if o.games and d.name not in o.games or not d.name.startswith('01') or not (d / 'game.tsv').is_file(): continue
        raw = c.read(f'dm/games/{d.name}/pso_manifest.tsv.gz')
        theirs = recorded(gzip.decompress(raw).decode('utf-8')) if raw else []
        if not theirs: continue
        same = builds((d / 'game.tsv').read_text(encoding='utf-8')) & builds((c.read(f'dm/games/{d.name}/game.tsv') or b'').decode('utf-8'))
        if not (d / 'shader_map.tsv').is_file() and (not same or b'\nguest_vulkan\t' in (d / 'game.tsv').read_bytes() or 'no NVN shaders' in (d / 'game.tsv').read_text(encoding='utf-8')): continue
        new, ok, why = select(d, theirs, bool(same), o.cap)
        print(d.name, len(theirs), ok, len(new), why or ('cut' if len(new) == o.cap else ''), sep='\t')
        games += bool(new); total += len(new)
        path = d / 'pso_manifest.tsv'; text = own_text(path)
        if o.write and (new or path.is_file()):
            if new: text += ('' if not text or text.endswith('\n') else '\n') + f'{MARK}{c.rev} (MIT), dm/tools/recorded_programs.py\n' + '\n'.join(map(row, new)) + '\n'
            if not path.is_file() or text != path.read_text(encoding='utf-8'): path.write_text(text, encoding='utf-8', newline='')
    print(f'{games} games, {total} programs', file=sys.stderr)


if __name__ == '__main__': main()
