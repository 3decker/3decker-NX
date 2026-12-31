"""3DECKER-NX: the people who support the project on Ko-fi and said yes to being named, in the two places that show them, from one file: docs/supporters.txt.

  python -I tools/release/supporters.py write   writes the two places from docs/supporters.txt (add or delete a line there first)
  python -I tools/release/supporters.py check   the two places say what docs/supporters.txt says (exit code 1 if not)

The places: README.md between its supporters marks (near the top, under 3decker's Ko-fi button), and the app's asset 3decker-nx/supporters.txt (Settings > About > Licenses). Without names README.md has no section and
the asset is empty, so the app has no card. A name is plain text: what would be a link, an e-mail, an amount of money or invisible is refused, and in README.md
every sign that Markdown or HTML could read is written as a character reference.
"""
import argparse
import re
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kofi   # noqa: E402

ROOT = kofi.ROOT
SOURCE, README, ASSET = 'docs/supporters.txt', 'README.md', 'android/app/src/main/assets/3decker-nx/supporters.txt'
BEGIN, END = '<!-- supporters:begin -->', '<!-- supporters:end -->'
LONGEST = 40
JOINERS = '\u200c\u200d'   # inside Persian words and emoji


def problem(name):
    """Why this line is not a name to show, or None"""
    if len(name) > LONGEST:
        return f'longer than {LONGEST} characters'
    if any(c not in JOINERS and unicodedata.category(c) in ('Cc', 'Cf', 'Cs', 'Co', 'Cn', 'Zl', 'Zp') for c in name) or re.search('(?:^|\\s)[\u200c\u200d]|[\u200c\u200d]{2}|[\u200c\u200d]$', name):
        return 'has an invisible character'
    if not any(unicodedata.category(c)[0] in 'LNS' for c in name):
        return 'has no letter, number or symbol'
    marks = 0
    for c in unicodedata.normalize('NFC', name):
        marks = marks + 1 if unicodedata.category(c) in ('Mn', 'Me') else 0
        if marks > 3:
            return 'has too many marks on one letter'
    if '@' in name or '://' in name or re.search(r'(?i)\bwww\.|\b[\w-]+\.(?:com|net|org|io|gg|tv|me|app|dev|xyz|link|info|co)\b', name):
        return 'has a link, an e-mail or @: only the name goes here'
    if re.search(r'[$€£¥₩฿]\s*\d|\d\s*[$€£¥₩฿]|(?i:\b(?:usd|eur|gbp|brl)\b)', name):
        return 'has an amount: amounts are never shown'
    return None


def names(root):
    out = []
    for n, line in enumerate((root / SOURCE).read_bytes().decode('utf-8-sig').splitlines(), 1):
        name = line.strip()
        if not name or name == '#' or name.startswith('# '):   # "#1 fan" is a name
            continue
        why = problem(name)
        if why is None and name.casefold() in (x.casefold() for x in out):
            why = 'is there twice'
        if why:
            raise ValueError(f'{SOURCE} line {n}: the name {why}')
        out.append(name)
    return out


def plain(name):
    """The name as README.md writes it: letters, numbers and single spaces as they are, any other ASCII sign as a character reference; one of a right-to-left script kept apart from its neighbours"""
    text = ''.join(c if ord(c) > 127 or c.isalnum() or c == ' ' else f'&#{ord(c)};' for c in name)
    return f'\u2068{text}\u2069' if any(unicodedata.bidirectional(c) in ('R', 'AL') for c in name) else text


def block(people, user):
    if not people:
        return ''
    where = 'Ko-fi' if user == kofi.UNSET else f'<a href="https://ko-fi.com/{user}">3decker\'s Ko-fi</a>'
    return f'''<h3 align="center">Supporters</h3>

<p align="center">
  Thank you to the people who support 3decker-NX on {where} and chose to appear here. Donating is voluntary and unlocks no extra features.
</p>

<p align="center">
{' &middot;{0}'.format(chr(10)).join(plain(p) for p in people)}
</p>

'''


def wanted(root):
    """{file: its text}"""
    people = names(root)
    readme = (root / README).read_bytes().decode('utf-8').replace('\r\n', '\n')
    user = (root / kofi.SOURCE).read_text(encoding='utf-8').strip()
    return {README: kofi.one(f'({re.escape(BEGIN)}\n).*?({re.escape(END)})', block(people, user), readme, README), ASSET: ''.join(p + '\n' for p in people)}


def wrong(root):
    """What does not say the same as docs/supporters.txt"""
    return [f for f, text in wanted(root).items() if not (root / f).is_file() or (root / f).read_bytes().decode('utf-8').replace('\r\n', '\n') != text]


def write(root):
    for f, text in wanted(root).items():   # all of them, before anything is written
        (root / f).write_bytes(text.encode('utf-8'))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('what', choices=('write', 'check'))
    a = ap.parse_args(argv)
    try:
        if a.what == 'write':
            write(ROOT)
        bad = wrong(ROOT)
        n = len(names(ROOT))
    except (OSError, ValueError) as e:
        print(f'supporters: {e}', file=sys.stderr)
        return 1
    print('supporters: these do not say what docs/supporters.txt says, run "write": ' + ', '.join(bad) if bad else f'supporters: the same everywhere, {n} names')
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
