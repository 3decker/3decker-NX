"""The frozen API of a profile's own code (dm/games/<title ID>/patches.py, peanuts-docs/project/ARCHITECTURE.md "Profile code"): it imports only nso_asm, the standard
library's struct, bisect and functools, and, for a rule that finds its place itself (nso_match.py locate_stub), nso_match and loader_census, which ship beside the rewriter
(pack_android.py REWRITER); takes only names those define, and reaches the rewriter only through the ctx helpers below. Profile code ships with the app (owner decision D1 a) and
is to shrink; a new need goes into the rewriter as a helper, not into one game's file."""
import ast
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
IMPORTS = {'nso_asm', 'struct', 'bisect', 'functools', 'nso_match', 'loader_census'}   # bisect ... loader_census: a MATCH_STUBS rule with a search of its own (108466f90)
OURS = ('nso_asm', 'nso_match', 'loader_census')
CTX = {'here', 'emit', 'state', 'site', 'put', 'render_scale', 'limit_only', 'base', 'others', 'build_id',   # base, others: a MATCH_STUBS rule's matched function and its other functions
       'found', 'scratch'}   # found: what a rule's own search returned (108466f90); scratch: a stub's zeroed, writable page (64b37d2bf)
# a profile that may import more, with the reason (Animal Crossing's pinned rows files are patches.tsv variant_rows now)
EXCEPTIONS = {'01002B00111A2000': ({'re'}, "Hyrule Warriors: Age of Calamity: its search looks for several instruction patterns from every byte of main in one pass")}
# a profile that uses more of the ctx, with the reason (none: Kirby's Dream Buffet's ctx.base / ctx.others are the MATCH_STUBS ctx patch_nso.py gives since 2026-12-21)
CTX_EXCEPTIONS = {}


def names(module):
    t = ast.parse((REPO / f'dm/tools/{module}.py').read_text(encoding='utf-8'))
    out = set()
    for n in t.body:
        if isinstance(n, (ast.FunctionDef, ast.ClassDef)): out.add(n.name)
        if isinstance(n, ast.Assign): out |= {x.id for t in n.targets for x in (t.elts if isinstance(t, ast.Tuple) else [t]) if isinstance(x, ast.Name)}   # A, B = 1, 2 too
    return out


class PatchApi(unittest.TestCase):
    def test_every_patches_py_keeps_to_the_api(self):
        defined, problems = {m: names(m) for m in OURS}, []
        for f in sorted((REPO / 'dm/games').glob('*/patches.py')):
            gid = f.parent.name
            allowed = IMPORTS | EXCEPTIONS.get(gid, (set(), ''))[0]
            t = ast.parse(f.read_text(encoding='utf-8'))
            for n in ast.walk(t):
                if isinstance(n, ast.Import):
                    problems += [f'{gid}: import {a.name}' for a in n.names if a.name.split('.')[0] not in allowed]
                elif isinstance(n, ast.ImportFrom):
                    if (n.module or '').split('.')[0] not in allowed: problems.append(f'{gid}: from {n.module} import ...')
                    elif n.module in defined: problems += [f'{gid}: {n.module} has no {a.name}' for a in n.names if a.name != '*' and a.name not in defined[n.module]]
                elif isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id == 'ctx' and n.attr not in CTX | CTX_EXCEPTIONS.get(gid, (set(), ''))[0]:
                    problems.append(f'{gid}: ctx.{n.attr} is not part of the frozen helper API')
        self.assertEqual(problems, [], 'profile code outside its API: add the helper to the rewriter (nso_asm or ctx) instead')

    def test_the_modules_ship_with_the_rewriter(self):
        t = ast.parse((REPO / 'scripts/pack_android.py').read_text(encoding='utf-8'))
        ships, = [ast.literal_eval(n.value) for n in t.body if isinstance(n, ast.Assign) and any(isinstance(x, ast.Name) and x.id == 'REWRITER' for x in n.targets)]
        self.assertEqual([m for m in OURS if m + '.py' not in ships], [])

    def test_exceptions_still_needed(self):
        for gid, (extra, _) in EXCEPTIONS.items():
            text = (REPO / 'dm/games' / gid / 'patches.py').read_text(encoding='utf-8')
            for m in extra: self.assertIn(m, text, f'{gid} no longer uses {m}: drop it from EXCEPTIONS')
        for gid, (extra, _) in CTX_EXCEPTIONS.items():
            text = (REPO / 'dm/games' / gid / 'patches.py').read_text(encoding='utf-8')
            for m in extra: self.assertIn(f'ctx.{m}', text, f'{gid} no longer uses ctx.{m}: drop it from CTX_EXCEPTIONS')


if __name__ == '__main__':
    unittest.main()
