#!/usr/bin/env python3
"""3decker-NX: the answers to the survey about the app (app 2.1.8+: Opinion.surveyText), by option, by version and by language, and what players wrote.

    survey.py            # reads the opinions sent from the app (the issues stars.py reads; gh) and prints the counts and the comments
    survey.py --counts   # without the comments

An answer is an opinion whose text starts with "[survey 1] likes: interface, chat | dislikes: mods | lang: fr", then "| why: ..." and "| change: ..." with the player's words.
Of each installation only the last answer counts. Python 3 standard library only; runs with python -I.
"""
import collections
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import stars   # noqa: E402

PARTS = ('interface', 'games', 'settings', 'mods', 'textures', 'controls', 'consoles', 'screens', 'saves', 'updates', 'chat', 'support', 'help', 'translation', 'other')   # Opinion.java's
NONE = 'none'
LINE = re.compile(r'^\[survey 1\] likes: ([a-z, -]+) \| dislikes: ([a-z, -]+) \| lang: ([a-z]{2})(?: \| why: ([^|]*?))?(?: \| change: ([^|]*))?$', re.M)


def answers(bodies):
    """[{likes, dislikes, lang, why, change, stars, app}] of the survey's answers among the comments' texts (oldest first), the last one of each installation"""
    last = {}
    for i, b in enumerate(bodies):
        words, mark, box = b.partition('```text\n')
        m = LINE.search(re.sub(r'\\([\\`*_\[\]<>|~!#+.-])', r'\1', words))   # the Worker escapes what GitHub would read as Markdown
        if not m or not mark or not stars.MARK.search(b):
            continue
        d = dict(l.split(': ', 1) for l in box.split('\n```')[0].splitlines() if ': ' in l)
        app = re.search(r'\d+\.\d+\.\d+', d.get('app', ''))
        keys = lambda s, known: [k for k in s.split(', ') if k in known]
        v = stars.VOTER.search(b)
        last[v[1] if v else i] = {'likes': keys(m[1], PARTS), 'dislikes': keys(m[2], PARTS + (NONE,)), 'lang': m[3], 'why': (m[4] or '').strip(), 'change': (m[5] or '').strip(),
                                  'stars': d.get('stars', '?'), 'app': app[0] if app else '?'}
    return list(last.values())


def table(a):
    """The counts of these answers: option, how many like it, how many do not"""
    likes, dislikes = (collections.Counter(k for x in a for k in x[w]) for w in ('likes', 'dislikes'))
    rows = sorted(PARTS, key=lambda k: (-likes[k] - dislikes[k], PARTS.index(k)))
    return ''.join(f'  {k:<12}{likes[k]:>6}{dislikes[k]:>10}\n' for k in rows if likes[k] or dislikes[k]) + f'  {"I like it all":<12}{dislikes[NONE]:>15}\n'


def report(a, comments=True):
    out = [f'{len(a)} answers\n  {"":<12}{"like":>6}{"dislike":>10}\n{table(a)}']
    for what, name in (('app', 'Version'), ('lang', 'Language')):
        key = (lambda v: [int(n) if n.isdigit() else -1 for n in v.split('.')]) if what == 'app' else (lambda v: v)
        for v in sorted({x[what] for x in a}, key=key):
            some = [x for x in a if x[what] == v]
            out.append(f'{name} {v}: {len(some)} answers\n{table(some)}')
    if comments:
        said = [x for x in a if x['why'] or x['change']]
        out.append(f'Written comments: {len(said)}\n' + ''.join(f"- {x['stars']}/5, {x['app']}, {x['lang']}. Likes {', '.join(x['likes']) or '-'}; dislikes {', '.join(x['dislikes']) or '-'}\n"
                                                                + (f"    why: {x['why']}\n" if x['why'] else '') + (f"    change: {x['change']}\n" if x['change'] else '') for x in said))
    return '\n'.join(out)


def main():
    if sys.argv[1:] not in ([], ['--counts']):
        raise SystemExit(__doc__)
    sys.stdout.reconfigure(encoding='utf-8')
    print(report(answers(stars.opinions()), not sys.argv[1:]))


if __name__ == '__main__':
    main()
