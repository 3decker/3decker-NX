#!/usr/bin/env python3
"""3DECKER-NX: English texts of the app's own Java (android/app/src: main, ondevice and the small consoles) that have no row in the language tables (assets/3decker-nx/i18n/es.tsv, pt.tsv, id.tsv, ko.tsv, th.tsv, fr.tsv, ar.tsv, vi.tsv, ru.tsv).

The app builds its pages in English and dev.peanuts.ui.Lang swaps a text for its table row when the page is laid out (or when the code asks, Lang.any). A text
made from parts ("Download " + name) matches a "{}" row ("Download {}"). This scan reads every string literal passed to a UI call (setText, setTitle,
setMessage, the dialog buttons, Toasts.makeText, PUi/Ui helpers, Lang.any/t/pick, ...) and every literal elsewhere that reads like an English sentence, joins a
concatenation into one template (each non-literal part becomes {}), and looks the template up the way Lang does (the whole text, a {} row, line by line,
"Label: value", "a · b", "a, b"). What has no row in a language is reported.

  python3 -I tools/i18n/check_untranslated.py                       count and list
  python3 -I tools/i18n/check_untranslated.py --baseline FILE       fail only on texts not in FILE (written when FILE does not exist yet)
  python3 -I tools/i18n/check_untranslated.py --baseline FILE --update   rewrite FILE with today's list

A baseline row is "path<TAB>lang<TAB>text" (no line numbers, so moving code does not change it). Python standard library only.
"""
from __future__ import annotations

import argparse
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
SRC = ROOT / 'android/app/src'
JAVA = SRC / 'main/java'
# The app's other source folders with texts of its own: Prepare on the phone and the small consoles. s2/android has string resources (Tx, strings.xml) instead
MORE = tuple(SRC / d / 'java' for d in ('ondevice', 'gba', 'nds', 'n64', 'snes', 'sega', 'ps1'))
I18N = ROOT / 'android/app/src/main/assets/3decker-nx/i18n'
LANGS = ('es', 'pt', 'id', 'ko', 'th', 'fr', 'ar', 'vi', 'ru')

# Calls whose string arguments are texts a player reads (the method's own name, any receiver)
UI_METHODS = {
    'setText', 'setTitle', 'setMessage', 'setPositiveButton', 'setNegativeButton', 'setNeutralButton', 'setHint', 'setContentDescription',
    'setSubtitle', 'setSummary', 'setTooltipText', 'makeText', 'any', 't', 'explain', 'confirmDanger', 'small', 'button', 'section', 'body',
    'status', 'title', 'iconButton', 'note', 'says', 'head', 'header', 'chip', 'tile', 'listCard', 'action', 'sheet', 'createChooser',
    'value',   # a settings row's own line: new Ui.Setting(...).value("A .zip or a pack folder")
}
# Receivers whose every call takes UI text (PUi.text, Ui.row, ...): only their string arguments with a space or a capital are kept
UI_RECEIVERS = {'PUi', 'Ui', 'Toasts', 'Sheet'}
# Constructors whose string arguments are shown (new Advice(...), new Ui.Setting(...), GameMenu items, ...)
UI_CONSTRUCTORS = {'Advice', 'Setting', 'Item', 'Check', 'Group', 'Section', 'Tab', 'Say', 'Segmented', 'Body', 'Row', 'Choice', 'Option'}
# Calls whose string arguments are never shown: logs, errors, keys, comparisons, network and file names
SKIP_METHODS = {
    'equals', 'equalsIgnoreCase', 'startsWith', 'endsWith', 'contains', 'matches', 'indexOf', 'lastIndexOf', 'replace', 'replaceAll', 'replaceFirst',
    'split', 'compile', 'getString', 'putString', 'getBoolean', 'putBoolean', 'getInt', 'putInt', 'getLong', 'putLong', 'getFloat', 'putFloat',
    'remove', 'getStringSet', 'putStringSet', 'get', 'getOrDefault', 'containsKey', 'has', 'opt', 'optString', 'optInt', 'optLong', 'optBoolean',
    'optJSONObject', 'optJSONArray', 'getJSONObject', 'getJSONArray', 'setRequestProperty', 'addRequestProperty', 'getHeaderField', 'loadLibrary',
    'getenv', 'setenv', 'getProperty', 'setProperty', 'getIdentifier', 'parse', 'format', 'w', 'e', 'i', 'd', 'v', 'wtf', 'println', 'print',
    'printf', 'note', 'trace', 'gameKey', 'key', 'pref', 'getSharedPreferences', 'getSystemService', 'forName', 'getMethod', 'getField',
    'getDeclaredMethod', 'getDeclaredField', 'putExtra', 'getStringExtra', 'getIntExtra', 'getBooleanExtra', 'hasExtra', 'setAction', 'Intent',
    'File', 'open', 'openFd', 'resolve', 'exec', 'nativeCall', 'call', 'env', 'arg', 'flag', 'json', 'field', 'tag',
}
# 3DECKER-NX: made by dm/tools/report_lines.py: copies of log lines that keep a report short, never on the screen. A text the app shows is checked where it is written. WiiULog holds the shapes of the Wii U engine's own log lines, compared and never shown
NOT_SHOWN = {'NewLines.java', 'WiiULog.java'}
SKIP_RECEIVERS = {'Log', 'System', 'Native', 'Pattern', 'Matcher', 'Uri', 'Os', 'Runtime', 'Thread'}

TOKEN = re.compile(r'''
    (?P<ws>\s+)
  | (?P<lc>//[^\n]*)
  | (?P<bc>/\*.*?\*/)
  | (?P<tb>"""(?:\\.|[^\\])*?""")
  | (?P<str>"(?:\\.|[^"\\\n])*")
  | (?P<chr>'(?:\\.|[^'\\\n])+')
  | (?P<id>[A-Za-z_$][A-Za-z0-9_$]*)
  | (?P<num>\d[\w.]*)
  | (?P<op>::|->|&&|\|\||[=!<>]=|\+\+|--|[-+*/%&|^]=|.)
''', re.S | re.X)

ESC = {'n': '\n', 't': '\t', 'r': '\r', 'b': '\b', 'f': '\f', '0': '\0', 's': ' ', '"': '"', "'": "'", '\\': '\\'}


def unquote(lit: str) -> str:
    body = lit[3:-3] if lit.startswith('"""') else lit[1:-1]
    out, i = [], 0
    while i < len(body):
        ch = body[i]
        if ch == '\\' and i + 1 < len(body):
            nx = body[i + 1]
            if nx == 'u':
                j = i + 1
                while j < len(body) and body[j] == 'u':
                    j += 1
                out.append(chr(int(body[j:j + 4], 16)))
                i = j + 4
                continue
            out.append(ESC.get(nx, nx))
            i += 2
            continue
        out.append(ch)
        i += 1
    return ''.join(out)


def tokens(src: str):
    """(kind, text, line): comments and blanks dropped"""
    line = 1
    for m in TOKEN.finditer(src):
        kind, text = m.lastgroup, m.group()
        if kind not in ('ws', 'lc', 'bc'):
            yield kind, text, line
        line += text.count('\n')


# ---------------------------------------------------------------- the tables, read and matched as Lang does

def table(lang: str, i18n: pathlib.Path = I18N) -> dict[str, str]:
    m = {}
    for line in (i18n / f'{lang}.tsv').read_text(encoding='utf-8').splitlines():
        if not line or line.startswith('#'):
            continue
        tab = line.find('\t')
        if tab <= 0 or tab == len(line) - 1:
            continue
        m[line[:tab].replace('\\n', '\n')] = line[tab + 1:].replace('\\n', '\n')
    return m


class Matcher:
    DOT_SEP = ' \u00b7 '
    STATUS_DOT = '\u25cf  '
    NAME = re.compile(r'(^|[\s(])[a-z]{2,}\b')

    def __init__(self, m: dict[str, str]):
        self.m = m
        pats = []
        for k, v in m.items():
            if '{}' in k:
                rx = '(.+?)'.join(re.escape(b) for b in k.split('{}'))
                pats.append((re.compile(rx, re.S), v, len(k)))
        pats.sort(key=lambda p: -p[2])
        self.patterns = pats

    def pattern(self, s: str):
        for rx, to, _ in self.patterns:
            x = rx.fullmatch(s)
            if x:
                return to
        return None

    def parts(self, s: str, sep: str):
        i = s.find(sep)
        if i <= 0:
            return None
        a, rest = s[:i], s[i + len(sep):]
        er = self.m.get(rest) or self.pattern(rest)
        if er is None and sep != ': ':
            er = self.parts(rest, sep)
        # Lang shows the known side in the language and the other as it is: covered only when neither side is English words left over
        a_ok = a in self.m or not self.NAME.search(a)
        r_ok = er is not None or not self.NAME.search(rest)
        return True if (a_ok and r_ok and (a in self.m or er is not None)) else None

    def list(self, s: str):
        if ', ' not in s:
            return None
        hit = False
        for p in s.split(', '):
            if p in self.m:
                hit = True
            elif self.NAME.search(p):
                return None
        return True if hit else None

    def text(self, s: str) -> bool:
        """True when Lang.text would change something in s (the whole, or a line of it)"""
        if s in self.m:
            return True
        if s.startswith(self.STATUS_DOT):
            return self.text(s[len(self.STATUS_DOT):])
        for line in s.split('\n'):
            if line in self.m or self.pattern(line) is not None or self.parts(line, ': ') or self.parts(line, self.DOT_SEP) or self.list(line):
                return True
        return False

    def covers(self, template: str) -> bool:
        """The template's English is translated: as written (a {} row), or with a value in each {} (as Lang sees it at run time)"""
        if template in self.m:
            return True
        sample = template.replace('{}', '7')
        if self.text(sample):
            # every line with English words in it must be covered, else the page shows half a sentence in English
            for line in sample.split('\n'):
                if not ENGLISH.search(line):
                    continue
                if not (line in self.m or self.pattern(line) is not None or self.parts(line, ': ') or self.parts(line, self.DOT_SEP) or self.list(line)):
                    return False
            return True
        return False


ENGLISH = re.compile(r'[A-Za-z]{2,}')
SPANISH = re.compile(r'[áéíóúñÁÉÍÓÚÑ¿¡ãõçâêôÃÕÇ]')
ES_WORDS = re.compile(r'\b(el|los|las|del|para|juegos?|una|con|que|esta|este|por|tus?|sin|como|y|se|al|hay|Usar|Descargar|Otras?|Si|Usa|Juego|Ninguno)\b')
EN_WORDS = re.compile(r'\b(the|and|is|to|of|with|for|this|it|you|your|on|in|a|an|or|not|are)\b', re.I)
WORD = re.compile(r"[A-Za-z][a-z']+")
IDENT = re.compile(r'^[\w.$/:#%@+=\-\[\]{}<>*|,;&?!()^~\\]*$')
SENTENCE_HINT = re.compile(r'^(?:[A-Z][a-z]|A )')   # "A game is running" too


def shown_text(s: str, strict: bool) -> bool:
    """A literal (or template) that a player would read as English words"""
    bare = s.replace('{}', ' ').strip()
    if not ENGLISH.search(bare):
        return False
    if is_spanish(bare):
        return False   # the code's own Spanish (or Portuguese) words
    if ' ' not in bare and (IDENT.match(bare) and not re.match(r'^[A-Z][a-z]+[.!?…:]?$', bare)):
        return False   # a key, a name or a path: "app_language", "nx.log", "OK"
    if re.search(r'https?://|\\[dws]|%[sd0-9.]|\$\{|</?\w+>|\bDM_[A-Z]|^[a-z_]+=|[=\[\]{};]{2}', bare):
        return False
    if strict:   # a literal outside a UI call: only a sentence
        words = WORD.findall(bare)
        lower = [w for w in words if w[0].islower()]
        return bool(SENTENCE_HINT.match(s)) and len(words) >= 3 and len(lower) >= 2
    return True


# ---------------------------------------------------------------- the Java side

class Frame:
    __slots__ = ('name', 'recv', 'ctor', 'args', 'cur')

    def __init__(self, name, recv, ctor):
        self.name, self.recv, self.ctor = name, recv, ctor
        self.args, self.cur = [], []


def split_top(toks, sep):
    out, cur, depth = [], [], 0
    for t in toks:
        if t[1] in '([{':
            depth += 1
        elif t[1] in ')]}':
            depth -= 1
        if depth == 0 and t[0] == 'op' and t[1] == sep:
            out.append(cur)
            cur = []
        else:
            cur.append(t)
    out.append(cur)
    return out


def ternary(toks):
    """cond ? a : b at the top level → (cond, a, b), else None"""
    depth, q = 0, -1
    for i, t in enumerate(toks):
        if t[1] in '([{':
            depth += 1
        elif t[1] in ')]}':
            depth -= 1
        elif depth == 0 and t[1] == '?' and q < 0:
            q = i
        elif depth == 0 and t[1] == ':' and q >= 0:
            # the first top-level ':' after '?' that is not a nested ternary's
            inner = sum(1 for u in toks[q + 1:i] if u[1] == '?') - sum(1 for u in toks[q + 1:i] if u[1] == ':')
            if inner == 0:
                return toks[:q], toks[q + 1:i], toks[i + 1:]
    return None


PT = '\x01'   # marks a template whose Spanish the code gives itself
ES_CONDS = {'spanish', 'es', 'sp', 'isSpanish'}


def templates(toks, cap=16):
    """The texts an expression can make: a list of templates (each non-literal part {}); [] when it holds no literal"""
    if not any(t[0] in ('str', 'tb') for t in toks):
        return []
    tern = ternary(toks)
    if tern:
        cond, a, b = tern
        es_first = any(t[1] in ES_CONDS for t in cond)   # Lang.spanish(c) ? "Spanish" : "English": the English needs only a Portuguese row
        out = ([] if es_first else templates(a, cap)) + ([PT + x for x in templates(b, cap)] if es_first else templates(b, cap))
        return out[:cap] or []
    parts = split_top(toks, '+')
    if len(parts) == 1:
        p = parts[0]
        while len(p) >= 2 and p[0][1] == '(' and p[-1][1] == ')':
            p = p[1:-1]
        if len(p) == 1 and p[0][0] in ('str', 'tb'):
            return [unquote(p[0][1])]
        if p is not parts[0] and ternary(p):
            return templates(p, cap)
        return []   # a call or a name: its literals are its own calls' arguments
    alts = ['']
    lit = False
    for p in parts:
        q = p
        while len(q) >= 2 and q[0][1] == '(' and q[-1][1] == ')' and ternary(q[1:-1]) is None and len(split_top(q[1:-1], '+')) > 1:
            q = q[1:-1]
        if len(q) == 1 and q[0][0] in ('str', 'tb'):
            pieces, lit = [unquote(q[0][1])], True
        elif len(q) >= 2 and q[0][1] == '(' and q[-1][1] == ')' and ternary(q[1:-1]):
            pieces = templates(q[1:-1], cap) or ['{}']
            lit = lit or pieces != ['{}']
        elif len(split_top(q, '+')) > 1:
            pieces = templates(q, cap) or ['{}']
        else:
            pieces = ['{}']
        alts = [a + b for a in alts for b in pieces][:cap]
    if not lit:
        return []
    return [re.sub(r'(\{\})+', '{}', a) for a in alts]


def calls(src: str):
    """(call name, receiver, is constructor, argument index, argument count, templates, line) for every argument holding a literal"""
    toks = list(tokens(src))
    stack: list[Frame | None] = []
    for i, (kind, text, line) in enumerate(toks):
        if text == '(':
            prev = toks[i - 1] if i else None
            if prev and prev[0] == 'id' and prev[1] not in ('if', 'while', 'for', 'switch', 'catch', 'synchronized', 'return', 'try'):
                recv = toks[i - 3][1] if i >= 3 and toks[i - 2][1] == '.' else ''
                ctor = i >= 2 and toks[i - 2][1] == 'new' or (i >= 4 and toks[i - 2][1] == '.' and toks[i - 4][1] == 'new')
                f = Frame(prev[1], recv, ctor)
                f.cur = []
                stack.append(f)
                continue
            stack.append(None)
            for f in stack[:-1][::-1]:
                if f is not None:
                    f.cur.append((kind, text, line))
                    break
            continue
        if text == ')' and stack:
            f = stack.pop()
            if f is None:
                for g in stack[::-1]:
                    if g is not None:
                        g.cur.append((kind, text, line))
                        break
                continue
            f.args.append(f.cur)
            yield from finish(f)
            for g in stack[::-1]:
                if g is not None:
                    g.cur.append(('call', f.name, line))   # the call's own name stays (a ternary on Lang.spanish(c) is told by it)
                    break
            continue
        if text == ',' and stack and stack[-1] is not None and depth_ok(stack[-1].cur):
            stack[-1].args.append(stack[-1].cur)
            stack[-1].cur = []
            continue
        for f in stack[::-1]:
            if f is not None:
                f.cur.append((kind, text, line))
                break


def depth_ok(cur):
    d = 0
    for t in cur:
        if t[1] in '[{':
            d += 1
        elif t[1] in ']}':
            d -= 1
    return d == 0


def finish(f: Frame):
    n = len(f.args)
    temps = [templates(arg) for arg in f.args]
    spanish = [bool(t) and all(is_spanish(x) for x in t) for t in temps]
    for k, arg in enumerate(f.args):
        lits = [t for t in arg if t[0] in ('str', 'tb')]
        if not lits:
            continue
        tk = temps[k]
        if k + 1 < n and spanish[k + 1]:   # ("English", "Español", ...): the code gives the Spanish, the table only the Portuguese
            tk = [PT + x for x in tk]
        yield f.name, f.recv, f.ctor, k, n, tk, lits[0][2]


def is_spanish(s: str) -> bool:
    bare = s.replace(PT, '').replace('{}', ' ')
    return bool(SPANISH.search(bare) or (ES_WORDS.search(bare) and not EN_WORDS.search(bare)))


def literals_outside_calls(src: str):
    """Literals not inside any call's parentheses (a field, an array, a return): (template list, line)"""
    toks = list(tokens(src))
    depth = 0
    stmt = []
    for kind, text, line in toks:
        if text == '(':
            if depth == 0:
                stmt.append(('call', stmt[-1][1] if stmt else '', line))
            depth += 1
            continue
        if text == ')':
            depth -= 1
            continue
        if depth == 0:
            if text in (';', '{', '}', ','):
                if stmt:
                    yield stmt
                stmt = []
                continue
            if text in ('=', 'return', '->', 'case') or (kind == 'op' and text in ('+=',)):
                stmt = []   # the value only: "x = ...", "return ...", "case ...:"
                continue
            stmt.append((kind, text, line))


def classify(name, recv, ctor, k, n):
    """'ui' (any text), 'sentence' (only a sentence), 'skip', 'pt' (Lang.pick's English: the code has the Spanish), 'pick3', or 'id' (a text given in en, es and pt: only Indonesian, Korean, Thai, French, Arabic, Vietnamese and Russian take it from their tables)"""
    if name == 'Advice' and ctor:   # DriverAdvice.Advice(system, en, es, whyEn, whyEs, altEn, altEs, ...): the Spanish is given, Portuguese comes from the table
        return 'pt' if k in (1, 3, 5) else 'skip'
    if name == 'pick':
        if n >= 4:
            return 'id' if k == 1 else 'skip'
        return 'pt' if k == 1 else 'skip'
    if recv in SKIP_RECEIVERS or name.endswith('Exception') or name.endswith('Error') or name in ('Failure', 'fail', 'Refused', 'Problem'):
        return 'skip'
    if name in SKIP_METHODS and not (recv in UI_RECEIVERS and name in UI_METHODS):
        return 'skip' if name not in ('put', 'note') else 'sentence'
    if ctor and name in UI_CONSTRUCTORS:
        return 'ui'
    if name in UI_METHODS or recv in UI_RECEIVERS:
        return 'ui'
    return 'sentence'


def scan(java_root: pathlib.Path = JAVA, tables: dict[str, Matcher] | None = None):
    """Sorted unique findings (relative path, lang, template, first line)"""
    if tables is None:
        tables = {lang: Matcher(table(lang)) for lang in LANGS}
    es_values = set(tables['es'].m.values()) if 'es' in tables else set()
    seen: dict[tuple[str, str, str], int] = {}
    for path in sorted(java_root.rglob('*.java')):
        if path.name in NOT_SHOWN:
            continue
        rel = (path.relative_to(ROOT) if path.is_relative_to(ROOT) else path.relative_to(java_root)).as_posix()
        src = path.read_text(encoding='utf-8', errors='replace')
        found: list[tuple[str, list[str], int]] = []
        for name, recv, ctor, k, n, temps, line in calls(src):
            how = classify(name, recv, ctor, k, n)
            if how == 'skip':
                continue
            found.append((how, temps, line))
        for stmt in literals_outside_calls(src):
            found.append(('sentence', templates(stmt) or [unquote(t[1]) for t in stmt if t[0] in ('str', 'tb')], stmt[0][2]))
        for how, temps, line in found:
            for tpl in temps:
                pt_only = PT in tpl
                tpl = tpl.replace(PT, '')
                if tpl in es_values or not shown_text(tpl, how in ('sentence',)):
                    continue
                for lang, mt in tables.items():
                    if (how == 'pt' or pt_only) and lang == 'es' or how == 'id' and lang not in ('id', 'ko', 'th', 'fr', 'ar', 'vi', 'ru'):
                        continue
                    if not mt.covers(tpl):
                        key = (rel, lang, tpl)
                        seen.setdefault(key, line)
    return sorted((r, lang, t, ln) for (r, lang, t), ln in seen.items())


def esc(s: str) -> str:
    return s.replace('\\', '\\\\').replace('\n', '\\n').replace('\t', '\\t')


def unesc(s: str) -> str:
    return re.sub(r'\\(.)', lambda m: {'n': '\n', 't': '\t'}.get(m.group(1), m.group(1)), s)


def read_baseline(p: pathlib.Path) -> set[tuple[str, str, str]]:
    out = set()
    for line in p.read_text(encoding='utf-8').splitlines():
        if not line or line.startswith('#'):
            continue
        r, lang, t = line.split('\t', 2)
        out.add((r, lang, unesc(t)))
    return out


def write_baseline(p: pathlib.Path, rows) -> None:
    keys = sorted({(r, lang, t) for r, lang, t, _ in rows})
    head = ('# 3DECKER-NX: English texts with no row in es.tsv / pt.tsv / id.tsv / ko.tsv / th.tsv / fr.tsv / ar.tsv / vi.tsv / ru.tsv when this baseline was written (tools/i18n/check_untranslated.py --baseline).\n'
            '# CI fails only on a text not listed here. Add the rows, then shrink this file with --update. path<TAB>lang<TAB>text (\\n = line break)\n')
    p.write_text(head + ''.join(f'{r}\t{lang}\t{esc(t)}\n' for r, lang, t in keys), encoding='utf-8', newline='\n')


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    ap.add_argument('--baseline', type=pathlib.Path, help='compare against this file (written when missing): fail only on new untranslated texts')
    ap.add_argument('--update', action='store_true', help='with --baseline: rewrite the file with the current list')
    ap.add_argument('--quiet', action='store_true', help='print only the counts')
    ap.add_argument('--java', type=pathlib.Path, help=argparse.SUPPRESS)   # the tests' own tree
    ap.add_argument('--i18n', type=pathlib.Path, default=I18N, help=argparse.SUPPRESS)
    a = ap.parse_args(argv)
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    tables = {lang: Matcher(table(lang, a.i18n)) for lang in LANGS}
    rows = sorted(r for d in ((a.java,) if a.java else (JAVA, *MORE)) if d.is_dir() for r in scan(d, tables))
    texts = {t for _, _, t, _ in rows}
    by_lang = {lang: sum(1 for _, la, _, _ in rows if la == lang) for lang in LANGS}
    print(f'untranslated: {len(texts)} texts ({", ".join(f"{la} {c}" for la, c in by_lang.items())})')
    if a.baseline is None:
        if not a.quiet:
            for r, lang, t, ln in rows:
                print(f'{r}:{ln}\t{lang}\t{esc(t)}')
        return 0
    if a.update or not a.baseline.exists():
        write_baseline(a.baseline, rows)
        print(f'baseline written: {a.baseline} ({len(rows)} rows)')
        return 0
    base = read_baseline(a.baseline)
    now = {(r, lang, t): ln for r, lang, t, ln in rows}
    new = sorted(k for k in now if k not in base)
    gone = len(base - set(now))
    for r, lang, t in new:
        print(f'NEW {r}:{now[(r, lang, t)]}\t{lang}\t{esc(t)}')
    if gone:
        print(f'{gone} baseline rows are translated now: shrink the file with --update')
    if new:
        print(f'{len(new)} new untranslated texts: add es.tsv / pt.tsv / id.tsv / ko.tsv / th.tsv / fr.tsv / ar.tsv / vi.tsv / ru.tsv rows (a text made from parts: a "{{}}" row)', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
