#!/usr/bin/env python3
"""3decker-NX: each game's history ("Lo que se ha trabajado en este juego"), written once per change.

Every change that affects how a game runs adds one small fragment, changes/next/<slug>.tsv (key, a tab, the value; one key a line):

  games     the game keys, separated by spaces: a title ID (01... Switch 1, 04... Switch 2, as dm/games and s2/dm/games name them), or
            *switch1 / *switch2 (every game of that console), or - (the app, no game)
  area      only with games - or *...: what part of the app (app, reportes, controles, drivers, idioma, partidas, consolas, ajustes)
  kind      nuevo | arreglo | rendimiento | gráficos | sonido | controles | estabilidad
  status    arreglado (checked on a phone) | mejorado | en prueba (not run on a phone yet) | problema conocido (no fix yet)
  tier      todas | gama baja | gama media | gama alta (several: "gama baja, gama media")
  driver    optional: the driver it passes or was fixed with (Turnip, Qualcomm, Mali, PanVK, sistema)
  reports   optional: 3decker-NX-reports issue numbers ("61 65")
  rebuild   optional: sí when the game has to be prepared again
  es        the text for players, in plain Spanish (tú), one or two sentences that stand alone, not starting with the game's name
  pt, en    the same in Portuguese (Brazil) and English (es is used when missing; check warns)
  es@<key>  optional: another text for one game of a fragment with several (pt@<key>, en@<key> too)
  general   optional: no keeps the entry out of a version's notes (the bulk "included since" rows)
  confirmed optional: "1.5.6 #80", a player confirmed the fix
  source    optional: internal notes (where the fix came from, a commit). Never shown and never checked for names.

The player's text never names another app or emulator, a DM_/NX_ switch or a commit hash (check fails on them): say "otro emulador" or nothing.
Third-party credit and licences stay in NOTICE and Settings › About.

  python -I tools/history/history.py new [slug] [--games ...] [--kind ...] ...   asks for what is missing and writes changes/next/<slug>.tsv
  python -I tools/history/history.py check                                        every fragment valid, generated files up to date (exit 1 if not)
  python -I tools/history/history.py missing [--since vX.Y.Z]                     games whose folder changed since the tag with no fragment in next/
  python -I tools/history/history.py release X.Y.Z [--date YYYY-MM-DD]            changes/next/ -> changes/X.Y.Z/, the date in changes/versions.tsv
  python -I tools/history/history.py build [--notes X.Y.Z]                        writes the APK's history.tsv and history.json; --notes prints a
                                                                                  version's notes (Markdown, Spanish) instead, for the changelog

changes/versions.tsv lists every version, newest first, with its date ("-" for the version not published yet, whose fragments are in next/; the one after it may be listed too, its fragments in changes/X.Y.Z/).
"""

import argparse
import datetime
import json
import pathlib
import re
import shutil
import subprocess
import sys

REPO = pathlib.Path(__file__).resolve().parents[2]
CHANGES = REPO / 'changes'
ASSETS = REPO / 'android/app/src/main/assets/3decker-nx'
OUT_TSV = ASSETS / 'history.tsv'
OUT_JSON = ASSETS / 'history.json'

KINDS = ['nuevo', 'arreglo', 'rendimiento', 'gráficos', 'sonido', 'controles', 'estabilidad']
STATUSES = ['arreglado', 'mejorado', 'en prueba', 'problema conocido']
TIERS = ['todas', 'gama baja', 'gama media', 'gama alta']
AREAS = ['app', 'reportes', 'controles', 'drivers', 'idioma', 'partidas', 'consolas', 'ajustes']
DRIVERS = ['Turnip', 'Qualcomm', 'Mali', 'PanVK', 'sistema']
LANGS = ['es', 'pt', 'en']
KEYS = {'games', 'area', 'kind', 'status', 'tier', 'driver', 'reports', 'rebuild', 'general', 'confirmed', 'source'} | set(LANGS)
ALL_CONSOLES = {'*switch1': 'Switch 1', '*switch2': 'Switch 2'}

# Other apps and emulators: never in a player's text (case-insensitive, whole words)
BANNED = ['Peanuts', 'Banana', 'BananaNative', 'Banana Native', 'Cherry', 'Cherry Native', 'Asterwake', 'Eden', 'yuzu', 'Citron', 'Sudachi',
          'Ryujinx', 'Suyu', 'Sumi', 'Torzu', 'Skyline', 'Strato', 'Kenji', 'Polar', 'Lichii', 'nxnative', 'seedds', 'MaliPeanutGPT',
          'AzaharPlus', 'Citra', 'Uzuy', 'Yuzu']
BANNED_RE = re.compile(r'(?<![\w])(' + '|'.join(re.escape(b) for b in sorted(set(BANNED), key=len, reverse=True)) + r')(?![\w])', re.I)
SWITCH_RE = re.compile(r'\b(?:DM|NX|DMSH|PN)_[A-Z0-9_]{2,}\b')
HASH_RE = re.compile(r'\b(?=[0-9a-f]*\d)(?=[0-9a-f]*[a-f])[0-9a-f]{7,40}\b')
VERSION_RE = re.compile(r'^\d+\.\d+\.\d+$')
GAME_RE = re.compile(r'^0[14][0-9A-F]{14}$')


class Bad(Exception):
    pass


# ---- Reading ----

def games(repo=REPO):
    """{title ID: (console, name)} of every profile, Switch 1 (dm/games) and Switch 2 (s2/dm/games)"""
    out = {}
    for console, root in (('Switch 1', repo / 'dm/games'), ('Switch 2', repo / 's2/dm/games')):
        if not root.is_dir():
            continue
        for d in sorted(root.iterdir()):
            f = d / 'game.tsv'
            if not d.is_dir() or not GAME_RE.match(d.name.upper()):
                continue
            name = d.name
            if f.is_file():
                for line in f.read_text(encoding='utf-8').splitlines():
                    if line.startswith('name\t'):
                        name = line.split('\t', 1)[1].strip()
                        break
            out[d.name.upper()] = (console, name)
    return out


def parse(text, where='fragment'):
    """A fragment's text -> {key: value}; Bad on a line that is not key<TAB>value or a key twice"""
    out = {}
    for n, line in enumerate(text.splitlines(), 1):
        if not line.strip() or line.startswith('#'):
            continue
        if '\t' not in line:
            raise Bad(f'{where}:{n}: not "key<TAB>value": {line[:60]!r}')
        k, v = line.split('\t', 1)
        k, v = k.strip(), v.strip()
        if k in out:
            raise Bad(f'{where}:{n}: {k} twice')
        out[k] = v
    return out


def versions(root=CHANGES):
    """[(version, date)] newest first; date '-' for the one not published yet"""
    f = root / 'versions.tsv'
    out = []
    if f.is_file():
        for line in f.read_text(encoding='utf-8').splitlines():
            if not line.strip() or line.startswith('#'):
                continue
            v, _, d = line.partition('\t')
            out.append((v.strip(), d.strip() or '-'))
    return out


def vkey(v):
    return tuple(int(x) for x in v.split('.'))


def next_version(root=CHANGES):
    """The version next/ is for: the oldest one without a date. A later one's fragments wait in its own folder (changes/X.Y.Z/) until it is the next"""
    undated = [v for v, d in versions(root) if d == '-']
    return undated[-1] if undated else None


def fragments(root=CHANGES):
    """[(version, date, slug, path, fields)] of every fragment, newest version first; next/ is the version not published yet"""
    dates = dict(versions(root))
    nxt = next_version(root)
    out = []
    if not root.is_dir():
        return out
    for d in sorted(root.iterdir()):
        if not d.is_dir():
            continue
        if d.name == 'next':
            ver, date = nxt or 'next', '-'
        elif VERSION_RE.match(d.name):
            ver, date = d.name, dates.get(d.name, '?')
        else:
            continue
        for f in sorted(d.glob('*.tsv')):
            out.append((ver, date, f.stem, f, parse(f.read_text(encoding='utf-8'), str(f.relative_to(root.parent)))))
    out.sort(key=lambda x: (vkey(x[0]) if VERSION_RE.match(x[0]) else (999,), x[2]), reverse=True)
    return out


def split_list(v, sep=None):
    if not v or v == '-':
        return []
    return [x.strip() for x in (v.split(sep) if sep else v.split()) if x.strip()]


def tiers(v):
    return [t.strip() for t in re.split(r'\s*[,/]\s*', v or '') if t.strip()]


# ---- Checking ----

def check_fragment(fields, known, where='fragment'):
    """(errors, warnings) of one fragment against the known games {title ID: (console, name)}"""
    err, warn = [], []
    for k in fields:
        base = k.split('@', 1)[0]
        if base not in KEYS:
            err.append(f'{where}: unknown key {k!r}')
        elif '@' in k:
            if base not in LANGS:
                err.append(f'{where}: only es/pt/en take @<game>: {k!r}')
            elif k.split('@', 1)[1].upper() not in [g.upper() for g in split_list(fields.get('games'))]:
                err.append(f'{where}: {k} names a game that is not in games')
    for k in ('games', 'kind', 'status', 'tier', 'es'):
        if not fields.get(k):
            err.append(f'{where}: {k} is missing')
    gs = split_list(fields.get('games'))
    for g in gs:
        if g == '-' or g in ALL_CONSOLES:
            continue
        if not GAME_RE.match(g):
            err.append(f'{where}: games: {g!r} is not a title ID (01.../04..., 16 hex digits, upper case), *switch1, *switch2 or -')
        elif g not in known:
            err.append(f'{where}: games: {g} has no profile in dm/games or s2/dm/games')
    if fields.get('games') == '-' or any(g in ALL_CONSOLES for g in gs):
        if fields.get('area') and fields['area'] not in AREAS:
            err.append(f'{where}: area {fields["area"]!r} is not one of {", ".join(AREAS)}')
    if fields.get('kind') and fields['kind'] not in KINDS:
        err.append(f'{where}: kind {fields["kind"]!r} is not one of {", ".join(KINDS)}')
    if fields.get('status') and fields['status'] not in STATUSES:
        err.append(f'{where}: status {fields["status"]!r} is not one of {", ".join(STATUSES)}')
    for t in tiers(fields.get('tier')):
        if t not in TIERS:
            err.append(f'{where}: tier {t!r} is not one of {", ".join(TIERS)}')
    if 'todas' in tiers(fields.get('tier')) and len(tiers(fields.get('tier'))) > 1:
        err.append(f'{where}: tier todas goes alone')
    if fields.get('driver') and fields['driver'] != '-' and fields['driver'] not in DRIVERS:
        warn.append(f'{where}: driver {fields["driver"]!r} is not one of {", ".join(DRIVERS)}')
    for r in split_list(fields.get('reports')):
        if not re.fullmatch(r'#?\d+', r):
            err.append(f'{where}: reports: {r!r} is not an issue number')
    if fields.get('rebuild') and fields['rebuild'] not in ('sí', 'si', 'no'):
        err.append(f'{where}: rebuild is sí or no')
    if fields.get('general') and fields['general'] not in ('sí', 'si', 'no'):
        err.append(f'{where}: general is sí or no')
    for k, v in fields.items():
        if k.split('@', 1)[0] not in LANGS:
            continue
        m = BANNED_RE.search(v)
        if m:
            err.append(f'{where}: {k} names another app ({m.group(1)}): say "otro emulador" or leave it out')
        m = SWITCH_RE.search(v)
        if m:
            err.append(f'{where}: {k} names a switch ({m.group(0)}): say what it does for the player')
        m = HASH_RE.search(v)
        if m:
            err.append(f'{where}: {k} has a hash ({m.group(0)}): keep it in source')
        if '\n' in v or '\t' in v:
            err.append(f'{where}: {k} has a tab or a line break')
    for lang in ('pt', 'en'):
        if fields.get('es') and not fields.get(lang):
            warn.append(f'{where}: no {lang} text (es is shown)')
    es = fields.get('es', '')
    for g in gs:
        name = known.get(g, (None, None))[1]
        if name and es.lower().startswith(name.lower()):
            warn.append(f'{where}: es starts with the game\'s name ({name}): the page already says it')
    return err, warn


def check(root=CHANGES, repo=REPO, out=sys.stdout, generated=True):
    known = games(repo)
    errors, warnings = [], []
    vs = versions(root)
    if not vs:
        errors.append('changes/versions.tsv: no versions')
    if sum(1 for _, d in vs if d == '-') > 2:
        errors.append('changes/versions.tsv: more than two versions without a date (the next one and the one after it)')
    listed = {v for v, _ in vs}
    for d in root.iterdir() if root.is_dir() else []:
        if d.is_dir() and VERSION_RE.match(d.name) and d.name not in listed:
            errors.append(f'changes/{d.name}: not in versions.tsv')
    if (root / 'next').is_dir() and any((root / 'next').glob('*.tsv')) and not next_version(root):
        errors.append('changes/next has fragments but versions.tsv has no version without a date')
    try:
        frs = fragments(root)
    except Bad as e:
        errors.append(str(e))
        frs = []
    for ver, date, slug, path, fields in frs:
        e, w = check_fragment(fields, known, str(path.relative_to(root.parent)))
        errors += e
        warnings += w
    if generated and not errors:
        tsv, js = render(frs, known, root)
        if not OUT_TSV.is_file() or OUT_TSV.read_text(encoding='utf-8') != tsv:
            errors.append(f'{OUT_TSV.relative_to(repo)}: not what build writes (run history.py build)')
        if not OUT_JSON.is_file() or OUT_JSON.read_text(encoding='utf-8') != js:
            errors.append(f'{OUT_JSON.relative_to(repo)}: not what build writes (run history.py build)')
    for w in warnings:
        print('warning: ' + w, file=out)
    for e in errors:
        print('FAIL: ' + e, file=out)
    n = len(frs)
    print(f'{n} fragments, {len(errors)} errors, {len(warnings)} warnings', file=out)
    return 1 if errors else 0


# ---- Building ----

def esc(s):
    return (s or '').replace('\\', '\\\\').replace('\t', ' ').replace('\n', '\\n')


def entries(frs, known):
    """One row a game a fragment (a fragment of several games is one row each, with its own text when it has es@<key>)"""
    rows = []
    for ver, date, slug, path, f in frs:
        gs = split_list(f.get('games'))
        for g in gs:
            console = known.get(g, (ALL_CONSOLES.get(g, '-'), None))[0]
            text = {lang: f.get(f'{lang}@{g}') or f.get(lang) or '' for lang in LANGS}
            if f.get(f'es@{g}') and not f.get(f'pt@{g}'):
                text['pt'] = f.get(f'es@{g}')
            if f.get(f'es@{g}') and not f.get(f'en@{g}'):
                text['en'] = f.get(f'es@{g}')
            rows.append({
                'id': f'{ver}-{slug}', 'version': ver, 'date': date, 'game': g, 'console': console,
                'area': f.get('area', '-') or '-', 'kind': f['kind'], 'status': f['status'],
                'tier': ', '.join(tiers(f.get('tier'))), 'driver': f.get('driver') or '-',
                'reports': ' '.join(r.lstrip('#') for r in split_list(f.get('reports'))) or '-',
                'rebuild': 'sí' if f.get('rebuild') in ('sí', 'si') else 'no',
                'confirmed': f.get('confirmed') or '-', 'general': 'no' if f.get('general') == 'no' else 'sí',
                'es': text['es'], 'pt': text['pt'] or text['es'], 'en': text['en'] or text['es'],
            })
    return rows


COLUMNS = ['id', 'version', 'date', 'game', 'console', 'area', 'kind', 'status', 'tier', 'driver', 'reports', 'rebuild', 'confirmed', 'es', 'pt', 'en']


def render(frs, known, root=CHANGES):
    """(history.tsv, history.json) as build writes them"""
    rows = entries(frs, known)
    head = ('# 3decker-NX: each game\'s history, written by tools/history/history.py build from changes/. Change the fragments there and build, '
            'not this file.\n')
    tsv = head + '\t'.join(COLUMNS) + '\n' + ''.join('\t'.join(esc(r[c]) for c in COLUMNS) + '\n' for r in rows)
    out = {'versions': [{'version': v, 'date': d} for v, d in versions(root)], 'games': {}, 'entries': []}
    for ver, date, slug, path, f in frs:
        gs = split_list(f.get('games'))
        for g in gs:
            if g in known:
                out['games'][g] = {'console': known[g][0], 'name': known[g][1]}
        e = {'id': f'{ver}-{slug}', 'version': ver, 'date': date, 'games': gs, 'kind': f['kind'], 'status': f['status'],
             'tier': tiers(f.get('tier')), 'text': {lang: f.get(lang) or f.get('es') for lang in LANGS}}
        for k in ('area', 'driver', 'confirmed'):
            if f.get(k) and f[k] != '-':
                e[k] = f[k]
        if split_list(f.get('reports')):
            e['reports'] = [int(r.lstrip('#')) for r in split_list(f.get('reports'))]
        if f.get('rebuild') in ('sí', 'si'):
            e['rebuild'] = True
        by = {k: v for k, v in f.items() if '@' in k}
        if by:
            e['text_by_game'] = by
        out['entries'].append(e)
    out['games'] = dict(sorted(out['games'].items()))
    js = json.dumps(out, ensure_ascii=False, indent=1, sort_keys=False) + '\n'
    return tsv, js


def notes(frs, known, version):
    """A version's notes in Spanish (Markdown bullets): games first (bold name, text, reports, rebuild, untested), the bulk new profiles in one line,
    then every game of a console, then the app by area"""
    mine = [x for x in frs if x[0] == version]
    lines, bulk = [], {}
    for ver, date, slug, path, f in mine:
        gs = [g for g in split_list(f.get('games')) if g in known]
        if not gs:
            continue
        if f.get('general') == 'no':
            continue
        if f['kind'] == 'nuevo' and len(gs) > 4 and not any('@' in k for k in f):
            bulk.setdefault((known[gs[0]][0], f['status']), []).extend(gs)
            continue
        names = [known[g][1] for g in gs]
        name = names[0] if len(names) == 1 else ', '.join(names[:-1]) + ' y ' + names[-1]
        tail = []
        if split_list(f.get('reports')):
            rs = ['#' + r.lstrip('#') for r in split_list(f.get('reports'))]
            tail.append(('reporte ' if len(rs) == 1 else 'reportes ') + ', '.join(rs))
        text = f['es'].rstrip()
        extra = ''
        if tail:
            extra += f' ({"; ".join(tail)})'
        if f.get('rebuild') in ('sí', 'si') and 'prepar' not in text.lower():
            extra += ' Hay que prepararlo de nuevo.'
        if f['status'] == 'en prueba' and 'sin probar' not in text.lower() and 'no se ha probado' not in text.lower():
            extra += ' Sin probar todavía en un teléfono.'
        lines.append(f'- **{name}:** {text}{extra}')
    for (console, status), gs in bulk.items():
        names = sorted(known[g][1] for g in gs)
        state = ', sin probar todavía' if status == 'en prueba' else ''
        lines.append(f'- **{len(gs)} juegos nuevos de {console}{state}:** ' + ', '.join(names[:-1]) + ' y ' + names[-1] + '.')
    for ver, date, slug, path, f in mine:
        gs = split_list(f.get('games'))
        if any(g in ALL_CONSOLES for g in gs) and f.get('general') != 'no':
            lines.append(f'- **Juegos de {" y ".join(ALL_CONSOLES[g] for g in gs if g in ALL_CONSOLES)}:** {f["es"]}')
    for area in AREAS + ['-']:
        for ver, date, slug, path, f in mine:
            if (f.get('games') or '').strip() == '-' and (f.get('area') or '-') == area and f.get('general') != 'no':
                lines.append(f'- {f["es"]}')
    return '\n'.join(lines) + ('\n' if lines else '')


def build(root=CHANGES, repo=REPO, out=sys.stdout):
    known = games(repo)
    frs = fragments(root)
    errs = []
    for ver, date, slug, path, fields in frs:
        errs += check_fragment(fields, known, str(path.relative_to(root.parent)))[0]
    if errs:
        for e in errs:
            print('FAIL: ' + e, file=out)
        return 1
    tsv, js = render(frs, known, root)
    OUT_TSV.write_text(tsv, encoding='utf-8', newline='\n')
    OUT_JSON.write_text(js, encoding='utf-8', newline='\n')
    print(f'{OUT_TSV.relative_to(repo)}: {tsv.count(chr(10)) - 2} rows; {OUT_JSON.relative_to(repo)}', file=out)
    return 0


# ---- Writing ----

def write_fragment(path, fields):
    order = ['games', 'area', 'kind', 'status', 'tier', 'driver', 'reports', 'rebuild', 'general', 'confirmed', 'es', 'pt', 'en']
    keys = [k for k in order if k in fields] + sorted(k for k in fields if k not in order and k != 'source') + (['source'] if 'source' in fields else [])
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(''.join(f'{k}\t{fields[k]}\n' for k in keys if fields[k] not in (None, '')), encoding='utf-8', newline='\n')


def find_games(known, words):
    """Title IDs whose name or ID holds every word"""
    w = [x.lower() for x in words.split()]
    return [g for g, (c, n) in known.items() if all(x in (n + ' ' + g).lower() for x in w)]


def new(args, root=CHANGES, repo=REPO, ask=input, out=sys.stdout):
    known = games(repo)
    f = {}

    def get(key, prompt, choices=None, value=None, optional=False):
        while True:
            v = value if value is not None else ask(prompt + (f' [{" / ".join(choices)}]' if choices else '') + ': ').strip()
            value = None
            if optional and not v:
                return ''
            if choices and v not in choices and not (key == 'tier' and all(t in choices for t in tiers(v))):
                print(f'  one of: {", ".join(choices)}', file=out)
                continue
            if v:
                return v

    gs = args.games
    while not gs:
        q = ask('Game (a name to search, a title ID, *switch1, *switch2 or - for the app): ').strip()
        if q in ('-',) or q in ALL_CONSOLES or GAME_RE.match(q.upper()):
            gs = q.upper() if GAME_RE.match(q.upper()) else q
            break
        hits = find_games(known, q)
        for i, g in enumerate(hits[:15], 1):
            print(f'  {i}. {known[g][1]} ({known[g][0]}, {g})', file=out)
        if not hits:
            print('  nothing found', file=out)
            continue
        pick = ask('Numbers, separated by spaces (Enter: search again): ').strip()
        if pick:
            gs = ' '.join(hits[int(i) - 1] for i in pick.split() if i.isdigit() and 0 < int(i) <= len(hits))
    f['games'] = gs
    if gs == '-' or gs in ALL_CONSOLES:
        f['area'] = get('area', 'Area', AREAS, args.area)
    f['kind'] = get('kind', 'Kind', KINDS, args.kind)
    f['status'] = get('status', 'Status', STATUSES, args.status)
    f['tier'] = get('tier', 'Phones', TIERS, args.tier or None)
    f['driver'] = args.driver if args.driver is not None else get('driver', 'Driver (Enter: none)', None, None, True)
    f['reports'] = args.reports if args.reports is not None else get('reports', 'Report numbers (Enter: none)', None, None, True)
    if args.rebuild:
        f['rebuild'] = 'sí'
    f['es'] = get('es', 'Text for players, Spanish (tú)', None, args.es)
    f['pt'] = args.pt if args.pt is not None else get('pt', 'Portuguese (Enter: later)', None, None, True)
    f['en'] = args.en if args.en is not None else get('en', 'English (Enter: later)', None, None, True)
    if args.source:
        f['source'] = args.source
    slug = args.slug or re.sub(r'[^a-z0-9]+', '-', (known.get(split_list(gs)[0], ('', 'app'))[1] if split_list(gs) else 'app').lower()).strip('-')[:40] + '-' + f['kind'].replace('á', 'a')
    path = root / 'next' / f'{slug}.tsv'
    n = 2
    while path.exists():
        path = root / 'next' / f'{slug}-{n}.tsv'
        n += 1
    e, w = check_fragment(f, known, str(path.name))
    for x in w:
        print('warning: ' + x, file=out)
    if e:
        for x in e:
            print('FAIL: ' + x, file=out)
        return 1
    write_fragment(path, f)
    print(f'wrote {path.relative_to(repo)}; run history.py build', file=out)
    return 0


def missing(since=None, root=CHANGES, repo=REPO, out=sys.stdout):
    """Games whose folder changed since the last tag (or since) and that no fragment in next/ names (a hint, not an error)"""
    if since is None:
        tags = subprocess.run(['git', '-C', str(repo), 'tag', '--list', 'v*', '--sort=-v:refname'], capture_output=True, text=True).stdout.split()
        since = tags[0] if tags else None
    if not since:
        print('no tag to compare with', file=out)
        return 0
    names = subprocess.run(['git', '-C', str(repo), 'diff', '--name-only', f'{since}..HEAD', '--', 'dm/games', 's2/dm/games'],
                           capture_output=True, text=True).stdout.split()
    changed = set()
    for p in names:
        parts = p.split('/')
        i = 2 if parts[0] == 'dm' else 3
        if len(parts) > i and GAME_RE.match(parts[i].upper()):
            changed.add(parts[i].upper())
    named = set()
    for ver, date, slug, path, f in fragments(root):
        if path.parent.name == 'next':
            named.update(split_list(f.get('games')))
    known = games(repo)
    left = sorted(changed - named)
    for g in left:
        print(f'{g}\t{known.get(g, ("?", "?"))[1]}', file=out)
    print(f'{len(left)} of {len(changed)} changed games since {since} have no fragment in changes/next', file=out)
    return 0


def release(version, date=None, root=CHANGES, out=sys.stdout):
    if not VERSION_RE.match(version):
        raise Bad(f'{version}: not X.Y.Z')
    date = date or datetime.date.today().isoformat()
    src, dst = root / 'next', root / version
    vs = versions(root)
    if any(v == version and d != '-' for v, d in vs):
        raise Bad(f'{version} is already published in versions.tsv')
    other = [v for v in [next_version(root)] if v and v != version]
    if other:   # next/ holds that version's changes: dating this one instead would file them under the wrong version
        raise Bad(f'versions.tsv has {other[0]} without a date, not {version}: is {version} the version being released?')
    dst.mkdir(parents=True, exist_ok=True)
    moved = 0
    for f in sorted(src.glob('*.tsv')) if src.is_dir() else []:
        if (dst / f.name).exists():
            raise Bad(f'{dst / f.name} exists')
        shutil.move(str(f), str(dst / f.name))
        moved += 1
    rows = [(v, date if v == version else d) for v, d in vs]
    if version not in [v for v, _ in vs]:
        rows.insert(0, (version, date))
    (root / 'versions.tsv').write_text('# version\tdate (- for the version not published yet; its fragments are in next/)\n'
                                       + ''.join(f'{v}\t{d}\n' for v, d in rows), encoding='utf-8', newline='\n')
    print(f'{moved} fragments moved to changes/{version}, dated {date}; run history.py build', file=out)
    return 0


def main(argv=None):
    p = argparse.ArgumentParser(prog='history.py', description=__doc__.split('\n\n')[0])
    sub = p.add_subparsers(dest='cmd', required=True)
    n = sub.add_parser('new')
    n.add_argument('slug', nargs='?')
    for k in ('games', 'area', 'kind', 'status', 'tier', 'driver', 'reports', 'es', 'pt', 'en', 'source'):
        n.add_argument('--' + k)
    n.add_argument('--rebuild', action='store_true')
    sub.add_parser('check')
    m = sub.add_parser('missing')
    m.add_argument('--since')
    r = sub.add_parser('release')
    r.add_argument('version')
    r.add_argument('--date')
    b = sub.add_parser('build')
    b.add_argument('--notes', metavar='X.Y.Z')
    a = p.parse_args(argv)
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    try:
        if a.cmd == 'new':
            return new(a)
        if a.cmd == 'check':
            return check()
        if a.cmd == 'missing':
            return missing(a.since)
        if a.cmd == 'release':
            return release(a.version, a.date)
        if a.cmd == 'build':
            if a.notes:
                sys.stdout.write(notes(fragments(), games(), a.notes))
                return 0
            return build()
    except Bad as e:
        print('FAIL: ' + str(e))
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
