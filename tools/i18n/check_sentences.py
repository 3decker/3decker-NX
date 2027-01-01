#!/usr/bin/env python3
"""3DECKER-NX: every English sentence in the app's Java that a player can read must have a row in the seven language tables.

check_untranslated.py reads the texts given to the pages' own calls. This one reads the rest too: the message of an exception that ends on the build card, a
String.format text, a text kept in a field and shown later, and the note of a game's screen_mode (dm/games/*/game.tsv). It works by the sentence: a sentence is
covered when a table has it as its own row, as part of a longer row, or through a row with {}. A log line is not read, nor a sentence whose Spanish and
Portuguese stand next to it in the code only for those two languages: the other five still need their row.

What is left and is right as it is goes in sentences_not_shown.tsv, one row each: FILE<TAB>SENTENCE<TAB>WHY (SENTENCE * = the whole file).

  python3 -I tools/i18n/check_sentences.py          fails when a sentence has no row and no exception, or an exception is not needed any more

Python standard library only.
"""
from __future__ import annotations

import importlib.util
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location('check_untranslated', HERE / 'check_untranslated.py')
cu = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(cu)

ROOT = cu.ROOT
SOURCES = tuple(p for p in sorted(cu.SRC.glob('*/java')) if 'test' not in p.parent.name.lower())
EXCEPTIONS = HERE / 'sentences_not_shown.tsv'
LOGS = {'log', 'note', 'say', 'println', 'print', 'LOG', 'trace', 'debug'}
LOG_RECEIVERS = {'Log'}
FORMAT = re.compile(r'%(?:\d+\$)?[-,+0# ]*\d*(?:\.\d+)?[dsfxX]')
# Where a sentence ends: also before a {} that stands for a whole sentence ("... was not imported.{} Copy the file again."), and after one ("{} Copy the file again.")
ENDS = re.compile(r'(?<=[.!?])(?:\{\})?\s+(?=[\w{"“(])|(?<=[.!?])\{\}$|^\{\}\s+(?=[A-Z][a-z]* [a-z])|\n')
MIN_WORDS = 2
# Files whose code gives these languages itself, next to the English: only the others need the row
OTHERS = re.compile(r'\b(ahora|una|otra|consola|muchos|tienes|guarda|o|meu|jogos?|enquanto|sekarang|bahasa|koreksi|les|vous)\b', re.I)   # words of the code's own Spanish, Portuguese, Indonesian and French texts
OWN_WORDS = {'AllGamesActivity.java': ('es', 'pt'), 'FromPeanuts.java': ('es', 'pt'), 'DriverAdvice.java': ('es',), 'DriverGuard.java': ('es', 'pt')}


def holes(s: str) -> str:
    """%d, %,d, %s and the like as {}"""
    return re.sub(r'(\{\})+', '{}', FORMAT.sub('{}', s)).replace('%%', '%')


def english(q: str) -> bool:
    return not cu.SPANISH.search(q) and not OTHERS.search(q) and len(cu.ES_WORDS.findall(q)) <= len(cu.EN_WORDS.findall(q)) and bool(re.search(r'[a-z]{2,} [a-z]|[a-z] \{\}|\{\} [a-z]', q))


def sentences(text: str) -> list[str]:
    out = []
    for q in ENDS.split(holes(text)):
        q = re.sub(r'^\{\}\s+(?=[A-Z][a-z]+,? [A-Za-z])', '', q.strip())
        if re.match(r'(\{\}|[A-Z0-9])', q) and q[-1:] in ('.', '!', '?') and len(q.split()) >= MIN_WORDS and english(q):
            out.append(q)
    return out


class Rows:
    """One table, asked by the sentence"""

    def __init__(self, m: dict[str, str]):
        keys = [holes(k) for k in m]
        self.keys = set(keys)
        self.all = '\0'.join(keys)
        self.patterns = [re.compile('.+?'.join(re.escape(b) for b in k.split('{}')), re.S) for k in keys if '{}' in k and len(k.replace('{}', '').strip()) > 14]

    def has(self, s: str) -> bool:
        return s in self.keys or s in self.all or any(p.fullmatch(s) or p.fullmatch(s.replace('{}', '7')) for p in self.patterns)


def texts(src: str):
    """(text, line, given) of every literal or joined text that is not a log line; given = its Spanish stands next to it"""
    for name, recv, _ctor, _k, _n, temps, line in cu.calls(src):
        if name in LOGS or recv in LOG_RECEIVERS:
            continue
        for t in temps:
            yield t.replace(cu.PT, ''), line, cu.PT in t
    for stmt in cu.literals_outside_calls(src):
        for t in cu.templates(stmt) or [cu.unquote(x[1]) for x in stmt if x[0] in ('str', 'tb')]:
            yield t.replace(cu.PT, ''), stmt[0][2], cu.PT in t


def scan(sources=SOURCES, games: pathlib.Path | None = ROOT / 'dm/games', i18n: pathlib.Path = cu.I18N):
    """{(file name, sentence): (line, [languages with no row])}"""
    tables = {lang: Rows(cu.table(lang, i18n)) for lang in cu.LANGS}
    found: dict[tuple[str, str], tuple[int, list[str]]] = {}

    def look(name, text, line, given):
        for s in sentences(text):
            if (name, s) not in found:
                found[name, s] = (line, [la for la in cu.LANGS if not (given and la == 'es') and la not in OWN_WORDS.get(name, ()) and not tables[la].has(s)])

    for root in sources:
        for path in sorted(root.rglob('*.java')):
            if path.name not in cu.NOT_SHOWN:
                for text, line, given in texts(path.read_text(encoding='utf-8', errors='replace')):
                    look(path.name, text, line, given)
    for path in sorted(games.glob('*/game.tsv')) if games else ():
        for n, row in enumerate(path.read_text(encoding='utf-8').splitlines(), 1):
            cells = row.split('\t')
            if cells[0] == 'screen_mode' and len(cells) > 2:
                look(path.parent.name + '/game.tsv', cells[2], n, False)
    return found


def exceptions(path: pathlib.Path = EXCEPTIONS) -> dict[tuple[str, str], str]:
    out = {}
    for n, row in enumerate(path.read_text(encoding='utf-8').splitlines(), 1):
        if row and not row.startswith('#'):
            cells = row.split('\t')
            if len(cells) != 3 or not cells[2].strip():
                raise ValueError(f'{path.name}:{n}: FILE, SENTENCE and WHY, separated by tabs')
            out[cells[0], cells[1]] = cells[2]
    return out


def check(found, known) -> tuple[list[str], list[str]]:
    """(sentences with no row and no exception, exceptions that are not needed)"""
    missing, used = [], set()
    for (name, s), (line, langs) in sorted(found.items()):
        if not langs:
            continue
        key = next((k for k in ((name, s), (name, '*')) if k in known), None)
        if key:
            used.add(key)
        else:
            missing.append(f'{name}:{line}\t{" ".join(langs)}\t{s}')
    return missing, sorted(f'{a}\t{b}' for a, b in set(known) - used)


def main() -> int:
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    found = scan()
    missing, idle = check(found, exceptions())
    for m in missing:
        print('NO ROW', m)
    for i in idle:
        print('NOT NEEDED', i)
    print(f'{len(found)} sentences, {sum(1 for _, la in found.values() if not la)} with their rows, {len(missing)} without, {len(idle)} exceptions not needed')
    return 1 if missing or idle else 0


if __name__ == '__main__':
    sys.exit(main())
