#!/usr/bin/env python3
"""3DECKER-NX: every English sentence in the app's Java that a player can read must have a row in the seven language tables.

check_untranslated.py reads the texts given to the pages' own calls. This one reads the rest too: the message of an exception that ends on the build card, a
String.format text, a text kept in a field and shown later, and the note of a game's screen_mode (dm/games/*/game.tsv). It works by the sentence: a sentence is
covered when a table has it as its own row, as part of a longer row, or through a row with {}. A log line is not read, nor a sentence whose Spanish and
Portuguese stand next to it in the code only for those two languages: the other five still need their row.

A list the player picks from (Sheet.setItems and the like) is read by the line, with or without a full stop: its labels are often joined from pieces ("2 files, 6.1 MB",
"(automatic, before a restore)"), also in another method or class. Each line with words in it needs its row, whole, with {} for what changes (choices()).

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
        self.labels = [re.compile('(.+?)'.join(re.escape(b) for b in k.split('{}'))) for k in keys if '{}' in k and LINE_WORD.search(k)]
        self.patterns = [re.compile('.+?'.join(re.escape(b) for b in k.split('{}')), re.S) for k in keys if '{}' in k and len(k.replace('{}', '').strip()) > 14]

    def line(self, s: str) -> bool:
        """A whole line of a label: a row of its own, a longer row with {}, or its parts each side of a middle dot. "(recommended)" stands after a name, and a {} at the
        end may hold another line. A {} of a row never stands for English words here: "{}, {} game" is no row for "{}, with the game\""""
        if s.startswith('('):
            s = '{} ' + s
        return any(t in self.keys or any(m and not LINE_WORD.search(' '.join(m.groups())) for m in (p.fullmatch(t) for p in self.labels)) for t in {s, re.sub(r'(?<=\))\{\}$', '', s)}) or ' \u00b7 ' in s and all(self.line(p) for p in s.split(' \u00b7 ') if LINE_WORD.search(p))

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


CHOOSERS = re.compile(r'^set(?:SingleChoice|MultiChoice)?Items$')
LINE_WORD = re.compile(r"(?<![\w./-])(?!(?:fps|bytes)\b)[a-z]{3,}(?![\w./=-])")   # not a unit alone: "60 fps" is the same in the seven languages


def _value(toks, i, ends):
    """The tokens from i up to the first of ends outside every bracket"""
    depth, out = 0, []
    for t in toks[i:]:
        if depth == 0 and t[1] in ends:
            break
        depth += (t[1] in '([{') - (t[1] in ')]}') if len(t[1]) == 1 else 0
        if depth < 0:
            break
        out.append(t)
    return out


class Sources:
    """The app's classes, for a label made elsewhere: what a method returns and what a variable holds"""

    def __init__(self, files: dict[str, str]):
        self.toks = {name: list(cu.tokens(src)) for name, src in files.items()}
        self.methods, self.values = {}, {}
        for name, toks in self.toks.items():
            method = None
            for i, (_kind, text, _line) in enumerate(toks[:-2]):
                if text in ('String', ']') and re.match(r'[A-Za-z_]\w*$', toks[i + 1][1]):   # String name( ... ), String name = ..., String[] name
                    if toks[i + 2][1] == '(':
                        method = (name, toks[i + 1][1])
                    elif text == 'String' and toks[i + 2][1] == '=':
                        self.values.setdefault((name, toks[i + 1][1]), []).append(_value(toks, i + 3, ';,'))
                elif text in ('void', 'boolean', 'int', 'long', 'float', 'File', 'class') and toks[i + 2][1] in '({':
                    method = None
                elif text == 'return' and method:
                    self.methods.setdefault(method, []).append(_value(toks, i + 1, ';'))

    def made(self, name, toks, seen):
        """(file, template) of every text these tokens can be made of, one step into each variable and each method they name"""
        out = [(name, t, toks[0][2]) for t in cu.templates(toks)] if toks else []
        for i, (_kind, text, _line) in enumerate(toks):
            if not re.match(r'[A-Za-z_]\w*$', text):
                continue
            if i + 1 < len(toks) and toks[i + 1][1] == '(':
                owner = toks[i - 2][1] + '.java' if i >= 2 and toks[i - 1][1] == '.' else name
                key, where = (owner if owner in self.toks else name, text), self.methods   # p.detail(): a class of the same file
            else:
                key, where = (name, text), self.values
            if key in where and (key, where is self.methods) not in seen:
                seen.add((key, where is self.methods))
                for v in where[key]:
                    out += self.made(key[0], v, seen)
        return out


def choices(files: dict[str, str]):
    """(file, template, line) of the labels of every list the player picks from: the array or list given to setItems, and what its entries are made of"""
    srcs = Sources(files)
    for name, toks in srcs.toks.items():
        lists = {toks[i + 2][1] for i, t in enumerate(toks[:-2]) if CHOOSERS.match(t[1]) and toks[i + 1][1] == '('}
        seen = set()
        for i, (_kind, text, _line) in enumerate(toks[:-4]):
            if text not in lists or not re.match(r'[A-Za-z_]\w*$', text):
                continue
            v = []
            if toks[i + 1][1] == '[':   # labels[i] = ...
                j = next((j for j in range(i + 2, min(i + 20, len(toks))) if toks[j][1] == ']'), None)
                v = _value(toks, j + 2, ';') if j and toks[j + 1][1] == '=' else []
            elif toks[i + 1][1] == '.' and toks[i + 2][1] == 'add' and toks[i + 3][1] == '(':   # labels.add(...)
                v = _value(toks, i + 4, ')')
            if v:
                yield from srcs.made(name, v, seen)


def lines(text: str) -> list[str]:
    """The lines of a label that say something: words, with a part that changes or in brackets; a sentence is sentences()'s"""
    out = []
    for q in holes(text).split('\n'):
        q = q.strip()
        if ('{}' in q or q.startswith('(')) and q[-1:] not in '.!?' and LINE_WORD.search(q) and not cu.SPANISH.search(q) and not OTHERS.search(q):
            out.append(q)
    return out


def scan(sources=SOURCES, games: pathlib.Path | None = ROOT / 'dm/games', i18n: pathlib.Path = cu.I18N):
    """{(file name, sentence): (line, [languages with no row])}"""
    tables = {lang: Rows(cu.table(lang, i18n)) for lang in cu.LANGS}
    found: dict[tuple[str, str], tuple[int, list[str]]] = {}

    def look(name, text, line, given):
        for s in sentences(text):
            if (name, s) not in found:
                found[name, s] = (line, [la for la in cu.LANGS if not (given and la == 'es') and la not in OWN_WORDS.get(name, ()) and not tables[la].has(s)])

    files = {}
    for root in sources:
        for path in sorted(root.rglob('*.java')):
            if path.name not in cu.NOT_SHOWN:
                src = path.read_text(encoding='utf-8', errors='replace')
                files[path.name] = src
                for text, line, given in texts(src):
                    look(path.name, text, line, given)
    for name, text, line in choices(files):
        for q in lines(text.replace(cu.PT, '')):
            if (name, q) not in found:
                found[name, q] = (line, [la for la in cu.LANGS if not (cu.PT in text and la == 'es') and la not in OWN_WORDS.get(name, ()) and not tables[la].line(q)])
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
