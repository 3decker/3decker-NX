"""SettingKeys.java (the launcher's one registry of per-game settings) read from its source, for the tests that ask which lists a key is in."""
import re
from pathlib import Path

SRC = Path(__file__).resolve().parents[3] / 'android/app/src/main/java/dev/nxnative/android/SettingKeys.java'
ROW = re.compile(r'''k\("(\w+)", '(.)', (\w+), ([\w |]+?), "''')
SHORT = {'RR': {'S1', 'REPORT', 'RESET'}, 'RRS': {'S1', 'REPORT', 'RESET', 'SHARE'}, 'R': {'S1', 'RESET'}, '0': set()}


def rows():
    """name → (type, scope, flags), in registry order"""
    out = {}
    for name, typ, scope, expr in ROW.findall(SRC.read_text(encoding='utf-8')):
        flags = set()
        for t in (x.strip() for x in expr.split('|')): flags |= SHORT.get(t, {t})
        out[name] = (typ, scope, flags)
    return out


def keys(*flags):
    """The keys of the rows that have every flag, in registry order"""
    return [n for n, (_, _, f) in rows().items() if set(flags) <= f]
