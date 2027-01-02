"""3DECKER-NX: the texts of every question the app asks before it deletes, replaces, resets or overwrites, read out of the Java code of both halves, for
test_i18n_questions. A question is a call of confirmDanger, a dialog with a button whose words say such a thing (ACTS), or a
dialog's text that says it (SAYS). Its texts are the ones in the call,
in the method up to the call when the message is put together there, and in the project's own text methods it calls."""
import functools
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[2]
SRC = {'main': ROOT / 'android/app/src', 's2': ROOT / 's2/android/app/src'}
S2_RES = SRC['s2'] / 'main/res'

ACTS = re.compile(r'(?i)\b(delet|remov|reset|replac|clear|overwrit|restor|clean|forget|eras|wip(e|ing)\b|free up|convert|go back to|older|newer|undo|discard|uninstall|put back|without.backup|'
                  r'new save|import|updat|change|use recommended|use th|copy i|copy and|copy$|start over|again|empty|default|switch)|(?i:removeLabel|resetName)')
SAYS = re.compile(r'(?i)\b(is|are|be) (deleted|removed|replaced|reset|cleared|overwritten)\b|\bdeletes\b')
METHOD = re.compile(r'^ {4,12}(?!return\b|if\b|for\b|while\b|else\b|try\b|switch\b|new\b|synchronized \(|[})/*])[\w<>\[\]., @?]+ (\w+)\([^;{}]*\)(?: throws [\w., ]+)? \{[^\n]*$', re.M)
LITERAL = re.compile(r'"((?:[^"\\\n]|\\.)*)"')
# What is said elsewhere than in the question: errors, short notices, the log
ASIDE = re.compile(r'(?:\bLog\.\w|makeText|\berror|getSharedPreferences|putExtra|new File|\.refused)\(')


def skip(s, i):
    """Past the string, character or comment that starts at i, or i itself"""
    if s[i] in '"\'':
        q, j = s[i], i + 1
        while s[j] != q:
            j += 2 if s[j] == '\\' else 1
        return j + 1
    if s.startswith('//', i):
        return s.find('\n', i) if '\n' in s[i:] else len(s)
    if s.startswith('/*', i):
        return s.index('*/', i) + 2
    return i


def closing(s, i, pair='()'):
    """Where what opens at i closes"""
    n = 0
    while i < len(s):
        j = skip(s, i)
        if j != i:
            i = j
            continue
        n += (s[i] == pair[0]) - (s[i] == pair[1])
        if n == 0:
            return i
        i += 1
    raise ValueError('never closes')


def start(s, i):
    """Where the statement that holds i starts: read from the method's head, so a ; or { in a text is not taken for one"""
    return max(s.rfind(';\n', 0, i), s.rfind('{\n', 0, i), s.rfind('}\n', 0, i)) + 1


@functools.lru_cache(None)
def read(f):
    return f.read_text(encoding='utf-8')


@functools.lru_cache(None)
def files(half):
    return [f for f in sorted(SRC[half].rglob('*.java')) if 'jvmtest' not in f.parts]


@functools.lru_cache(None)
def by_class(half):
    out = {}
    for f in files(half):
        out.setdefault(f.stem, f)
    return out


@functools.lru_cache(None)
def english():
    """The Switch 2 part's English, by resource name"""
    return dict(re.findall(r'<(?:string|plurals) name="(\w+)"[^>]*>(.*?)</(?:string|plurals)>', read(S2_RES / 'values/strings.xml'), re.S))


def bare(code):
    """The code without what is said aside"""
    out, i = '', 0
    for m in ASIDE.finditer(code):
        if m.start() < i:
            continue
        out += code[i:m.start()]
        try:
            i = closing(code, m.end() - 1) + 1
        except ValueError:
            i = len(code)
    return out + code[i:]


def words(code, half, f, deep=True):
    """(texts, resource names) in the code, and in the text methods of the project it calls"""
    code = re.sub(r'(?<!\\)"\s*(?://[^\n]*\s*)?\+\s*(?://[^\n]*\s*)?"', '', bare(code))   # "one " + "text" is one text
    texts, names = set(LITERAL.findall(code)), set(re.findall(r'R\.(?:string|plurals)\.(\w+)', code))
    if deep:
        for cls, name in set(re.findall(r'\b(?:([A-Z]\w+)\.)?([a-z]\w+)\(', code)):
            g = by_class(half).get(cls) if cls else f
            if g is None:
                continue
            for m in re.finditer(r'^ *[\w ]*\b(?:String|CharSequence) ' + name + r'\([^;{}]*\)[^;{}]*\{', read(g), re.M):
                body = read(g)[m.end() - 1:]
                t, n = words(body[:closing(body, 0, '{}')], half, g, False)
                texts |= t
                names |= n
    return texts, names


def label(code):
    """A button's words, resource names read as their English"""
    return re.sub(r'R\.string\.(\w+)', lambda m: '"' + english().get(m[1], m[1]) + '"', code)


def questions(half):
    """(file, line, code of the call, texts, resource names, whether it is a confirmDanger), one per question"""
    out = []
    for f in files(half):
        s, seen = read(f), set()
        spots = [(m.start(), m.end() - 1, True) for m in re.finditer(r'(?<!void )\bconfirmDanger\(', s)]
        spots += [(m.start(), m.end() - 1, False) for m in re.finditer(r'\.set(?:Positive|Neutral|Negative)Button\(', s)]
        for m in re.finditer(r'\.(?:note|text|setMessage|setItems)\(', s):   # a choice whose buttons do not say it: the save state slots
            if SAYS.search(' '.join(LITERAL.findall(s[m.end():closing(s, m.end() - 1)]))):
                said = s[m.start():closing(s, m.end() - 1)]
                out.append((f.name, s.count('\n', 0, m.start()) + 1, said, *words(said, half, f), False))
        for at, opens, danger in sorted(spots):
            end = closing(s, opens)
            head = s[opens:end].split('->')[0]
            if not danger and not ACTS.search(label(head)):
                continue
            a = at if danger else start(s, at)
            if (a, danger) in seen:
                continue
            seen.add((a, danger))
            method = [m.start() for m in METHOD.finditer(s, 0, at)]
            before = s[method[-1]:a] if method else ''
            ask = head if danger else s[a:at] + head
            if danger or 'setMessage(' in ask:
                # a message that is a name, not a text, was put together above
                more = before if re.search(r'[(,]\s*(m|msg|message|body|text|why|what|note|ask|title|action)\b(?!\()', ask) else ''
            else:   # the message is set in another statement of the method
                end_of = closing(s, s.index('{', s.index(')', method[-1])), '{}') if method else at
                more = s[method[-1]:end_of] if method else ''
            text, names = words(ask + '\n' + more, half, f)
            out.append((f.name, s.count('\n', 0, at) + 1, ask, text, names, danger))
    return out


def made_of(piece, joined):
    """Whether the texts hold this piece, whole or in parts put together at run time (a choice between two texts in the middle)"""
    while piece not in joined:
        lo, hi = 0, len(piece)   # the longest start that is there: a shorter start of it always is too
        while lo < hi:
            mid = (lo + hi + 1) // 2
            lo, hi = (mid, hi) if piece[:mid] in joined else (lo, mid - 1)
        if lo < 8:
            return False
        piece = piece[lo:]
    return True


def rows_of(texts, keys):
    """The rows of a language table that hold these texts: each fixed piece of the row's English comes from them"""
    joined = '\0'.join(t for t in texts if len(t) > 3)
    out = []
    for k in keys:
        pieces = [x.strip() for x in re.split(r'\{\}|\\n', k) if len(x.strip()) > 3]
        if pieces and all(made_of(x, joined) for x in pieces):
            out.append(k)
    return out


if __name__ == '__main__':
    for h in SRC:
        for n, line, _, text, names, _ in questions(h):
            print(h, n, line, sorted(text, key=len)[-3:], sorted(names)[:8])
