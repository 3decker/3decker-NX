#!/usr/bin/env python3
"""Profiles of other editions of a game (another region or package) whose main program is a build that a profile here already takes: editions.tsv, one row each.

  python -I tools/profiles/editions.py write [<title ID> ...]   dm/games/<ID>/ from its base's profile, and every list a game has to be on (a second run changes nothing)
  python -I tools/profiles/editions.py check                    each edition still says what its base says, compares every module, and is on its lists

An edition is its base's settings under its own title ID, so its save, its card and its cover are its own. What could be different in it is not assumed:
  modules    every module the base's rows name keeps its build ID there: with another sdk or subsdk Prepare stops and names it (DumpLayout.find). A module the base's rows do
             not name can be given in the extra column; one still without a name is said in the note and in the packer's log (pack_android.py unnamed).
  files      no shader table is copied: Prepare reads the player's own files and takes the shaders it finds (ShaderLibs.adoptSplitTables), and stops when it finds none.
"""
import csv
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import import_profile as ip

REPO = ip.REPO
LIST = Path(__file__).with_name('editions.tsv')
GAMES = REPO / 'dm/games'
# keyed by a build or a shader, or a hint: right for the same program, and without effect where a shader is not there
KEPT = ('patches.py', 'patches.tsv', 'bf_want.tsv', 'dual_want.tsv', 'pso_manifest.tsv')
SAME = 'same program as the edition we support; not tried'


def rows():
    with open(LIST, encoding='utf-8', newline='') as f:
        return {r['id']: r for r in csv.DictReader((l for l in f if not l.startswith('#')), delimiter='\t', quoting=csv.QUOTE_NONE)}


def text(i): return (GAMES / i / 'game.tsv').read_text(encoding='utf-8')


def named(build): return dict(c.split('=', 1) for c in build.rstrip('\t').split('\t')[3:] if '=' in c)


def base_builds(r): return [l.rstrip('\t') for l in text(r['base']).splitlines() if l.startswith('build\t')]


def versions(r): return [v.partition('=')[0] for v in r['versions'].split()]


def builds(r):
    """The edition's build rows: the base's, under the edition's version numbers. The name of a version is the base's only where the number is the same"""
    vs, got = r['versions'].split(), base_builds(r)
    own = {l.split('\t')[1]: l for l in got}
    out = []
    for n, v in enumerate(vs):
        v, _, of = v.partition('=')
        src = own['v' + of] if of else own.get('v' + v) or got[len(got) - len(vs) + n]
        c = src.split('\t')
        out.append('\t'.join(['build', 'v' + v, c[2] if c[1] == 'v' + v else '?', *c[3:], *r['extra'].split()]))
    return out


def notice(all_): return ('Game profiles (dm/games/<ID>) that are copies of one already here for another edition of the same game (tools/profiles/editions.py), each under the notice and licence of the one in brackets, its authors kept: '
                          + ', '.join(f"{i} ({r['base']})" for i, r in all_.items()) + '\n')


def unnamed(r, tsv): return [m for m in ip.value(tsv, 'modules').split() if not any(m in named(b) for b in builds(r))]


def game_tsv(r):
    done, out = False, [f"# 3DECKER-NX: {r['name']}: the profile of {r['base']} with this edition's title ID ({SAME}). tools/profiles/editions.py writes it",
                        "# What is said below of runs and measures is of that edition."]
    vs = versions(r)
    for l in text(r['base']).splitlines():
        l = l.rstrip('\t'); k = l.split('\t')[0]
        if 'DECKER-NX: profile of' in l: l = l.replace('Not run in this app yet.', '').rstrip()
        if l.startswith('#'): l = re.sub(r',? ?survey \S*(?: folder>)?\S*survey\.md', '', l)
        if k in ('title_id', 'program_id'): l = f"{k}\t{r['id']}"
        elif k == 'name': l = f"name\t{r['name']}"
        elif k == 'ipa': l = f"ipa\t{re.sub('[^A-Za-z0-9]', '', r['name'])[:40]}{r['id'][7:]}.ipa"
        elif k == 'build':
            if done: continue
            done = True; l = '\n'.join(builds(r))
        elif k == 'package': l = f'package\tv{vs[-1]}'
        elif k == 'shader_versions': l = 'shader_versions\t' + ' '.join('v' + v for v in vs)
        out.append(l)
    return '\n'.join(out) + '\n'


def readme(r, tsv):
    base = ip.value(text(r['base']), 'name')
    vs = [f"{d} (`{v}`)" if d != '?' else f'`{v}`' for v, d in ip.builds(tsv)]
    gone = unnamed(r, tsv)
    lines = [f"# {r['name']} (`{r['id']}`)", '',
             f"> **3decker-NX:** {SAME}. It is the [profile of `{r['base']}`](../{r['base']}/README.md) ({base}) under this edition's own title ID, {ip.UNTESTED}. Nobody has run this edition with it, on any device.",
             '>', f"> - {'This version is' if len(vs) == 1 else 'These versions are'} accepted: {', '.join(vs)}.",
             "> - Who made the profile, and its licence, are in that page and in [NOTICE](../../../NOTICE)."]
    if r['faults']: lines.append(f"> - Known of the edition we support, and to be expected here: {r['faults']}.")
    lines += ['', '## When this edition is different', '',
              "- Another `main`, `sdk` or `subsdk`: Prepare stops, and Details names the module and both build IDs." if not gone else
              f"- Another `main` or `sdk`: Prepare stops, and Details names the module and both build IDs. {', '.join(f'`{m}`' for m in gone)} cannot be compared: the profile names no build of it, and the packer's log says so.",
              "- Other files: no shader table is shipped. Prepare reads every file of the game, so finding the shaders takes longer, and builds the ones it finds; it stops when it finds none.",
              '', '## Builds', '', '| Version | Module | Build ID |', '|---|---|---|']
    for b in builds(r): lines += [f"| `{b.split(chr(9))[1]}` | `{m}` | `{i}` |" for m, i in named(b).items()]
    if r['extra']: lines += ['', f"`{r['extra'].split('=')[0]}` is the one every profile here built with the same Nintendo SDK release and engine has, not one read from this game: a different one makes Prepare stop, not the game fail."]
    return '\n'.join(lines) + '\n'


def write(r):
    d = GAMES / r['id']; d.mkdir(exist_ok=True)
    tsv = game_tsv(r)
    for name, data in (('game.tsv', tsv), ('README.md', readme(r, tsv))):
        if not (d / name).is_file() or (d / name).read_bytes() != data.encode(): (d / name).write_bytes(data.encode()); print('wrote', d.name, name)
    for n in KEPT:
        if (GAMES / r['base'] / n).is_file(): shutil.copyfile(GAMES / r['base'] / n, d / n)


def lists(r):
    i, tsv, name = r['id'], text(r['id']), r['name']
    v, shown = ip.package(tsv)
    base = v == 'v0'
    ip.edit('peanuts/release-titles.txt', lambda t: ip.add_id(t, i))
    ip.edit('android/app/gradle.properties', lambda t: ip.add_games(t, i))
    notes = REPO / f'peanuts/kits/games/{i}.tsv'
    if not notes.exists(): notes.write_bytes(f"# kit notes\tformat 1\nversion\t1.0.0\t2027-01-01\t0.2.2.1\nnew\tBuilds version {shown}.\n".encode())
    readme_ = (GAMES / 'README.md').read_text(encoding='utf-8')
    of = next((l for l in readme_.splitlines() if l.startswith('| [') and f"| `{r['base']}` |" in l), None)
    sdk, engine, api = [c.strip() for c in of.strip('| ').split(' | ')[3:6]]
    engine = re.split(r'; (?:profile|copy|from) ', engine)[0]
    ip.edit('dm/games/README.md', lambda t: ip.table_row(t, i, f"| [{name}]({i}/README.md) | `{i}` | {shown} | {sdk} | {engine}; copy of `{r['base']}`'s profile, untested here | {api} |", '| Game | Title ID'))
    status = f"Another edition of a game already here (same program as `{r['base']}`), not tested yet in this app; {'base version' if base else 'update'} {shown}"
    ip.edit('README.md', lambda t: ip.table_row(t, i, f'| {name} | `{i}` | {status} |', '| `0100FA10190A0000` | Another edition', '|'))
    with_ = {'es': f'con la versión base {shown}, sin actualizaciones' if base else f'con la actualización {shown}', 'pt': f'com a versão base {shown}, sem atualizações' if base else f'com a atualização {shown}',
             'en': f'with the base version {shown}, no updates' if base else f'with update {shown}'}
    said = {'es': 'Ya se puede preparar desde la app esta otra edición del juego, {}. Lleva el mismo programa que la edición que ya teníamos, pero todavía no la hemos probado en un teléfono: cuéntanos cómo va con «Reportar este juego».',
            'pt': 'Esta outra edição do jogo já pode ser preparada pelo app, {}. Ela tem o mesmo programa da edição que já tínhamos, mas ainda não a testamos em um celular: conte como foi em «Reportar este jogo».',
            'en': 'This other edition of the game can now be prepared in the app, {}. It has the same program as the edition we already had, but we have not tested it on a phone yet: tell us how it goes with «Report this game».'}
    body = [f'games\t{i}', 'kind\tnuevo', 'status\ten prueba', 'tier\ttodas'] + ([f"reports\t{r['reports']}"] if r['reports'] else []) + [f'{l}\t{said[l].format(with_[l])}' for l in said] + [f"source\tprofile: {r['base']}"]
    (REPO / f'changes/next/perfil-{ip.slug(name)}-{i.lower()}.tsv').write_bytes(('\n'.join(body) + '\n').encode())


def problems(all_=None):
    lists_ = {p: (REPO / p).read_text(encoding='utf-8') for p in ('peanuts/release-titles.txt', 'android/app/gradle.properties', 'dm/games/README.md', 'README.md', 'NOTICE')}
    out, names = [], {}
    for i, r in (all_ or rows()).items():
        d = GAMES / i
        if not (d / 'game.tsv').is_file(): out.append(f'{i}: no profile'); continue
        tsv = text(i)
        if tsv != game_tsv(r): out.append(f"{i}: game.tsv is not its base's ({r['base']}) any more: run editions.py write {i}")
        if SAME not in (d / 'README.md').read_text(encoding='utf-8'): out.append(f'{i}: README.md does not say it was not tried')
        if any((d / t).exists() for t in ('shader_map.tsv', 'shader_facts.tsv', 'shader_files.tsv', 'shader_pairs.tsv', 'pso_pairs.tsv')): out.append(f'{i}: has shader tables, which are of the other edition')
        taken = [named(b) for b in base_builds(r)]
        for b in builds(r):
            mine = {m: x for m, x in named(b).items() if f'{m}={x}' not in r['extra'].split()}
            if mine not in taken: out.append(f'{i}: {b} is no build of {r["base"]}')
        if gone := unnamed(r, tsv):
            if f"{', '.join(f'`{m}`' for m in gone)} cannot be compared" not in (d / 'README.md').read_text(encoding='utf-8'): out.append(f'{i}: README.md does not say that {gone} cannot be compared')
        for p, t in lists_.items():
            if i not in t: out.append(f'{i}: not in {p}')
        if r['name'] in names: out.append(f"{i}: the name of {names[r['name']]}")
        names[r['name']] = i
    return out


def main(a):
    all_ = rows()
    if a[:1] == ['write']:
        which = [all_[i] for i in a[1:]] or list(all_.values())
        for r in which: write(r)
        for r in which: lists(r)
        line = notice(all_); head = line[:line.index(':')]
        ip.edit('NOTICE', lambda t: re.sub(re.escape(head) + '.*\n', lambda m: line, t) if head in t else t.replace('A build of dm/games/0100A83022A22000 (1.23)', line + 'A build of dm/games/0100A83022A22000 (1.23)', 1))
        ip.frame_rates([r['id'] for r in which])
    elif a == ['check']:
        bad = problems(all_); print('\n'.join(bad) or f'{len(all_)} editions as their bases, on their lists'); return bool(bad)
    else: raise SystemExit(__doc__)


if __name__ == '__main__': sys.exit(main(sys.argv[1:]))
