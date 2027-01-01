#!/usr/bin/env python3
"""A profile imported from another project brings its shader tables, and those name the files and containers that project's splitter reads. Without that reader here, Prepare
finds no shaders (Immortals Fenyx Rising #764, Civilization VII, No Man's Sky) or finds them under other names and reports other shaders. So: every '#<KIND>@<offset>' a
shader_map.tsv names has to be a label some reader of the same side (dm, or s2/dm for Switch 2) writes, and every key of a game.tsv has to be named somewhere in the code.
A gap that is known and not closed is listed below with its reason, and its line has to go when it is closed. No game data, and nothing of the splitter is run."""
import ast, re, unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SIDES = {'Switch 1': 'dm', 'Switch 2': 's2/dm'}
KIND = re.compile(rb'#([A-Za-z][A-Za-z0-9_-]*)@(?:0x[0-9a-f]+|[0-9]+)(?=[#/.+\r\n])')

# (side, title ID, kind): why the map names it and no reader makes it
NO_READER = {
    ('Switch 1', '01001C8016B4E000', 'NXSHADER'): "FIFA 23: a map of another tool, whose names ('datax.big#…', no '/' before) no scan here gives; ssr_eabig.py reads such effects as '#GLSLC@'",
    ('Switch 2', '040000B0196AA000', 'RGXD'): "Red Dead Redemption: its effects are in shaders.rpf, whose member names (in the map) need nxnative's rpf6.py; s2's splitter has no RPF6 reader",
}
# (side, key): the profiles' keys no code here reads
NO_USE = {
    ('Switch 1', 'build_type'): 'a note of the profile (Resident Evil 0 HD Remaster), no setting',
    ('Switch 1', 'fg_compositor_rotate'): "Mario & Luigi: Brothership: Peanuts' frame generation (its PR #961), not in this tree",
    ('Switch 1', 'fg_grid'): "Mario & Luigi: Brothership: Peanuts' frame generation (its PR #961), not in this tree",
    ('Switch 1', 'shader_covers'): "FIFA 23: a build whose shaders the listed version's tables cover, a check of nxnative's game.py",
    ('Switch 2', 'fps_max'): "Pikmin 4: nxnative's limit for its frame rate setting",
    ('Switch 2', 'nro_build'): 'Mario Tennis Fever: read by the dm side and by its patch checks only',
    ('Switch 2', 'pool_skip_retired'): 'Ocarina of Time: a switch of Asterwake, not in its public source',
    ('Switch 2', 'tex_release'): 'Ocarina of Time: a switch of Asterwake, not in its public source',
    ('Switch 2', 'zip_store'): 'how a Mac or iPhone app is packed, which this app does not do',
}


def label_kinds(tools):
    """The kinds the readers write: '#KIND@' (or '#KIND' at its end, the offset added by a caller) in the text of an f-string, or as a whole string set to a name (TAG = '#OCT@').
    A string in a list of kinds, as SINGLE_STAGE's, or one that is only looked for writes none. And, where an f-string has '#{…}@', the plain strings handed to calls or
    standing in an f-string's braces (movie_networks(…, 'NDVE'), {"XBC1" if xbc else "cmp-zlib"})"""
    made, given, by_name = set(), set(), False
    text = lambda n: isinstance(n, ast.Constant) and isinstance(n.value, str)
    for p in sorted(tools.glob('*.py')):
        for n in ast.walk(ast.parse(p.read_text(encoding='utf-8'))):
            if isinstance(n, ast.JoinedStr):
                parts = [v.value if text(v) else None for v in n.values]
                for i, t in enumerate(parts):
                    if t is None: continue
                    made.update(re.findall(r'#([A-Za-z][A-Za-z0-9_-]+)(?:@|$)', t))
                    if t.endswith('#') and i + 2 < len(parts) and parts[i + 1] is None and (parts[i + 2] or '').startswith('@'): by_name = True
                given.update(c.value for v in n.values if not text(v) for c in ast.walk(v) if text(c))
            elif isinstance(n, ast.Call): given.update(a.value for a in n.args if text(a))
            elif isinstance(n, ast.Assign) and text(n.value) and (m := re.fullmatch(r'#([A-Za-z][A-Za-z0-9_-]*)@', n.value.value)): made.add(m[1])
    return made, given if by_name else set()


def map_kinds(games):   # {kind: {title ID: a source}} of the profiles' maps
    out = {}
    for p in sorted(games.glob('*/shader_map.tsv')):
        data = p.read_bytes()
        for m in KIND.finditer(data):
            of = out.setdefault(m[1].decode(), {})
            if p.parent.name not in of: of[p.parent.name] = data[data.rfind(b'\t', 0, m.start()) + 1:data.find(b'\n', m.end())].decode('utf-8', 'replace').strip()
    return out


def code_words(side):
    """The quoted words of a side's code. Switch 2's: s2 and the script that imports it into the app"""
    roots = [REPO / 'dm', REPO / 'scripts', REPO / 'peanuts/scripts', REPO / 'android/app'] if side == 'Switch 1' else [REPO / 's2', REPO / 'android/s2lib']
    out = set()   # (the app's package dev.peanuts.build is code, not a build's output)
    for root in roots:
        for p in root.rglob('*'):
            rel = p.relative_to(REPO).as_posix()
            if p.suffix not in ('.py', '.c', '.h', '.inc', '.m', '.java', '.gradle', '.sh') or re.search(r'/((?<!dev/peanuts/)build|third_party|tests|jvmtest)/', rel) or not p.is_file(): continue
            if rel.endswith('dm/tools/docs_patches.py'): continue   # it names the profiles' keys for the documents
            out.update(re.findall(r'''["']([A-Za-z_][A-Za-z0-9_]*)(?:\\t)?["']''', p.read_text(encoding='utf-8', errors='replace')))
    return out


class ProfileSources(unittest.TestCase):
    maxDiff = None

    def test_every_source_kind_has_a_reader(self):
        gaps = {}
        for side, root in SIDES.items():
            made, given = label_kinds(REPO / root / 'gfx/tools')
            for kind, games in map_kinds(REPO / root / 'games').items():
                if kind not in made | given: gaps.update({(side, g, kind): source for g, source in games.items()})
        new = [f'{side} {g}: no reader writes #{kind}@ ({source})' for (side, g, kind), source in sorted(gaps.items()) if (side, g, kind) not in NO_READER]
        self.assertEqual(new, [], 'bring the reader with the profile (its origin has one)')
        self.assertEqual(sorted(set(NO_READER) - set(gaps)), [], 'closed: take the line out of NO_READER')

    def test_every_profile_key_is_read(self):
        gaps = {}
        for side, root in SIDES.items():
            words = code_words(side)
            for p in sorted((REPO / root / 'games').glob('*/game.tsv')):
                for ln in p.read_text(encoding='utf-8').splitlines():
                    key = ln.split('\t')[0]
                    if key and not ln.startswith(('#', ' ', '\t')) and key not in words: gaps.setdefault((side, key), []).append(p.parent.name)
        self.assertEqual({k: v for k, v in sorted(gaps.items()) if k not in NO_USE}, {}, 'a key no code reads does nothing here')
        self.assertEqual(sorted(set(NO_USE) - set(gaps)), [], 'read now, or in no profile: take the line out of NO_USE')

    def test_a_list_of_kinds_is_no_reader(self):
        import tempfile
        with tempfile.TemporaryDirectory() as t:
            Path(t, 'a.py').write_text("""ONE = ('#LISTED@', '#ALSO@')\nout = f'{x}#MADE@{c:#x}'\ny = f'{x}#{tag}@{c:#x}'\nTAG = '#TAGGED@'\nz = f'{x}#ENDS'\nread(d, 'GIVEN')\nif '#ASKED@' in s: pass\n""", encoding='utf-8')
            made, given = label_kinds(Path(t))
        self.assertEqual(made, {'MADE', 'TAGGED', 'ENDS'}); self.assertIn('GIVEN', given); self.assertFalse({'LISTED', 'ALSO', 'ASKED'} & (made | given))


if __name__ == '__main__':
    unittest.main()
