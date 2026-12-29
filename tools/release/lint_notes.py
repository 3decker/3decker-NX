#!/usr/bin/env python3
"""3decker-NX: checks release notes for what players should not see (docs/release-notes-template.md).

    lint_notes.py --version X.Y.Z            # that version's section of the in-app changelog
    lint_notes.py --all                      # every section of the in-app changelog
    lint_notes.py <notes file> [--version X.Y.Z]   # a notes file (the GitHub release body), whole or one section
    add --warn-only to always exit 0

FAIL (exit 1):
  - names of other apps or projects (credits belong in About, NOTICE and the README, not in the notes)
  - internal switch names (DM_…, NX_…, AW_…)
  - commit hashes (7-40 hex characters with at least one digit and one letter)
  - source file names (*.java, *.c, *.h, *.py, *.tsv …)
  - `code` spans
  - a summary over 500 characters (the **Resumen:** line, or an <es-419>/<pt-BR>/<en-US> block): Google Play's limit
WARN:
  - engine jargon, "tomado de" style origins, emulator names instead of the console, device-class words other than
    gama baja/media/alta, generic masculine "jugador/es" and "el desarrollador", "simplemente/fácil", "sin probar"
    said more than once in a section, a section over 4000 characters.

The list of added games (added_games.py) is left out of a notes file: neither its length nor the games' names count.

Python 3 standard library only; runs with python -I.
"""
import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import added_games  # noqa: E402

REPO = Path(__file__).resolve().parents[2]
CHANGELOG = REPO / 'android/app/src/main/assets/3decker-nx/changelog-versions.md'
SUMMARY_MAX = 500
SECTION_MAX = 4000

I = re.IGNORECASE

# (rule, pattern, advice). Each match is one finding.
FAILS = [
    ('otra app', re.compile(
        r'\b(Peanuts(?:\s+Native)?|MaliPeanutGPT|Cherry(?:\s+Native)?|Banana\s?Native|Banana|Asterwake|Polar|nxnative|seedds|'
        r'(?<!Another )Eden|yuzu|Suyu|Torzu|Citron|Sudachi|Ryujinx|Lichii|Swap2|Anka|AzaharPlus|Citra|Skyline|Strato|Uzuy|Kenji-?NX)\b', I),
     'no other app or project names in the notes: say the console, or "otro emulador"; credits go in About / NOTICE / README'),
    ('switch interno', re.compile(r'\b(?:DM|NX|AW)_[A-Z0-9_]+\b'),
     'internal switch names are for the dev log, not players'),
    ('hash', re.compile(r'\b(?=[0-9a-f]*\d)(?=[0-9a-f]*[a-f])[0-9a-f]{7,40}\b', I),
     'no commit hashes in the notes'),
    ('archivo', re.compile(r'(?<![\w/])[\w./-]*\w\.(?:java|kt|kts|c|cc|cpp|h|hpp|py|ps1|sh|tsv|gradle|ya?ml|so|smali|glsl|spv)\b'),
     'no source file names in the notes'),
    ('código', re.compile(r'`[^`\n]+`'),
     'no `code` spans: write the button or place by its name in the app'),
]

WARNS = [
    ('jerga', re.compile(
        r'\b(UBWC|R4G4|RGB9E5|R11G11B10|CASC|IPK|JIT|mnpp(?::\w+)?|0x[0-9a-f]{3,}|SPIR-?V|LZ4|Oodle|rpmalloc|heap|búfer(?:es)?|buffers?|'
        r'punteros?|pase de dibujo|regiones de memoria|guest Vulkan|placed memory(?: maps)?|pipelines?|codec|sysmem|gmem|nobin|noubwc|nolrz|'
        r'UTF-8|hilos?|núcleos?|barrera|registros de programa)\b', I),
     'engine jargon: say what changes for the player instead'),
    ('origen', re.compile(r'\b(tomad[oa]s?\s+de|portad(?:o|a|os)\s+de|copiad[oa]s?\s+de|vía)\b', I),
     'where a fix came from is for the commit, not the notes'),
    ('emulador', re.compile(r'\b(Dolphin|Cemu|Azahar)\b'),
     'name the console: GameCube y Wii, Wii U, 3DS'),
    ('gama', re.compile(
        r'\b(viej[oa]s?|antigu[oa]s?|débil(?:es)?|potentes?|low-end|budget|flagship|gama alta de verdad)\b', I),
     'for phones say gama baja / media / alta (entry-level / mid-range / high-end)'),
    ('neutral', re.compile(r'\b(jugador(?:es|as?)?)\b(?!\s*\d)', I),
     'prefer "quien juega", "la comunidad", "otras personas" (keep "jugador 1" as the slot name)'),
    ('neutral', re.compile(r"\b(desarrollador(?:es)?)\b", I),
     'prefer "el equipo de 3decker-NX"'),
    ('excluyente', re.compile(r'\b(simplemente|fácil(?:mente)?|obviamente)\b', I),
     'drop it: say the concrete step'),
]

UNTESTED = re.compile(r'\b(sin probar|no probad[oa]s?|not (?:yet )?tested)\b', I)
SUMMARY_LINE = re.compile(r'^\s*(?:[-*]\s*)?\*\*(Resumen|Resumo|Summary|En una frase|Em uma frase|In one line):\*\*\s*(.*)$', I)
SUMMARY_BLOCK = re.compile(r'<(es-419|es-ES|es|pt-BR|en-US|en)>(.*?)</\1>', re.S)
HEAD = re.compile(r'^## (\S+)')


class Finding:
    def __init__(self, level, where, line, rule, text, advice):
        self.level, self.where, self.line, self.rule, self.text, self.advice = level, where, line, rule, text, advice

    def __str__(self):
        return f'{self.level} {self.where}:{self.line}: {self.rule} «{self.text}» — {self.advice}'


def sections(text):
    """-> [(version, first line number, [lines])] for each '## X.Y.Z' section; text before the first one is left out"""
    out, cur = [], None
    for n, line in enumerate(text.splitlines(), 1):
        m = HEAD.match(line)
        if m:
            cur = (m.group(1), n, [line])
            out.append(cur)
        elif cur:
            cur[2].append(line)
    return out


def lint_block(where, first, lines):
    """Lint one section (or a whole file): -> [Finding]"""
    found = []
    for i, line in enumerate(lines):
        n = first + i
        for rule, pat, advice in FAILS:
            for m in pat.finditer(line):
                found.append(Finding('FAIL', where, n, rule, m.group(0), advice))
        for rule, pat, advice in WARNS:
            for m in pat.finditer(line):
                found.append(Finding('WARN', where, n, rule, m.group(0), advice))
        s = SUMMARY_LINE.match(line)
        if s and len(s.group(2).strip()) > SUMMARY_MAX:
            found.append(Finding('FAIL', where, n, 'resumen', f'{s.group(1)}: {len(s.group(2).strip())} caracteres',
                                 f'a summary has {SUMMARY_MAX} characters at most (Google Play)'))
    body = '\n'.join(lines)
    for m in SUMMARY_BLOCK.finditer(body):
        size = len(m.group(2).strip())
        if size > SUMMARY_MAX:
            found.append(Finding('FAIL', where, first + body.count('\n', 0, m.start()), 'resumen', f'<{m.group(1)}>: {size} caracteres',
                                 f'a summary has {SUMMARY_MAX} characters at most per language (Google Play)'))
    untested = [first + i for i, line in enumerate(lines) for _ in UNTESTED.finditer(line)]
    if len(untested) > 1:
        found.append(Finding('WARN', where, untested[1], 'sin probar', f'{len(untested)} veces',
                             'say it once, in the "Por probar" section'))
    if len(body.rstrip()) > SECTION_MAX:
        found.append(Finding('WARN', where, first, 'largo', f'{len(body.rstrip())} caracteres',
                             f'keep the full note under {SECTION_MAX} characters; per-game detail goes on the game page'))
    return found


def lint_text(text, name, version=None, all_sections=False):
    """-> [Finding], or raises LookupError when the version has no section"""
    if version:
        secs = [s for s in sections(text) if s[0] == version]
        if not secs:
            raise LookupError(f'{name} has no "## {version}" section')
    elif all_sections:
        secs = sections(text)
    else:
        return lint_block(name, 1, text.splitlines())
    found = []
    for ver, first, lines in secs:
        found += lint_block(ver if name == CHANGELOG.name else f'{name} {ver}', first, lines)
    return found


def main(argv=None):
    ap = argparse.ArgumentParser(description='Check release notes for other app names, internal names, jargon and length.')
    ap.add_argument('file', nargs='?', help='a notes file (default: the in-app changelog)')
    ap.add_argument('--version', help='only the "## X.Y.Z" section')
    ap.add_argument('--all', action='store_true', help='every section of the changelog')
    ap.add_argument('--warn-only', action='store_true', help='report, but exit 0 even with FAIL')
    a = ap.parse_args(argv)
    if a.version and not re.fullmatch(r'\d+\.\d+\.\d+', a.version):
        ap.error('--version takes X.Y.Z')
    if not a.file and not a.version and not a.all:
        ap.error('give --version X.Y.Z, --all, or a notes file')
    path = Path(a.file) if a.file else CHANGELOG
    try:
        text = added_games.without(path.read_text(encoding='utf-8'))
    except OSError as e:
        print(f'lint_notes: cannot read {path}: {e}', file=sys.stderr)
        return 2
    try:
        found = lint_text(text, path.name, a.version, a.all)
    except LookupError as e:
        print(f'lint_notes: {e}', file=sys.stderr)
        return 2
    for f in found:
        print(f)
    fails = sum(f.level == 'FAIL' for f in found)
    warns = len(found) - fails
    print(f'lint_notes: {path.name}: {fails} FAIL, {warns} WARN')
    return 1 if fails and not a.warn_only else 0


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    sys.exit(main())
