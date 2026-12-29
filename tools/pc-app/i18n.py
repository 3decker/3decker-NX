# The window's texts: lang/<code>.tsv, one "key<TAB>text" a line (\n is a new line, {name} is filled in). A new language is a new file: its "language" row is the
# name shown in the list. A key a language lacks is shown in English. peanuts/tests/test_pc_app.py checks every file's keys and {names}.
import locale, os
from pathlib import Path

HERE = Path(__file__).resolve().parent / 'lang'


def read(path):
    out = {}
    for line in Path(path).read_text(encoding='utf-8').splitlines():
        if line and not line.startswith('#'):
            k, _, v = line.partition('\t'); out[k] = v.replace('\\n', '\n')
    return out


def languages(): return {p.stem: read(p) for p in sorted(HERE.glob('*.tsv'))}


def system_language(have):
    code = ''
    if os.name == 'nt':
        import ctypes
        code = locale.windows_locale.get(ctypes.windll.kernel32.GetUserDefaultUILanguage(), '')
    code = (code or os.environ.get('LANG', '')).split('_')[0].lower()
    return code if code in have else 'en'


class Texts:
    def __init__(self, code=None):
        self.all = languages(); self.set(code)

    def set(self, code): self.code = code if code in self.all else system_language(self.all)

    def __call__(self, key, **k):
        s = self.all[self.code].get(key) or self.all['en'].get(key) or key
        return s.format(**k) if k else s

    def has(self, key): return key in self.all['en']
